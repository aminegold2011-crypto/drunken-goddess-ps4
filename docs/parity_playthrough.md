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
| bar_round | 2570-2602 | `dg_gameplay_session` r15 `run_full_round_scenario(seed=20261229)`, `dg_ui` scenario `bar_hud` (`WB_MainGame`, `WB_MainGame_Board`), recovered p86 scoring defaults | `MapEntry From=NewGame` -> 6 turns of the recovered state machine (`Start`, `PlayDrinkToBoard`, `ShuffleDrinksOnBoard`, `SelectTrickCard`, `SelectGlassPlayer`, `SelectGlassBartender`, `SelectedGlassBoth`, `Cheer`, `DrawCard`, `SuggestChangeRules`; `BustBartender` turn 4, `BustPlayer` turns 5-6, `GameOver` + Retry) with 17 distinct EventScripts dispatched (57 `script`/`script_completed` pairs) and executed by `StoryScriptRunner` over the decoded `analysis/gameplay/story_bundle.json` (57 executions, `script_commands_executed=1096`, `script_faults=0`; fix12 F8 + W1 a51 overkill condition bridge), recovered scoring hooks (no synthetic coin hook), growth transition and choice dialog, and the projected recovered audio cues (section 2). The r15 scenario hash is `aa251774ca587d40` (568 entries, 32 ticks, 15 visited states; merged version e2019bb3 + a22 bfffe9f8: a16 `CS_Battle_Lose` args/coin-flip +2 rows and fix12 P03-C +6 `overkill` rows over the 560-entry p95 golden); fix12 P03-C wires the recovered `IsFamOverkill`/`GetExcessAlcohol` evaluation into `Cheer` (+6 `overkill` trace rows), so `victory_coin` records `base=800 coins=1600 resolved=true unresolved=` (turn-4 Fam 118/6, excess 112 >= margin 10, alcohol score 120, rule 1 x2) and `add_coin` records `amount=1600 coin=0->1600` from the recovered reward model. | 586 records, ticks 2570-2602 (`event` 511, `state` 58, `audio` 14, `score` 1, `ui` 2) |
| search | 2610-2612 | `dg_search_runtime` r18 `SearchRuntime` over the g03 default catalog, `dg_ui` scenario `search_mode` (`WB_SearchMode` over `WB_MainGame`) | `start_search_from_lose` (2,0,3), `execute_interaction` (ToiletMirror), `collect_soul_at_spot` (WallMirror, `SOULS_SPECIAL_SILVER01`), `resolve_rabbit` (RabbitBarTable, +50 coins), `reduce_search_count`; 8 events, event-log digest `6851bd110e522968`, remaining search count 3, 1 soul acquired. | 13 records, ticks 2610-2612 (`event` 9, `score` 1, `state` 1, `ui` 2) |
| result | 2630-2632 | `dg_ui` scenarios `game_over` + `choice_modal` (`WB_GameOver` + `WB_Choise` over `WB_MainGame`), `dg_scoring_ui::bind_game_over`, g02 growth transition | Growth transition with the same input as the r15 GameOver state (xp 0 -> 0, level 1 -> 1, run alcohol 0, 1 tick, `finished=true`), 37 UI bindings / 4 status rows, choice dialog keys `SYS_05BTN_END_000` (retry) / `SYS_05BTN_TTL_000` (title), `use_money=false`, retry label resolved. | 11 records, ticks 2630-2632 (`state` 1, `event` 2, `score` 2, `ui` 6) |
| save | 2650-2653 | recovered p73 `dg_save` serializers (`src/save`, GVAS UE 5.8 format + INI) | Writes `save_state/GameData.sav` (GVAS `BCS_SaveGame`: level 1, coins 50, 1 soul, 2 unlocked drinks, `en-US`, save data version 3), `save_state/SystemData.sav` (GVAS `BCS_SystemSaveGame`), and `save_state/GameUserSettings.ini` (`[/Script/Bacchus.BCS_GameUserSettings]`, master volume 100) into a fresh per-run directory; digests/sizes are computed from the bytes written by the recovered serializers. | 4 records, ticks 2650-2653 (`state` 1, `save` 3) |
| load | 2670-2674 | recovered p73 `dg_save` loaders | Fresh loaders re-read and parse all three files from disk; decoded values and file digests/sizes match the saved files (`save_load_verified`, `format: "GVAS+INI"`). | 5 records, ticks 2670-2674 (`state` 1, `save` 3, `event` 1) |

Record composition of the full trace (`741` records = header + `739` body +
summary):

| type | count |
| --- | ---: |
| `state` | 74 |
| `event` | 566 |
| `input` | 39 |
| `ui` | 32 |
| `audio` | 14 |
| `save` | 8 |
| `score` | 4 |
| `video` | 2 |

All ten screens required by the p20 profile are entered through `state`
records: `boot, title, menu, bar_round, search, result, pause, settings, save,
load` (the header additionally declares `gameplay` and `video`, both also
entered). Save/load digests (real bytes written and re-read on disk):

| slot | file | bytes | sha256 | save tick | load tick |
| --- | --- | ---: | --- | ---: | ---: |
| `GameData` | `save_state/GameData.sav` (GVAS) | 4623 | `7d65aa3294a208b114342350c57565373368253fcd4cdf74525b248445e5d851` | 2651 | 2671 |
| `SystemData` | `save_state/SystemData.sav` (GVAS) | 1869 | `d007c2b837d04c2766c3f941fe713940939fd2419b59345c7b4044ad15c05071` | 2652 | 2672 |
| `settings` | `save_state/GameUserSettings.ini` (INI) | 464 | `e57b3c0a171a7eb0d530e9ef333ab75c9fa200094ec1001c7ca586db60088f83` | 2653 | 2673 |

The boot harness prefix additionally emits a system-slot load at tick 0 and a
save at tick 2489 (harness boot state); that boot-prefix store does not emit a
file digest. The 8 `save` records are those 2 boot-prefix records plus the 3
save and 3 load records above. `save_load_verified` (tick 2674) reports
`profile_equal=true`, `system_equal=true`, `settings_equal=true`, coins 50,
acquired souls 1, unlocked drinks 2, player level 1, game level 1,
`save_data_version=3`, `culture_name=en-US`, `sound_volume_master=100`.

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
evidence (r15 trace hash `aa251774ca587d40`, r18 event-log digest
`6851bd110e522968`, audio cue table sha256 `5c38fa85...`, original shipping
exe sha256 `9c657b78...`; the original executable is not re-executed by this
host run).

Summary `counters` (all values emitted by the run, none hand-written):

```
audio_cue_bgm 5              audio_cue_one_shot 9        audio_cue_records 14
audio_cue_scripts 5          script_dispatches 57        av_cue_table_sha256 5c38fa85...
script_commands_executed 1096                            script_executions 57
script_faults 0
body_records 739             records 741                 final_tick 2674
boot_harness_records 108     boot_harness_ticks 2550     menu_bound 27
session_entries 568          session_ticks 32            session_states 15
session_score_records 1      session_trace_hash aa251774ca587d40
result_bound 37              result_status_rows 4
search_coins 50              search_events 8             search_log_hash 6851bd110e522968
search_rabbit_coin 50        search_log_hash_low32 240265576
save_profile_bytes 4623      save_settings_bytes 464     save_system_bytes 1869
save_profile_sha256 7d65aa32...  save_settings_sha256 e57b3c0a...  save_system_sha256 d007c2b8...
```

Reference artifact committed with this task (byte-identical to a fresh run):

- `analysis/parity/p20_full_playthrough.trace.jsonl` - 741 records, 100664
  bytes, sha256
  `9d15b82d030832d4ba357bfe8dbc86c6e16eda2af33df0ca08dc354fb93354e8`
  (with the fix12 W1 decoded-StoryScriptRunner bridge: `script_dispatches=57`,
  `script_commands_executed=1096`, `script_faults=0`; the same 741 records,
  only the replay-state hashes inside the session evidence shift).
- `analysis/parity/p20_trace_golden.json` - p20 golden summary produced by
  `tools/parity/p20_trace_tool.py golden` (label `p20.full_playthrough`,
  covered screens, cue counts, save/load pairs, sha256/bytes/records); 2596
  bytes, sha256
  `f7048b52ff0453433965d9b825bf70c66474dbe28d501d1fa60f096ea5f97676`.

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
`--help`. Exit codes: `0` ok, `1` run/write failure, `2` usage error. `--seed`
accepts only a non-negative decimal integer; missing values, negative numbers,
trailing garbage (`12x`) and out-of-range values exit `2` instead of being
silently coerced (fix12 P93-12; `dg_gameplay_session_trace --seed` uses the same
strict parser). The trace text contains no host paths; the save directory is
removed before the run by default so no stale state influences digests
(`--no-reset-save` preserves an existing save dir, verified byte-identical to a
default run).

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
| `run1` | `9d15b82d030832d4ba357bfe8dbc86c6e16eda2af33df0ca08dc354fb93354e8` | 100664 | 741 | 2674 | `load` |
| `run2` | `9d15b82d030832d4ba357bfe8dbc86c6e16eda2af33df0ca08dc354fb93354e8` | 100664 | 741 | 2674 | `load` |

Validation commands and expected output:

```powershell
python tools\parity\run_parity.py validate --trace analysis\parity\p20_full_playthrough.trace.jsonl
# VALID ... records=741 source=port scenario=p20.full_playthrough screens=boot,title,menu,bar_round,gameplay,search,result,save,load,settings,pause,video sha256=9d15b82d...

python tools\parity\p20_trace_tool.py validate --trace analysis\parity\p20_full_playthrough.trace.jsonl
# PASS ... sha256=9d15b82d... bytes=100664 records=741 covered=boot,title,menu,bar_round,search,result,pause,settings,save,load

python tools\parity\p20_trace_tool.py determinism `
  --trace out\run1\trace.jsonl --trace out\run2\trace.jsonl
# identical=true all_valid=true

python tools\parity\p20_trace_tool.py check-golden `
  --trace analysis\parity\p20_full_playthrough.trace.jsonl `
  --golden analysis\parity\p20_trace_golden.json
# PASS golden=p20.full_playthrough trace_sha256=9d15b82d...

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
  for the recovered p73 save layout and fix12 P93-12): all 13 checks PASS on
  two fresh runs (audio/video/UI provenance, boot prefix, determinism,
  linkage, p14 schema, p20 profile, p20 trace tool, save/load, plus
  `save_codec` independent Python GVAS/INI reload with typed roundtrip and
  value cross-check against `save_load_verified`, `cli_contract` for
  help/unknown/missing/invalid-seed rejection, seeded relative-vs-absolute
  path independence, custom `--trace`/`--summary` targets and
  `--no-reset-save`/default-reset behaviour, and `portable_evidence` scanning
  the final JSON for host-path leaks); evidence in
  `analysis/parity/p20_agent9_host_integration.json` is emitted path-free and
  deterministic (`<repo>`, `<work>`, `<build_dir>`, `<playthrough_exe>`,
  `<boot_harness_cli>`, `<trace_tool>` tokens).
- `tools/qa/p20_agent35_acceptance_audit.py` (helper agent-35; updated for
  `dg_save` linkage and p73 GVAS/INI files, the merged p86 scoring slice and
  fix12 W1 EventScript VM linkage): self-test PASS, deliverables/recovered/
  trace/schema hard checks PASS; the EventScript VM is now recognised as
  linked through `dg_gameplay_session`'s PUBLIC `dg_story`/`dg_event_runtime`
  dependencies (`linkage=transitive:dg_gameplay_session`, no false
  `eventscript_vm_not_linked` gap); its remaining items are the explicitly
  documented gaps in section 7 (no post-title `input` records, hand-authored
  stage transitions at fixed tick bases, growth-transition result inputs,
  p73 host save payload, audio cue projection scope, original golden gate
  status, docs keyword scan); evidence in
  `analysis/parity/p20_agent35_acceptance_audit.json`.
- `tools/parity/p20_agent47_scoring_flow_audit.py` (helper agent-47; fix12
  merged-tree pins refreshed by helper agent-52: 568 / `aa251774ca587d40` /
  seed12345 568 / `11582cb9482299e1` / `base=800 coins=1600` /
  `amount=1600 coin=0->1600`): 79/79 checks PASS on the merged trace with
  default pins; `tools/parity/p20_agent31_acceptance.py run` with the
  `dg_playthrough.exe` runner: PASS on two fresh runs (identical trace sha256
  `9d15b82d...`, 741 records / 100664 B), evidence in
  `analysis/parity/p20_agent31_full_run_acceptance.json`; agent-9 host
  integration 13/13 PASS (`analysis/parity/p20_agent9_host_integration.json`),
  agent-35 acceptance audit PASS (`analysis/parity/p20_agent35_acceptance_audit.json`),
  agent-21 reference flow 63/63 checks / 788 records deterministic
  (`analysis/parity/p20_agent21_reference_flow_evidence.json`).

## 6. Tests

- `tests/playthrough/test_playthrough.cpp` (`dg_playthrough_tests`):
  `playthrough.compose_full_flow` checks structure, canonical ordering,
  monotonic ticks, all ten screens, save/load digest records, the 14 audio
  cue records and exact per-cue counts, summary counters, non-empty GVAS/INI
  save files on disk and determinism (identical trace text/sha256 and save
  bytes) across two runs; `playthrough.option_validation` checks that a
  missing repo root fails with a non-empty error.
- `dg_playthrough_cli` (ctest): runs the binary end-to-end and matches
  `ok=1 records=741 body_records=739 .* final_screen=load`;
  `dg_playthrough_cli_bad_seed_{abc,12x,-1,18446744073709551616}` and
  `dg_gameplay_session_trace_bad_seed` are `WILL_FAIL` CTest cases locking the
  strict `--seed` rejection.
- `tests/parity/test_p20*.py` (157 passed, 1 skipped): helper tooling
  (trace tool, import capture, agent-9 host integration + portability/CLI
  codec helpers, agent-21 reference flow, agent-31 acceptance, agent-47
  scoring flow, etc.). The agent-21 reference-flow driver now also links
  `dg_event_runtime`/`dg_story`/`dg_gameplay_rules` because the W1
  `dg_gameplay_session` calls `event_runtime::apply_fam_overkill`.
- Full host matrix on the integrated candidate (owner e2019bb3 + a22 bfffe9f8
  + a33 30310232 + a51 62699dbe W1 + a57 f4875e14 + a52 7ed6b2ce p20 refresh
  + agent-9 P93-12 seed/checker/artifact fixes):
  `ctest --test-dir build -C Release --output-on-failure -j 8` =
  **204/204 passed** (0 failed; host pytest `tests/gameplay` + `tests/parity`:
  879 passed, 4 skipped, with only the 4 pre-existing `p16_agent38` failures
  also present on owner `e2019bb3`).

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
3. **Decoded EventScript execution is real, but audio cues are still a
   projection and no live presentation sink is driven.** Through
   `dg_gameplay_session` the playthrough links `dg_story`/`dg_event_runtime`
   and (fix12 F8 + W1 a51) the 57 dispatched EventScripts execute their
   decoded commands via `StoryScriptRunner` over the recovered
   `analysis/gameplay/story_bundle.json` (`script_commands_executed=1096`,
   `script_faults=0`, with decoded `BCS_ChobiCondition_*` predicates evaluated
   over a shared `RuntimeState`). Script execution itself therefore no longer
   relies on a record-only runner. However, the `audio` records are still
   projected from the p13 recovered cue table (section 2), not emitted by the
   VM's presentation sink: only unconditional direct `PlaySE`/`PlayBGM`
   commands of dispatched scripts are emitted, all at the script dispatch
   tick. Conditional cues, `StopBGM`/`StopSE`, movie cue projection, voice
   lines, fade times and intra-script wait timing are **not modelled** in the
   projection. The stage-boundary transitions remain host-composed (item 4).
4. **Stage boundaries and inputs are composed by host code, not one
   continuous state machine.** Transitions between stages after the boot
   harness prefix are emitted at fixed composition tick bases (`2550` title ->
   menu, `2570` menu -> bar_round, `2610` bar_round -> search, `2630` search ->
   result, `2650` result -> save, `2670` save -> load). All 39 `input` records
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
