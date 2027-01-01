# p20-agent-21 — Host full-playthrough reference-flow oracle and deterministic trace (split 1/4, independent helper slice)

## Summary

Built an independent, new-files-only host reference-flow oracle for the p20
full-playthrough trace (`dg-parity-trace-v1`) that drives the real recovered
host modules through every required stage:

`boot -> video logo -> title -> menu (WB_GameMenu) -> bar_round -> search -> result -> save -> load -> title`

The oracle produces a canonical compact/sorted-key ASCII LF trace of
**779 records / 137,056 bytes / sha256
`f4688814fc06e1a04fbb6e69eeba9c191ddc321daca6454d68dce39072d329de`**,
byte-identical across two fresh runs, with `source="port"`, `summary.result="ok"`,
`summary.final_screen="title"`, all 10 p20 profile screens visited by `state`
records, and cue coverage for `input`, `event`, `audio`, `video`, `ui`, `save`.

The trace passes `tools/parity/schema.py` validation, `tools/parity/run_parity.py
validate`, and agent-7's `p20_trace_tool.py` profile (`validate` and
`determinism`, 9/9 checks PASS including matching save/load digests). A 16-test
stdlib `unittest` suite covers schema/profile/coverage, real slot-file digest
roundtrip, two-run determinism, stage oracle values, evidence JSON hygiene, CLI
end-to-end, and negative mutation rejection. 63 oracle assertions run inside
the generator and are recorded in the small evidence JSON.

Work stayed strictly in new files: no edits to `src/playthrough/**`, root
`CMakeLists.txt`, owner docs/reports, `tools/parity/p20_trace_tool.py`, or any
sibling helper file. Base: `486a7c44`; branch: `agent-21/help-p20`.

Honest scope: a21 has no original game cache (`C:\dgps4-cache\original` absent)
and no converted PCM audio, so this is a **port-side recovered-module reference
oracle**, not an original-exe runtime capture; audio evidence is real manifest
resolution plus real `CueController::playSe` dispatch using a explicitly
labelled host-test silence clip (details below).

## Findings

### Stage provenance and observed values (all observed locally, not inferred)

1. **Boot / title / video / pause / settings** — real
   `build-p20\bin\dg_boot_harness_cli.exe --repo-root repo --output-dir <dir>
   --scenario replay_boot_flow --fresh --persistence-boot-save` (fixed 60 Hz):
   - 117 records, 17,553 bytes, raw trace sha256
     `ddd5c5739afbade4932033dc100ec72e8dd20df7ea3cbbaf4d06b7ff3b791143`
     (identical across fresh runs).
   - States: `boot` enter tick 0 (`boot_checks`) -> `boot` replace tick 11
     (`boot_notice`) -> `video` replace tick 56 (`boot_logo`) -> `title` replace
     tick 2489 -> `gameplay` 2494 -> `pause` 2497 -> `settings` 2506 -> `pause`
     2518 -> `gameplay` 2531 -> `pause` 2534 -> `title` 2549.
   - Video: play `T_PRERENDER_OP_EN` tick 56, `duration_ticks=2433`,
     `loop=false`; end tick 2489 (2433 ticks = 40.541667 s).
   - System boot save: load at tick 0 and save at tick 2489 both slot `system`,
     sha256 `306e05d33ec4c611347b70b79dd856ce4161ab3a26c9d6a153fe8c5202649254`,
     size 172 (matches a7's earlier independent observation).
   - The boot harness scenario ends at Title with its own `summary.result="quit"`
     (tick 2555, `ticks=2556`). The composer drops that summary, keeps its
     header metadata as provenance, and appends the driver stage records
     starting at global tick 2556 (`tick_offset = boot_summary.tick + 1`). The
     composite summary is `result="ok"`, `final_screen="title"`, tick 3148
     (`ticks.total=3149`).

2. **Menu** — real `dg::gameplay::menu::GameMenuFlow`
   (`src/gameplay/game_menu_flow.h`, `libdg_game_menu_flow.a`, p05 Q6 native
   WB_GameMenu flow; constants `SYS_05BTN_MNU_040/041`, `quit`, `From=Menu?`):
   - 13 emitted `menu.action.*` events:
     - Title: `ShowConfirmDialog(mode=Title, text_key=SYS_05BTN_MNU_040, z_order=120)`
       observed twice (confirm cancelled with `on_dialog_result(false)`, then
       reopened and confirmed), `ScheduleDeferredConfirm(Title)`,
       `execute_deferred_confirm()` -> `title_travel_requested=1`,
       `OpenLevel(level="/Game/Bacchus/Maps/Boot.Boot", options="From=Menu?",
       absolute=1)`.
     - Quit: `ShowConfirmDialog(Quit, SYS_05BTN_MNU_041, z_order=120)`,
       `ScheduleDeferredConfirm(Quit)`, `PlayMenuCue(cue_key=Q)`,
       `CreateQuitTransitionWidget(z_order=3)`, `RequestClose(arg0=1, arg1=0)`,
       `ExecuteConsoleCommand(command=quit)`, `console_quit_requested=1`.
     - Back: `PlayMenuCue(cue_key=C)`, `PlayExitAnimation`,
       `handle_out_animation_finished()` -> `RequestClose(arg0=0, arg1=0)`,
       `started=1, closed=1, close_requested=1`.
   - 4 `ui` records for `WB_GameMenu/ConfirmDialog` (Title visible, Title
     cancelled hidden, Title visible, Quit visible).

3. **Audio cues** — real `dg::audio::CueManifest` + `CueController` loaded from
   committed `data/audio/audio_cue_manifest.json` (125,487 bytes; the only audio
   files in the repo are `audio_catalog.json` and `audio_cue_manifest.json`, no
   PCM clips):
   - `CS_Menu_Exit` (recovered WB_GameMenu quit EventScript cue) resolves
     lookup-only to 4 assets: `me/me007,voice/SYS_EXIT_000,voice/SYS_EXIT_010,
     voice/SYS_EXIT_020`; emitted as event `audio.cue_resolved`
     (`playback=lookup_only_cs_script_cue`), **no** audio playback record
     (CS_* cues are `NotPlayable` in the controller).
   - `SC_MainGame_Board_Count_Down` has 9 real variants in the manifest.
     `controller.setRandomSeed(1)` + `playSe(...)` returned
     `CueStatus::Ok`, `variant_index=5`,
     `resolved_asset_id="se/Baccuhs_NumberDown_6"`,
     `resolved_cue_name="SC_MainGame_Board_Count_Down"`, bus `SFX`, loop false.
     Because converted original PCM is absent on this host, a test-only 1-frame
     silence `AudioClip` is registered for the 9 variant assets in
     `MemoryCueAssetProvider` purely to exercise the real resolve/pool/mixer
     dispatch path. The trace event `audio.cue_dispatched` explicitly carries
     `provider_pcm="host_test_silence_1frame_no_converted_pcm_on_host"`; the
     single `audio` record (`action=play`, `cue=SC_MainGame_Board_Count_Down`,
     `channel=SFX`, `loop=false`) asserts manifest resolution + controller
     dispatch metadata, **not** original PCM sample parity.

4. **Bar round** — real `dg::gameplay::session::run_full_round_scenario(20261229)`
   (`src/gameplay/main_game_session.h`, `libdg_gameplay_session.a`):
   - `ScenarioResult`: 559 structured `SessionTraceEntry` rows, `ticks=32`,
     15 visited states, `trace_hash=18ab32864d7c9869` (double-run stable).
   - Each row emitted as `bar_round.step.<sanitized action>` with data
     `sequence`, `state`, `action`, `source_tick` and the row `detail` (capped
     at 240 chars; ASCII verified), plus `bar_round.completed` summary event.
     (An earlier informal note of "563 lines / 557 rows" referred to the CLI
     text dump; the actual `ScenarioResult.trace.size()` is 559 and is what
     the trace and oracle assert.)

5. **Search** — real `dg::gameplay::search_runtime::SearchRuntime` over
   `search::default_catalog()` (`libdg_search_runtime.a` +
   `libdg_search_collection.a` + `libdg_save.a` + `libdg_persistence.a`):
   - Seeded profile: `game_level=1, level_win_count=3, coins=500,
     player_level=2, total_xp=640, search.in_progress=true, search.win=true`.
   - `start_search_from_win()` -> ok, result `Win`, resumed 0, 12 soul
     assignments, 8 rabbit assignments.
   - `execute_interaction("Gramophone")` -> ok, flow 12, deny 0;
     `execute_interaction("BookPile")` -> ok, flow 10, deny 0.
   - `collect_soul_at_spot("WallMirror", "SOULS_SPECIAL_SILVER01")` -> ok,
     `coin_spent=0`, `first_key_grant=1`, key items `KEY_SILVER`.
   - `resolve_rabbit("RabbitBarTable")` -> ok, `rabbit_spot_index=21`,
     `coin_awarded=50`, `coins_after=550`.
   - `perform_bar_drink()` -> glass drink id 10, first use, count 1.
   - `record_level_win()` -> level 1, `level_win_count=4`, 0 returned keys.
   - `check_level_advance()` -> can advance, next level 2, reason `None`;
     `advance_level()` -> ok, 1 -> 2, deny `None`, lost keys 0.
   - `progress()` -> `game_level=2, current_round_index=0, level_win_count=0,
     wins_total=1, soul_acquisitions_total=1, remaining_search_count=4,
     max_search_count=4, coins=550, search_in_progress=1, rabbit_found=1,
     endings_achieved=0, soul_assignments=12, rabbit_assignments=8`.
   - Real event log: 14 `SearchEvent` records (`event_type_name`, `rule_id`,
     `confidence`, a/b/c), `event_log_hash=ee348ba7ab83a6e8`; emitted as
     `search.event.*` events plus `search.event_log` summary.
   - Exported profile (`coins=550`, owned key `KEY_SILVER`) is carried into
     the save stage; slot data verifies `owned_key_items=KEY_SILVER`.

6. **Result** — real recovered scoring functions
   `src/gameplay/scoring_recovered.h` + `src/scoring_ui/recovered_result_composition.h`:
   - `calc_victory_coin_reward` on committed vector shape H7_U08_002
     (fam alcohol 20/50, player alcohol 10, level multiplier 3, default
     `Rule()`): `multiplier=3, alcohol_sum=30, base=90, overkill=0,
     pre_multiplier_reward=90, reward=90`.
   - `calc_drink_deck_bonus` on H8_U09_009 components
     `{5 special, 5 plain, 9 special}`: `sum_alcohol=19, special_count=2,
     same_alcohol_count=2, bonus=43`.
   - `is_fam_overkill` (fam 20/50, margin 10, player status byte 0) -> false.
   - `make_signed_number_text` UI text: reward `"+90"`, bonus `"+ 43"`; two
     `score` records (`result.victory_coin_reward=90`,
     `result.drink_deck_bonus=43`) and two result `ui` records
     (`WB_Result/VictoryCoinReward`, `WB_Result/DrinkDeckBonus`).

7. **Save / load** — real `dg::persistence::PersistenceService`
   (`src/persistence/include/dg/persistence/service.hpp`, `libdg_persistence.a`
   + `libdg_save.a`):
   - Fresh temp save root per run; `ensure_directories()` then
     `create_slot(2, slot)` with deterministic slot payload (`saved_at` and
     `last_saved_time = "2026-12-30T00:00:00Z"`, label
     `"p20-agent21-reference"`, `play_time_seconds=1234`, `player_level=2`,
     `coins=550`, `total_xp=640`, `clear_round_index=1`,
     `unlocked_drink_ids=10/20/30`, current skill `1`, ending `1`,
     `run_alcohol_consumed=1.5`, `one_night_count=1`, challenge
     `max_started_internal_level=2`, `battle_round=3`, `bgm_game_level=1`).
   - Saved file: `<save_root>/save/slots/slot_2.sav`, **4,250 bytes**, sha256
     `b6e7957c75f60666a9f16fb4cba15451d607f6f533b7196830f819c93eba12bf`
     (identical across fresh runs/roots; no wall-clock/path bytes leak into
     the file).
   - A **fresh** `PersistenceService` instance calls `load_slot(2)`:
     `usable()==true`, loaded `SaveSlot == expected` (field-equal), verified
     `saved_at`, label, play time, coins, level, xp, clear round index.
   - Python composer computes the real file SHA-256/size and writes the same
     `sha256`/`size` into both the slot-2 `save` and `load` records (ticks
     588/590 local -> 3144/3146 global); states `save` enter/exit, `load`
     enter/exit, final `title` replace from `load`.

### Profile / gate results

- `tools/parity/run_parity.py validate` on the generated trace: **VALID**,
  779 records, source port, scenario `p20_agent21_full_playthrough`, screens
  `boot,title,menu,bar_round,gameplay,search,result,save,load,settings,pause,video`.
- Agent-7 `p20_trace_tool.py validate` (independent copy in workspace, tool
  version `p20-trace-tool-v1`): **PASS**, `covered=boot,title,menu,bar_round,
  search,result,pause,settings,save,load`; 9/9 profile checks pass (schema,
  canonical bytes, source_port, summary_ok, header_screens_coverage,
  state_screen_coverage, boot_entry, save_load_roundtrip, cue_coverage).
- Agent-7 `p20_trace_tool.py determinism` on the two fresh run traces:
  **PASS determinism runs=2 identical=true**.

## Changes

All files are new; nothing existing was modified.

- `tools/parity/p20_agent21_reference_flow/reference_flow_driver.cpp` (898
  lines) — standalone C++20 host driver emitting 662 JSONL body records
  (relative ticks starting at 0) for menu/audio/bar_round/search/result/
  save/load using the real reconstructed headers/libraries above. Compiled
  against the existing host build static libs with MinGW g++ 14.2.0; no root
  `CMakeLists.txt` change.
- `tools/parity/p20_agent21_reference_flow/run_reference_flow.py` (1,495 lines)
  — builds the driver if needed, runs `dg_boot_harness_cli` and the driver on
  fresh output/save roots, merges/shifts/validates into canonical
  `dg-parity-trace-v1`, verifies two-run determinism, runs 63 oracle
  assertions, computes real slot digests, writes the canonical trace and the
  small deterministic evidence JSON. CLI supports `--repo-root`, `--build-dir`,
  `--driver`, `--work-dir`, `--output`, `--evidence`, `--seed`, `--runs`,
  `--cxx`, `--quiet`.
- `tools/parity/p20_agent21_reference_flow/__init__.py` — package marker.
- `tests/parity/test_p20_agent21_reference_flow.py` (545 lines, 16 tests) —
  schema/canonical bytes, 10-screen + cue coverage, tick offset/monotonicity,
  two-fresh-run byte identity, 63 oracle checks, menu actions, audio cue
  resolution/dispatch, bar_round/search values, scoring + UI text, real
  slot-file digest roundtrip, boot video geometry, evidence JSON deterministic
  and path-free, CLI end-to-end with prebuilt driver, schema/oracle mutation
  rejection, and `compose_trace` rejection of inconsistent inputs. Skips only
  when no host build tree/boot harness is present.
- `analysis/parity/p20_agent21_reference_flow_evidence.json` (7,959 bytes) —
  derived deterministic evidence: trace sha256/bytes/record counts/run hashes,
  boot/driver/stage metrics, module provenance, caveats, 63 oracle check
  results. No absolute host paths, timestamps, or raw traces.
- `reports/helpers/p20-agent-21.md` — this report.

Raw trace artifacts stay outside the repository:
`C:\dgps4-a21\work\p20-21\p20_agent21_trace.jsonl` and
`C:\dgps4-a21\work\p20-21\pipeline\run{1,2}\trace.jsonl`.

Reproduce (from `C:\dgps4-a21\repo`):

```powershell
python -X utf8 tools\parity\p20_agent21_reference_flow\run_reference_flow.py ^
  --repo-root C:\dgps4-a21\repo --build-dir C:\dgps4-a21\build-p20 ^
  --work-dir C:\dgps4-a21\work\p20-21\pipeline ^
  --output C:\dgps4-a21\work\p20-21\p20_agent21_trace.jsonl ^
  --evidence analysis\parity\p20_agent21_reference_flow_evidence.json
```

## Verification

Environment observed: Windows, Python 3.12.10, MinGW
`g++.exe (x86_64-posix-seh-rev2, Built by MinGW-Builds project) 14.2.0`,
existing host CMake/Ninja Release tree `C:\dgps4-a21\build-p20` (built prior,
untouched), repo base `486a7c44`.

1. `python -X utf8 -m py_compile tools\parity\p20_agent21_reference_flow\run_reference_flow.py`
   -> exit 0.
2. Runner (fresh compile + 2 fresh runs + 63 oracle checks):
   `reference_flow scenario=p20_agent21_full_playthrough records=779
   bytes=137056 sha256=f4688814fc06e1a04fbb6e69eeba9c191ddc321daca6454d68dce39072d329de
   runs=2 deterministic=true checks=63 passed` -> exit 0.
3. `python -X utf8 tools\parity\run_parity.py validate --trace C:\dgps4-a21\work\p20-21\p20_agent21_trace.jsonl`
   -> `VALID trace=... records=779 source=port
   scenario=p20_agent21_full_playthrough
   screens=boot,title,menu,bar_round,gameplay,search,result,save,load,settings,pause,video
   sha256=f4688814fc06e1a04fbb6e69eeba9c191ddc321daca6454d68dce39072d329de`.
4. Independent agent-7 tool (`PYTHONPATH=C:\dgps4-a21\repo`, copy at
   `work\p20-21\a7tool\p20_trace_tool.py`):
   - `validate --trace ...\p20_agent21_trace.jsonl` ->
     `PASS trace=p20-21/p20_agent21_trace.jsonl
     sha256=f4688814fc06e1a04fbb6e69eeba9c191ddc321daca6454d68dce39072d329de
     bytes=137056 records=779 source=port
     scenario=p20_agent21_full_playthrough
     covered=boot,title,menu,bar_round,search,result,pause,settings,save,load`.
   - `determinism --trace ...\pipeline\run1\trace.jsonl --trace ...\pipeline\run2\trace.jsonl`
     -> `PASS determinism runs=2 identical=true sha256=f4688814...
     bytes=137056 records=779`.
5. `python -X utf8 -m unittest tests.parity.test_p20_agent21_reference_flow -v`
   -> `Ran 16 tests in 6.615s` — **OK** (all 16 tests OK; fresh driver compile
   + pipeline + negative checks included).
6. Evidence JSON written by CLI: 7,959 bytes, `oracle_all_passed=true`,
   `oracle_check_count=63`, `trace.deterministic=true`, run1==run2 sha,
   boot raw sha `ddd5c573...` both runs, slot sha `b6e7957c...` (4,250 bytes)
   both runs; test asserts the evidence text contains no repo/work absolute
   paths or `C:/`/`C:\` prefixes.
7. Determinism details: two fresh boot output dirs and two fresh save roots
   produced identical boot raw trace (17,553 bytes, `ddd5c573...`), identical
   driver stdout (662 records), identical `slot_2.sav` (4,250 bytes,
   `b6e7957c...`), and identical composite trace bytes (137,056 bytes,
   `f4688814...`).

## Handoff / Next steps

- **For owner a44 / acceptance helpers a35, a8, a9, a31, a47:** the owner's
  pushed trace (WIP sha `e5c546ee...` / 730 rec as reported in #p20 at
  18:00 UTC) was not yet on `origin/agent-44/p20` when this branch was
  delivered (remote remained `486a7c44`). Use the values above as independent
  reference targets for cross-checking the owner trace once pushed:
  - boot: 117-record sub-trace, `T_PRERENDER_OP_EN` play tick 56 duration 2433
    end tick 2489, system slot 172 B `306e05d3...`;
  - menu: 13 `GameMenuFlow` actions including `OpenLevel Boot.Boot
    From=Menu? absolute=1`, console `quit`, `RequestClose(1,0)` / `(0,0)`;
  - bar_round seed 20261229: 559 structured entries, ticks 32, 15 visited
    states, `trace_hash=18ab32864d7c9869`;
  - search: `KEY_SILVER` from `WallMirror/SOULS_SPECIAL_SILVER01`, rabbit
    `RabbitBarTable` index 21 +50 coins (coins 550), bar drink glass 10,
    level win 1/win_count 4, advance 1->2, 14 real events /
    `event_log_hash=ee348ba7ab83a6e8`;
  - result: victory coin reward 90 (`+90`), drink deck bonus 43 (`"+ 43"`),
    overkill false;
  - save/load: `PersistenceService` slot-2 DGRS file 4,250 B
    `b6e7957c75f60666a9f16fb4cba15451d607f6f533b7196830f819c93eba12bf`,
    reloaded equal by a fresh service instance.
- **Caveats / blockers (explicit):**
  - Original shipping exe and cooked data are not present on a21
    (`C:\dgps4-cache\original` absent, no `.wav` in repo): no original golden
    capture or original PCM parity was possible here. Verify the trace remains
    a port-side oracle only.
  - Audio: `CS_Menu_Exit` is lookup-only manifest resolution (4 assets); the
    single `audio` trace record comes from real `CueController::playSe`
    dispatch of `SC_MainGame_Board_Count_Down` (9 variants, status Ok, variant
    5 -> `se/Baccuhs_NumberDown_6`) using a host test-only 1-frame silence
    provider clip. Replacing that with real converted PCM when available on a
    cache-equipped host is the next audio step; the cue/asset IDs and dispatch
    path already follow the committed manifest.
  - The oracle drives recovered host modules directly (boot harness +
    `reference_flow_driver`) and does not exercise the owner's
    `src/playthrough/**` runtime; it is intended for independent cross-check,
    not as a replacement for the owner's integration. Driver stage records are
    body events/inputs/ui/scores/states; post-boot ticks are offset by 2556
    after the boot section rather than being one continuous engine clock.
  - Result stage uses the committed scoring vector shapes (H7_U08_002,
    H8_U09_009) rather than per-round values computed from bar_round
    telemetry; it verifies the recovered scoring/UI-text functions, not a
    round-to-result data binding.
  - Menu coverage is the native Q6 `GameMenuFlow` state machine (confirm/
    quit/back actions and cues), not full UMG widget rendering.
- **Next moves:** after a44 pushes `agent-44/p20`, run `run_parity.py
  validate` + agent-7 `p20_trace_tool.py validate/determinism` on the owner
  trace and compare its menu/bar_round/search/result/save-load records against
  the reference values above; if an owner record diverges, the driver source
  here gives the exact recovered call sequence and inputs that produced the
  reference. Once converted PCM or original goldens are available on a cache
  host, swap the test provider for real clips and optionally capture original
  goldens with `mmap`/trace parity tooling.
