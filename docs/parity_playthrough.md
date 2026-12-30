# p20 - host full-playthrough flow and deterministic trace

Status: host playthrough **implemented and deterministic** (Windows host build,
MinGW g++ 14.2.0, CMake 3.31.6, Release). Console/PS4 hardware execution of the
composed flow is still **PENDING** (no console evidence in this task) and the
open visual/asset gaps are listed in [Limitations](#limitations).

This document describes the `dg_playthrough` host composition:

```
boot -> title -> pause/settings -> title -> menu -> bar_round -> search
     -> result -> save -> load
```

It emits **one** canonical `dg-parity-trace-v1` JSONL trace (`source: "port"`,
scenario `p20.full_playthrough`) built from the recovered port modules and the
real extracted UI layouts/localization. The trace is a reference port trace,
**not** an original-game capture and **not** a claim of pixel parity.

## 1. What is composed

| Stage | Ticks | Recovered module / data | What runs | Trace records |
| --- | --- | --- | --- | --- |
| boot / title / pause / settings | 0-2549 | `dg_boot_harness` (`replay_boot_flow` scenario, `data/config/boot_harness_scenarios.json`), `Boot.umap` order per p48/p02 | notice (`boot_notice`), logo movie (`boot_logo`, asset `T_PRENDER_OP_EN`, 2433 ticks), `title_entered`, Continue -> gameplay boundary, pause push/pop, embedded settings (tab switch, master volume, close), pause resume, return to title. The scripted Quit Game tail after the final `title_entered` is omitted so the playthrough continues Title -> menu. | 108 records, ticks 0-2549 (`state` 11, `event` 42, `input` 39, `ui` 12, `save` 2, `video` 2) |
| menu | 2550-2569 | `dg_ui` `UiFlowRuntime` + `dg::ui::WidgetCatalog::load_repo` (extracted layouts `analysis/ui/layouts`), `analysis/ui/runtime/p18_flow_bindings.json`, `dg_scoring_ui::bind_difficulty_select` | Extracted `WB_DifficultySelect` mounted through scenario `difficulty_select`; recovered difficulty preview bound (27 bindings, no missing paths); Normal card selected and confirmed. | 12 records, ticks 2550-2559 (`state` 1, `event` 1 `difficulty_selected`, `ui` 10) |
| bar_round | 2570-2609 | `dg_gameplay_session` r15 `run_full_round_scenario(seed=20261229)`, `dg_ui` scenario `bar_hud` (`WB_MainGame`, `WB_MainGame_Board`) | `MapEntry From=NewGame` -> 6 turns of the recovered state machine (`Start`, `PlayDrinkToBoard`, `ShuffleDrinksOnBoard`, `SelectTrickCard`, `SelectGlassPlayer`, `SelectGlassBartender`, `SelectedGlassBoth`, `Cheer`, `DrawCard`, `SuggestChangeRules`; `BustBartender` turn 4, `BustPlayer` turns 5-6, `GameOver` + Retry) with 17 distinct EventScripts dispatched (57 `script`/`script_completed` pairs), recovered scoring hooks, growth transition and choice dialog, and the projected recovered audio cues (section 2). | 577 records, ticks 2570-2602 (`event` 502, `state` 58, `audio` 14, `score` 1, `ui` 2) |
| search | 2610-2629 | `dg_search_runtime` r18 `SearchRuntime` over the g03 default catalog, `dg_ui` scenario `search_mode` (`WB_SearchMode` over `WB_MainGame`) | `start_search_from_lose` (2,0,3), `execute_interaction` (ToiletMirror), `collect_soul_at_spot` (WallMirror, `SOULS_SPECIAL_SILVER01`), `resolve_rabbit` (RabbitBarTable, +50 coins), `reduce_search_count`; event-log digest `6851bd110e522968`. | 13 records, ticks 2610-2612 (`event` 9, `score` 1, `state` 1, `ui` 2) |
| result | 2630-2649 | `dg_ui` scenarios `game_over` + `choice_modal` (`WB_GameOver` + `WB_Choise` over `WB_MainGame`), `dg_scoring_ui::bind_game_over`, g02 growth transition | Growth transition with the same input as the r15 GameOver state (xp 0 -> 0, level 1 -> 1, run alcohol 0, 1 tick, `finished=true`), 47 UI bindings / 6 status rows, choice dialog keys `SYS_05BTN_END_000` (retry) / `SYS_05BTN_TTL_000` (title), `use_money=false`, retry label resolved. | 11 records, ticks 2630-2632 (`state` 1, `event` 2, `score` 2, `ui` 6) |
| save | 2650-2669 | `dg::persistence::PersistenceService` (r28) over DGRS files `save/profile.sav`, `config/settings.sav` | Profile save (level 1, coins 50, 1 soul, 2 unlocked drinks, language `en`) and settings save to a fresh per-run directory; digests/sizes are computed from the bytes written. | 3 records, ticks 2650-2652 (`state` 1, `save` 2) |
| load | 2670-2673 | same `PersistenceService` (recovery-aware load) | Fresh service instance loads both files; decoded values and file digests/sizes match the saved files (`save_load_verified`). | 5 records, ticks 2670-2673 (`state` 1, `save` 2, `event` 1, `summary` 1) |

Record composition of the full trace (`730` records = header + `728` body +
summary):

| type | count |
| --- | ---: |
| `state` | 74 |
| `event` | 557 |
| `input` | 39 |
| `ui` | 32 |
| `audio` | 14 |
| `save` | 6 |
| `score` | 4 |
| `video` | 2 |

All ten screens required by the p20 profile are entered through `state`
records: `boot, title, menu, bar_round, search, result, pause, settings, save,
load` (the header additionally declares `gameplay` and `video`, both also
entered). Save/load digests (real bytes written and re-read on disk):

| slot | bytes | sha256 | save tick | load tick |
| --- | ---: | --- | ---: | ---: |
| `profile` | 3577 | `0f0515a6e4e531c4cd4287c1f5fc5729b5765513a460ed1d7dd50518a7a46b88` | 2651 | 2671 |
| `settings` | 1144 | `f8dd4a451784af77ee562b340cf2f8e9e23df89120ce5d85f3a8411c57449bdb` | 2652 | 2672 |
| `system` (boot harness store) | 172 | digest not emitted by the harness store | 2489 | 0 |

## 2. Recovered audio cues (`audio` records)

The r15 `run_full_round_scenario` host scenario records script dispatch
entries but does not run the full EventScript VM, so it has no presentation
sink that plays audio. To emit **real, recovered** cue records without
inventing names or timings, p20 projects the unconditional top-level audio
commands of the EventScripts that the scenario actually dispatches:

1. `tools/gameplay/recover_av_cues.py` (p13) decodes every EventScript cue
   command from the committed derived manifests (`analysis/gameplay/
   story_bundle.json`, `event_command_schema.json`, audio/video/Fam manifests)
   together with handler semantics recovered from the original Windows UE 5.8
   shipping executable (sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`).
2. `tools/parity/p20_build_av_cue_table.py` filters that output to commands
   that are a direct child of the script root command list
   (`branch_trail == [CBS_ScriptAsset/Commands]` - no `If`/`Switch`/`Random`
   branch), command in `{PlaySE, PlayBGM}`, whose `Sound` reference resolves to
   a real entry in `data/audio/audio_cue_manifest.json` (`assets` / `cues`).
   It writes the compact deterministic table
   `analysis/parity/p20_av_cue_table.json` (sha256
   `5c38fa85d3e4673ab0ca9f325ae587b1425e187e7822a691fd504bc08efff052`,
   25213 bytes): 50 scripts, 109 entries (27 `PlayBGM`, 82 `PlaySE`), 0
   unresolved entries.
3. `src/playthrough/playthrough.cpp` loads the table at runtime (the table
   sha256 is recorded in the trace header evidence and summary counters). When
   the r15 session trace contains `script <name>`, the cues for `<name>` are
   emitted as `audio` records at that script's dispatch tick, in script order.

In the full playthrough 5 of the 17 dispatched scripts have unconditional
direct play cues, producing 14 audio records (5 `play` / BGM, 9 `one_shot`):

| tick | script | audio records (`action cue channel [volume loop]`) |
| ---: | --- | --- |
| 2571 | `CS_EVENT_000_00` | `play bgm/bgm010 bgm [loop]`, `one_shot se/ArtNext se [vol 1, loop false]`, `play bgm/bgm070 bgm [loop]`, `one_shot se/CloseBarDoor se`, `one_shot se/ArtNext se`, `one_shot se/JustLocked se` |
| 2590 | `CS_EVENT_010_00` | `one_shot me/me002 me`, `play bgm/bgm130 bgm [loop]` |
| 2590 | `CS_Battle_Win` | `play bgm/bgm130 bgm [loop]` |
| 2596 | `CS_Battle_Lose` | `one_shot me/me004 me`, `one_shot se/Blackout se` |
| 2601 | `CS_EVENT_020_00` | `one_shot me/me004 me`, `one_shot se/Playerlimit se`, `play bgm/bgm200 bgm [loop]` |

Recovered command semantics applied (from `tools/gameplay/av_cue_rules.py`):
`PlaySE` with `Name=""`, `FadeInTime=0`, `Loop=false`,
`bKeepAfterScriptEnd=false` takes the simple one-shot path
(`0x144d4ec80`); `PlayBGM` takes the audio-director call (`0x144d4f700`,
director call returns false in the recovered table); BGM assets carry the
`loop` flag in the cue manifest. `volume` is emitted as the integer trace
encoding of the recovered `Volume` property (1.0 -> `1`).

**Deliberate exclusions (not fabricated):**

- Conditional cues (`PlaySE`/`PlayBGM` under `If`/`Else`/`Switch`/`Random`)
  are not emitted; e.g. `CS_Battle_Start` only has `PlaySE me008` under an
  `If`, and `CS_Battle_GameOver` has no direct cues.
- `StopBGM` / `StopSE` control commands are not emitted because the trace
  `audio` schema requires a `cue` field and the recovered `StopBGM` events
  carry no target/ref (`CS_EVENT_010_00` #48, `CS_Battle_Win` #69/#82); this
  table does not synthesize a target cue name.
- `PlayMovie` / `PlayFullscreenMovie` / `PlaySkillMovie` are out of scope for
  the audio projection.
- Timing: all cues of a script share the script's dispatch tick. Intra-script
  `Wait` ordering (`top_level_order_index` 5, 13, 15, 23, 29, 30 in
  `CS_EVENT_000_00`) is preserved in emission order but not spread over
  simulated frames, because the host scenario dispatches scripts without
  running the EventScript VM clock.

## 3. Trace format, counters and reference hashes

The trace follows `tools/parity/schema.py` (`dg-parity-trace-v1`): canonical
compact JSON (`sort_keys=True`, `separators=(",",":")`, ASCII-escaped UTF-8),
LF line endings, trailing newline, header first, non-decreasing `tick`
(`tick_rate` 60), summary last. There are no host paths, timestamps or process
data inside the trace.

Header (`source: "port"`, `scenario: "p20.full_playthrough"`,
`capture_tool: "dg_playthrough (p20 host composition)"`, `tick_rate: 60`,
`screens: [boot, title, menu, bar_round, gameplay, search, result, save, load,
settings, pause, video]`) records staged provenance and pins the recovered
evidence (r15 trace hash `18ab32864d7c9869`, r18 event-log digest
`6851bd110e522968`, audio cue table sha256, original shipping exe sha256).

Summary `counters` (all values emitted by the run, none hand-written):

```
audio_cue_bgm 5              audio_cue_one_shot 9        audio_cue_records 14
audio_cue_scripts 5          script_dispatches 57        av_cue_table_sha256 5c38fa85...
body_records 728             records 730                 final_tick 2673
boot_harness_records 108     boot_harness_ticks 2550     menu_bound 27
session_entries 559          session_ticks 32            session_states 15
session_score_records 1      session_trace_hash 18ab32864d7c9869
result_bound 47              result_status_rows 6
search_coins 50              search_events 8             search_log_hash 6851bd110e522968
search_rabbit_coin 50        search_log_hash_low32 240265576
save_profile_bytes 3577      save_settings_bytes 1144
```

Reference artifact committed with this task (byte-identical to a fresh run):

- `analysis/parity/p20_full_playthrough.trace.jsonl` - 730 records, 98170
  bytes, sha256
  `e5c546ee7c3e3251a3bac46dc034a06427044082c4125db5d2380e0a79ba4246`.
- `analysis/parity/p20_trace_golden.json` - p20 golden summary produced by
  `tools/parity/p20_trace_tool.py golden` (label `p20.full_playthrough`,
  covered screens, cue counts, save/load pairs, sha256/bytes/records).

## 4. Building and running

```powershell
# from the repository root
cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release `
  -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe
cmake --build build --target dg_playthrough dg_playthrough_tests
ctest --test-dir build --output-on-failure   # includes dg_playthrough_tests + dg_playthrough_cli

# run the full playthrough (outputs are written under --out; saves under --out/save_state)
build\bin\dg_playthrough.exe --repo-root . --out out\run1 `
  --trace out\run1\trace.jsonl --summary out\run1\summary.json
```

CLI options: `--repo-root DIR`, `--out DIR`, `--save-dir DIR`,
`--trace FILE`, `--summary FILE`, `--seed N` (default `20261229`), `--no-reset-save`,
`--help`. Exit codes: `0` ok, `1` run/write failure, `2` usage error. The trace
text contains no host paths; the save directory is removed before the run by
default so no stale state influences digests.

The run needs the committed repository data relative to `--repo-root`:
`analysis/ui/layouts`, `analysis/ui/runtime/p18_flow_bindings.json`,
`data/config/boot_harness_scenarios.json`, `analysis/gameplay/*` inputs for
the r15 session, `data/audio/audio_cue_manifest.json` (via the generated cue
table) and `analysis/parity/p20_av_cue_table.json`. Original game files in
`C:\dgps4-cache\original` are **not** needed at run time.

## 5. Determinism and validation

Two fresh runs (`run1`, `run2`, each with its own reset save directory)
produce byte-identical traces:

| run | sha256 | bytes | records | final tick | final screen |
| --- | --- | ---: | ---: | ---: | --- |
| `run1` | `e5c546ee7c3e3251a3bac46dc034a06427044082c4125db5d2380e0a79ba4246` | 98170 | 730 | 2673 | `load` |
| `run2` | `e5c546ee7c3e3251a3bac46dc034a06427044082c4125db5d2380e0a79ba4246` | 98170 | 730 | 2673 | `load` |

Validation commands and expected output:

```powershell
python tools\parity\run_parity.py validate --trace analysis\parity\p20_full_playthrough.trace.jsonl
# VALID ... records=730 source=port scenario=p20.full_playthrough screens=boot,title,menu,bar_round,gameplay,search,result,save,load,settings,pause,video sha256=e5c546ee...

python tools\parity\p20_trace_tool.py validate --trace analysis\parity\p20_full_playthrough.trace.jsonl
# PASS ... covered=boot,title,menu,bar_round,search,result,pause,settings,save,load

python tools\parity\p20_trace_tool.py determinism `
  --trace out\run1\trace.jsonl --trace out\run2\trace.jsonl
# identical=true all_valid=true

python tools\parity\p20_trace_tool.py check-golden `
  --trace analysis\parity\p20_full_playthrough.trace.jsonl `
  --golden analysis\parity\p20_trace_golden.json
# PASS golden=p20.full_playthrough trace_sha256=e5c546ee...

# regenerate the cue table and verify it matches the committed one
python tools\parity\p20_build_av_cue_table.py --check
```

`tools/parity/p20_trace_tool.py` (helper agent-7, merged into this branch with
its 57 unit tests and evidence) enforces the p20 split-1/4 profile on top of
the p14 schema: `source == "port"`, `summary.result == "ok"`, all ten required
screens in `header.screens` and entered by `state` records with `boot` first,
a matching real save -> load `sha256`/`size` pair, and at least one record of
each of `input, event, audio, video, ui, save` (`--no-require-cues` exists for
diagnostics only). `record` can wrap any emitter command to require identical
valid traces across runs.

`tools/parity/import_original_capture.py` + `analysis/parity/
p20_original_goldens.json` + `tools/parity/goldens/originals/{p02,p49}/*.jsonl`
(helper agent-1, merged with 11 tests) transcribe the committed p02/p49
original capture evidence into `source: "original"` goldens. They do not
contain audio records (the original captures have none) and are not a golden
for this port trace; they document what the original evidence does and does
not cover.

## 6. Tests

- `tests/playthrough/test_playthrough.cpp` (`dg_playthrough_tests`):
  `playthrough.compose_full_flow` checks structure, canonical ordering,
  monotonic ticks, all ten screens, save/load digest records, the 14 audio
  cue records and exact per-cue counts, summary counters, non-empty save files
  and determinism (identical trace text/sha256 and save bytes) across two
  runs; `playthrough.option_validation` checks that a missing repo root fails
  with a non-empty error.
- `dg_playthrough_cli` (ctest): runs the binary end-to-end and matches
  `ok=1 records=730 body_records=728 .* final_screen=load`.
- `tests/parity/test_p20_trace_tool.py` (57 tests) and
  `tests/parity/test_import_original_capture.py` (11 tests): helper tooling.

## 7. Limitations

Confirmed limits, stated explicitly so nothing here is read as more than it is:

1. **No original full playthrough capture exists.** The committed original
   evidence (p02/p49 captures, `analysis/rev/captures`) covers boot/title,
   menu, bar_round, search, result, pause/settings with screenshots and inputs,
   but no audio records and no complete save/load digest pair. This trace is a
   port reference trace; parity against original goldens is bounded by that
   evidence and is not claimed here.
2. **No pixels.** The playthrough emits structural `ui` records (mounted
   layouts, bound widget text) from the extracted layouts; it does not render
   frames or capture screenshots. Screenshot parity is owned by p88.
3. **Audio cue projection, not EventScript VM playback.** Only unconditional
   direct `PlaySE`/`PlayBGM` commands of dispatched scripts are emitted, all at
   the script dispatch tick. Conditional cues, `StopBGM`/`StopSE`, movie cue
   projection, voice lines, fade times and intra-script wait timing are not
   simulated. Running the EventScript VM presentation sink end-to-end in this
   host composition remains follow-up work.
4. **Save format.** `save/profile.sav` and `config/settings.sav` use the
   clean-room DGRS schema (`dg::save`). Digests and sizes are real for the
   bytes written by this port, but DGRS is **not** byte-compatible with the
   original UE save files, and the original save format was not recovered in
   this task.
5. **Host-only scope.** The composed flow runs on Windows host; it is not
   wired into the PS4/OpenOrbis app path or executed on console hardware
   (console PENDING). `runtime_app`/`app_scene.cpp` remain separate work.
6. **Original executable not re-executed.** The shipping executable SHA-256 is
   pinned as provenance; no original runtime execution was performed during
   this playthrough run.
7. **Stage gaps between modules.** Transitions between stages are host
   composition boundaries (e.g. title menu selection -> `difficulty_select`,
   GameOver -> search start from lose). They follow the recovered flows but
   are not a continuous EventScript/UMG session as in the original game.

## 8. Next steps

- Run the same trace through the EventScript VM with the presentation sink so
  cue timing (Wait/order) and conditional/stop cues come from execution rather
  than projection.
- Add screenshot records for the ten screens (p88 renderer path) and compare
  against the p02/p49 original goldens via `tools/parity/diff.py`.
- Recover the original save file layout so profile/settings digests can be
  compared with original captures.
- Wire the host composition into the PS4/OpenOrbis app flow and run on console
  CI/hardware; document console evidence separately.
