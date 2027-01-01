# par08 helper (agent-32) — P08-C endings, credits, gallery independent original-vs-port parity

## Summary

Role: HELPER on board task `par08` (owner agent-26), row **P08-C endings / credits / gallery**
(including the P08-C-adjacent tips / comic / ending-call text data, because those share the same
P08-C runtime path). Branch: `agent-32/help-par08` (based on `origin/main` @ `b2ebf335`; helper
work is reports + evidence only, no candidate production files were modified).

Pinned artifacts compared:

- Candidate source: `origin/agent-2/p95` @ `2c594d427ecd8ce812937b0572227aa940326d69`
  (detached worktree `C:\Users\RDP\AppData\Local\Temp\opencode\wt-par08-cand`; read-only).
- Original game: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
  (observed on this host: 151,393,064 B, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`)
  and the committed original extractions under `analysis/gameplay/extracted/**`,
  `analysis/gameplay/event_scripts_decoded.json`, `analysis/gameplay/scoring.json`,
  `analysis/ui/layouts/**`, `analysis/bundle_v2/manifest.json`.
- Date of run: 2027-01-01. Evidence scope: **host/static + host runtime probe only**.
  No PS4 console run and no original-game ending/credits capture was executed or available on this
  host; console/hardware PASS is not claimed anywhere.

Verdict per sub-area:

| Sub-area | Verdict | Basis |
|---|---|---|
| P08-C **data parity** (native script effects, scoring endings, ending-call text/localization, staff rolls + DT tables, tips, comic movies, ending thumbnails) | **PASS** | 7/7 comparator verdicts PASS, 0 field/value/key diffs vs original |
| Bundle UI presence / layouts / flow bindings | **PASS** (with provenance-pin note, see M6) | 11 thumbnails, 17 screens / 101 packages incl. WB_Credits/WB_Ending/WB_Ending_Kari/WB_ComicEvent/WB_TipsList, 18 flow screens, 28 scenarios, 72 dispatch rules, 37 flows |
| **Runtime behavior of P08-C in the shipping PS4 composition** | **MISMATCH — OPEN** | Host RuntimeEngine probe: 8 original P08-C-bearing scripts run OK, 582 events routed, but 0 UI dispatches, UI scenario stays `boot`, no ending/credits/tips/comic entry point; EventRouter has no PresentationService; `PlayStaffRoll` and 6 other classes absent from native effects; staff-roll tables have no reader |
| **Original-vs-port visual/runtime parity** (ending/credits/tips/comic screen output, gallery) | **BLOCKED** | No original ending/credits/tips/comic capture exists (`p20_original_goldens.json` has 3 captures for boot/title/menu/bar_round/cutscene/load/result/pause/search/settings only; `p20_trace_golden.json` is explicitly a **port** trace with 10 screens, none of these); no PS4 console evidence |
| Gallery | **N/A** | No gallery screen/asset found in original scanned data, layouts, flow bindings, or candidate data; original uses 11 ending thumbnails + 17 tips + 11 comic movie assets |

Overall: P08-C **data is faithful to the original** (no data fix warranted on this branch), but the
**recovered P08-C content is not wired into the PS4 runtime path**, and visual/runtime parity is
unproven. The p95 verdict must stay truthful `BLOCKED / NOT RELEASE_READY`.

## Findings

### F1. Data parity — PASS (7/7 verdicts, 0 diffs)

All checks were run by `reports/evidence/par08/agent32/p08c_compare.py` against the candidate
worktree; raw results in `p08c_compare.json` (`summary` all `PASS`).

1. **Native script effects (`src/gameplay/native_script_effects_data.inc`)** — PASS.
   - File 25,756 B, sha256 `9e2775791c0b50919ce830100204ba9d9b617e821c0d2e787de1c17f230a40b3`;
     header source = `analysis/gameplay/event_scripts_decoded.json` (3,447,156 B, sha256
     `4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c`).
   - 58 rows / 24 scripts: ShowEnding 11/11, HideEnding 11/11, AchieveEnding 11/11, 0 field diffs
     (plus StartMainGame 18, RestartMainGame 1, StartSearchMode 6).
2. **Scoring endings (`analysis/gameplay/scoring.json` endings vs `src/gameplay/scoring_data.inc`
   and ShowEnding exports)** — PASS.
   - 11/11 catalog entries, 0 field diffs; ShowEnding script payloads vs scoring entries 0 diffs;
     11 ending image paths `T_ENDING_000..T_ENDING_100` (/Game/Bacchus/Art/UI/Ending/Thumbnail/...).
3. **Ending-call / UI / item text (`data/gameplay/text.json` vs original extracted)** — PASS.
   - `DA_LocalizeTextData_EndingCall` 26/26 keys, `DA_LocalizeTextData_Item` 38/38 keys,
     `DA_LocalizeTextData_UI` 172/172 keys; 0 missing/extra keys, 0 value diffs across all 15
     language tags, including strict raw language-tag casing (`strict_tagset_diff_keys=0`,
     `strict_value_diffs=0` for all three tables).
4. **Localization (`data/localization/localization.json` lookups)** — PASS.
   - 15 languages (`de,en,es,es-419,fr,it,ja,ko,pl,pt-BR,ru,th,tr,zh-Hans,zh-Hant`).
   - EndingCall 26/26 keys found by `.KEY` suffix, 0 missing, 0 value diffs; SYS_MEMO 32/32;
     FEMMEART 6/6. `DA_LocalizeTextData_System` 33/33 keys found by suffix, 0 missing (text-table
     casing issue for System is separate P08-B, see M8).
5. **Staff rolls (`data/gameplay/ui_metadata.json` assets + `DT_StaffRoll*` tables vs original
   extracted `analysis/gameplay/extracted/ui/staff_rolls.json` + `analysis/gameplay/extracted/data/tables`)** — PASS.
   - 3 assets `DA_StaffRoll`, `DA_StaffRoll_END020`, `DA_StaffRoll_Ending`: each 19 entries + 5
     centerOverrides, 0 field diffs.
   - `DT_StaffRoll` 1,181/1,181 rows, `DT_StaffRoll_Ending` 183/183 rows, 0 missing/extra/bad rows,
     0 metadata diffs.
6. **Tips (`data/gameplay/tips.json` vs original extracted `analysis/gameplay/extracted/data/tips.json`)** — PASS.
   - 17/17 entries (`DA_Tips`), 0 field diffs; 14 Memo + 3 Painting entries.
   - Candidate order is sorted by id and differs from the original asset insertion order
     (`Memo000, Memo090, Memo120, ...`); this is an ordering/derivation artifact, not a value diff.
   - Candidate `counts.resolvedTextKeys=0 / unresolvedTextKeys=17` is a derived exact-key lookup
     artifact: each tip's `textKey` (`SYS_MEMO_000`, `SYS_DIALOGUE_FEMMEART_01`, ...) pairs with
     `_TITLE` / `_TEXT` suffix keys — all 14 Memo pairs exist in `DA_LocalizeTextData_Item`, all 3
     Painting pairs exist in `DA_LocalizeTextData_UI`. `derived_flags_mismatch` empty.
7. **Comic movies (`data/gameplay/comic_movies.json` vs original extracted)** — PASS.
   - 11/11 assets (`DA_ComicMovie_*`), 0 field diffs, 0 extra assets.

### F2. Bundle presence, layouts, flow bindings — PASS

From `analysis/bundle_v2/manifest.json` (`e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953`,
1,131,680 B, 2,681 entries, 10 packs):

- **11 ending thumbnails present** (`textures/ui/ending/thumbnail/t_ending_000` … `t_ending_100`),
  all format `bc7`, `mip_count=1`, `srgb=true`, all within pack bounds, names match the 11 scoring
  image names. Examples: `t_ending_000` 1,639,680 B, 1708x960, sha256
  `ebb323f9bba1703b62ce71ede969d07f049c714e89cd33e72a685d8c2e64c61a`; `t_ending_100` 2,073,600 B,
  1920x1080, sha256 `0f182461ee1a8774...` (full hashes in `p08c_compare.json`).
  **Correction to owner report:** the owner's `T_ENDING` census of 0 is a case/bookkeeping artifact;
  the assets exist lowercase as `t_ending_*` and are in the manifest.
- `analysis/ui/runtime/ui_layouts_bundle.json` (3,329,236 B, sha256
  `8b4fbe7166f4af1d19d0bb972434decd900ebac0e60d33c4d125eaa958e5bf0f`): 17 screens, 101 packages;
  includes `WB_Ending`, `WB_Ending_Kari`, `WB_Credits`, `WB_ComicEvent`, `WB_TipsList`; 0 raw
  `T_ENDING`/`t_ending` references inside the layouts bundle. `WB_Credits` (`analysis/ui/layouts/widgets/Bacchus/Art/UI/Title/WB_Credits.json`)
  has 17 widgets, 5 texts, 4 asset refs, hierarchy `WB_Credits_C > BCS_CreditsDialog >
  BCS_SettingConfirmDialog > BCS_MenuRootWidget > UINavWidget > ...`, RollData import
  `DA_StaffRoll` (`/Game/Bacchus/EventScript/StaffRoll/DA_StaffRoll.DA_StaffRoll`).
- `analysis/ui/runtime/p18_flow_bindings.json`: 18 screens (no gallery), 28 scenarios (includes
  `ending`, `ending_kari`, `credits`, `tips`, `comic`), 72 dispatch rules, 37 flows. Target rules
  exist for `title.credits` (push credits), `title.credits/back` (pop), `ending_requested` (push
  ending), `ending_kari_requested`, `ending_kari_finished` (pop + push game_over), `tip_requested`
  (push tips, state tips_page=0), `comic_requested`.
- Datasets matching manifest bytes: `data/ui/layouts` (3,329,236 B, `8b4fbe7166f4...`),
  `data/localization/strings` (1,489,004 B, `ce6fbc26cec8...`).
- Datasets **not** byte-matching manifest: `gameplay/ui_metadata` (151,490 B; manifest pack raw
  `e6cafada3073...`, HEAD loose `771fc0a21af2...`), `gameplay/tips` (4,329 B; manifest
  `4e5f9be80fab...`, HEAD `b956e03678ab...`), `gameplay/text` (1,500,726 B; manifest
  `10ef04679e05...`, HEAD `fdbfbb21c193...`). See M6: the loose files differ from manifest only by
  two `.source.*` provenance-hash fields and match commit `bdfe5c67e16c30c0eb29c55dc48d8da4d0bf8c4b`.

### F3. Runtime reachability in the shipping PS4 composition — MISMATCH (OPEN)

This is the core P08-C gap. It is **not** a data defect: the recovered data/tables are present and
faithful, but the PS4 runtime does not present any of it.

**Static facts (candidate `2c594d42`, recorded in `p08c_compare.json.runtime_static`):**

- `EventRouter` routes `RouteCategory::Ui` events to `presentation_`; when `presentation_ == nullptr`
  it calls `mark_unrouted()` (`src/event_runtime/src/event_router.cpp` ~493-496). `RuntimeEngine`
  calls `event_router->bind_runtime_services(*story_state, search_catalog)` at
  `src/ps4_app/runtime_engine.cpp:439` and **never sets a presentation service** (`presentation_service`
  occurs only in `event_runtime` hpp/cpp and `trace_harness.cpp`; 0 occurrences in `src/ps4_app`).
- Event category table: P08-C classes split `ui` (`show_ending`, `hide_ending`, `play_staff_roll`,
  `show_death_call`, `hide_death_call`, `show_tips_list`) and `save` (`achieve_ending`,
  `mark_tip_acquired`, `mark_painting_seen`, `record_one_night`). Command table/recovered VM table
  map all 10 classes (declarations only; no handlers that render credits/tips/ending/comic).
- `RuntimeEngine` `apply_ui_scenario` supports only `{bar_hud, boot, difficulty_select, drink_result,
  game_menu, search_mode, settings_basic, title_default}`; `dispatch_ui` only `title.new_game`.
  `RuntimeFlowState` enum = `None, Boot, Title, Menu, Bar, Search, Result, Pause, Settings, SaveLoad`
  (no ending/credits/tips/comic state). `EntryFlowCommand` enum = `None, BeginNewGame,
  LaunchGameplay, OpenSearch, CompleteSearchWin, PauseGame, OpenSettings, OpenSaveLoad, Quit`;
  `ps4_entry.cpp` has 0 ending/credits references.
- `src/ps4_app/CMakeLists.txt` links `dg_ui`, `dg_gameplay_session`, `dg_event_runtime`, etc. but
  **not** `dg_scoring_ui` and **not** `dg_native_script_effects`.
- `native_script_effects_data.inc` models only 6 classes (StartMainGame, RestartMainGame,
  StartSearchMode, AchieveEnding, ShowEnding, HideEnding; generator whitelist in
  `tools/gameplay/gen_native_script_effects.py` `CLASS_TO_KIND` contains exactly those 6). For the
  remaining P08-C classes the decoded corpus has exports but the native table has 0 rows:

  | Class | Decoded exports | inc rows | Export locations |
  |---|---|---|---|
  | `BCS_ChobiCommand_PlayStaffRoll` | 2 | 0 | EVENT_END02 export 52 (DA_StaffRoll_END020, FadeSeconds 1.0); EVENT_END10 export 33 (DA_StaffRoll_Ending) |
  | `BCS_ChobiCommand_ShowDeathCall` | 1 | 0 | EVENT_END05 export 14 (Text END_040, Sound Blackout, Font_Heading, Band false) |
  | `BCS_ChobiCommand_HideDeathCall` | 1 | 0 | EVENT_END05 export 6 |
  | `BCS_ChobiCommand_ShowTipsList` | 1 | 0 | CS_Search_Tips export 1 (WB_TipsList_C) |
  | `BCS_ChobiCommand_MarkTipAcquired` | 4 | 0 | EVENT_090 LustSoul; Painting Bar/FamRoom/Toilet (PaintingMemo03/01/02) |
  | `BCS_ChobiCommand_MarkPaintingSeen` | 3 | 0 | Painting Bar/FamRoom/Toilet (BarPainting/FamRoomPainting/ToiletPainting) |
  | `BCS_ChobiCommand_RecordOneNight` | 2 | 0 | EVENT_090 exports 29, 30 |

  `native_script_effects` callers outside `src/gameplay/native_script_effects.*` and its test = 0.
- **Staff rolls:** no data reader or playback handler exists in `src/`; `staff_roll` references are
  only `src/story/src/command_table.cpp:130,445` and `src/story/src/recovered_vm_table.inc:72`
  (class→event mapping). `credits_scroll` occurs only as a numeric state variable in
  `src/ui/screens/ui_bindings.cpp:429,1489,1491,1495,1496`; no scroll renderer consumes
  `DT_StaffRoll`/`DT_StaffRoll_Ending` rows.
- **Scoring UI / ScreenManager:** `scoring_ui::bind_ending` exists only in
  `src/scoring_ui/scoring_ui.{cpp:428,h:183}`; `ScreenManager` is referenced only in its own
  directory and `src/ui/tests/test_ui_screens.cpp`. Neither is reachable from `src/ps4_app`.
- **Comic movies:** only hardcoded references in `src/gameplay/search_collection.cpp:3139,3147,3157`
  (`DA_ComicMovie_SpecialArt000/010/020`); no comic presentation path.
- UI catalog/bindings do define the screens (`ui_catalog.cpp:464-467`: `ending->WB_Ending`,
  `comic->WB_ComicEvent`, `tips->WB_TipsList`; `ui_bindings.cpp:240,297,299,401` credits/tips/comic),
  and flow bindings have the scenarios/rules, but they are not driven by any PS4 entry point.

**Host runtime probe (`p08c_runtime_probe.cpp`, output `p08c_runtime_probe_output.jsonl`):**

Compiled against the same candidate libraries as `dg_ps4_runtime_engine_tests` and run with
`repo_root=<candidate worktree>`, fresh `save_root`, `allow_missing_assets=true`, `language=en`:
initialization `run_ok=true`, `ui_loaded=true` (`ui_screen_count=18`, `ui_scenario_count=28`,
`ui_rule_count=72`), `story_loaded=true` (`story_script_count=126`), starts in scenario `boot` /
`WB_Boot`, `story_scripts_run=0`, `story_events_routed=0`, `ui_dispatches=0`, `persistence_saves=0`,
`persistence_loads=1` (profile load at init). Because no converted `.dgpack` assets are present in a
source checkout, `assets_mounted=false`, `overlay_real_assets=false` (2 init notes; this is expected
host-checkout behavior, not a candidate defect).

Then the original P08-C-bearing scripts were run via `RuntimeEngine::runStoryScript`:

| Script | run_ok | story_events_routed (cumulative) | ui_scenario | ui_top_asset | ui_dispatches | persistence_saves |
|---|---|---|---|---|---|---|
| `EVENT_END02/CS_EVENT_END02_00` | true | 183 | boot | WB_Boot | 0 | 0 |
| `EVENT_END05/CS_EVENT_END05_00` | true | 209 | boot | WB_Boot | 0 | 0 |
| `EVENT_END10/CS_EVENT_END10_00` | true | 329 | boot | WB_Boot | 0 | 0 |
| `EVENT_100/CS_EVENT_100_00` | true | 364 | boot | WB_Boot | 0 | 0 |
| `Battle/CS_Battle_GameOver` | true | 373 | boot | WB_Boot | 0 | 0 |
| `Search/CS_Search_Tips` | true | 377 | boot | WB_Boot | 0 | 0 |
| `Search/Painting/CS_Search_Painting_Bar` | true | 496 | boot | WB_Boot | 0 | 0 |
| `EVENT_090/CS_EVENT_090_00` | true | 582 | boot | WB_Boot | 0 | 0 |

`current_state` stayed `none` and `overlay_frames=0` throughout; `story_last_error` empty for all
runs. `enter()` returned true for `title, menu, bar, search, result, pause, settings, save_load`, but
there is no API/state for ending, credits, tips, comic, or staff roll.

Interpretation: the VM executes and routes events (the counter is `report.events_routed` from
`RuntimeAdapter::run_script`, `runtime_engine.cpp:915+`), and `save`-category events reach the
in-memory `RuntimeSaveService::on_save_event` (`event_router.cpp:316+`, updates
`profile.achieved_ending_ids`, `acquired_tip_ids`, painting/one-night counters), but:
- all six `ui`-category P08-C events are unrouted (no presentation service, UI dispatches 0, UI
  scenario never leaves `boot`, including `play_staff_roll`, `show_tips_list`, `show_ending`,
  `hide_ending`, `show_death_call`, `hide_death_call`);
- the probe observes `persistence_saves=0` across scripts that emit `achieve_ending`,
  `mark_tip_acquired`, `mark_painting_seen`, `record_one_night` (no profile/game persist from this
  path);
- no ending/credits/tips/comic screen can be reached from the PS4 entry flow, so the faithful data
  is dead-weight at runtime on PS4 today.

### F4. Original-vs-port runtime/visual parity — BLOCKED

- `analysis/parity/p20_original_goldens.json`: 3 captures; screens union `{bar_round, boot,
  cutscene, load, menu, pause, result, search, settings, title}`; `ending/credits/gallery` not
  captured.
- `analysis/parity/p20_trace_golden.json`: `source="port"` (host reference port trace, **not** an
  original capture); covered screens `{boot, title, menu, bar_round, search, result, pause, settings,
  save, load}`; none of ending/credits/tips/comic.
- No capture images named ending / credits / staff / gallery / tips / comic exist in the repo.
- No PS4 console evidence exists for this row; console PASS is never claimed.
- The owner report records T29 ending trigger as `BlockedReclassified` (no Blueprint class
  reference) and the ending path in `MainGameSession` as test-hook only; my probe independently
  confirms there is no working ending/credits runtime entry point in `src/ps4_app` (it does not
  re-derive the T29 reverse-engineering result).

### F5. Cross-cutting observation (not P08-C-specific): PS4 runtime files vs bundle staging

Recorded for P95/P08-E/p93 packaging owners; **not verified against the actual canonical PKG
contents on this host** (the PKG extraction lives on agent-26's host).

- `ps4_entry.cpp:57-58` defaults `repo_root=/app0`, `asset_root=/app0/assets`.
- `RuntimeEngine`/`WidgetCatalog` load at runtime from `repo_root`: `analysis/fonts/font_atlas_manifest.json`
  and `analysis/fonts/atlas` (`runtime_engine.cpp:346,350`), `analysis/ui/runtime/ui_texture_index.json`
  (`:366`), `analysis/ui/runtime/p18_flow_bindings.json` (`:388`), `analysis/gameplay/story_bundle.json`
  (`:422`), `analysis/video/prepared_movies_manifest.json` (`:516`; also `ps4_entry.cpp:182`), plus
  via `WidgetCatalog::load_repo` (`ui_catalog.cpp:272-286`): `analysis/ui/layouts`,
  `analysis/ui/widget_inventory.json`, `analysis/gameplay/extracted/text`,
  `data/localization/localization.json`, and `data/ui/font_manifest.json` (`runtime_engine.cpp:348`).
- `analysis/bundle_v2/manifest.json` has **0** entries under `analysis/` (2,681 entries, 0 mention
  `analysis/`); the P08-C-related manifest entries are the 11 thumbnails, 47 font atlas pages,
  `data/ui/font_atlas`, `data/ui/layouts`, `data/ui/font_manifest`, `data/localization/...`,
  `gameplay/tips`, `gameplay/text`, `gameplay/ui_metadata`.
- `scripts/ps4/package_full.py` (candidate) `ALLOWED_EXTRA_STAGE_PREFIXES = ("assets/", "movies/")`
  (line 118) and `APP_STAGE_PATHS` contains only `eboot.bin`, `sce_sys/*`, `sce_module/*`; no
  `analysis/...` staging path exists in `package_full.py`. `docs/ps4/runtime_entry_v2.md` §5 already
  lists `/app0/analysis/...` as "runtime layout and staging gaps".
- Implication: unless the canonical PKG stages `analysis/**` separately (e.g. via a p93 release
  stage script), `RuntimeEngine` initialization on PS4 would fail to load layouts/bindings/fonts/
  story from `/app0/analysis/...`. This is a packaging/runtime-composition question for
  P95/P08-E/p93; it is orthogonal to P08-C data fidelity but affects whether any UI (not just
  P08-C) can run from the PKG.

### F6. Owner report cross-check (`reports/tasks/par08.md`)

Independently reproduced/confirmed:

- All P08-C asset/table/text values match the original; no P08-C data fix is needed.
- Owner already recorded `PlayStaffRoll` 0 rows / native script effects covering 6 kinds and the
  2-field provenance drift of `gameplay/{ui_metadata,tips,text}` vs manifest.
- Owner's p20 trace is a host port trace, not an original capture; its screens exclude
  ending/credits/staff/gallery.

Corrections / additions from this helper:

- **Thumbnails exist:** 11 `textures/ui/ending/thumbnail/t_ending_000..100` entries are present in
  the manifest (bc7, pack-bounds OK); owner's `T_ENDING 0` count is a case/bookkeeping artifact.
- **Absent native classes:** extend the absent-native list from `PlayStaffRoll` (2 exports) to all
  7 P08-C classes missing from `native_script_effects_data.inc` (PlayStaffRoll 2, ShowDeathCall 1,
  HideDeathCall 1, ShowTipsList 1, MarkTipAcquired 4, MarkPaintingSeen 3, RecordOneNight 2 = 13
  original exports with 0 modeled rows).
- **Runtime proof:** EventRouter has no presentation service in `src/ps4_app`; host probe shows
  8 scripts / 582 events with 0 UI dispatch, 0 scenario change, 0 persistence save; `scoring_ui`
  and `ScreenManager` are not linked/reachable from `ps4_app`; staff-roll tables have no reader.
- **Tips resolution nuance:** `resolvedTextKeys=0/17` is an exact-key lookup artifact; all 17
  `_TITLE`/`_TEXT` pairs exist (14 Item, 3 UI); tips order sorted vs original asset order is not a
  value mismatch.
- **Text/localization:** EndingCall/Item/UI and loc lookups 0 diffs (strict tag casing included);
  separately reproduced the P08-B `DA_LocalizeTextData_System` lowercase tag casing defect
  (zh-hans/zh-hant/pt-br) with 0 value diffs on common tags.
- **Candidate tip delta:** `git diff --stat 2c594d42 a520f1f1` (later p95 tip) = 41 files, all p93
  packaging/release evidence/scripts/tests; P08-C path filter matches **0** files
  (`candidate_tip_delta.txt`). P08-C findings hold for both pins.
- **Packaging observation:** `/app0/analysis/...` dependency vs manifest/extra staging prefixes (F5).

### Mismatch ledger

| ID | Sub-area | Status | Mismatch / evidence | Next owner/action |
|---|---|---|---|---|
| H32-M1 | P08-C runtime presentation | **OPEN** (not fixed) | `show_ending`, `hide_ending`, `play_staff_roll`, `show_death_call`, `hide_death_call`, `show_tips_list` are `ui` category; `EventRouter` unrouted when `presentation_==nullptr` (`event_router.cpp:493-496`), `runtime_engine.cpp:439` binds no presentation service; probe: 582 events routed, 0 UI dispatches, UI stays `boot`, no ending/credits/tips/comic entry point in `RuntimeEngine`/`EntryFlowCommand`/`ps4_entry` | New fix task: PS4 PresentationService + UI-flow dispatch wiring for P08-C events, entry points + states for ending/credits/tips/comic; then host tests + console run |
| H32-M2 | Staff roll credits playback | **OPEN** | Original `PlayStaffRoll` exports 2 (EVENT_END02 → DA_StaffRoll_END020, EVENT_END10 → DA_StaffRoll_Ending), data tables 1,181 + 183 rows faithful, but 0 rows in `native_script_effects_data.inc`, no `DA_StaffRoll` reader, no `DT_StaffRoll*` consumer; `credits_scroll` only a numeric state variable (`ui_bindings.cpp:429,1489-1496`) | Same fix task: staff-roll data reader + scroll/present handler; extend end-to-end test |
| H32-M3 | Native script effects coverage | **OPEN** | 7 P08-C classes / 13 decoded exports absent from generator whitelist and `.inc`; module has 0 callers outside itself/tests and `dg_native_script_effects` is not linked into `dg_ps4_app`; all its tests passing does not prove runtime use | Same fix task: model remaining classes or route them through presentation/save services; wire/verify on PS4 path |
| H32-M4 | Save-category events persistence | **OPEN** | `achieve_ending`, `mark_tip_acquired`, `mark_painting_seen`, `record_one_night` reach in-memory `RuntimeSaveService` only in host path; probe `persistence_saves=0` after 8 scripts; no observable profile/ending/tip state through `RuntimeEngineStatus` | Same fix task: persist save-category events and expose/test ending/tip/painting/one-night state; console verify later |
| H32-M5 | Original-vs-port visual/runtime parity | **BLOCKED** | No original capture covers ending/credits/tips/comic/gallery (3 p20 goldens: boot/title/menu/bar_round/cutscene/load/result/pause/search/settings; p20 trace is port-only); no console evidence | Capture original ending/credits/tips/comic screens (original game) and PS4 run; update parity gate; console-PENDING |
| H32-M6 | Bundle/dataset provenance pins | **OPEN** (low risk) | `gameplay/ui_metadata`, `gameplay/tips`, `gameplay/text` loose files differ from manifest bytes only in `.source.censusSha256` (`abc96512…`→`bd61f6a7…`) and `.source.extractedIndexSha256` (`6d350bec…`→`1163b513…`), same sizes, content identical to commit `bdfe5c67`; refresh commit `393df311`; pack raw hashes (`e6cafada…`, `4e5f9be8…`, `10ef0467…`) differ from loose files | Packaging/data owner: re-pin manifest or document provenance refresh; zero semantic diff in P08-C values |
| H32-M8 | P08-B text language tag casing (outside P08-C tables) | **OPEN** | `data/gameplay/text.json` `DA_LocalizeTextData_System`: 33/33 keys have lowercase `zh-hans`/`zh-hant`/`pt-br` tags vs original canonical `zh-Hans`/`zh-Hant`/`pt-BR` (sample key `EPILOGUE_000_000`); values on common tags 0 diffs; `localization.json` lookup 33/33 OK | P08-B owner (not a P08-C table; not fixed here) |

Not a mismatch (explained artifact): candidate tips `counts.resolvedTextKeys=0/unresolvedTextKeys=17`
and sorted entry order (see F1.6); gallery absent in original (N/A).

## Changes

No production/candidate files were changed on this helper branch. The candidate worktree
`wt-par08-cand` was used read-only for comparison/tests; host build artifacts live under
`C:\Users\RDP\AppData\Local\Temp\opencode\build-par08-cand`.

Added on `agent-32/help-par08`:

- `reports/helpers/par08-agent-32.md` — this report.
- `reports/evidence/par08/agent32/p08c_compare.py` — deterministic static comparator (original vs
  candidate) for P08-C data, bundle/layout/flow presence, and runtime reachability facts.
- `reports/evidence/par08/agent32/p08c_compare.json` — comparator output (full data verdicts,
  per-key/diff counts, runtime_static scan results).
- `reports/evidence/par08/agent32/p08c_bundle_provenance.py` / `p08c_bundle_provenance.json` —
  manifest-vs-HEAD dataset byte comparison + provenance-commit semantic diff proof.
- `reports/evidence/par08/agent32/p08c_runtime_probe.cpp` — host probe source driving the PS4
  RuntimeEngine composition through the original P08-C scripts and state entry points.
- `reports/evidence/par08/agent32/p08c_runtime_probe_output.jsonl` — probe output (JSONL).
- `reports/evidence/par08/agent32/python_unittests.txt` — 5 candidate unittest module runs.
- `reports/evidence/par08/agent32/host_ctest.txt` — 13/13 host ctest run.
- `reports/evidence/par08/agent32/native_script_effects_tests.txt`,
  `scoring_ui_tests.txt`, `ps4_runtime_engine_tests.txt` — direct test binary logs.
- `reports/evidence/par08/agent32/candidate_tip_delta.txt` — `2c594d42..a520f1f1` diff stat and
  P08-C path-filter result (none).

Evidence file hashes (sha256, lower-case):

| File | Bytes | sha256 |
|---|---|---|
| `candidate_tip_delta.txt` | 2912 | `e6f7af402f732940b3c6b8ac384372d2b80e330337072b798604969fea8ceeef` |
| `host_ctest.txt` | 1739 | `15356c7c6036d3e89a7c8c61f494288f7dc57d0a9a47ffbf33b770222ed4a0ab` |
| `native_script_effects_tests.txt` | 2375 | `be1cee17d1caa2e621103f627188619da7c839bdc1aa41e5b8d2c36aa7ba06b7` |
| `p08c_bundle_provenance.json` | 4266 | `67a044ae50a8239324015efa376a86cd9a9f70dc5f29ac896ce08a93529d1c23` |
| `p08c_bundle_provenance.py` | 4363 | `652251a92ce30150ccc35b070d930223e0e29add96337fd9b207e5dec18388a5` |
| `p08c_compare.json` | 77766 | `ecd8d92214cd50938dc831b041ab1532f3c7a1e66a6497562251f18a6e142261` |
| `p08c_compare.py` | 54782 | `f80d1c6309e5d0981de23d87ed309aaa75b0af57aefafffebfc3f5b02b6a4165` |
| `p08c_runtime_probe.cpp` | 6575 | `f7d32824d6e94564d9afd35a0ac61549d5f1421e8a77ab579dd260c99425ef14` |
| `p08c_runtime_probe_output.jsonl` | 4893 | `eedb5502bdb7e1235137447062ef09481456cca0fd96dcb95e240b4da901390c` |
| `ps4_runtime_engine_tests.txt` | 35 | `f4b23e4c9d81b7862f84525aa9d7d966d870d03d563992487e9e00cbe3c8c5ab` |
| `python_unittests.txt` | 16935 | `da55ef8b781f2fe133c22835d0748b625d1537b3e3e6aafdb6639e1f5e5a1a9a` |
| `scoring_ui_tests.txt` | 3961 | `7d3970a8d663b27dc014adac59bb08d8492a37807cda1767e04609c1906e5544` |

## Verification

Environment: Windows host, Python 3.12.10, MinGW g++ 14.2.0, CMake 3.31.6, Ninja 1.13.2,
`DG_BUILD_TESTS=ON`, Release. No original binaries/media were committed; original files remained in
`C:\dgps4-cache\original`.

Commands and observed outputs:

1. **Static comparator** (run from `C:\dgps4-a32\repo`):
   ```
   python reports\evidence\par08\agent32\p08c_compare.py --repo "C:\Users\RDP\AppData\Local\Temp\opencode\wt-par08-cand" --out reports\evidence\par08\agent32\p08c_compare.json
   ```
   rc=0; summary: `native_script_effects PASS`, `scoring_endings PASS`, `endcall_text_and_loc PASS`,
   `staff_rolls PASS`, `tips PASS`, `comic_movies PASS`, `thumbnails PASS`; `datasets_match_manifest
   false` for only `gameplay/ui_metadata`, `gameplay/tips`, `gameplay/text` (F2/M6). Console output:
   `native_script_effects: diffs=0`, `scoring_endings: diffs=0`, `staff_rolls: diffs=0`, `tips: diffs=0`,
   `comic_movies: diffs=0`, `text[EndingCall/Item/UI]: keys 26/26, 38/38, 172/172 key_diffs=0 value_diffs=0`,
   `loc[EndingCall/SYS_MEMO/FEMMEART]: found=26/26, 32/32, 6/6 missing=0 value_diffs=0`,
   `thumbnails: 11 names_match=True`.
2. **Bundle provenance**:
   ```
   python reports\evidence\par08\agent32\p08c_bundle_provenance.py --repo "C:\Users\RDP\AppData\Local\Temp\opencode\wt-par08-cand" --out reports\evidence\par08\agent32\p08c_bundle_provenance.json
   ```
   rc=0; manifest `e74af7a2…` @ HEAD `2c594d42`; `ui_metadata`/`tips`/`text` manifest bytes match
   commit `bdfe5c67e16c30c0eb29c55dc48d8da4d0bf8c4b`, differing at HEAD only in the 2 `.source.*`
   hash fields, same byte sizes; `data/ui/layouts` and `data/localization/strings` byte-match manifest.
3. **Candidate Python unittests** (candidate worktree, `PYTHONIOENCODING=utf-8`; log
   `python_unittests.txt`):
   - `python -m unittest tests.gameplay.test_p15_agent34_ending_closure` → `Ran 40 tests … OK` rc=0
   - `python -m unittest tests.assets.test_compile_gameplay_data` → `Ran 22 tests … OK` rc=0
   - `python -m unittest tests.gameplay.test_eventscript_handler_contract` → `Ran 16 tests … OK` rc=0
   - `python -m unittest tests.assets.test_compile_localization` → `Ran 10 tests … OK` rc=0
   - `python -m unittest tests.ui.test_p18_agent17_font_text_parity` → `Ran 16 tests … OK (skipped=3)` rc=0
4. **Generator self-checks** (candidate worktree):
   - `python tools\gameplay\gen_native_script_effects.py --check` → rc=0, `scripts=24 commands=58
     in_order=41 outside=17 output_sha256=9e2775791c0b50919ce830100204ba9d9b617e821c0d2e787de1c17f230a40b3`;
     per_kind StartMainGame 18, RestartMainGame 1, StartSearchMode 6, AchieveEnding 11, ShowEnding 11,
     HideEnding 11.
   - `python tools\gameplay\gen_scoring_data.py --check` → rc=0, output sha `45ebc740…`.
   - `python tools\assets\compile_gameplay_data.py --check` → rc=0, 25 datasets, index fragment
     `ce1c8587cbdf`, `75ca8457adcf`.
5. **Host CMake + Ninja build and ctest** (`build-par08-cand`, `-DDG_BUILD_TESTS=ON`, Release):
   313 build steps built `dg_native_script_effects_tests`, `dg_scoring_ui_tests`,
   `dg_event_runtime_tests`, `dg_ui_tests`, `dg_ps4_runtime_engine_tests`,
   `dg_ps4_runtime_real_flow_tests`, `dg_ps4_app_tests`, `dg_eventscript_harness`.
   `ctest --test-dir <build> -R "^(dg_ui_tests|gameplay\.native_script_effects|gameplay\.scoring_ui|
   event_runtime\.conditions|event_runtime\.router|event_runtime\.vm|event_runtime\.harness|
   event_runtime\.recovered_core|event_runtime\.harness_cli_full|event_runtime\.recovered_cbs_control|
   dg_ps4_app_tests|dg_ps4_runtime_real_flow_tests|dg_ps4_runtime_engine_tests)$" --output-on-failure`
   → **13/13 passed, 0 failed, 7.63 s** (`host_ctest.txt`). Note: the first run showed
   `event_runtime.harness_cli_full` Not Run because `dg_eventscript_harness.exe` had not been built
   yet; after building it, all 13 passed. Direct binaries: `dg_native_script_effects_tests` OK,
   `dg_scoring_ui_tests` OK, `dg_ps4_runtime_engine_tests` OK (logs saved).
6. **Host runtime probe**: compiled by reusing the candidate `test_runtime_engine.cpp` compile flags
   and the `dg_ps4_runtime_engine_tests` link line with `p08c_runtime_probe.obj`; compile rc=0 (no
   warnings after cleanup), link rc=0. Run:
   ```
   build-par08-cand\bin\p08c_runtime_probe.exe "C:/Users/RDP/AppData/Local/Temp/opencode/wt-par08-cand" <fresh save dir>
   ```
   rc=0; output 4,893 B, sha256 `eedb5502bdb7e1235137447062ef09481456cca0fd96dcb95e240b4da901390c`
   (identical across two runs). Results in F3: init OK, 8/8 scripts `run_ok=true`,
   `story_events_routed` 0→582, `ui_dispatches=0`, `ui_scenario` stays `boot`, `persistence_saves=0`,
   `current_state=none`, `overlay_frames=0`.
7. **Candidate tip delta check**:
   `git diff --stat 2c594d42 a520f1f1` = 41 files changed (p93 packaging/release evidence, scripts,
   tests, `reports/tasks/p93.md`); P08-C path filter matches `(none)` (`candidate_tip_delta.txt`).
8. **No console/hardware evidence** was produced or claimed. No original-game visual capture was
   produced or claimed.

## Handoff / Next steps

1. **Owner agent-26 / par08 consolidation:** treat P08-C **data** rows as PASS (with the thumbnail
   correction and the 7-class absent-native extension), and keep P08-C **runtime/visual** rows
   truthfully MISMATCH/OPEN and BLOCKED. No P08-C data change is needed; do not merge this helper
   branch's report as a runtime fix.
2. **Proposed fix task (not yet allocated; cross-cutting, outside helper scope):**
   - PS4 presentation/UI-flow wiring: implement a `PresentationService` in `src/ps4_app` and attach
     it in `runtime_engine.cpp:439`; route `show_ending`/`hide_ending`/`play_staff_roll`/
     `show_death_call`/`hide_death_call`/`show_tips_list` into `ui_flow` scenarios/screens
     (`ending`, `ending_kari`, `credits`, `tips`, `comic` already exist in
     `p18_flow_bindings.json`); add RuntimeEngine/`EntryFlowCommand` entry points/states for
     ending/credits/tips/comic; link/use `dg_scoring_ui` (`bind_ending`) or equivalent real binding.
   - Staff roll: implement `DA_StaffRoll` reader and `DT_StaffRoll` / `DT_StaffRoll_Ending` scroll
     presentation for `WB_Credits` (beyond the `credits_scroll` counter).
   - Native effects / save events: extend `gen_native_script_effects.py` whitelist + `.inc` to the 7
     missing classes (13 exports: PlayStaffRoll 2, ShowDeathCall 1, HideDeathCall 1, ShowTipsList 1,
     MarkTipAcquired 4, MarkPaintingSeen 3, RecordOneNight 2), or route them through the
     presentation/save services; persist save-category events so `achieve_ending`, tips, painting,
     one-night state survives (verify `persistence_saves > 0`).
   - Re-run the host probe (`p08c_runtime_probe.cpp`) after the fix: expect non-`boot` UI scenario
     on EVENT_END02/END05/END10/100/Tips/Painting and persistence saves.
3. **Parity capture/gate:** capture original ending/credits/tips/comic screens from the original
   game and produce PS4/WARP goldens (console evidence required before any console PASS); extend
   `p20_original_goldens`/parity gate coverage to these screens.
4. **Packaging (P95/P08-E/p93):** confirm whether the canonical PKG stages `/app0/analysis/**` and
   `/app0/data/localization/localization.json`/`data/ui/font_manifest.json`; otherwise
   `RuntimeEngine` UI/story init paths (F5) will fail on PS4 regardless of P08-C fixes.
5. **P08-B owner:** fix `DA_LocalizeTextData_System` lowercase language tags (`zh-hans`, `zh-hant`,
   `pt-br`) in `data/gameplay/text.json` (outside P08-C tables; `localization.json` lookups already
   resolve 33/33).
6. **Reproduce from this branch:**
   ```
   python reports\evidence\par08\agent32\p08c_compare.py --repo "C:\Users\RDP\AppData\Local\Temp\opencode\wt-par08-cand" --out reports\evidence\par08\agent32\p08c_compare.json
   python reports\evidence\par08\agent32\p08c_bundle_provenance.py --repo "C:\Users\RDP\AppData\Local\Temp\opencode\wt-par08-cand" --out reports\evidence\par08\agent32\p08c_bundle_provenance.json
   ```
   and rebuild/rerun the probe against the candidate libraries (compile/link line derivation and
   probe source are in `p08c_runtime_probe.cpp`; test logs and ctest command output are saved in
   `reports\evidence\par08\agent32\`).

Console status: **console-PENDING**; this helper report is host/static evidence only.
