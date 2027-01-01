# p20 - host full-playthrough flow and deterministic trace

Status: host playthrough **implemented and deterministic** (Windows host build,
MinGW g++ 14.2.0, CMake 3.31.6, Release). Console/PS4 hardware execution of the
composed flow is still **PENDING** (no console evidence in this task) and the
open visual/asset/EventScript gaps are listed in [Limitations](#limitations).

This document describes the `dg_playthrough` host composition:

```
boot -> title -> pause/settings -> title -> menu -> bar_round -> search
     -> result -> save -> load
```

It emits **one** canonical `dg-parity-trace-v1` JSONL trace (`source: "port"`,
scenario `p20.full_playthrough`) built from the recovered port modules and the
real extracted UI layouts/localization. The trace is a reference port trace,
**not an original-game capture** and **not a claim of pixel parity**.

## 1. What is composed

| Stage | Ticks | Recovered module / data | What runs | Trace records |
| --- | --- | --- | --- | --- |
| boot / title / pause / settings | 0-2549 | `dg_boot_harness` (`replay_boot_flow` scenario, `data/config/boot_harness_scenarios.json`), `Boot.umap` order per p48/p02 | notice (`boot_notice`), logo movie (`boot_logo`, asset `T_PRENDER_OP_EN`, 2433 ticks), `title_entered`, Continue -> gameplay boundary, pause push/pop, embedded settings (tab switch, master volume, close), pause resume, return to title. The scripted Quit Game tail after the final `title_entered` is omitted so the playthrough continues Title -> menu. | 108 records, ticks 0-2549 (`state` 11, `event` 42, `input` 39, `ui` 12, `save` 2, `video` 2) |
| menu | 2550-2559 | `dg_ui` `UiFlowRuntime` + `dg::ui::WidgetCatalog::load_repo` (extracted layouts `analysis/ui/layouts`), `analysis/ui/runtime/p18_flow_bindings.json`, `dg_scoring_ui::bind_difficulty_select` | Extracted `WB_DifficultySelect` mounted through scenario `difficulty_select`; recovered difficulty preview bound (27 bindings, no missing paths); Normal card selected and confirmed. | 12 records, ticks 2550-2559 (`state` 1, `event` 1 `difficulty_selected`, `ui` 10) |
| bar_round | 2570-2723 | `dg_gameplay_session` r15 `run_full_round_scenario(seed=20261229)`, `dg_ui` scenario `bar_hud` (`WB_MainGame`, `WB_MainGame_Board`), recovered p86 scoring defaults | `MapEntry From=NewGame` -> 6 turns of the recovered state machine (`Start`, `PlayDrinkToBoard`, `ShuffleDrinksOnBoard`, `SelectTrickCard`, `SelectGlassPlayer`, `SelectGlassBartender`, `SelectedGlassBoth`, `Cheer`, `DrawCard`, `SuggestChangeRules`; `BustBartender` turn 4, `BustPlayer` turns 5-6, `GameOver` + Retry) with 16 distinct EventScripts dispatched (56 `script`/`script_completed` pairs executed through `StoryScriptRunner` over the decoded bundle), recovered scoring hooks (no synthetic coin hook), growth transition and choice dialog, and the projected recovered audio cues (section 2). The r15 scenario hash is `9d50ee33e2d3fa67` (598 entries, 153 ticks, 15 visited states; merged fix12 tree a50 F1/F2 + a13 F3/F4 + a18 F5 + a60 F7: F1/F2 rebuilds the T26/T27 result flow from the recovered Kismet/decoded scripts with corrected MarkFamWon polarity; a13 F3/F4 splits BustPlayer's LP!=0 coin flip into the async Start CoinFlip -> kCoinFlipPressed -> Result/RandomBool + WaitDelay(2.0 s) -> OnFinish chain (+121 ticks, explicit K2_EndAbility@368/@3260/@290, 3x restart_glass); a18 F5 adds the WB_GameOver lifecycle rows; a60 F7 applies the CS_Battle_GameOver ending command effects once); fix12 P03-C wires the recovered `IsFamOverkill`/`GetExcessAlcohol` evaluation into `Cheer` (+6 `overkill` trace rows), so `victory_coin` records `base=800 coins=1600 resolved=true unresolved=` (turn-4 Fam 118/6, excess 112 >= margin 10, alcohol score 120, rule 1 x2) and `add_coin` records `amount=1600 coin=0->1600` from the recovered reward model. | 615 records, ticks 2570-2723 (`state` 58, `event` 541, `audio` 13, `score` 1, `ui` 2) |
| search | 2731-2733 | `dg_search_runtime` r18 `SearchRuntime` over the g03 default catalog, `dg_ui` scenario `search_mode` (`WB_SearchMode` over `WB_MainGame`) | `start_search_from_lose` (2,0,3), `execute_interaction` (ToiletMirror), `collect_soul_at_spot` (WallMirror, `SOULS_SPECIAL_SILVER01`), `resolve_rabbit` (RabbitBarTable, +50 coins), `reduce_search_count`; 8 events, event-log digest `6851bd110e522968`, remaining search count 3, 1 soul acquired. | 13 records, ticks 2731-2733 (`event` 9, `score` 1, `state` 1, `ui` 2) |
| result | 2751-2753 | `dg_ui` scenarios `game_over` + `choice_modal` (`WB_GameOver` + `WB_Choise` over `WB_MainGame`), `dg_scoring_ui::bind_game_over`, g02 growth transition | Growth transition with the same input as the r15 GameOver state (xp 0 -> 0, level 1 -> 1, run alcohol 0, 1 tick, `finished=true`), 37 UI bindings / 4 status rows, choice dialog keys `SYS_05BTN_END_000` (retry) / `SYS_05BTN_TTL_000` (title), `use_money=false`, retry label resolved. | 11 records, ticks 2751-2753 (`state` 1, `event` 2, `score` 2, `ui` 6) |
| save | 2771-2774 | recovered p73 `dg_save` serializers (`src/save`, GVAS UE 5.8 format + INI) | Writes `save_state/GameData.sav` (GVAS `BCS_SaveGame`: level 1, coins 50, 1 soul, 2 unlocked drinks, `en-US`, save data version 3), `save_state/SystemData.sav` (GVAS `BCS_SystemSaveGame`), and `save_state/GameUserSettings.ini` (`[/Script/Bacchus.BCS_GameUserSettings]`, master volume 100) into a fresh per-run directory; digests/sizes are computed from the bytes written by the recovered serializers. | 4 records, ticks 2771-2774 (`state` 1, `save` 3) |
| load | 2791-2795 | recovered p73 `dg_save` loaders | Fresh loaders re-read and parse all three files from disk; decoded values and file digests/sizes match the saved files (`save_load_verified`, `format: "GVAS+INI"`). | 5 records, ticks 2791-2795 (`state` 1, `save` 3, `event` 1) |

Record composition of the full trace (`770` records = header + `768` body +
summary):

| type | count |
| --- | ---: |
| `state` | 74 |
| `event` | 596 |
| `input` | 39 |
| `ui` | 32 |
| `audio` | 13 |
| `save` | 8 |
| `score` | 4 |
| `video` | 2 |

All ten screens required by the p20 profile are entered through `state`
records: `boot, title, menu, bar_round, search, result, pause, settings, save,
load` (the header additionally declares `gameplay` and `video`, both also
entered). Save/load digests (real bytes written and re-read on disk):

| slot | file | bytes | sha256 | save tick | load tick |
| --- | --- | ---: | --- | ---: | ---: |
| `GameData` | `save_state/GameData.sav` (GVAS) | 4623 | `7d65aa3294a208b114342350c57565373368253fcd4cdf74525b248445e5d851` | 2772 | 2792 |
| `SystemData` | `save_state/SystemData.sav` (GVAS) | 1869 | `d007c2b837d04c2766c3f941fe713940939fd2419b59345c7b4044ad15c05071` | 2773 | 2793 |
| `settings` | `save_state/GameUserSettings.ini` (INI) | 464 | `e57b3c0a171a7eb0d530e9ef333ab75c9fa200094ec1001c7ca586db60088f83` | 2774 | 2794 |

The boot harness prefix additionally emits a system-slot load at tick 0 and a
save at tick 2489 (harness boot state); that boot-prefix store does not emit a
file digest. The 8 `save` records are those 2 boot-prefix records plus the 3
save and 3 load records above. `save_load_verified` (tick 2795) reports
`profile_equal=true`, `system_equal=true`, `settings_equal=true`, coins 50,
acquired souls 1, unlocked drinks 2, player level 1, game level 1,
`save_data_version=3`, `culture_name=en-US`, `sound_volume_master=100`.

## 2. Recovered audio cues (`audio` records)

The r15 `run_full_round_scenario` host scenario executes the dispatched
EventScripts through `StoryScriptRunner` over the decoded bundle (and replays
their output events through `EventRouter` for the summary counters), but its
trace `audio` records still use the p13 projection table rather than VM-timed
playback. To emit **real, recovered** cue records without inventing names or
timings, p20 projects the unconditional top-level audio commands of the
EventScripts that the scenario actually dispatches:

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

In the full playthrough 4 of the 16 dispatched scripts have unconditional
direct play cues, producing 13 audio records (4 `play` / BGM, 9 `one_shot`):

| tick | script | audio records (`action cue channel [volume loop]`) |
| ---: | --- | --- |
| 2571 | `CS_EVENT_000_00` | `play bgm/bgm010 bgm [loop]`, `one_shot se/ArtNext se [vol 1, loop false]`, `play bgm/bgm070 bgm [loop]`, `one_shot se/CloseBarDoor se`, `one_shot se/ArtNext se`, `one_shot se/JustLocked se` |
| 2590 | `CS_EVENT_010_00` | `one_shot me/me002 me`, `play bgm/bgm130 bgm [loop]` |
| 2596 | `CS_Battle_Lose` | `one_shot me/me004 me`, `one_shot se/Blackout se` |
| 2722 | `CS_EVENT_020_00` | `one_shot me/me004 me`, `one_shot se/Playerlimit se`, `play bgm/bgm200 bgm [loop]` |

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
  simulated frames, because the trace `audio` records are a dispatch-time
  projection even though script execution itself now runs through
  `StoryScriptRunner`.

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
evidence (r15 trace hash `9d50ee33e2d3fa67`, r18 event-log digest
`6851bd110e522968`, audio cue table sha256 `5c38fa85...`, original shipping
exe sha256 `9c657b78...`; the original executable is not re-executed by this
host run).

Summary `counters` (all values emitted by the run, none hand-written):

```
audio_cue_bgm 4              audio_cue_one_shot 9        audio_cue_records 13
audio_cue_scripts 4          script_dispatches 56        av_cue_table_sha256 5c38fa85...
script_executions 56         script_commands_executed 974 script_faults 0
script_events_dispatched 658 script_events_routed 333    script_events_unrouted 0
body_records 768             records 770                 final_tick 2795
boot_harness_records 108     boot_harness_ticks 2550     menu_bound 27
session_entries 598          session_ticks 153           session_states 15
session_score_records 1      session_trace_hash 9d50ee33e2d3fa67
result_bound 37              result_status_rows 4
search_coins 50              search_events 8             search_log_hash 6851bd110e522968
search_rabbit_coin 50        search_log_hash_low32 240265576
save_profile_bytes 4623      save_settings_bytes 464     save_system_bytes 1869
save_profile_sha256 7d65aa32...  save_settings_sha256 e57b3c0a...  save_system_sha256 d007c2b8...
```

Reference artifact committed with this task (byte-identical to a fresh run):

- `analysis/parity/p20_full_playthrough.trace.jsonl` - 770 records, 106417
  bytes, sha256
  `615a75f6faae2b2e7d7bfc4665e1ccc0679673d75dfb2134f1e911a2c31794b1`.
- `analysis/parity/p20_trace_golden.json` - p20 golden summary produced by
  `tools/parity/p20_trace_tool.py golden` (label `p20.full_playthrough`,
  covered screens, cue counts, save/load pairs, sha256/bytes/records); 2624
  bytes, sha256
  `9fc635d4c39e29a8f366fd2606e808da7bdf4d4c9c3386e6060287b86839e959`.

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
produce byte-identical traces and save files:

| run | sha256 | bytes | records | final tick | final screen |
| --- | --- | ---: | ---: | ---: | --- |
| `run1` | `615a75f6faae2b2e7d7bfc4665e1ccc0679673d75dfb2134f1e911a2c31794b1` | 106417 | 770 | 2795 | `load` |
| `run2` | `615a75f6faae2b2e7d7bfc4665e1ccc0679673d75dfb2134f1e911a2c31794b1` | 106417 | 770 | 2795 | `load` |

Validation commands and expected output:

```powershell
python tools\parity\run_parity.py validate --trace analysis\parity\p20_full_playthrough.trace.jsonl
# VALID ... records=770 source=port scenario=p20.full_playthrough screens=boot,title,menu,bar_round,gameplay,search,result,save,load,settings,pause,video sha256=615a75f6...

python tools\parity\p20_trace_tool.py validate --trace analysis\parity\p20_full_playthrough.trace.jsonl
# PASS ... sha256=615a75f6... bytes=106417 records=770 covered=boot,title,menu,bar_round,search,result,pause,settings,save,load

python tools\parity\p20_trace_tool.py determinism `
  --trace out\run1\trace.jsonl --trace out\run2\trace.jsonl
# identical=true all_valid=true

python tools\parity\p20_trace_tool.py check-golden `
  --trace analysis\parity\p20_full_playthrough.trace.jsonl `
  --golden analysis\parity\p20_trace_golden.json
# PASS golden=p20.full_playthrough trace_sha256=615a75f6...

# regenerate the cue table and verify it matches the committed one
python tools\parity\p20_build_av_cue_table.py --check
# OK ... sha256=5c38fa85... bytes=25213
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

Helper acceptance/integration audits are rerun against this branch:

- `tools/parity/p20_agent9_host_integration_check.py` (helper agent-9; updated
  for the recovered p73 save layout; rerun by helper agent-56 on the merged
  fix12 tree): all 10 checks PASS (`failed=[] skipped=[] gaps=[]`) on two fresh
  runs (audio/video/UI provenance, boot prefix, determinism, linkage, p14
  schema, p20 profile, p20 trace tool, save/load), trace sha256
  `615a75f6faae2b2e7d7bfc4665e1ccc0679673d75dfb2134f1e911a2c31794b1`, 770
  records; evidence refreshed in
  `analysis/parity/p20_agent9_host_integration.json`.
- `tools/parity/p20_agent31_acceptance.py run` with the `dg_playthrough.exe`
  runner (rerun by helper agent-56): PASS on 2 fresh runs
  (`runs_completed`, `determinism`, `acceptance_all_runs` all ok; identical
  trace sha256 `615a75f6...`, 106417 bytes, 770 records); evidence refreshed
  in `analysis/parity/p20_agent31_full_run_acceptance.json`.
- `tools/qa/p20_agent35_acceptance_audit.py` (helper agent-35; updated for
  `dg_save` linkage and p73 GVAS/INI files and the merged p86 scoring slice;
  rerun by helper agent-56 on the merged trace): verdict PASS, self-test PASS,
  deliverables/recovered/trace/schema hard checks PASS (13 audio cues,
  bar_round/result/save tick checks, save/load digest pairs at ticks
  2772/2792, 4 status rows, 37 bindings). The tool reports 8 gaps; two of its
  hard-coded gap messages are stale on the merged tree
  (`eventscript_vm_not_linked`: `dg_playthrough` now executes the 56 session
  scripts through `StoryScriptRunner` over `story_bundle.json`, 974 commands,
  0 faults, and routes their output events; `hand_authored_stage_transitions`
  "fixed tick bases": post-title bases are now derived from the bar_round end
  tick at 2731/2751/2771/2791). The still-real gaps are the section 7 items
  (no post-title `input` records, growth-transition result inputs mirrored
  from r15, dispatch-time audio cue projection scope, save payload not
  byte-compatible with a live original capture, original golden gate status,
  docs keyword check); evidence refreshed in
  `analysis/parity/p20_agent35_acceptance_audit.json`.
- `tools/parity/p20_agent47_scoring_flow_audit.py` (helper agent-47; merged
  fix12 pins refreshed by helper agent-56: 598 entries / 153 ticks /
  `9d50ee33e2d3fa67` / seed12345 598 / `0eda12d270a1dbc5` / `base=800
  coins=1600` / `amount=1600 coin=0->1600`): `python -X utf8
  tools/parity/p20_agent47_scoring_flow_audit.py --trace
  analysis/parity/p20_full_playthrough.trace.jsonl` -> 79/79 checks PASS on
  the merged trace with default pins; unit tests
  `test_p20_agent47_scoring_flow_audit` 9/9 PASS.
- `tools/parity/p20_agent21_reference_flow/run_reference_flow.py` (helper
  agent-21; standalone driver lib list extended by helper agent-56 with
  `libdg_story.a`, `libdg_event_runtime.a`, `libdg_gameplay_rules.a` for the
  merged `main_game_session` link): oracle 63/63 checks PASS, 2 runs
  deterministic, 818 records / 146449 bytes, trace sha256
  `85a3558603ca33970f120a69c5c7a31abe9deab9c11a99d8ecfbe6e88cd6ac94`,
  bar_round 598 entries / 153 ticks / `9d50ee33e2d3fa67`; evidence refreshed
  in `analysis/parity/p20_agent21_reference_flow_evidence.json`; unit tests
  `test_p20_agent21_reference_flow` 16/16 PASS.

## 6. Tests

- `tests/playthrough/test_playthrough.cpp` (`dg_playthrough_tests`):
  `playthrough.compose_full_flow` checks structure, canonical ordering,
  monotonic ticks, all ten screens, save/load digest records, the 13 audio
  cue records and exact per-cue counts, summary counters, non-empty GVAS/INI
  save files on disk and determinism (identical trace text/sha256 and save
  bytes) across two runs; `playthrough.option_validation` checks that a
  missing repo root fails with a non-empty error.
- `dg_playthrough_cli` (ctest): runs the binary end-to-end and matches
  `ok=1 records=770 body_records=768 .* final_screen=load`.
- `tests/parity/test_p20*.py` (150 tests, 1 skipped): helper tooling
  (trace tool, import capture, agent-9 host integration, agent-21 reference
  flow, agent-31 acceptance, agent-47 scoring flow, etc.).
- Full host matrix on the merged fix12 tree: `ctest --test-dir build-fix12
  -j 8 --output-on-failure` = **201/201 passed**.

## 7. Limitations

Confirmed limits, stated explicitly so nothing here is read as more than it is:

1. **No original full playthrough capture exists.** The committed original
   evidence (p02/p49 captures, `analysis/rev/captures`) covers boot/title,
   menu, bar_round, search, result, pause/settings with screenshots and inputs,
   but no audio records and no complete save/load digest pair. This trace is a
   port reference trace (**not a capture**, not an original-game capture);
   parity against original goldens is bounded by that evidence and is not
   claimed here. The p14 original-golden gate remains reference-only
   (`gate=false`).
2. **No pixels.** The playthrough emits structural `ui` records (mounted
   layouts, bound widget text) from the extracted layouts; it does not render
   frames or capture screenshots. Screenshot parity is owned by p88.
3. **EventScript VM linked for script execution; audio trace records remain a
   dispatch-time projection.** `dg_playthrough_core` links
   `dg_gameplay_session` -> `dg_story`/`dg_event_runtime` (the recovered
   EventScript VM): the full round now executes the 56 dispatched session
   scripts through `StoryScriptRunner` over `analysis/gameplay/story_bundle.json`
   (974 commands, 0 faults) and replays their output events through
   `EventRouter` (`script_events_routed=333`, `unrouted=0`, exported as
   summary counters). The trace `audio` records are still the p13 projection:
   only unconditional direct `PlaySE`/`PlayBGM` commands of dispatched scripts
   are emitted, all at the script dispatch tick. Conditional cues,
   `StopBGM`/`StopSE`, movie cue projection, voice lines, fade times and
   intra-script wait timing are **not modelled** in those `audio` records.
4. **Stage boundaries and inputs are composed by host code, not one
   continuous state machine.** Transitions between stages after the boot
   harness prefix use composition tick bases (`2550` title -> menu, `2570`
   menu -> bar_round; search/result/save/load are derived from the bar_round
   end tick with the original +8/+20/+20/+20 gaps, landing at `2731`, `2751`,
   `2771`, `2791` for the 153-tick merged session instead of the old fixed
   `2610`/`2630`/`2650`/`2670`). All 39 `input` records
   are inside the boot_harness prefix (tick < 2550); the post-title stages are
   scripted module calls without input records. The result growth transition
   mirrors the r15 GameOver inputs (xp 0, level 1) rather than an independent
   result-screen state transition. These are known host composition gaps, not
   simulated original session continuity.
5. **Save format recovered from p73, payload not a live original capture.**
   The earlier clean-room DGRS save format (`save/profile.sav`,
   `config/settings.sav`) is no longer used; the stage now writes the recovered
   p73 GVAS/INI files (`GameData.sav`, `SystemData.sav`,
   `GameUserSettings.ini`) with the recovered serializers and re-reads them
   with the recovered loaders. The payload values come from the host r15/r18
   scenario (`LastSavedTime` pinned to 0), so byte-identity with a save written
   by the running original game is not claimed and was not captured.
6. **Host-only scope.** The composed flow runs on Windows host; it is not
   wired into the PS4/OpenOrbis app path or executed on console hardware
   (console PENDING). `runtime_app`/`app_scene.cpp` remain separate work.
7. **Original executable not re-executed.** The shipping executable SHA-256 is
   pinned as provenance; no original runtime execution was performed during
   this playthrough run.

## 8. Next steps

- Link the recovered EventScript VM (`dg_event_runtime`/`dg_story`) and its
  presentation sink so script dispatch, cue timing (Wait/order), conditional
  and stop cues, and session state transitions come from VM execution rather
  than projection/composition tick bases (removes the main blocker above).
- Add input records and continuous flow transitions across menu/bar_round/
  search/result if the recovered UI/session drivers expose them without host
  tick-base padding.
- Add screenshot records for the ten screens (p88 renderer path) and compare
  against the p02/p49 original goldens via `tools/parity/diff.py`.
- Capture a live original-game save pair to compare against the recovered
  p73 GVAS/INI bytes and payload values.
- Wire the host composition into the PS4/OpenOrbis app flow and run on console
  CI/hardware; document console evidence separately.
