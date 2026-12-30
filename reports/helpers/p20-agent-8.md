# p20 — agent-8 helper: independent AV cue & save/load digest verification

## Summary

Independent verification of the `p20` host full-playthrough against the pushed
owner branch `origin/agent-44/p20` at
`4838870172f38f0925c02722a5799bccef1c88cc` ("p20: full host playthrough trace,
p86 scoring merge, p73 GVAS/INI save stage, docs + audits"). New files only; no
owner files were modified. This updates my earlier helper delivery
`ff37b9f5` (verified on `a35c7023`) for the new owner head.

* Fresh Release build from the pushed tree reproduces the committed trace
  `analysis/parity/p20_full_playthrough.trace.jsonl` **byte-for-byte**:
  99,102 bytes, 732 records, sha256
  `8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8`;
  two independent CLI runs produce identical trace and `summary.json`.
* My independent validator (`tools/parity/p20_agent8_validate.py`, 19 unit
  tests) reports **PASS: 64 passed, 0 failed, 1 warning, 2 info** on the pushed
  trace, fresh-run `summary.json` and on-disk `save_state` files. The only
  warning is the standalone `summary.json` omission of 6 string counters
  (unchanged, low severity).
* **SC_bgm210_Once divergence resolved (109/109)**: the earlier 108/109
  cross-check was a defect in *my* validator, not in the owner table.
  `SC_bgm210_Once` is a SoundCue (`audio_cue_manifest.json` `cues` entry:
  `cat:"bgm"`, `mode:"once"`, `variants:["bgm/bgm210"]`), not a wave asset.
  `src/audio` `resolveLoop` makes a `mode:"once"` SoundCue non-looping. After
  resolving SoundCues through `cues` (cue id = `SC_bgm210_Once`, cat `bgm`,
  loop false) the full runtime table now matches independent derivation
  **109/109** with zero divergences, and both agree with
  `tools/parity/p20_build_av_cue_table.py --check`.
* Independent p13 derivation from `analysis/gameplay/story_bundle.json`:
  126/126 assets have root `Commands == execution_order_export_indices`;
  50 scripts contain 109 direct top-level PlaySE/PlayBGM commands (27 PlayBGM
  + 82 PlaySE). The 5 scripts dispatched by the playthrough project to the
  **exact 14 audio records** in the trace (5 bgm `play` + 9 `one_shot`, cue,
  channel, action, loop, volume, order, tick, dispatch window).
* Post-p86 scoring profile is now fully consistent: scenario hash
  `f142f4eacaa64e57` (559 entries, 32 ticks, 15 states; seed 12345
  `9e84f08d4bc2958c`), `result_status_rows=4`, `result_bound=37`,
  `victory_coin base=0 coins=0 resolved=true unresolved=`, `add_coin
  amount=0 coin=0->0`, score record `bust_bartender_victory_coin` delta 0
  value 0 (no synthetic +200).
* Save/load is the recovered p73 **GVAS + INI** path: `GameData.sav` (5,752 B
  `GVAS`), `SystemData.sav` (1,869 B `GVAS`), `GameUserSettings.ini` (464 B
  CRLF `[/Script/Bacchus.BCS_GameUserSettings]`). Save/load sha256 + size
  round-trip, fresh on-disk files, trace records and summary counters all
  agree (`save_load_verified` tick 2674, `profile_equal/system_equal/
  settings_equal=true`).
* Owner docs/report are refreshed on this head (`docs/parity_playthrough.md`
  23,308 B, `reports/tasks/p20.md` 13,663 B) and describe the GVAS/INI stage,
  p86 scoring defaults and 14 audio cues. Remaining low-severity items are
  listed in Findings 6-7 and Handoff.

## Findings

All findings below are confirmed by commands in Verification unless marked as
an unverified note.

### 1. Independent audio cue derivation vs trace (14/14 exact)

Derived directly from the committed p13 manifests without using the owner's
generator:

* `analysis/gameplay/story_bundle.json`: 126 assets checked, 126/126 root
  `references["Commands"]` equal `execution_order_export_indices`; 50 scripts
  have direct top-level audible commands = 109 entries (27 PlayBGM, 82 PlaySE:
  69 SE + 13 ME). Asset paths come from serialized `Sound.instanced_struct`
  `Path` (`/Game/Bacchus/Audio/<CAT>/<name>.<name>`); cue identity/category/loop
  is resolved through `data/audio/audio_cue_manifest.json` (`assets` for 890
  wave assets, `cues` for 100 SoundCue/CS mappings; 1 PlayBGM points at a
  SoundCue: `SC_bgm210_Once`, see section 2).
* The trace dispatches 17 distinct scripts (57 `script`/`script_completed`
  pairs, names + ticks paired exactly). Exactly 5 of those scripts carry direct
  cues and emit 14 audio records, each immediately after its script dispatch
  event and before the next dispatch:

| Script | Dispatch tick | Count | Cues (in order) |
|---|---:|---:|---|
| `CS_EVENT_000_00` | 2571 | 6 | `bgm/bgm010`, `se/ArtNext`, `bgm/bgm070`, `se/CloseBarDoor`, `se/ArtNext`, `se/JustLocked` |
| `CS_EVENT_010_00` | 2590 | 2 | `me/me002`, `bgm/bgm130` |
| `CS_Battle_Win` | 2590 | 1 | `bgm/bgm130` |
| `CS_Battle_Lose` | 2596 | 2 | `me/me004`, `se/Blackout` |
| `CS_EVENT_020_00` | 2601 | 3 | `me/me004`, `se/Playerlimit`, `bgm/bgm200` |

* Every audio record matches the derived payload exactly: PlayBGM →
  `{action:"play", channel:"bgm", cue, loop:true}` (no `volume` field);
  PlaySE/ME → `{action:"one_shot", channel:"se"|"me", cue, loop:false,
  volume:1.0}`. All 14 cues exist in `audio_cue_manifest.json` with matching
  category; all 5 BGM cues carry the manifest `loop` flag.
* Five-script total is 14 = 5 bgm + 9 one_shots; independent dispatch-window
  attribution includes every audio record (none outside dispatch windows, none
  at a different tick).

### 2. SC_bgm210_Once runtime-table divergence investigated and resolved (109/109)

* Runtime table `analysis/parity/p20_av_cue_table.json` sha256
  `5c38fa85d3e4673ab0ca9f325ae587b1425e187e7822a691fd504bc08efff052`
  (25,213 B, schema `dgps4.p20-av-cue-table/1`): 50 scripts, 109 entries
  (`entries=109`, `play_bgm=27`, `play_se=82`), matching the trace summary
  counter `av_cue_table_sha256`; `p20_build_av_cue_table.py --repo . --check`
  reports `OK ... sha256=5c38fa85... bytes=25213`.
* Located entry: `CS_EVENT_END10_00` export_index 30, order 60, `PlayBGM`,
  asset `/Game/Bacchus/Audio/BGM/SC_bgm210_Once`, table row
  `{action:"play", channel:"bgm", category:"bgm", cue:"SC_bgm210_Once",
  no loop key}`. It is **not dispatched** in the playthrough, so it has no
  runtime audio record; the divergence was only in my table cross-check.
* Root cause of the earlier 108/109: my `derive_direct_av()` only looked in
  `audio_cue_manifest.json["assets"]` (waves). `SC_bgm210_Once` is a SoundCue,
  not a wave; it lives in `["cues"]` as
  `{src:"SC", cat:"bgm", bus:"BGM", mode:"once", variants:["bgm/bgm210"],
  nodes:["SoundNodeWavePlayer"], cs_refs:["CS_EVENT_END10_00"]}`. Confirmed
  independently by:
  * `tools/audio/build_cue_manifest.py:162` — `mode = "once" if name.endswith("_Once") ...`;
  * `src/audio/src/cue_controller.cpp:92-110` — `resolveLoop`: a SoundCue with
    `mode == "once"` never loops (explicit comment names `SC_bgm210_Once`);
  * `docs/gameplay/av_cues_recovered.md:1685-1694,4386` — SoundCue resolved
    from `Bacchus/Audio/BGM/SC_bgm210_Once.uasset`, exact wave ref
    `/Game/Bacchus/Audio/BGM/bgm210`;
  * `src/audio/tests/test_cue_controller.cpp:558-571` and
    `docs/rev/av_cue_dossier.md:6323` — same once/loop semantics.
* Fix in my validator: PlayBGM resolves wave assets via `assets` (loop from
  manifest `loop` flag) and SoundCues via `cues` (cue id = SoundCue name,
  category from cue, `mode:"once"` → loop false, no volume); PlayBGM `loop`
  comparison treats an omitted `loop` key in the runtime table as `false`
  (the runtime loader `load_av_cue_table` initializes `loop=false` when the
  key is absent; `src/playthrough/playthrough.cpp:301-305`). Result: table vs
  derivation **109/109 identical**, 0 divergences, all 14 dispatched entries
  exact, counts equal (109/27/82/50), 1 SoundCue resolution recorded in
  evidence JSON. My earlier recommendation that the owner change
  `CS_EVENT_END10_00` is withdrawn — the owner table/row is semantically
  correct; no owner change is required.

### 3. Save/load p73 GVAS + INI parity (8 records, 3 files)

Pushed trace lifecycle (all `result:"ok"`):

| Tick | Action | Slot | sha256 | Size | On-disk file / container |
|---:|---|---|---|---:|---|
| 0 | load | system | — | — | system boot load (boot-harness prefix) |
| 2489 | save | system | — | — | boot-harness flow save (no digest) |
| 2651 | save | `GameData` | `7a3a1ba2acc03c40b250a6670efb455377340b18541ae2462eab9732247961e7` | 5752 | `GameData.sav` magic `GVAS` |
| 2652 | save | `SystemData` | `d007c2b837d04c2766c3f941fe713940939fd2419b59345c7b4044ad15c05071` | 1869 | `SystemData.sav` magic `GVAS` |
| 2653 | save | `settings` | `e57b3c0a171a7eb0d530e9ef333ab75c9fa200094ec1001c7ca586db60088f83` | 464 | `GameUserSettings.ini` CRLF, `[/Script/Bacchus.BCS_GameUserSettings]`, `SoundVolumeMaster=100` |
| 2671 | load | `GameData` | same as save | 5752 | re-read + parsed, equal |
| 2672 | load | `SystemData` | same as save | 1869 | re-read + parsed, equal |
| 2673 | load | `settings` | same as save | 464 | re-read + parsed, equal |

* Event `save_load_verified` at tick 2674: `format:"GVAS+INI"`,
  `profile_equal/system_equal/settings_equal:true`, `save_data_version:3`,
  `coins:50`, `acquired_souls:1`, `unlocked_drinks:2`,
  `player_level/game_level:1`, `sound_volume_master:100`,
  `culture_name:"en-US"`, `has_acquired_rabbit_memo:false`.
* Fresh-run files in `<run>/save_state/` re-hashed independently (two runs
  identical): all three sizes and sha256 digests match the save records, load
  records, and trace summary counters (`save_profile/save_system/
  save_settings` `_bytes` and `_sha256`). `save_load.files` in evidence JSON
  marks GameData/SystemData magic `GVAS` and settings magic `[/Sc`; all
  `save.*` checks pass.
* Owner docs are now consistent with this: `docs/parity_playthrough.md`
  documents GVAS/INI `GameData.sav`/`SystemData.sav`/`GameUserSettings.ini`
  and records the DGRS format only as superseded history (line 324-325);
  `reports/tasks/p20.md` line 50-58 likewise documents the recovered p73
  serializers. No stale "current DGRS" claims remain in the p20 docs.
* Scope caveat: this round-trips one host-constructed profile/system/settings
  payload through the recovered serializers/loaders (no original shipping save
  cross-load; `LastSavedTime` pinned 0 for determinism).

### 4. Post-p86 scoring profile and scenario reconciliation

* `session_trace_hash=f142f4eacaa64e57` equals the current repo scenario pin
  `tests/gameplay/test_main_game_session_scenario.cpp:96`; 559 entries, 32
  ticks, 15 visited states; seed 12345 → `9e84f08d4bc2958c`.
* `result_status_rows=4` (was 6 pre-p86), `result_bound=37` (was 47),
  `menu_bound=27`.
* Tick 2590 `victory_coin` event detail `base=0 coins=0 resolved=true
  unresolved=` and `add_coin` `amount=0 coin=0->0`; the tick-2590 score record
  is `{reason:"bust_bartender_victory_coin", target:"coins", delta:0,
  value:0}`. No synthetic +200 coin hook remains. Remaining score records:
  `rabbit_reward` +50 coins at 2611, `growth_transition` xp.total 0→0 and
  player.level →1 at 2631 (4 score records total).
* My validator detects post-p86 from the observed session hash and enforces
  the above (not just warning): `summary.scoring_profile` passes.

### 5. Summary counters and hash reconciliation

All 20 recomputable numeric counters equal the trace summary record:
`records=732`, `body_records=730`, `final_tick=2674`, `script_dispatches=57`,
`audio_cue_records=14`, `audio_cue_bgm=5`, `audio_cue_one_shot=9`,
`audio_cue_scripts=5`, `save_profile_bytes=5752`, `save_system_bytes=1869`,
`save_settings_bytes=464`, `session_entries=559`, `session_ticks=32`,
`session_states=15`, `session_score_records=1`,
`boot_harness_records=108` (max prefix tick 2549 = `boot_harness_ticks` 2550−1),
`search_coins=50`, `search_events=8`, `search_rabbit_coin=50`,
`search_log_hash_low32=240265576` (0x0e522968).

String/hash counters: `session_trace_hash=f142f4eacaa64e57` (matches repo test
pin); `search_log_hash=6851bd110e522968` equals `search_log_summary.data.hash`;
`av_cue_table_sha256` equals the table file sha; all three save `_sha256`
counters equal save records and on-disk files. `summary.tick ==
counters.final_tick == max body tick == 2674`; `final_screen="load"` equals the
last state record. `menu_bound=27` and `result_bound=37` are owner-reported
scoring_ui binding counts not recomputable from trace records alone (reported
as info, covered by scoring/UI helper audits).

Standalone fresh-run `summary.json` (2,189 B, sha256
`9c17d0a0e3461d9a24d0c164870e1dfa72c3e5a6f1565acc96d2a16b59fc203d`, identical
in run1/run2) agrees on `ok/sha256/records/body_records/final_tick/
final_screen/screens` and 24 common counters, but still omits six **string**
counters present in the trace summary record: `session_trace_hash`,
`search_log_hash`, `av_cue_table_sha256`, `save_profile_sha256`,
`save_system_sha256`, `save_settings_sha256` (warning
`summary.standalone_string_counters`; `src/playthrough/playthrough_main.cpp`
serializes only the integer `result.counters` map). The trace summary record is
authoritative and complete; this is a low-severity CLI parity gap.

### 6. Build, determinism and existing gates

* Built from `48388701` in a clean build dir with MinGW g++ 14.2.0, CMake
  3.31.6, Ninja, `-DCMAKE_BUILD_TYPE=Release -DDG_BUILD_TESTS=ON`; targets
  `dg_playthrough`, `dg_playthrough_tests` and (full build) all targets built;
  `cmake --build ...` rerun reports `no work to do`.
* Two independent CLI runs in separate output dirs: trace sha256
  `8b579471...` (99,102 B, 732 records) == committed trace; summary.json
  sha256 `9c17d0a0...` identical; `save_state` files identical.
* `dg_playthrough_tests.exe`: `2 test(s) run, 0 failed`
  (`playthrough.compose_full_flow`, `playthrough.option_validation`).
* Full host CTest on the fresh build: `ctest --test-dir build-p20-owner-a8
  --output-on-failure` → `100% tests passed, 0 tests failed out of 185`
  (`185/185`, 53.51 s), including `dg_playthrough_cli` (#184) and
  `dg_p20_edge_flows_tests` (#185), matching the owner's 185/185 claim.
* p14 `tools/parity/run_parity.py validate`: `VALID ... records=732
  source=port scenario=p20.full_playthrough screens=boot,title,menu,bar_round,
  gameplay,search,result,save,load,settings,pause,video
  sha256=8b579471...` (both committed trace and fresh run1 trace).
* Agent-7 `tools/parity/p20_trace_tool.py validate`: `PASS ... bytes=99102
  records=732 ... covered=boot,title,menu,bar_round,search,result,pause,
  settings,save,load`; `check-golden` with
  `analysis/parity/p20_trace_golden.json` (2,595 B, sha256 `48d78693...`):
  `PASS golden=p20.full_playthrough trace_sha256=8b579471... bytes=99102
  records=732`.
* Agent-47 `p20_agent47_scoring_flow_audit.py --trace ... --session-trace-hash
  f142f4eacaa64e57`: `checks passed: 79/79`, `RESULT: PASS (p86
  scoring/result transitions conform)`.
* Agent-31 `p20_agent31_acceptance.py check --trace ...`: `PASS
  (dg-p20-acceptance-check-v1)`.
* Agent-35 `p20_agent35_acceptance_audit.py --repo-root . --binary
  <build>/bin/dg_playthrough.exe`: `verdict: PASS`, `hard_checks 20/20 ok`
  (including GVAS/INI save format, p86 no-synthetic-hook check, docs/report
  headings, CMake wiring, linkage). Its reported gaps are the known scope
  items (EventScript VM not linked, fixed stage inputs, single host payload,
  no original capture).
* Trace overview: 732 = 1 header + 730 body + 1 summary; body types
  `audio 14, event 557, input 39, save 8, score 4, state 74, ui 32, video 2`;
  12 header screens all entered (`boot,title,menu,bar_round,gameplay,search,
  result,save,load,settings,pause,video`).

### 7. Remaining low-severity artifact/doc inconsistency

* `analysis/gameplay/r15_full_round_trace.txt` on `48388701` is 31,956 B,
  547 entries, footer `hash=9b591e95711a7b4e` (sha256 `6100d6d0...`) — the p86
  standalone trace artifact. The merged tree's current
  `dg_gameplay_session_trace.exe full_round` produces 33,221 B, 559 entries,
  footer `hash=f142f4eacaa64e57` (sha256 `7662038d...`), matching the scenario
  test pin and the p20 trace. `docs/gameplay/session_controller.md:58,334-335`
  still describes the committed file as 547 entries / `ae59211c19d6af4e` /
  31,960 B (older than even the p86 artifact), while `reports/tasks/p20.md:42`
  correctly notes the standalone p86 hash difference. The committed r15 file
  should be regenerated from the merged tree (or clearly relabeled as p86
  standalone legacy) and session_controller.md refreshed. This does not
  affect the p20 trace, which uses the live scenario output (559 entries,
  `f142f4eacaa64e57`).

### 8. Other honest gaps / nuances (not failures)

* EventScript VM is not linked into `dg_playthrough`: audio records are the
  static direct-command projection for dispatched scripts at the dispatch tick
  (no intra-script Wait timing, no PCM decode/playback, no conditional
  cues / StopBGM / StopSE). `SC_bgm210_Once` is validated only at table level
  (not dispatched). Documented in `docs/parity_playthrough.md` section 2.
* Save/load round-trips one host-constructed state; no original shipping save
  cross-load; `LastSavedTime=0` pinned.
* Trace body uses the legacy flat host record layout (header claims
  `dg-parity-trace-v1`, 12 screens) without per-record schema/seq; accepted by
  p14 `run_parity.py` and `p20_trace_tool.py`.
* Post-title stages use fixed tick bases (menu 2550, bar 2570, search 2610,
  result 2630, save 2650, load 2670) with host scenario inputs; result growth
  transition uses the r15 GameOver inputs (xp 0, level 1, alcohol 0).
* No live original Windows UE 5.8 runtime capture was compared; the trace is a
  port host composition (header provenance says so). Console/PS4 execution is
  PENDING.
* `reports/tasks/p20.md:31` states `agent-8/help-p20` had no commits on origin
  at the time of writing; `refs/heads/agent-8/help-p20` has been on origin at
  `ff37b9f5` and this update commit follows.

## Changes

New files only (no edits to owner files; branch `agent-8/help-p20` on top of
`origin/agent-44/p20 @48388701`):

* `tools/parity/p20_agent8_validate.py` (66,346 B, sha256
  `2798ca3d21c2a011471db726a6cad36f70b62101679c8ee994e9b0c57b76a811`) —
  independent validator CLI (`--trace`, `--second-trace`, `--summary`,
  `--save-dir`, `--av-table`, `--repo-root`, `--json-out`, repeatable
  `--path-map`). Changes on this head: SoundCue resolution via manifest `cues`
  (cue id/category/mode, `once` → loop false, recorded in
  `av_table.sound_cue_resolutions`), PlayBGM `loop` absent-as-false table
  comparison, full-table cross-check now hard-fail at 109/109 + table counts,
  post-p86 `summary.scoring_profile` check (hash `f142f4ea...`,
  `result_status_rows=4`, `victory_coin`/`add_coin`/score delta 0),
  `save_load.acquired_souls=1` check.
* `tests/parity/test_p20_agent8_validate.py` (29,370 B, sha256
  `a3597d2cf1b883071b0db440dead95174c00ccc911a8624141c5945c988809c2`) —
  19 unittest cases (was 17): BGM SoundCue resolves via `cues` (replaces the
  old manifest-missing expectation), committed runtime table matches
  independent derivation 109/109 (SC row `SC_bgm210_Once` at order 60 with no
  `loop` key), post-p86 coin semantics mutation detected; plus prior fixture,
  cue/order/tick/volume mutations, save digest/file tamper, GVAS/INI container
  pass/fail, determinism mismatch, summary/standalone drift, table mutation
  cases.
* `analysis/parity/p20_agent8_av_save_evidence.json` (34,979 B, sha256
  `729edd64b51682341b25df3b9b2e90db8153faadf2c799b233f6545d56b71e54`) —
  machine-readable evidence from the run below; schema
  `dgps4.p20-agent8-validation/1`; 0 absolute drive paths (mapped to
  `<OWNER_TREE>` / `<RUN_TMP>`).
* `reports/helpers/p20-agent-8.md` — this report.

## Verification

All commands run against owner head `48388701` checked out in a separate
worktree `C:\dgps4-a8\wt-p20-owner`; build `C:\dgps4-a8\build-p20-owner-a8`;
temp outputs under `C:\Users\RDP\AppData\Local\Temp\opencode\a8_post_p86`.

```powershell
# 1. Fresh build from pushed tree 48388701
cmake -S wt-p20-owner -B build-p20-owner-a8 -G Ninja -DCMAKE_BUILD_TYPE=Release `
  -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe -DDG_BUILD_TESTS=ON
cmake --build build-p20-owner-a8 --target dg_playthrough dg_playthrough_tests
# -> 203 build steps; build-p20-owner-a8\bin\dg_playthrough.exe linked

# 2. Two independent runs (separate output dirs)
build-p20-owner-a8\bin\dg_playthrough.exe --repo-root wt-p20-owner `
  --out <tmp>\run1 --trace <tmp>\run1\trace.jsonl --summary <tmp>\run1\summary.json
# -> ok=1 records=732 body_records=730 final_tick=2674 final_screen=load
#    sha256=8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8
build-p20-owner-a8\bin\dg_playthrough.exe --repo-root wt-p20-owner `
  --out <tmp>\run2 --trace <tmp>\run2\trace.jsonl --summary <tmp>\run2\summary.json
# -> same trace sha256; summary.json both 9c17d0a0...; save_state identical:
#    GameData.sav 5752 7a3a1ba2..., SystemData.sav 1869 d007c2b8...,
#    GameUserSettings.ini 464 e57b3c0a...

# 3. Playthrough unit tests + full host CTest
build-p20-owner-a8\bin\dg_playthrough_tests.exe
# -> 2 test(s) run, 0 failed
ctest --test-dir build-p20-owner-a8 --output-on-failure
# -> 100% tests passed, 0 tests failed out of 185 (53.51 s)

# 4. My validator unit tests (owner head tree; also copied to repo base tree)
cd wt-p20-owner  # temporary copy of my two test/validator files, removed after
python -X utf8 -m unittest tests.parity.test_p20_agent8_validate
# -> Ran 19 tests ... OK
cd repo         # branch agent-8/help-p20 (base a35c7023 scenario pin 18ab...)
python -X utf8 -m unittest tests.parity.test_p20_agent8_validate
# -> Ran 19 tests ... OK (skipped=1: post-p86 mutation skipped on pre-p86 base)

# 5. My validator on committed trace + fresh run2 + run1 summary/save_state
cd repo
python -X utf8 tools\parity\p20_agent8_validate.py `
  --trace wt-p20-owner\analysis\parity\p20_full_playthrough.trace.jsonl `
  --second-trace <tmp>\run2\trace.jsonl --summary <tmp>\run1\summary.json `
  --save-dir <tmp>\run1\save_state --repo-root wt-p20-owner `
  --json-out analysis\parity\p20_agent8_av_save_evidence.json `
  --path-map "wt-p20-owner=<OWNER_TREE>" --path-map "<tmp>=<RUN_TMP>"
# -> checks: 64 passed, 0 failed, 1 warning, 2 info -> PASS
#    WARN summary.standalone_string_counters (6 omitted string counters)
#    INFO summary.counter_menu_bound=27, summary.counter_result_bound=37
#    av_table: 109/109 matched, 0 divergences, counts match, 1 SoundCue row
#    (CS_EVENT_END10_00 order 60 cue SC_bgm210_Once cat bgm mode once loop false)
```

```powershell
# 6. Existing repo/helper gates on the pushed tree (from wt-p20-owner)
python -X utf8 tools\parity\run_parity.py validate --trace analysis\parity\p20_full_playthrough.trace.jsonl
# -> VALID ... records=732 source=port scenario=p20.full_playthrough sha256=8b579471...
python -X utf8 tools\parity\p20_trace_tool.py validate --trace analysis\parity\p20_full_playthrough.trace.jsonl
# -> PASS ... bytes=99102 records=732 ... covered=boot,title,menu,bar_round,search,result,pause,settings,save,load
python -X utf8 tools\parity\p20_trace_tool.py check-golden --trace analysis\parity\p20_full_playthrough.trace.jsonl `
  --golden analysis\parity\p20_trace_golden.json
# -> PASS golden=p20.full_playthrough trace_sha256=8b579471... bytes=99102 records=732
python -X utf8 tools\parity\p20_build_av_cue_table.py --repo . --check
# -> OK ...\analysis\parity\p20_av_cue_table.json sha256=5c38fa85... bytes=25213
python -X utf8 tools\parity\p20_agent47_scoring_flow_audit.py --trace analysis\parity\p20_full_playthrough.trace.jsonl `
  --session-trace-hash f142f4eacaa64e57 --json-out <tmp>\a47_audit.json
# -> checks passed: 79/79; RESULT: PASS
python -X utf8 tools\parity\p20_agent31_acceptance.py check --trace analysis\parity\p20_full_playthrough.trace.jsonl
# -> PASS (dg-p20-acceptance-check-v1)
python -X utf8 tools\qa\p20_agent35_acceptance_audit.py --repo-root . `
  --binary C:\dgps4-a8\build-p20-owner-a8\bin\dg_playthrough.exe --work-dir <tmp>\a35 --out <tmp>\a35_audit.json --json
# -> verdict PASS; hard_checks 20/20 ok
```

Evidence JSON spot-check: `result=PASS`, `counts={passed:64, failed:0,
warnings:1, info:2}`, `trace={bytes:99102, sha256:8b579471..., records:732}`,
`determinism.byte_identical=true`, `av_table.matched_entries=109`,
`derived_entries=109`, `divergences=[]`, `sound_cue_resolutions` 1 row
(`SC_bgm210_Once`, variants `["bgm/bgm210"]`), `save_load.files` all
GVAS/INI with matching sha256+size, `standalone_summary.sha256=9c17d0a0...`,
`standalone_summary.missing_counters` = the 6 string counters, 0 absolute
drive paths.

## Handoff / Next steps

Owner agent-44 / integrator:

1. No blocking defect found on `48388701` for the p20 host trace/AV/save
   scope: trace, golden, AV table, GVAS/INI save files, docs and task report
   are mutually consistent and reproducible; my validator passes **64/0** and
   existing p14/p20-trace/agent-31/agent-35/agent-47 gates pass. My earlier
   `CS_EVENT_END10_00`/`SC_bgm210_Once` finding is withdrawn as a validator
   defect (owner table row is correct per `audio_cue_manifest.json` `cues` and
   `src/audio` `resolveLoop`).
2. Low severity, optional before merge: regenerate committed
   `analysis/gameplay/r15_full_round_trace.txt` from the merged tree
   (`dg_gameplay_session_trace.exe full_round` → 559 entries, 33,221 B, footer
   `hash=f142f4eacaa64e57`), or relabel it clearly as the p86 standalone legacy
   trace; update `docs/gameplay/session_controller.md:58,334-335` (currently
   says 547 entries / `ae59211c19d6af4e` / 31,960 B).
3. Low severity, optional: serialize the six string counters
   (`session_trace_hash`, `search_log_hash`, `av_cue_table_sha256`,
   `save_profile_sha256`, `save_system_sha256`, `save_settings_sha256`) into
   standalone `--summary` output so it matches the trace summary record; trace
   remains authoritative.
4. Optional test hardening: add a unit test asserting the committed
   `analysis/parity/p20_av_cue_table.json` matches `p20_build_av_cue_table.py`
   output (already checked here) and, if desired, the SoundCue `once` → no
   `loop` convention in `p20_build_av_cue_table.py`.
5. Merge `agent-8/help-p20` (fast-forward/cherry-pick of my 4 new files; no
   owner files touched). Re-run verification command after any future owner
   trace regeneration:

```powershell
python tools\parity\p20_agent8_validate.py `
  --trace analysis\parity\p20_full_playthrough.trace.jsonl `
  --summary <fresh-run>\summary.json --save-dir <fresh-run>\save_state `
  --repo-root . --json-out <evidence>.json
```

Remaining scope gaps are the documented port limitations, not validator
failures: EventScript VM not linked (static direct-command audio projection),
one host-constructed save payload (no original shipping save cross-load),
legacy flat trace record layout, fixed post-title tick bases/host inputs, no
original Windows runtime capture, PS4/console execution PENDING.
