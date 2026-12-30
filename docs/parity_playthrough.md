# p20 - host full-playthrough flow and deterministic trace

Status: host playthrough **implemented and deterministic** (Windows host build,
MinGW g++ 14.2.0, CMake 3.31.6, Ninja, Release; Python 3.12.10). The owner WIP
was merged with `origin/agent-5/p86` (recovered scoring/result paths) on helper
branch `agent-22/help-p20`; the reference trace below is the post-p86 merged
trace. Console/PS4 hardware execution of the composed flow is still **PENDING**
(no console evidence in this task) and the open visual/asset gaps are listed in
[Limitations](#limitations).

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
| menu | 2550-2559 | `dg_ui` `UiFlowRuntime` + `dg::ui::WidgetCatalog::load_repo` (extracted layouts `analysis/ui/layouts`), `analysis/ui/runtime/p18_flow_bindings.json`, `dg_scoring_ui::bind_difficulty_select` | Extracted `WB_DifficultySelect` mounted through scenario `difficulty_select`; recovered difficulty preview bound (27 bindings, no missing paths); Normal card selected and confirmed. | 12 records, ticks 2550-2559 (`state` 1, `event` 1 `difficulty_selected`, `ui` 10) |
| bar_round | 2570-2602 | `dg_gameplay_session` r15 `run_full_round_scenario(seed=20261229)`, `dg_ui` scenario `bar_hud` (`WB_MainGame`, `WB_MainGame_Board`) | `MapEntry From=NewGame` -> 6 turns of the recovered state machine (`Start`, `PlayDrinkToBoard`, `ShuffleDrinksOnBoard`, `SelectTrickCard`, `SelectGlassPlayer`, `SelectGlassBartender`, `SelectedGlassBoth`, `Cheer`, `DrawCard`, `SuggestChangeRules`; `BustBartender` turn 4, `BustPlayer` turns 5-6, `GameOver` + Retry) with 17 distinct EventScripts dispatched (57 `script`/`script_completed` pairs), p86 recovered scoring/result paths (recovered p07 U08 `CalcVictoryCoinReward` default, no synthetic coin hook; scenario inputs carry zero battle alcohol/overkill so `victory_coin` records `base=0 coins=0 resolved=true`, one score record delta 0), growth transition and choice dialog, and the projected recovered audio cues (section 2). The merged session trace is 559 entries / 32 ticks, FNV hash `f142f4eacaa64e57`. | 577 records, ticks 2570-2602 (`event` 502, `state` 58, `audio` 14, `score` 1, `ui` 2) |
| search | 2610-2612 | `dg_search_runtime` r18 `SearchRuntime` over the g03 default catalog, `dg_ui` scenario `search_mode` (`WB_SearchMode` over `WB_MainGame`) | `start_search_from_lose` (2,0,3), `execute_interaction` (ToiletMirror), `collect_soul_at_spot` (WallMirror, `SOULS_SPECIAL_SILVER01`), `resolve_rabbit` (RabbitBarTable, +50 coins), `reduce_search_count`; event-log digest `6851bd110e522968`. | 13 records, ticks 2610-2612 (`event` 9, `score` 1, `state` 1, `ui` 2) |
| result | 2630-2632 | `dg_ui` scenarios `game_over` + `choice_modal` (`WB_GameOver` + `WB_Choise` over `WB_MainGame`), `dg_scoring_ui::bind_game_over`, g02 growth transition | Growth transition with the same input as the r15 GameOver state (xp 0 -> 0, level 1 -> 1, run alcohol 0, 1 tick, `finished=true`), 37 UI bindings / 4 status rows (p86 removed the synthetic victory-coin hook so the old 6-row/47-binding pin no longer applies), choice dialog keys `SYS_05BTN_END_000` (retry) / `SYS_05BTN_TTL_000` (title), `use_money=false`, retry label resolved. | 11 records, ticks 2630-2632 (`state` 1, `event` 2, `score` 2, `ui` 6) |
| save | 2650-2653 | recovered p73 `dg::save` GVAS/INI serializers (`dg/save/bcs_save.hpp`, `bcs_settings_ini.hpp`, `bcs_paths.hpp`) | Writes `GameData.sav` (GVAS `/Script/Bacchus.BCS_SaveGame`), `SystemData.sav` (GVAS `/Script/Bacchus.BCS_SystemSaveGame`) and `GameUserSettings.ini` (`[/Script/Bacchus.BCS_GameUserSettings]`) to a fresh per-run `save_state` directory. Profile fields map from the r18 `SearchRuntime` profile (levels 1, coins 50, 1 acquired soul, 2 unlocked drinks, search state); difficulty is the menu-selected Normal; `last_saved_time=0` for determinism; system `culture_name=en-US`; default `BcsGameUserSettings` (`SoundVolumeMaster=100`). Digests/sizes are computed from the bytes actually written to disk. | 4 records, ticks 2650-2653 (`state` 1, `save` 3) |
| load | 2670-2674 | same p73 `dg::save` loaders | Reads the three files back from disk, parses them with the recovered GVAS/INI loaders, rejects unknown properties/keys, compares decoded values against the saved state, and re-hashes the on-disk bytes; emits `save_load_verified` (format `GVAS+INI`, decoded coins/levels/souls/culture/master volume). | 5 records, ticks 2670-2674 (`state` 1, `save` 3, `event` 1) |

Record composition of the full trace (`732` records = header + `730` body +
summary):

| type | count |
| --- | ---: |
| `event` | 557 |
| `state` | 74 |
| `input` | 39 |
| `ui` | 32 |
| `audio` | 14 |
| `save` | 8 |
| `score` | 4 |
| `video` | 2 |
| `header` | 1 |
| `summary` | 1 |

All ten screens required by the p20 profile are entered through `state`
records: `boot, title, menu, bar_round, search, result, pause, settings, save,
load` (the header additionally declares `gameplay` and `video`, both also
entered). Save/load digests (real bytes written and re-read on disk):

| slot | bytes | sha256 | save tick | load tick |
| --- | ---: | --- | ---: | ---: |
| `GameData` (`GameData.sav`) | 5752 | `7a3a1ba2acc03c40b250a6670efb455377340b18541ae2462eab9732247961e7` | 2651 | 2671 |
| `SystemData` (`SystemData.sav`) | 1869 | `d007c2b837d04c2766c3f941fe713940939fd2419b59345c7b4044ad15c05071` | 2652 | 2672 |
| `settings` (`GameUserSettings.ini`) | 464 | `e57b3c0a171a7eb0d530e9ef333ab75c9fa200094ec1001c7ca586db60088f83` | 2653 | 2673 |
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
evidence (r15 session trace hash `f142f4eacaa64e57` / 559 entries after the
p86 merge, r18 event-log digest `6851bd110e522968`, p73 recovered GVAS/INI
save format, audio cue table sha256, original shipping exe sha256).

Summary `counters` (all values emitted by the run, none hand-written):

```
audio_cue_bgm 5              audio_cue_one_shot 9        audio_cue_records 14
audio_cue_scripts 5          script_dispatches 57        av_cue_table_sha256 5c38fa85...
body_records 730             records 732                 final_tick 2674
boot_harness_records 108     boot_harness_ticks 2550     menu_bound 27
session_entries 559          session_ticks 32            session_states 15
session_score_records 1      session_trace_hash f142f4eacaa64e57
result_bound 37              result_status_rows 4
search_coins 50              search_events 8             search_log_hash 6851bd110e522968
search_rabbit_coin 50        search_log_hash_low32 240265576
save_profile_bytes 5752      save_profile_sha256 7a3a1ba2...
save_system_bytes 1869       save_system_sha256 d007c2b8...
save_settings_bytes 464      save_settings_sha256 e57b3c0a...
```

The trace summary record carries all 30 counters (24 numeric + the 6 string
digests shown above). The standalone `--summary` JSON currently emits the 24
numeric counters and omits the 6 string digest counters (tracked as a minor
owner follow-up; all digests are in the trace and recomputable from the files).

Reference artifact committed with this task (byte-identical to a fresh run):

- `analysis/parity/p20_full_playthrough.trace.jsonl` - 732 records (header +
  730 body + summary), 99,102 bytes, sha256
  `8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8`.
- `analysis/parity/p20_trace_golden.json` - p20 golden summary produced by
  `tools/parity/p20_trace_tool.py golden` (label `p20.full_playthrough`,
  covered screens, cue counts, save/load pairs, sha256/bytes/records).

## 4. Building and running

```powershell
# from the repository root
cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release `
  -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe -DDG_BUILD_TESTS=ON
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
| `run1` | `8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8` | 99102 | 732 | 2674 | `load` |
| `run2` | `8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8` | 99102 | 732 | 2674 | `load` |

Validation commands and observed output:

```powershell
python tools\parity\run_parity.py validate --trace analysis\parity\p20_full_playthrough.trace.jsonl
# VALID trace=... records=732 source=port scenario=p20.full_playthrough screens=boot,title,menu,bar_round,gameplay,search,result,save,load,settings,pause,video sha256=8b579471...

python tools\parity\p20_trace_tool.py validate --trace analysis\parity\p20_full_playthrough.trace.jsonl
# PASS ... sha256=8b579471... bytes=99102 records=732 source=port scenario=p20.full_playthrough covered=boot,title,menu,bar_round,search,result,pause,settings,save,load

python tools\parity\p20_trace_tool.py determinism `
  --trace out\run1\trace.jsonl --trace out\run2\trace.jsonl
# PASS determinism runs=2 identical=true sha256=8b579471... bytes=99102 records=732

python tools\parity\p20_trace_tool.py check-golden `
  --trace analysis\parity\p20_full_playthrough.trace.jsonl `
  --golden analysis\parity\p20_trace_golden.json
# PASS golden=... trace_sha256=8b579471... bytes=99102 records=732

# regenerate the cue table and verify it matches the committed one
python tools\parity\p20_build_av_cue_table.py --check
# OK ... p20_av_cue_table.json sha256=5c38fa85... bytes=25213
```

`tools/parity/p20_trace_tool.py` (helper agent-7, merged into this branch with
its unit tests and evidence) enforces the p20 split-1/4 profile on top of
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
not cover. Per the owner instruction the p14 manifest is left untouched: on the
untouched 6-entry synthetic manifest `run_parity.py gate --require-original`
still reports `original_loaded=0` (FAIL); applying the three printed
`add-golden --no-gate` commands on a temporary copy gives 3 reference-only
original entries and `PARITY GATE PASS`.

Scoring/result conformance on the merged trace (helper agent-47 audit,
`tools/parity/p20_agent47_scoring_flow_audit.py`): **78/79 checks pass**. The
single failing check is the audit's hard-coded pre-merge p86 session hash
`9b591e95711a7b4e`; the merged p20+p86 session has 559 entries (p15/p16 state
machine + p86 scoring) and hash `f142f4eacaa64e57`, which is the refreshed
golden asserted by `test_main_game_session_scenario.cpp`. All scoring checks
pass: `victory_coin` `base=0 coins=0 resolved=true unresolved=`,
`add_coin amount=0 coin=0->0`, score `coins` delta 0, `result_status_rows=4`,
`result_bound=37`, growth transition status rows 4.

## 6. Tests

- `tests/playthrough/test_playthrough.cpp` (`dg_playthrough_tests`):
  `playthrough.compose_full_flow` checks structure, canonical ordering,
  monotonic ticks, all ten screens, save/load digest records (real p73
  GVAS/INI files), the 14 audio cue records and exact per-cue counts, summary
  counters (post-p86: `session_entries=559`, `session_trace_hash=f142f4eacaa64e57`,
  `result_bound=37`, `result_status_rows=4`), victory-coin/scoring and
  growth-transition records (`base=0 coins=0 resolved=true`, delta 0, status
  rows 4), non-empty save files and determinism across two runs;
  `playthrough.option_validation` checks that a missing repo root fails with
  a non-empty error. Observed: **2/2 tests, 0 failed**.
- `dg_playthrough_cli` (ctest): runs the binary end-to-end and matches
  `ok=1 records=732 body_records=730 .* final_screen=load`.
  **Ctest counts placeholder.**
- Merged p86/gameplay/scoring targets: `dg_gameplay_session_tests` **29/29**,
  `dg_scoring_tests` **17/17**, `dg_scoring_recovered_tests` **414/414 vectors
  + 19/19 NaN checks**, `dg_scoring_ui_tests` **11/11**,
  `dg_scoring_ui_p16_agent29_tests` **10/10**,
  `dg_p16_agent47_scoring_facade_tests` **8/8**; refreshed pins: session trace
  hash `f142f4eacaa64e57` / seed 12345 `9e84f08d4bc2958c`, scoring_ui game-over
  level-up render hash `0xC866C7E61C84218F` (semantic text/visibility checks
  unchanged; the p86 pin `0xD5309DC9D32046AB` predates the newer p20-base ui
  runtime template-child naming/deferred recompute).
- Python parity tests for the p20 tooling:
  `python -m unittest tests.parity.test_p20_trace_tool
  tests.parity.test_p20_agent21_reference_flow
  tests.parity.test_import_original_capture` -> **68 tests OK (skipped=1)**;
  `import_original_capture.py check` PASS; `p20_build_av_cue_table.py --check`
  OK.

## 7. Limitations

Confirmed limits, stated explicitly so nothing here is read as more than it is:

1. **No original full playthrough capture exists.** The committed original
   evidence (p02/p49 captures, `analysis/rev/captures`) covers boot/title,
   menu, bar_round, search, result, pause/settings with screenshots and inputs,
   but no audio records and no complete save/load digest pair. Original goldens
   are reference-only (`gate=false`); no port trace is diff-gated against an
   original golden. This trace is a port reference trace, not an original-game
   capture and not a capture of the shipping runtime; parity against original
   goldens is bounded by that evidence and is not claimed here.
2. **No pixels.** The playthrough emits structural `ui` records (mounted
   layouts, bound widget text) from the extracted layouts; it does not render
   frames or capture screenshots. Screenshot parity is owned by p88.
3. **EventScript VM is not linked (known blocker).** The recovered event script
   VM `dg_playthrough_core`
   composes the r15 gameplay session scenario + `dg_search_runtime` +
   `dg_ui`/`dg_scoring_ui` + `dg::save`; it does not link `dg_event_runtime` /
   `dg_story`, so script execution is not modelled (not modeled) here and
   scripts are dispatched by name in the r15 scenario rather than executed by
   the real EventScript VM. Audio is a projection of unconditional direct
   `PlaySE`/`PlayBGM` commands of dispatched scripts (all at the script dispatch
   tick; conditional cues, `StopBGM`/`StopSE`, movie cue projection, voice
   lines, fade times and intra-script wait timing are not simulated).
4. **Save format.** Save/load uses the recovered p73 `dg::save` GVAS/INI
   serializers (`GameData.sav` `/Script/Bacchus.BCS_SaveGame`, `SystemData.sav`
   `/Script/Bacchus.BCS_SystemSaveGame`, `GameUserSettings.ini`
   `[/Script/Bacchus.BCS_GameUserSettings]`), not the clean-room DGRS store.
   Digests/sizes are from the bytes written on disk and re-read; the loaders
   reject unknown properties/keys and decoded values compare equal. Caveats:
   profile values are mapped from the r18 `SearchRuntime` profile plus
   fixed/default fields (`difficulty=Normal`, `last_saved_time=0`,
   `culture_name=en-US`, default `BcsGameUserSettings`); `bFound = !bFaceDown`
   is the documented name-mismatch hypothesis for rabbit assignments. No
   original save file was compared; without such a capture the generated bytes
   must be treated as not byte-compatible with the original game's save files
   until proven otherwise, and byte-level parity remains unverified.
5. **Host-only scope.** The composed flow runs on Windows host; it is not
   wired into the PS4/OpenOrbis app path or executed on console hardware
   (console PENDING). `runtime_app`/`app_scene.cpp` remain separate work.
6. **Original executable not re-executed.** The shipping executable SHA-256 is
   pinned as provenance; no original runtime execution was performed during
   this playthrough run.
7. **Stage gaps between modules.** Transitions between stages are host
   composition boundaries: after the boot harness prefix, menu / bar_round /
   search / result / save / load are independent recovered-module invocations
   joined by hand-authored `state replace` records at fixed tick bases (2550,
   2570, 2610, 2630, 2650, 2670), not one continuous event-driven session. All
   39 `input` records belong to the boot-harness prefix; post-title stages have
   no input records. The result growth transition mirrors the r15 GameOver
   inputs (xp 0, level 1, run alcohol 0) so it binds 4 status rows and grants 0
   XP; it is not an interactive level-up. They follow the recovered flows but
   are not a continuous EventScript/UMG session as in the original game.

## 8. Next steps

- Link the recovered EventScript VM (`dg_event_runtime`/`dg_story`) with the
  presentation sink and drive the composed flow through real script execution
  so cue timing (Wait/order), conditional/stop cues and stage transitions come
  from execution rather than projection/host composition boundaries.
- Make post-title stages input-driven (menu/bar/search/result/save/load) and
  wire the host composition into the PS4/OpenOrbis app flow; run on console
  CI/hardware and document console evidence separately.
- Add screenshot records for the ten screens (p88 renderer path) and compare
  against the p02/p49 original goldens via `tools/parity/diff.py`.
- Diff the recovered p73 GVAS/INI save output against an original save capture
  so byte/field parity (not only loader roundtrip) is evidenced.
- Owner should merge this helper branch (p86 merge + refreshed golden pins +
  post-p86 trace/golden/docs + strengthened playthrough test) and write the
  task report `reports/tasks/p20.md` (still absent).
