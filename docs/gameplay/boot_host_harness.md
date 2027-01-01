# Host boot / title / menu state-flow harness (p75)

Deterministic, fixed-step (60 Hz) **host** harness that drives the original-data
boot → title → settings → pause flow and emits a canonical
`dg-parity-trace-v1` trace, structural screen snapshots, a portable golden and a
JSON summary. It is a data-driven integration harness over already-committed
converted original data and recovered controllers; it is **not** a pixel
renderer, not a PS4/Orbis binary and not a capture from the original runtime.

- Module: `src/boot_harness/` (`dg_boot_harness` library, `dg_boot_harness_cli`)
- Tests: `tests/boot_harness/` (`dg_boot_harness_tests` + 3 CLI golden tests)
- Scenarios: `data/config/boot_harness_scenarios.json`
- Source of runtime data: `data/config/boot_config.json` (compiled by
  `tools/assets/compile_config_data.py`, schema `dg.config.boot_config/1`),
  `analysis/gameplay/*`, `analysis/ui/layouts/*`, `analysis/video/video_inventory.json`,
  r22 localization, r23 settings/pause controllers, r28 persistence, r07 input.

## Files and targets

| File | Purpose |
| --- | --- |
| `src/boot_harness/boot_harness.h` | Public API: `Phase`, options, result, scenario/step/seed structs, golden/verify/write helpers |
| `src/boot_harness/boot_harness.cpp` | Fixed-step `Harness` state machine, real asset/localization/UI/persistence wiring, trace/event/snapshot/golden emission |
| `src/boot_harness/scenarios.cpp` | Self-contained scenario JSON parser and validator (`dgps4.boot_harness_scenarios/1`) |
| `src/boot_harness/trace_json.cpp/.h` | Canonical compact ASCII sorted-key JSON writer, SHA-256 |
| `src/boot_harness/harness_main.cpp` | `dg_boot_harness_cli` argument parsing, `--golden-verify`, `--list-scenarios` |
| `tests/boot_harness/test_boot_harness.cpp` | 7 test cases covering parser, 3 scenarios, trace/snapshot/golden invariants, options, faults, timeouts |
| `tests/boot_harness/golden/*.txt` | Committed goldens (68 / 76 / 56 keys) verified by CTest |
| `data/config/boot_harness_scenarios.json` | `first_run`, `replay_boot_flow`, `returning_player` |

The root `CMakeLists.txt` adds `src/boot_harness` and `tests/boot_harness` and
adds `dg_boot_harness`, `dg_boot_harness_cli`, `dg_boot_harness_tests` to the
required target lists.

## Real inputs consumed

The harness does not carry its own copies of boot data; every value comes from
committed original-data compilations and recovered code:

- **`data/config/boot_config.json`** (via `dg::bootslice::load_boot_config_from_repo`):
  - `show_splash=true`, `splash_skippable=true`, `notice_auto_advance=false`
    (fix01: fresh-launch splash enabled; Legal Notice waits for ENTER and never
    auto-advances)
  - states/phases (`boot_checks`, `splash`, `loading`, `boot_notice`,
    `boot_logo`, `language_select`, `title`, `error`)
  - 15 languages (`en, ja, zh-Hans, zh-Hant, ko, ru, fr, de, es-ES, es-419, it,
    pt-BR, pl, tr, th`) with `SYS_05BTN_LNG_*` display keys
  - required assets: `Boot.umap, BP_GameMode_Boot, BP_PlayerController_Boot,
    WB_Boot, WB_LanguageSelect, WB_Title, WB_Title_Logo, WB_Setting,
    CS_Title_NewGame, CS_Title_Continue, CS_Title_Settings, CS_Title_Exit`
  - logo URIs `Movie/Logo/T_PRERENDER_OP_{EN,JP,SC}.mp4` and variant rules
    `ja→JP`, `zh-Hans→SC`, fallback `EN`
  - `timing_seconds`: `fade_in 0.5, hold 4.5, min_input 0.5, splash_lead_in 4.0,
    splash 11.5, min_loading 0.05, timeout 5.5, load_timeout 10.0,
    logo_fallback 40.541667` (fix01: splash lead-in/white card bounded by the
    observed p49/a34 original captures; notice fade-in/hold/timeout follow the
    confirmed `WB_Boot Start_INST` timeline; `hold_seconds` is only used when
    `notice_auto_advance=true`)
  - notice text tables (`SYS_ATTENTION_010` heading / `SYS_ATTENTION_020` body in
    the 15 languages)
- **`dg::bootslice::ConvertedBootAssetSource`** — loads converted widget layout
  JSON records for `WB_LanguageSelect`, `WB_Setting_ChoiceButtonLang`, `WB_Boot`,
  `WB_Title_Logo`, `WB_Title` from `analysis/...` (preflight, load, error
  injection hooks).
- **`dg::bootslice::ConvertedBootMediaPlayer`** — reads
  `analysis/video/video_inventory.json` and reports logo movie duration
  (2433 ticks from `40.541667 s × 60`) / media-end / loop metadata.
- **`dg::ui::ScreenRuntime` / `WidgetCatalog`** — instantiates the real extracted
  widget layouts; focus/navigation uses the real node paths.
- **`dg::loc_ui::LocUiRuntime`** — resolves notice heading/body, title actions,
  language display names and settings/pause labels from the real localization
  tables (e.g. `SYS_05BTN_LNG_*`, `SYS_ATTENTION_*`, settings/pause keys).
- **r23 `SettingsUiController` / `PauseMenuController`** — real settings tabs
  (General/Sound/Language/…), draft/apply/confirm flow, embedded-from-pause
  return semantics, pause confirm overlay and Return-to-Title replace.
- **r28 `PersistenceService` / `MemoryBootSaveStore` / `PersistenceBootSaveStore`**
  — real system/save/config paths and serialization for `returning_player`
  (`memory_save=false`); spoofed in-memory store for other scenarios.
- **r07 `dg::input::InputManager`** — raw keyboard frames produced by the script
  driver (press/release per key) are mapped to logical UI actions through
  `data/config/input_map.json`; the harness feeds key frames, never logical
  actions directly.
- **Recovered boot decision/state code** (`dg::gameplay::boot::BootOptions`,
  `configure_boot_runtime`, `BootFlow`) for `ShouldPlayBootFlow`,
  `NeedsFirstLanguageSelect`, language default/save, logo variant selection.

### Provenance / evidence status

- Original exe: `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.
- `b15` (`docs/gameplay/boot_sequence.md`, `analysis/gameplay/boot_sequence.json`)
  and `b18` (`docs/gameplay/boot_state_machine.md`,
  `analysis/gameplay/boot_b18_state_probe.json`) supply the config-derived
  sequence, timers status, 15-language table and logo invariants.
- `p48` (agent-21) reported in `#p75` (2026-12-30) confirmed static/runtime
  findings, reproduced in the trace header `evidence` string:
  - `BCS_BootFlowSubsystem::ShouldPlayBootFlow` thunk `0x144cd22d0` → impl
    `0x144e481b0` → tail-jump `0x144e47d70` (checks startup string
    `"From"`/`"Menu"`, sets `[subsys+0x48]`); `HasPlayedBootFlow` `0x144ccf540`
    returns `[rcx+0x48]`.
  - `BCS_UserSettingsSubsystem::NeedsFirstLanguageSelect` impl `0x144dc0750`
    (`NoLanguageSelect` setting → false; else `[this+0x70] <= 1`);
    `SetLanguageByIndex 0x144dc1ef0`; `SaveCurrentLanguageIfNotSaved
    0x144dc19c0`; `GetDefaultCulture 0x144dbddb0`.
  - `BCS_AsyncAction_FirstLanguageSelect::ShowFirstLanguageSelectIfNeeded`
    `0x144cd2360` → `0x144e47c60`; `HandleLanguageDecided` `0x144ccf200` →
    `0x144e47a70`.
  - `BCS_BootNoticeWidget::BeginLogoMovie` `0x144ccd5a0` → `0x144e48530`;
    `HandleLogoMovieEndReached` `0x144ccf220` → `0x144e48af0`;
    `GetLocalizedLogoMovie` `0x144cce4a0` → `0x144e488c0` (`ja*→JP`,
    `zh-Hans/zh-CN/zh-SG→SC`, else `EN`).
  - `Boot.umap` ExecuteUbergraph: `ShouldPlayBootFlow=false → Show Title`
    directly; `true → ShowFirstLanguageSelectIfNeeded(WB_LanguageSelect, 10000)
    → OnFinished → Start Boot Flow` → `WB_Boot` notice/logo →
    `OnFinishFadeOut` 0.2 s → `WB_Title`. Observed fresh-launch order (`p02`):
    Language Select (~96.8 s) → Alliance Arts splash (~143.0 s) → notice
    (~183.7 s) → logo (~190.4 s) → Title (~240.6 s).
  - `WB_Title_Logo` switch: `en→0`, `ja→1`, `zh-Hans→2`, default→0.
  - Evidence caveat: these p48/p03 details were shared via fleet chat while
    their branches were still WIP; agent-59 did not independently re-analyze
    the exe. p48's `analysis/rev/boot_functions.json` and p03's
    `analysis/gameplay/boot_flow_recovered.json` were not present on origin at
    the time of writing (see Handoff).

## State machine

Phases (`dg::boot_harness::Phase`, fixed 60 Hz, `kFixedDt = 1/60`):

`boot_checks → [language_select] → [boot_notice → [splash] → boot_logo] → title →
[gameplay] → [pause] → [settings] → … → error`

The harness does not have a `loading` phase; its `boot_checks` performs the
asset preflight/load like the `loading` state of `BootFlow`. Fresh launch order
observed in the original (`p49`/`a34`) and reproduced here: Language Select →
Legal Notice → dark lead-in + white Alliance Arts splash → localized logo ->
Title (fix01). Returned profiles with `ShouldPlayBootFlow=false` go straight to
Title; `replay_boot_flow=true` replays notice → splash → logo → Title.

| Phase | Entry / guards | Behaviour | Exit |
| --- | --- | --- | --- |
| `boot_checks` | Every run start and error retry | Preflight required assets from `boot_config.json` (`ConvertedBootAssetSource`), load boot config, input map, layouts; emits `assets_loaded`/`asset_preflight_*` events; waits `min_loading_seconds` (0.05 s → 3 ticks) | Failure → `error`; `needs_language_select` → `language_select`; else `route_to_boot_stage()` (`boot_notice` when `ShouldPlayBootFlow`, else `title`) |
| `language_select` | `NeedsFirstLanguageSelect` true (no saved language and not `no_language_select`); entered from `boot_checks` before the boot-flow stages | Instantiates real `WB_LanguageSelect` (84 nodes, 16 focusable, focus on `Lang_0`); 15 language buttons + `DecideButton`; Confirm on a language saves system language via boot save store (`save.system`), then `HandleLanguageDecided`; Cancel/Back on initial select stays | Confirm → save (failure → `error`) → `boot_notice` (when boot flow should play) else `title` |
| `boot_notice` | Only when `ShouldPlayBootFlow` true (`!has_played_boot_flow` or `replay_boot_flow`) | Instantiates real `WB_Boot` layout (12 nodes), resolves localized `SYS_ATTENTION_010/020` text into heading/body; min-input gate `min_input_seconds×60 = 30` ticks (Confirm/Cancel before the gate is ignored and counted); `notice_auto_advance=false` → no auto gate and no timeout (waits for user input, like the original ENTER); opt-in auto gate `hold_seconds×60 = 270` ticks when `notice_auto_advance=true` | `notice_skipped{source=input,...}` (Confirm/Cancel at/after gate) or opt-in `notice_auto_advanced{source=auto,...}` → `splash` (when enabled) else `boot_logo` |
| `splash` | Only if `boot_config.show_splash=true` and not `skip_splash`, after `boot_notice` | `splash_started` event with `lead_in_ticks=240`, `ticks=930`, `skippable=true`; dark lead-in `ceil(splash_lead_in_seconds×60)=240` ticks (runtime draws nothing/black) then white Alliance Arts card `ceil(splash_seconds×60)=690` ticks; Confirm/Cancel before lead-in is ignored and counted (`ignored_inputs`), at/after lead-in skips (when `splash_skippable`); auto timeout at 930 ticks | `splash_finished{skipped,ticks_in_state}` → `boot_logo` |
| `boot_logo` | After notice (+ splash when enabled) | Selects logo variant from language (`ja→JP`, `zh-Hans→SC`, else `EN`), instantiates `WB_Title_Logo` (4 nodes, screen `video`), resolves URI `Movie/Logo/T_PRERENDER_OP_<V>.mp4`, starts `ConvertedBootMediaPlayer` (duration from `video_inventory.json`, 2433 ticks = 40.541667 s; emits `video` play record); min-input gate 30 ticks | `logo_finished{reason=input_skip}` at/after gate or `logo_finished{reason=media_end}` at duration → complete flow (`has_played_boot_flow` save) → `title`; `logo_play_failed` → `error` |
| `title` | Boot flow done or skipped | Instantiates real `WB_Title` (73 nodes, 10 focusable, initial focus `Root/VerticalBox_0/Button_NewGame/NavButton`); actions filtered by `title_actions`: `Continue` disabled unless a game save exists; navigation via real focus graph (Up/Down wrap); `Enter` on New Game → title action `new_game`, Continue (if enabled) → `gameplay`, Settings → `settings` (push), Exit → quit | Transition as selected; title quit sets `result=quit` |
| `gameplay` | Title Continue, or synthetic boundary for pause tests | Host gameplay boundary (no gameplay gameplay logic; `WB_Gameplay` out of scope); `Escape` opens `pause`; `gameplay_entered`/`gameplay_left` events | `Escape` → `pause` (push) |
| `pause` | Escape from gameplay | Instantiates real r23 `PauseMenuController` (34 nodes; focus `…/TrickListButton`); buttons Trick List / Settings / Title (localized); Trick List → `trick_list_requested` event (host boundary, no `WB_TrickList`); Settings → `settings` (push, return=Pause); Title → confirm overlay (default No), Left/Right toggles, Left+Enter confirms Return to Title → replace `title` (depth 1); Cancel/Back restores focus; Escape resumes → `gameplay` | `Escape`/Back → `gameplay`; confirmed Title → `title`; Settings → `settings` |
| `settings` | Title Settings push, or Pause Settings push | Real r23 `SettingsUiController`: 143 nodes, initial tab General / focus `TabGeneralButton`; three tabs General/Sound/Language (`R` = host convenience TabRight; cyclic); draft edits; Default/Confirm overlay default NO, Left/Right toggles, Enter on YES applies (emits `settings_applied`, writes real settings save via persistence, updates language/UI, emits `settings_language_changed` when changed); Cancel/Back discards and pops; language changes on the Language tab (15 `LangButton_*` + Default) update the applied language | Apply stays; Cancel (`settings_closed`) → returns to `title` or `pause` with `pause_resumed_from_settings` when embedded from pause |
| `error` | Asset preflight/load failure, save failure, or runtime boot failure | Emits `asset_preflight_failed` / `asset_load_failed` / `save_write_failed` events and `error_entered{code,detail}` with screen `error` (repeat failures emit `error_repeated`); Confirm retries (`error_retry`, `error_retries` counter, back to `boot_checks`); Cancel/Back (`error_quit`) ends `result=quit` | Retry → `boot_checks`; quit → end |

Additional fixed mappings:

- `show_splash=true` in the real `boot_config.json`: every fresh/replay boot
  flow runs `boot_notice → splash → boot_logo`; `--skip-splash` /
  `options.skip_splash` (or `-nosplash` in the boot switches) bypasses the
  `splash` phase; a returning profile with `ShouldPlayBootFlow=false` skips the
  whole boot flow (notice/splash/logo) and goes straight to `title`.
- `ShouldPlayBootFlow` is true when `replay_boot_flow` is set or the seed has
  not played the boot flow; `needs_language_select` mirrors `NoLanguageSelect`
  (`options.no_language_select`) and `!has_saved_language`.
- `system_language` / seed language codes must be one of the 15 config codes
  (e.g. `es-ES`, not bare `es`; bare `es` fails with an `unsupported` error).
- Times are rounded to ticks with `llround`/`ceil` at 60 Hz; the harness uses
  no wall clock and no RNG, so traces are byte-identical across runs.
- Pause/Return-to-Title replaces the stack to `title` depth 1; title Settings
  and pause Settings are pushes (depth 2).
- Ignored/unbound inputs are counted in `ignored_inputs` (0 in all committed
  scenarios).

## Scripted input and scenarios

Scenario file schema `dgps4.boot_harness_scenarios/1`:

```json
{
  "schema": "dgps4.boot_harness_scenarios/1",
  "scenarios": [{
    "name": "first_run",
    "description": "...",
    "seed": {"has_played_boot_flow": false, "has_saved_language": false,
             "language_code": "", "has_game_save": false},
    "options": {"skip_splash": false, "replay_boot_flow": false,
                "memory_save": true, "system_language": "",
                "no_language_select": false},
    "steps": [{"wait": "title", "wait_focus": "Root/.../NavButton",
               "keys": ["Down", "Enter"], "note": "...",
               "min_ticks": 0, "timeout_ticks": 4000,
               "hold_frames": 2, "gap_frames": 1}]
  }]
}
```

- `wait`: one of `boot_checks, language_select, splash, boot_notice, boot_logo,
  title, gameplay, settings, pause, error`.
- `keys`: raw key names mapped through `input_map.json`; each key is held for
  `hold_frames` ticks, released, then `gap_frames` idle ticks (defaults 2/1).
  Empty `keys` makes a labelled observation step.
- `wait_focus`: optional exact ScreenRuntime focus path condition.
- `min_ticks`: ticks already spent in `wait` before the step may start.
- `timeout_ticks`: step wait budget (default 4000); expiry produces
  `script_timeout`, `result=timeout`, `ok=false`.
- `note` (≤160 chars): recorded as a `script_note` event at step start.
- Validation rejects: malformed JSON, wrong root/schema, missing/empty steps,
  unknown wait state, unknown key names, wrong types, out-of-range numbers,
  invalid scenario names (must match `[A-Za-z0-9_.-]+`), duplicate names,
  overlong notes.

Committed scenarios:

1. **`first_run`** — fresh profile (no saves), memory boot save store.
   Language Select first (snapshot tick 11): Right to `Lang_1` (ja), Confirm
   highlights, 4×Down to DecideButton, Confirm saves ja; notice at tick 31
   (`notice_entered`, `auto_advance=false`, `min_input_ticks=30`), Confirm
   30 ticks later (tick 61) skips the Legal Notice
   (`notice_skipped{action=Confirm,source=input,ticks_in_state=30}`); splash
   starts tick 61 (`lead_in_ticks=240,ticks=930,skippable=true`), dark lead-in
   then white card, skipped by Confirm at tick 311 (`skipped=true,
   ticks_in_state=250`); JP logo (`T_PRERENDER_OP_JP`) starts tick 311 and is
   skipped at tick 341 (30 ticks); Title in ja at tick 341 with Continue
   disabled; Down to Settings, Enter; Settings General tab: Down→Text Speed
   Prev, Right→Next, Enter steps Normal→Fast; 10×Down→Default, Right→Confirm,
   Enter opens Apply overlay; Left→YES, Enter applies (`settings_applied`,
   settings save written); Backspace closes settings to Title with focus
   preserved on Settings; Down→Quit Game, Enter quits.
   Observed: `result=quit ok=true final_state=title ticks=411 last_tick=410
   records=137 trace_sha256=f5ea74208825edb22ae446ade9c3fa448651029f4c20b6c9de876cf9f790a1bf`;
   state sequence `boot_checks,language_select,boot_notice,splash,boot_logo,title,settings,title`;
   6 snapshots; counters `events=35, input_presses=32, input_releases=31,
   language_select_confirms=1, notice_skips=1, logo_skips=1, save_writes=2,
   saves=4, settings_applies=1, settings_opens=1, title_actions=2, ui=23,
   videos=2`; `active_language=ja`, settings save 1142 B sha256
   `3f8a358c66e96bdb1627097cfcbc59ab5961b5b391f3e7bf23ed7113e2d8df69`, no
   system save.
2. **`replay_boot_flow`** — played/saved profile (`language_code=en`,
   `has_game_save=true`), `replay_boot_flow=true`, memory store. Notice at tick
   11 (`auto_advance=false`), skipped by Confirm at tick 41 (30 ticks); splash
   starts tick 41 (`lead_in_ticks=240,ticks=930`), runs the full timed path
   (930 ticks = 4.0 s lead-in + 11.5 s white card, `skipped=false`) to tick
   971; EN logo (`T_PRERENDER_OP_EN`) plays to `media_end` (play tick 971,
   finish tick 3404, duration 2433 ticks = 40.541667 s); Title Continue
   enabled (seeded game save); Down→Continue, Enter → gameplay; Escape →
   pause; Trick List raises `trick_list_requested`; Down→Settings, Enter →
   embedded Settings; `R`→Sound tab, Down→Master Volume Prev, Enter steps
   100→95 (draft only); Backspace cancels (draft discarded,
   `pause_resumed_from_settings`, focus restored on Settings); Down→Title,
   Enter → confirm overlay, Enter on Cancel restores focus to Title; Escape
   resumes gameplay; Escape → pause again; Down×2 → Title, Enter → confirm,
   Left→OK, Enter confirms `return_to_title` (replace); Title reloaded at tick
   3464, Up wraps New Game→Quit Game, Enter quits.
   Observed: `ticks=3471 last_tick=3470 records=124
   trace_sha256=4d923ea6de05444dd00d2a19eca446c5d853af8f0d9d78f3129826b19417e0de`;
   sequence `boot_checks,boot_notice,splash,boot_logo,title,gameplay,pause,settings,pause,gameplay,pause,title`;
   8 snapshots; counters `events=49, input_presses=23, input_releases=22,
   notice_skips=1, pause_opens=2, trick_list_requests=1, save_writes=1,
   saves=2, settings_opens=1, title_actions=2, ui=12, videos=2`;
   `logo_skips=0`; `pause_final_action=return_to_title`; `active_language=en`.
3. **`returning_player`** — played/saved profile, real persistence
   (`memory_save=false`); seed written through `PersistenceService` before the
   run. `ShouldPlayBootFlow=false` → Title directly (no notice/splash/logo);
   Down×2 → Settings, Enter; `R`×2 → Language tab; Down×2 → `LangButton_ja`,
   Enter selects ja in draft; 14×Down → Default, Right→Confirm, Enter opens
   Apply overlay; Left→YES, Enter applies: system language ja + settings
   saves, UI relocalized; Backspace closes settings to Title in ja with focus
   preserved; Down→Quit Game, Enter quits.
   Observed: `ticks=99 last_tick=98 records=113
   trace_sha256=d54cf515eec5d2a26bb6f98f0282e8c11a4891ed92d6a4d38c5c29e083b2ab68`;
   sequence `boot_checks,title,settings,title`; 3 snapshots; counters `events=22,
   input_presses=29, saves=3, settings_applies=1, settings_language_changes=1,
   settings_opens=1, title_actions=2, ui=25`; system save 172 B sha256
   `42abffa3d2cce43ee36ef5a97ea99d06f095828adca18ea8b79bceb21d19d2ab`,
   settings save 1144 B sha256
   `362b2224109f54cd56fa2671d717bd663a9f8961a60a08ffeb0d8e46c8eaea46`.

## Trace, snapshots, golden, summary

Output directory contents (`--output-dir`):

- `trace.jsonl` — canonical `dg-parity-trace-v1` JSONL (schema by p14,
  `tools/parity/schema.py`): one compact JSON object per line, sorted keys,
  ASCII with `\uXXXX` escapes, LF, trailing newline; first record `type=header`,
  last `type=summary`, non-decreasing `tick`. Header includes `schema`,
  `scenario`, `source="port"`, `tick_rate=60`, `screens` (canonical p14 screen
  ids seen), `description`, `provenance`, `evidence`, `capture_tool`,
  `original_exe_sha256`. Records:
  - `state` — phase entry/transition: `phase`, `screen`, `stack_depth`, `raw`,
    transition kind/from/to
  - `event` — named harness events (`assets_loaded`, `language_select_*`,
    `notice_*`, `logo_*`, `title_*`, `pause_*`, `settings_*`, `save_*`,
    `script_note`, `script_timeout`, `error_*`, …)
  - `input` — raw key press/release (`device=keyboard`, key, mapped
    `action_set`, …)
  - `ui` — UI snapshot/focus/navigation/action records
  - `video` — logo movie start/media_end/skip records with asset/URI/duration
  - `save` — save read/write results (`slot`, `action`, `result`, bytes/hash)
  - `summary` — final `result`, `final_screen`, `counters`, optional `error`
  - No `screenshot`, `rng`, `score`, or `audio` records are emitted.
  Record counts (excluding header/summary from type counts): `first_run`
  7 state/32 event/61 input/23 ui/2 video/4 save = 129 + 2 = 131;
  `replay_boot_flow` 11/45/43/12/2/2 = 115 + 2 = 117;
  `returning_player` 4/22/57/25/0/3 = 111 + 2 = 113.
- `screens/<NN>_<label>.json` — structural snapshots (schema
  `dgps4.boot_harness_snapshot/1`), one per script `wait` step that is reached,
  captured at the step start/finish boundary: `tick`, `phase`, `screen`,
  `label`, `scenario`, `focus`, `language`, `counts{drawn,focusable,nodes,text}`,
  and `nodes[{class, path, text, visible, focused, focusable, drawn}]` from the
  live `ScreenRuntime`. These are **not** pixel captures.
- `golden.txt` — `dgps4.boot_harness_golden/1` `key=value` lines (sorted keys,
  LF), 56–76 keys: schema/scenario/result/ok/final state+screen/ticks/last_tick/
  state_sequence/save_mode/active_language/notice/logo/title/settings/pause/
  save presence+bytes+sha256/counters (selected)/snapshot order+focus+nodes+
  ticks+sha256/script_errors/warnings/trace lines+records+sha256. Non-ASCII
  characters (e.g. ja/zh notice text in golden) are escaped as `?` per
  character so goldens are portable ASCII; full text remains in `summary.json`
  and snapshots.
- `summary.json` — schema `dgps4.boot_harness_summary/1`, full result object
  with UTF-8 notice text, counters, script notes, snapshots, save hashes,
  trace hashes and relative paths.

`--golden-verify <file>` compares all golden keys against the run (missing,
extra or mismatched keys fail with `golden_verified=<n> keys` on success).
The CLI writes relative paths only; traces contain no host paths.

## Build, run, test

```powershell
# Configure/build (host preset layout used in this repo)
cmake --build build/host --target dg_boot_harness_cli dg_boot_harness_tests -j 8

# Run one scenario and write outputs
.\build\host\bin\dg_boot_harness_cli.exe --repo-root . `
  --output-dir build/host/boot_harness_out/first_run `
  --scenario first_run --fresh `
  --golden-verify tests/boot_harness/golden/first_run.txt

# Unit + CLI golden tests
ctest --test-dir build/host -R "boot_harness|dg_boot_harness" --output-on-failure

# List scenarios / inline scenario file
.\build\host\bin\dg_boot_harness_cli.exe --list-scenarios

# Schema validation against task p14's checker (from a p14 tree)
python <p14>/tools/parity/run_parity.py validate --trace build/host/boot_harness_out/first_run/trace.jsonl
```

CLI flags: `--repo-root`, `--output-dir`, `--scenario`, `--scenarios-file`,
`--fresh`, `--replay-boot-flow`, `--skip-splash`, `--system-language`,
`--save-dir`, `--persistence-boot-save`, `--fail-save`, `--missing-asset`,
`--failing-asset`, `--max-ticks`, `--no-outputs`, `--golden-verify`,
`--list-scenarios`, `--help`.

## Tests

`tests/boot_harness/test_boot_harness.cpp` (7 test cases, run by
`dg_boot_harness_tests`):

1. `boot_harness.scenario_parser` — valid inline scenario + all fields, repo
   file loads 3 scenarios, 15 malformed/invalid inputs rejected with non-empty
   diagnostics.
2. `boot_harness.first_run_flow` — full result/golden/snapshot/trace/save
   assertions, tampered-golden rejection, byte-identical repeat run.
3. `boot_harness.replay_boot_flow` — full assertions including the user-gated
   notice (skipped at tick 41), full timed splash (930 ticks, lead-in + white
   card, to tick 971), logo `media_end` at tick 3404, pause/settings round
   trips and return_to_title (ticks=3471).
4. `boot_harness.returning_player_persistence` — persistence store writes
   `save/save/system.sav` and `save/config/settings.sav` and golden match.
5. `boot_harness.seed_options_and_language_variants` — `zh-Hans` → SC logo;
   `system_language=es-ES` + `no_language_select` skips Language Select and
   relocalizes title (`Nueva partida`); CLI override plumbed through.
6. `boot_harness.fault_injection_error_and_retry` — missing asset →
   `error` → Confirm retry → error → Backspace quit; forced load failure
   (`WB_Setting`); `fail_save` during Language Select → `error` with save
   failure record, no confirm counted; script wait timeout; `max_ticks`
   exhaustion; `max_ticks=0`; unknown scenario; missing repo config; invalid
   seed language.
7. `boot_harness.phase_name_roundtrip`.

Trace envelope assertions check header/summary placement, schema/source/tick
rate, allowed record types, non-decreasing ticks, state sequence match, raw
input device and action set, video fields, save fields, no CR/blank lines/
host paths, and SHA-256 equality.

CTest additionally registers 3 CLI golden tests
(`boot_harness_cli_{first_run,replay_boot_flow,returning_player}_golden`) that
run the real CLI under `build/host/tests/boot_harness/cli_<scenario>` and match
`golden_verified=[0-9]+ keys`.

## Fault injection

- `--missing-asset <id>` / `ConvertedBootAssetSource::set_forced_missing`:
  preflight fails with `asset_missing`, → `error` screen.
- `--failing-asset <id>` / `set_forced_load_failure`: load fails with
  `asset_load_failed` → `error`.
- `--fail-save`: `MemoryBootSaveStore::save` fails; Language Select confirm or
  settings apply emits save `result=error` and transitions to `error`.
- `error` phase: Confirm (`Enter`/`Space`/`Accept`) → `error_retry` →
  `boot_checks`; Cancel (`Backspace`/`Escape`/`Menu`) → `error_quit` →
  `result=quit` (`ok=true`, `final_state=error`).
- `max_ticks` and per-step `timeout_ticks` produce `result=timeout`, `ok=false`,
  `script_timeout` event and non-empty `error`.

## Deviations, limitations, and unresolved items

These are deliberate, observable differences from the original game; none are
presented as recovered original behavior:

1. **No pixel rendering / no screenshots.** Snapshots are structural JSON from
   the real widget layouts (node paths/classes/text/visibility/focus/draw
   flags); no textures/fonts are rasterized. Settings/pause screens are r23
   code-generated layouts with 5×7 fallback glyphs (no true-type font). No
   `screenshot` records are emitted; p14 parity screenshots are out of scope.
2. **Timings: partially confirmed.** The logo duration (40.541667 s = 2433
   ticks from `video_inventory.json` / `T_PRERENDER_OP_*` containers) is
   confirmed. The splash lead-in/white card (`splash_lead_in_seconds=4.0` →
   240 ticks, `splash_seconds=11.5` → 690 ticks, fix01) are bounded by the
   original p49/a34 captures (dark band ~t=224, white card ~t=354 at 60 Hz);
   notice fade-in/hold (`fade_in=0.5`, `hold_seconds=4.5`) mirror the confirmed
   `WB_Boot Start_INST` timeline. `min_input=0.5` (30 ticks), `min_loading=0.05`
   (3 ticks), `timeout=5.5`, `load_timeout=10.0` remain inferred host scheduler
   defaults (`timing_status` records their status). `notice_auto_advance=false`:
   `hold_seconds` is only consulted when a caller opts in, so the committed
   scenarios wait for user input on Legal Notice exactly as the original p49/a34
   capture does (ENTER dismissed it at 43.2 s). A CDO `HoldTime=5.0` reported
   via p03 chat differs from the 4.5 s export-41 hold; the 4.5 s value is used.
3. **Splash is exercised.** `boot_config.json` has `show_splash=true`
   (`splash_skippable=true`, fix01). Fresh/replay runs enter `boot_notice` →
   `splash` → `boot_logo`: `first_run` skips the white card at tick 311 (after
   the 240-tick lead-in), `replay_boot_flow` runs the full 930-tick timed path,
   and `--skip-splash` / `skip_splash` bypasses the phase. Splash length is
   bounded from p49/a34 captures, not decoded from a startup asset
   (`StartupMovies` has no project override).
4. **Title/settings/pause in non-Latin languages.** Golden files escape
   non-ASCII notice text to `?` per character for portability; full UTF-8 text
   is in `summary.json` and snapshots. Localized label text uses the
   committed localization tables; CJK glyph rasterization is not tested.
5. **Host gameplay boundary.** There is no gameplay simulation; Continue
   crosses into a `gameplay` phase that only exists to host `Escape → pause`.
   `WB_Gameplay`, Trick List (`WB_TrickList`) and the actual main game map are
   out of scope (`trick_list_requested` is a host request event only).
6. **Settings/pause screens are r23 code-generated** (not original
   `WB_Setting`/pause layouts) driven by real localization keys and settings
   semantics; the `R` key TabRight is a host convenience binding, not an
   original input. Original `WB_Setting` layouts are not used by r23.
7. **Memory boot save store in two scenarios.** `first_run` and
   `replay_boot_flow` use `MemoryBootSaveStore` seeded from scenario data;
   only `returning_player` exercises real `PersistenceBootSaveStore` GVAS
   writes. The harness does not read a real original-game save captured from
   the Windows build.
8. **Scripted keys are ideal.** Input is synthetic raw press/release frames at
   fixed ticks; no real device timing/jitter or Steam Input path. Navigation
   actions depend on `data/config/input_map.json` host mapping.
9. **p48/p03 evidence not independently verified.** The VAs and Boot.umap
   order are cited from p48/p02 fleet chat as of 2026-12-30; their formal
   branches (`analysis/rev/boot_functions.json`, `docs/rev/boot_dossier.md`,
   `analysis/gameplay/boot_flow_recovered.json`, `docs/gameplay/boot_flow_recovered.md`)
   were not on origin at delivery time. The harness's `BootFlow` decisions
   also retain b15/b18-derived `NeedsFirstLanguageSelect`/`ShouldPlayBootFlow`
   logic in `dg_boot_sequence` and `dg_boot_slice`; if p03/p48 revise ordering
   or guards, update `data/config/boot_harness_scenarios.json` and the ordered
   flow table together.
10. **Exact original error-screen UI** (asset failure/save failure) is
    represented by an `error` phase and events, not a recovered original
    error widget layout.
11. **First-run ordering (fix01).** b15/b18 prose listed notice/logo before
    language selection as a hypothesis; fix01 follows the observed original
    p49/a34/p02 order: language select (when needed) → Legal Notice → dark
    lead-in + white Alliance Arts splash → localized logo movie → Title. The
    harness does not enter language select for a returning profile with a saved
    language; `ShouldPlayBootFlow=false` goes directly to Title.

## Handoff / next probes

- fix09: real MP4 logo decode/playback of `T_PRERENDER_OP_{EN,JP,SC}.mp4` is
  still pending; the host harness uses `ConvertedBootMediaPlayer` metadata
  duration (2433 ticks) and does not decode frames.
- PS4 console: the first presented GNM frame, console boot timing and the gofile
  crash closure are BLOCKED without PS4 hardware; all evidence here is host-only.
- p03/p48: if the original `BootNotice` CDO `HoldTime=5.0` (vs export-41 4.5 s)
  or splash asset metadata is recovered, update `data/config/boot_config.json`,
  re-run `dg_boot_harness_cli --repo-root . --scenario <name> --fresh --output-dir <out>`
  and refresh the three committed goldens under `tests/boot_harness/golden/`.
- p14/p51: p75 traces validate against `dg-parity-trace-v1`
  (`run_parity.py validate` → `VALID ... records=131/117/113 source=port`).
  Console parity replay of these traces is host-generated synthetic input;
  p51 may consume `trace.jsonl`/`golden.txt` on PS4 CI once merged to main.
- Integrator: all files are source/docs/data/tests only (no original game
  binaries or extracted game assets).
