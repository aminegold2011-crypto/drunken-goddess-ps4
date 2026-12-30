# r13 - UI screen runtime, navigation and bindings

Status: implemented on `agent-55/r13` (host-verified). Source lives in
`src/ui/screens/` and compiles into the existing `dg_ui` static library. It is a
standalone headless layer over r06 (`src/ui/runtime/`) and the committed x07
bundle (`analysis/ui/runtime/ui_layouts_bundle.json`); no `src/runtime` file is
modified and no original game payload is read.

## Components

| File(s) | Responsibility |
| --- | --- |
| `src/ui/screens/x07_bundle.h/.cpp` | Parser/index over the committed `dgps4.ui_runtime_bundle/1` JSON: packages, widget trees/names, focus metadata, texts, dynamic delegate bindings, screen groups and localization key table. |
| `src/ui/screens/ui_bindings.h/.cpp` | Declarative 18-screen / 60-control registry plus binding-spec resolver (x07 groups, packages, widgets, focusables, text keys, delegates), JSON binding report and 19-item unknown/policy register. |
| `src/ui/screens/screen_manager.h/.cpp` | Headless `ScreenManager`: lifecycle, stack (`open_screen`/`replace_root`/`back`/pop), typed state, logical focus and runtime focus mirroring, guard/visibility evaluation, label resolution, flow/event dispatch, `snapshot_json()` and `trace_json()` with FNV-1a 64 hashes. |
| `src/ui/tests/test_ui_screens.cpp` | 11 host tests covering x07/bindings/x07 counts, all screens/layouts, navigation/wrap/fallback, every flow, rejected actions/events, localized labels, deterministic snapshots/traces and pinned hashes. |

`src/ui/CMakeLists.txt` adds the three `screens/*.cpp` translation units to
`DG_UI_SOURCES`; `src/ui/tests/CMakeLists.txt` adds `test_ui_screens.cpp` to
`DG_UI_TEST_SOURCES`. No other shared file is touched.

## Inputs (confirmed from committed data)

- x07 bundle: schema `dgps4.ui_runtime_bundle/1`, **17 screen groups**
  (16 populated + empty `misc`), **101 packages**, **1028 widgets**,
  **279 text occurrences** (142 StringTable entries), **31 dynamic delegate
  bindings**, **153 focusable widgets** (heuristic: UINav hierarchy + native
  Buttons), **14 navigation widgets** with
  `navigation_rules_extracted = 0`, **15 languages**.
- Extracted localization tables loaded from
  `analysis/gameplay/extracted/text/DA_LocalizeTextData_{UI,System,Trick}.json`:
  **UI = 172**, **System = 33**, **Trick = 72** entries. `initialize()` requires
  all three tables; other tables are not needed by the r13 screens.
- The r06 `WidgetCatalog` supplies extracted layouts and `ScreenRuntime`
  instances; every r13 layout is loaded with `source == "extracted"`.

## Binding resolution

`resolve_bindings()` checks every screen/layout/control/text/delegate target
against the x07 bundle and localization store. Current report:
`bindings: 328 total, 328 resolved (2 runtime-only string-table), 0 unresolved`.

| Binding kind | Total | Resolved |
| --- | ---: | ---: |
| `screen_group` | 17 | 17 |
| `screen_package` | 153 | 153 |
| `package` | 0 | 0 |
| `widget` | 5 | 5 |
| `focusable` | 55 | 55 |
| `text_key` | 82 | 82 |
| `delegate` | 16 | 16 |

Resolved statuses are `resolved=326` and `resolved_runtime_text=2`. The two
runtime-only bindings are `screen.game_over.title_screen.label` and
`screen.game_over.text.title_button_runtime_text`, both key
`UI/SYS_05BTN_END_000 = "Title Screen"`. That key is referenced by Blueprint
runtime (`WB_GameOver`) but absent from x07 layout text keys, so it resolves
against `DA_LocalizeTextData_UI` and is flagged explicitly. Without the
localization store the same two bindings fail with `missing_text_key` (326
resolved / 2 unresolved), which is asserted by the tests.

`ScreenManager::initialize()` fails closed when any binding is unresolved; it
never substitutes silent placeholders. JSON outputs: `BindingReport::to_json()`
schema `dgps4.ui_bindings_report/1` and `unknown_items_json()` schema
`dgps4.ui_unknown_items/1` (`count: 19`).

## Implemented screens (18 defs, 20 layout refs, 60 controls)

| Screen id | Layer | Layout package(s) | Controls (action names) | Evidence / notes |
| --- | --- | --- | --- | --- |
| `boot` | root | `WB_Boot` (P) | none (non-interactive) | Boot logo/attention; `boot_finished` event enters title. |
| `language_select` | modal | `WB_LanguageSelect` (P) | `confirm` | First-run prompt; `language_select_requested` pushes it, Confirm sets `language_confirmed`. |
| `title` | root | `WB_Title` (P) | `new_game`, `continue` (guard `has_save`), `challenge` (guard+visibility `challenge_unlocked`), `setting`, `exit`, `discord`, `twitter`, `issue`, `credits`, `stream_guide`, `delete_save` | Main menu; localized labels from WB_Title texts; 4 external URL actions. |
| `credits` | modal | `WB_Credits` (P) | `back`, `scroll_up`*, `scroll_down`* | `scroll_*` are non-focusable x07 buttons but activatable; Back returns. |
| `difficulty_select` | modal | `WB_DifficultySelect` (P) | `card_normal`, `card_hard`, `yes` (guard `difficulty_selected`), `no` | Policy: `card_normal` preselected; Yes enters `main_hud` with `From=NewGame?`. |
| `settings` | modal | `WB_Setting` (P) | `tab_basic`, `tab_sound`, `tab_language`, `reset_defaults`, 15 `row_*` (11 basic + 4 sound, page visibility), `decide`, `back` | Tab switches runtime `UINavSwitcher` page; rows toggle 0/1 (policy); `decide` pushes confirm. |
| `settings_confirm` | modal | `WB_Setting_Confirm` (P) | `yes`, `no` | Reused confirm dialog; context selects message key (`SYS_05BTN_SET_060`, `TTL_080/071/090`, `MNU_040/041`). |
| `main_hud` | root | `WB_MainGame` (P) | `open_game_menu`* | Non-focusable HUD button; blocked while `blocks_game_menu=true` (DrawCard/Cheer). |
| `game_menu` | overlay | `WB_GameMenu` (P) | `trick_list`, `setting`, `title_button`, `quit_button`, `back` | Default focus `trick_list`; labels from UI table; button->handler mapping is policy (Q6). |
| `game_menu_quit` | overlay | `WB_GameMenu_QuitDialogue` (P) | none (non-interactive) | Extracted layout has only 2 widgets (incomplete); still loadable for inspection. |
| `trick_list` | overlay | `WB_TrickList` (P) | `back` | Single focusable Back. |
| `game_over` | overlay | `WB_GameOver` (P), `WB_Choise` (A) | `skip`* (non-focusable), `title_screen`, `retry` (both visibility `game_over_choice`) | Runtime-created `WB_Choise` overlay modeled as auxiliary layout; Retry/Title labels from runtime keys. |
| `ending` | overlay | `WB_Ending` (P) | none (non-interactive) | Ending_02; `ending_finished` -> title (policy). |
| `ending_kari` | overlay | `WB_Ending_Kari` (P) | none (non-interactive) | Ending_01; `ending_kari_finished` -> `game_over` (confirmed T28). |
| `choice` | modal | `WB_Choise` (P) | `left`, `right` | In-game choice; labels from `choice_left_label`/`choice_right_label` states, else WB_Choise CDO literals. |
| `choice_simple` | modal | `WB_ChoiseSimple` (P), `WB_ChoiseSimpleButton` (A) | `option`, `new_game` | Challenge continue/choice dialog; both controls target the runtime-template button in the auxiliary layout. |
| `tips` | modal | `WB_TipsList` (P) | `back`, `prev_page`, `next_page` | 2-page cycle from inferred `tips_page_count=2`; entry event is synthetic. |
| `comic` | overlay | `WB_ComicEvent` (P) | `skip`* (non-focusable) | First skip arms `comic_skip_armed` + trace `comic_skip_confirm`, second skip dismisses. |

`(P)` = primary layout loaded into the instance's main `ScreenRuntime`;
`(A)` = auxiliary package instantiated as an owned `ScreenRuntime` (used for
`game_over`'s `WB_Choise` overlay and `choice_simple`'s
`WB_ChoiseSimpleButton` item template). `*` marks controls whose x07 focusable
flag is false; they remain logically visible/enabled and can be activated but
are excluded from focus traversal. Every non-boot screen is opened by the tests
and reports its layout loaded with zero errors; total instantiated primary nodes
across the 18 defs is 837.

`title.challenge` is logically visible/enabled when `challenge_unlocked=true`
but the extracted `WB_Title/Button_Challenge` is `Collapsed`, so
`runtime_focusable=false` and logical focus uses the documented fallback.
Similarly the primary `WB_GameOver`/`WB_ChoiseSimple` runtimes have no
focusable nodes; logical focus targets the auxiliary runtime and
`snapshot_json().screen.aux_layouts[].runtime_focus` records its path.

## Navigation and focus policy

All 14 x07 `Navigation` subobjects have `rules_extracted=false`: explicit
Up/Down/Left/Right focus rules are not serialized in committed data. r13
therefore uses a deterministic clean-room policy (listed as
`nav.rules_not_serialized` and `nav.focus_order_policy` in the unknown
register):

- Eligible controls are the screen registry's controls in declaration order
  filtered by `visible && enabled && focusable`.
- `focus_next`/`focus_down`/`focus_right` move forward with wrap;
  `focus_prev`/`focus_up`/`focus_left` move backward with wrap.
- On entry or when the current focus becomes ineligible, focus prefers the
  control with `default_focus`, else the first eligible control. On resume from
  a popped modal the previous logical focus is preserved when still eligible.
- `focus_control(action)` and `activate(action)` reject with structured trace
  codes: `no_active_screen`, `unknown_control`, `hidden_control`,
  `disabled_control`, `not_focusable`, `screen_not_interactive`,
  `no_focus`, `unhandled_action`; focus traversal with no eligible control uses
  `no_focusable_controls`; `back()` uses `no_back_action` when the screen
  declares none.
- Logical focus is mirrored into a runtime only when the mapped target node is
  effectively focusable (`ScreenRuntime::can_focus`); otherwise the runtime
  focus is cleared (`-1`) and the logical focus is retained. `set_state` and
  screen transitions also refresh focus and runtime state/text/switcher
  overrides.

## State model and guards

`initialize()`/`start()` seed these typed keys (sorted in snapshots):

- Booleans: `has_save=false`, `has_challenge_save=false`,
  `challenge_unlocked=false`, `difficulty_selected=true` (policy preselection),
  `settings_applied=false`, `game_over_choice=false`,
  `comic_skip_armed=false`, `language_confirmed=false`,
  `blocks_game_menu=false`, `in_game=false`.
- Strings: `difficulty="normal"`, `selected_difficulty="normal"`,
  `settings_page="basic"`, `choice_left_label=""`, `choice_right_label=""`,
  `choice_option_label=""`, `choice_context="challenge_choice"`,
  `choice_outcome=""`, `current_level=""`, `last_level_options=""`,
  `last_level_entry=""`, `challenge_map_options=""`,
  `retry_open_level_options=""`, `ending_name=""`,
  `last_external_url_action=""`.
- Numbers: `tips_page=0`, `tips_page_count=2`, `credits_scroll=0`, `ending_id=0`
  and one `setting.row_<name>=0` per settings row (15 keys).

Controls evaluate guards (`has_save`, `challenge_unlocked`,
`difficulty_selected`) and visibility (`challenge_unlocked`, `game_over_choice`,
page `basic`/`sound`) before focus/activation. Setting states mirror into the
active runtime; choice/confirm message overrides call `ScreenRuntime::set_text`
and settings page switches call `ScreenRuntime::set_switcher_index`.

## Flow and event summary

| Trigger | Result / trace detail | Evidence status |
| --- | --- | --- |
| `boot_finished` (boot only) | replace root `title` | confirmed boot -> title flow |
| `language_select_requested` | push `language_select`; Confirm sets `language_confirmed=true` and pops, or replaces root with `title` if root | inferred first-run entry |
| Title `new_game` (no `has_save`) | push `difficulty_select` | policy branch |
| Title `new_game` (`has_save`) | push `settings_confirm` context `new_game` key `SYS_05BTN_TTL_080`; Yes -> `difficulty_select`, No -> title | inferred confirm reuse |
| Title `continue` | challenge save -> push `choice_simple` context `challenge_continue`; else replace root `main_hud` with `From=Continue?`, entry `continue` | G03/G04 + policy label |
| Title `challenge` | replace root `main_hud` with `challenge_map_options` (default `""`), entry `challenge`, event `challenge` | partial / `flow.challenge_options_unresolved` |
| Title `setting` | push `settings` | confirmed UI entry |
| Title `exit` | push confirm context `exit` key `SYS_05BTN_TTL_090`; Yes sets `quit_requested=true`, trace `quit` verb `QuitGame`, pops | inferred confirm reuse |
| Title `delete_save` | push confirm context `delete_save` key `SYS_05BTN_TTL_071`; Yes clears `has_save`/`has_challenge_save` and pops | inferred confirm reuse |
| Title `discord`/`twitter`/`issue`/`stream_guide` | trace event `external_url_unresolved`, field `unknown=flow.social_urls_unresolved`, no navigation | `flow.social_urls_unresolved` |
| Title `credits` | push `credits`; Back pops; scroll state 0..N | UI navigation |
| Difficulty `card_normal`/`card_hard` | set `difficulty`, `difficulty_selected=true`; Yes -> `main_hud` `From=NewGame?`, entry `new_game`, trace `level_start`; action `no` pops | G02 + policy default |
| Settings tabs | set `settings_page`, switch runtime page, refresh focus | layout `UINavSwitcher` |
| Settings rows | toggle `setting.row_*` 0/1 | policy (`flow.settings_option_domains`) |
| Settings `reset_defaults` | all 15 rows to 0, trace state detail `0` | policy |
| Settings `decide` | push confirm context `settings` key `SYS_05BTN_SET_060`; Yes sets `settings_applied=true` and pops confirm + settings (or confirm only when opened from game menu); No pops confirm | inferred apply/close |
| `main_hud.open_game_menu` | if `blocks_game_menu` reject `game_menu_blocked`; else push `game_menu` | gate named in game state evidence; code policy |
| Game menu actions | `trick_list`/`setting` push; `title_button` confirm `game_menu_title` key `SYS_05BTN_MNU_040` (Yes replaces root `title`); `quit_button` confirm `game_menu_quit` key `SYS_05BTN_MNU_041` (Yes `quit_requested=true`, pops); `back` pops | policy mapping per Q6 |
| `game_over_triggered` | push `game_over`, clear `game_over_choice` | G10/G11 |
| `game_over_choice_ready` | set `game_over_choice=true`, focus `title_screen` in aux `WB_Choise` | runtime-created overlay |
| Game over `skip` | first reveals choice (`game_over_choice=true`); later skips trace `choice_already_revealed` | inferred timer skip |
| Game over `retry` | trace `retry` (`reset_progress=true`), replace root `main_hud` with `retry_open_level_options` (default `""`), entry `retry` | G10/G11 + policy options |
| Game over `title_screen` | trace OpenLevel `Boot`/`From=Menu?`, replace root `title` | G10/G11 |
| `choice_requested` | push `choice`, reset `choice_outcome` | G03 |
| Choice `left`/`right` | set `choice_outcome`, pop | G03 |
| `challenge_choice_requested` / Title Continue challenge | push `choice_simple`, reset context/outcome | G03/G04 |
| `choice_simple.option` | set `choice_outcome=option`, pop; Context `challenge_continue` -> `main_hud` `From=Continue?` entry `continue`; `challenge_choice` -> `main_hud` with `challenge_map_options`; trace `level_start` | G03/G04 |
| `choice_simple.new_game` | set `choice_outcome=new_game`, pop, run Title New Game flow (save flag decides confirm vs difficulty) | inferred route |
| `ending_requested` / `ending_kari_requested` | push `ending` (`Ending_02`) / `ending_kari` (`Ending_01`) | Q2 trigger unresolved |
| `ending_kari_finished` | pop `ending_kari`, push `game_over` | confirmed T28 |
| `ending_finished` | replace root `title`, clear in-game flags, trace `policy=return_to_title` | policy |
| `tip_requested` | push `tips`, `tips_page=0`; next/prev wrap mod 2; Back pops | entry/count inferred |
| `comic_requested` | push `comic`, `comic_skip_armed=false`; skip arms then confirms via `comic_finished` -> pop | skip semantics inferred |
| `comic_finished` | pop comic (requires active `comic`) | inferred dismiss |

Rejections are recorded as `reject` trace entries with `fields.code` and
increment `stats.rejected`; they never mutate the stack unless the handler
returns true. Context-mismatched events use `invalid_context`, repeated entry
events use `already_active`, unknown events use `unknown_event`, unknown
controls use `unknown_control`.

## Snapshot and trace output

`snapshot_json()` schema `dgps4.ui_screen_snapshot/1` is a single-line compact
JSON object with deterministic key order: `schema`, `ready`, `language`,
`active_screen`, `stack`, `stats` (`trace_entries`, `enters`, `leaves`,
`actions`, `rejected`), `bindings` (`summary`, `total`, `resolved`,
`runtime_resolved`, `unresolved`, `unknown_items`), `x07` counts,
`quit_requested`, `confirm` (`context`, `message_key`, `message`), `screen`
(object or `null`; `id`, `title`, `layer`, `interactive`, `has_focus`,
`back_action`, `runtime_asset`, `layout_loaded`, `layout_error`, `node_count`,
`runtime_focus`, `focused_action`, `aux_layouts[]` with `asset`, `loaded`,
`error`, `node_count`, `runtime_focus`), `controls[]` (action, package, widget,
label, label_source, label_key, visible, enabled, focusable, default_focus,
focused, runtime_target_present, runtime_focusable, runtime_target, note),
`controls_summary`, and sorted `state` with typed JSON values (numbers formatted
with a classic locale, non-integers up to 12 significant digits).

`trace_json()` schema `dgps4.ui_screen_trace/1` contains `count` and `entries[]`
with `seq` (1-based, reset by `clear_trace()`/`start()`), `type` (`init`,
`enter`, `leave`, `action`, `state`, `focus`, `event`, `quit`, `reject`),
`screen`, `action`, `detail`, and sorted `fields` (all strings). `fnv1a64()`
uses offset basis `14695981039346656037` and prime `1099511628211`; hashes are
emitted as 16 lowercase hex characters. First-run pinned vectors (from
`test_ui_screens.cpp`, artifacts written by `--out-dir`):

- boot snapshot `1f9ab0da4490dbf8`, boot trace `d0c70da8c0e3c962`
  (2 entries: init + enter boot).
- scripted title/settings flow snapshot `9f1cea090414e136`, trace
  `79ac055105f078e4` (after boot->title, state changes, focus traversal to
  settings, toggling a sound row, rejected/confirmed settings flow).
- Japanese title snapshot `a91f3087c014587a`.
- `clear_trace()` leaves stack/state intact and emits exactly
  `{"schema":"dgps4.ui_screen_trace/1","count":0,"entries":[]}`; `reset()`
  clears stack/state/trace while keeping `ready()`, and `start()` reproduces the
  boot snapshot and trace byte-for-byte.

## Unknown / unresolved items (19)

The full structured register is in `ui_bindings.cpp` and
`unknown_items_json()`; summaries:

- Navigation: `nav.rules_not_serialized` (14 nav widgets, no rules),
  `nav.focus_order_policy` (declaration-order traversal policy),
  `flow.modal_back_policy` (back/cancel handling partly policy).
- Layout: `layout.game_menu_quit_dialogue_incomplete` (2-widget layout, 0
  controls), `layout.native_rooted_overkill_bonus` (WB_OverkillBonus native
  rooted, 0 widgets), `layout.runtime_text_overrides` (WB_Choise placeholder
  literals / runtime labels).
- Flow: `flow.game_over_choice_runtime_created`,
  `flow.game_menu_bindings_unresolved`,
  `flow.confirm_dialog_reuse`, `flow.settings_option_domains`,
  `flow.settings_confirm_apply_semantics`,
  `flow.challenge_options_unresolved`, `flow.social_urls_unresolved`,
  `flow.ending_trigger_unresolved`, `flow.tips_entry_unresolved`,
  `flow.comic_skip_semantics`, `flow.difficulty_default_selection`,
  `flow.level_screen_grouping_inferred`.
- Text: `text.runtime_only_keys` (`SYS_05BTN_END_000` resolved only through
  the UI table).

No item is silently filled with invented game data; policy decisions are
documented above and emitted in traces where applicable.

## Verification

```powershell
cmake -S repo -B build/host -G Ninja -DDG_CXX_STANDARD=17 -DCMAKE_BUILD_TYPE=Release
cmake --build build/host --target dg_ui_tests -j 8
build/host/bin/dg_ui_tests.exe --filter r13 --out-dir <temp>/r13_out
```

The r13 test filter reports `passed=11 failed=0 skipped=0 total=11`; the full
`dg_ui_tests` binary includes the existing 47 tests. CI entry points are
`python repo/tools/ci/host_test_inventory.py --build-dir build/host
--cxx-standard 17`, `ctest --test-dir build/host --output-on-failure
--no-tests=error`, and `python repo/tools/ci/validate_repo.py`.
