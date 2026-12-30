# p20 — agent-8 helper: independent AV cue & save/load digest verification

## Summary

Independent verification of the `p20` host full-playthrough against the pushed owner
branch `origin/agent-44/p20` at `a35c7023701aaa897cc45cf5ca6028448c33b73b`
("p20 WIP snapshot: host playthrough composition + trace, helper a7/a21/agent-1
artifacts, av cue table"). New files only; no owner files were modified.

* Fresh Release build from the pushed tree reproduces the committed trace
  `analysis/parity/p20_full_playthrough.trace.jsonl` **byte-for-byte**:
  99,117 bytes, 732 records, sha256
  `ad0fbdb60108df44f8007cd4fbf0897b456c4de32bd10bf009a93b110bdfb1c4`;
  two independent CLI runs are byte-identical for trace and summary.
* My independent validator
  (`tools/parity/p20_agent8_validate.py`, 17 unit tests) reports
  **PASS: 63 passed, 0 failed, 3 warnings, 2 info** on the pushed trace,
  fresh-run `summary.json` and on-disk `save_state` files.
* Independent p13 derivation from `analysis/gameplay/story_bundle.json`:
  all 126 EventScripts have root `Commands` equal to
  `execution_order_export_indices`; 50 scripts contain 109 direct top-level
  PlaySE/PlayBGM commands (27 PlayBGM + 82 PlaySE). The 5 scripts dispatched by
  the playthrough project to the **exact 14 audio records** in the trace
  (cue, channel, action, loop, volume, order, tick, dispatch window).
* Save/load is now the recovered p73 **GVAS + INI** path (not the earlier WIP
  DGRS persistence): `GameData.sav` (5,752 B, `GVAS`), `SystemData.sav`
  (1,869 B, `GVAS`), `GameUserSettings.ini` (464 B, CRLF
  `[/Script/Bacchus.BCS_GameUserSettings]`). Save/load sha256 + size
  round-trip, on-disk files and summary byte/sha counters all agree.
* Existing repo/helper gates also pass on the pushed trace:
  `dg_playthrough_tests` 2/2, p14 `run_parity.py validate` VALID, agent-7
  `p20_trace_tool.py validate` PASS + `check-golden` PASS,
  `p20_build_av_cue_table.py --check` OK.
* Open items found (documented in Findings / Handoff): the pushed trace is
  still **pre-p86** (`session_trace_hash` `18ab32864d7c9869`,
  `result_status_rows=6`, synthetic `bust_bartender_victory_coin` +200);
  `docs/parity_playthrough.md` still describes the old DGRS save stage;
  `reports/tasks/p20.md` is absent; one non-dispatched audio table entry
  (`CS_EVENT_END10_00` / `SC_bgm210_Once`) diverges from asset-path derivation;
  standalone `summary.json` omits 6 string counters.

## Findings

All findings below are confirmed by commands in Verification unless marked as
an unverified handoff note.

### 1. Independent audio cue derivation vs trace (14/14 exact)

Derived directly from the committed p13 manifests without using the owner's
generator:

* `analysis/gameplay/story_bundle.json`: 126 assets checked, 126/126 root
  `references["Commands"]` equal `execution_order_export_indices`; 50 scripts
  have direct top-level audible commands = 109 entries (27 PlayBGM, 82 PlaySE:
  69 SE + 13 ME). Asset paths come from serialized `Sound.instanced_struct`
  `Path` (`/Game/Bacchus/Audio/<CAT>/<name>.<name>`); cue identity/category/loop
  is resolved through `data/audio/audio_cue_manifest.json` (890 assets, 100
  cues).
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

### 2. Runtime AV cue table cross-check (108/109; 1 non-dispatched divergence)

* `analysis/parity/p20_av_cue_table.json` sha256
  `5c38fa85d3e4673ab0ca9f325ae587b1425e187e7822a691fd504bc08efff052`
  (25,213 B, schema `dgps4.p20-av-cue-table/1`, counts `entries=109`,
  `play_bgm=27`, `play_se=82`, `scripts=50`) equals the trace summary counter
  `av_cue_table_sha256`; `p20_build_av_cue_table.py --repo repo --check`
  reports `OK ... sha256=5c38fa85... bytes=25213`.
* All 5 dispatched scripts in the runtime table match the independent
  derivation exactly (all 14 entries: action, category, channel, command, cue,
  export_index, order, loop, volume, asset).
* Whole-table comparison: **108/109 entries identical**. One divergence, not
  dispatched by this playthrough and therefore not affecting the 14 cues:
  `CS_EVENT_END10_00` order 60, PlayBGM, SoundCue asset
  `/Game/Bacchus/Audio/BGM/SC_bgm210_Once` (not present in
  `audio_cue_manifest.json` `assets`). The owner table keeps cue
  `SC_bgm210_Once` with no `loop` key; independent asset-path derivation
  yields `bgm/SC_bgm210_Once` (and PlayBGM loop=true). The owner table is
  internally justified by its documented "only manifest assets" rule, but the
  entry is a manifest gap worth resolving or documenting explicitly (add the
  SoundCue/asset to the manifest or mark it as a non-cue exception so the
  generator and independent derivation agree 109/109).

### 3. Save/load upgrade to recovered p73 GVAS + INI (8 records, 3 files)

The pushed snapshot replaced the earlier WIP DGRS persistence with the recovered
p73 `dg_save` serializers. Pushed trace lifecycle (all `result:"ok"`):

| Tick | Action | Slot | sha256 | Size | On-disk file / container |
|---:|---|---|---|---:|---|
| 0 | load | system | — | — | system boot load |
| 2489 | save | system | — | — | boot-harness flow save |
| 2651 | save | `GameData` | `7a3a1ba2acc03c40b250a6670efb455377340b18541ae2462eab9732247961e7` | 5752 | `GameData.sav` magic `GVAS` (header `GVAS\x03\x00\x00\x00...`) |
| 2652 | save | `SystemData` | `d007c2b837d04c2766c3f941fe713940939fd2419b59345c7b4044ad15c05071` | 1869 | `SystemData.sav` magic `GVAS` |
| 2653 | save | `settings` | `e57b3c0a171a7eb0d530e9ef333ab75c9fa200094ec1001c7ca586db60088f83` | 464 | `GameUserSettings.ini` CRLF, `[/Script/Bacchus.BCS_GameUserSettings]`, `SoundVolumeMaster=100` |
| 2671 | load | `GameData` | same as save | 5752 | re-read + parsed, equal |
| 2672 | load | `SystemData` | same as save | 1869 | re-read + parsed, equal |
| 2673 | load | `settings` | same as save | 464 | re-read + parsed, equal |

* Event `save_load_verified` at tick 2674: `format:"GVAS+INI"`,
  `profile_equal/system_equal/settings_equal:true`, `save_data_version:3`,
  `coins:50`, `unlocked_drinks:2`, `player_level/game_level:1`,
  `sound_volume_master:100`, `culture_name:"en-US"`,
  `has_acquired_rabbit_memo:false`, `acquired_souls:1`.
* Fresh-run on-disk files in `<run>/save_state/` were re-hashed independently:
  all three sizes and sha256 digests match the save records, the load records,
  and the summary counters (`save_profile/save_system/save_settings` `_bytes`
  and `_sha256`). Trace header `evidence` and summary notes correctly describe
  the GVAS/INI save stage.
* `docs/parity_playthrough.md` is **stale** on this point: line 29 still
  documents `dg::persistence::PersistenceService (r28)` over DGRS
  `save/profile.sav`, `config/settings.sav` for ticks 2650-2652 (3 records),
  and lines 270-271 list "clean-room DGRS schema" as a limitation. The pushed
  code/trace use p73 GVAS/INI (3 files, 8 save records). Owner should refresh
  that doc section before merge.

### 4. Summary counter reconciliation and hashes

All 20 recomputable numeric counters equal the trace summary record:
`records=732`, `body_records=730`, `final_tick=2674`, `script_dispatches=57`,
`audio_cue_records=14`, `audio_cue_bgm=5`, `audio_cue_one_shot=9`,
`audio_cue_scripts=5`, `save_profile_bytes=5752`, `save_system_bytes=1869`,
`save_settings_bytes=464`, `session_entries=559`, `session_ticks=32`,
`session_states=15`, `session_score_records=1`, `boot_harness_records=108`
(max prefix tick 2549 = `boot_harness_ticks` 2550 − 1), `search_coins=50`,
`search_events=8`, `search_rabbit_coin=50`,
`search_log_hash_low32=240265576` (0x0e522968).

String/hash counters: `session_trace_hash=18ab32864d7c9869` equals the current
repo scenario test expectation in
`tests/gameplay/test_main_game_session_scenario.cpp:93`;
`search_log_hash=6851bd110e522968` equals `search_log_summary.data.hash`;
`av_cue_table_sha256` equals the table file sha; all three save `_sha256`
counters equal the save records and disk files. `summary.tick ==
counters.final_tick == max body tick == 2674`; `final_screen="load"` equals the
last state record. `menu_bound=27` and `result_bound=47` are owner-reported
scoring_ui binding counts not recomputable from trace records alone (reported
as info, covered by scoring/UI helper audits).

Standalone fresh-run `summary.json` (sha256
`f7b7a8d7fdbe4528d4df983c2684ba0fbf3773cfe333c148628bd7797b681b1d`,
2,189 B) agrees on records/body_records/final_tick/final_screen/ok/screens/sha256
and 24 common counters, but omits six **string** counters that the trace
summary record carries: `session_trace_hash`, `search_log_hash`,
`av_cue_table_sha256`, `save_profile_sha256`, `save_system_sha256`,
`save_settings_sha256` (warning `summary.standalone_string_counters`).

### 5. Build, determinism and existing gates

* Built from the pushed tree with MinGW g++ 14.2.0, CMake 3.31.6, Ninja 1.13.2,
  `-DCMAKE_BUILD_TYPE=Release -DDG_BUILD_TESTS=ON`; targets `dg_playthrough`,
  `dg_playthrough_tests` built (202 ninja steps).
* Two independent CLI runs in separate output dirs produced identical trace
  sha256 `ad0fbdb6...` (99,117 B) and summary sha256 `f7b7a8d7...`, equal to
  the owner-committed trace sha; run1 and run2 save files identical.
* `dg_playthrough_tests.exe`: `2 test(s) run, 0 failed`
  (`playthrough.compose_full_flow`, `playthrough.option_validation`).
* p14 `tools/parity/run_parity.py validate`: `VALID ... records=732
  source=port scenario=p20.full_playthrough screens=boot,title,menu,bar_round,
  gameplay,search,result,save,load,settings,pause,video
  sha256=ad0fbdb6...`.
* Agent-7 `tools/parity/p20_trace_tool.py validate`: `PASS ... bytes=99117
  records=732 ... covered=boot,title,menu,bar_round,search,result,pause,settings,
  save,load`; `check-golden` with `analysis/parity/p20_trace_golden.json`:
  `PASS golden=p20.full_playthrough trace_sha256=ad0fbdb6...`.
* Trace overview: 732 = 1 header + 730 body + 1 summary; body types
  `audio 14, event 557, input 39, save 8, score 4, state 74, ui 32, video 2`;
  12 observed screens matching header screens; state phases `enter 58`,
  `replace 11`, `push 3`, `pop 2`; bar window ticks 2570-2609 = 577 records
  (event 502, state 58, audio 14, score 1, ui 2).

### 6. Pre-p86 status of the pushed snapshot (warning, owner follow-up)

The pushed branch is still **pre-p86** and its trace reflects the old r15
scoring profile:

* `session_trace_hash=18ab32864d7c9869` (p86 @3249452b expects
  `9b591e95711a7b4e`);
* `result_status_rows=6` (p86 expects 4);
* score record at tick 2590: `reason:"bust_bartender_victory_coin"`,
  `target:"coins"`, `delta:200`, `value:200` (p86 expects `0/0` with the
  synthetic U08 victory-coin hook removed); growth transition at 2631 is
  `xp.total 0->0`, `player.level 1->1`.
* Existing pre-p86 evidence is otherwise internally consistent (hash matches
  the current repo test and r15 reference trace). Owner a44 needs to merge p86
  and regenerate trace/summary/docs/table-counters; agent-47's post-p86 audit
  and agent-31/35 acceptance reruns should then be repeated. My validator
  automatically expects `result_status_rows=4` once the scenario test hash in
  the repo changes and will warn/fail accordingly.

### 7. Other honest gaps / nuances (not failures)

* EventScript VM is not linked into `dg_playthrough`: audio records are the
  static direct-command projection for dispatched scripts at the dispatch tick
  (no intra-script Wait timing, no PCM decode/playback). Confirmed by 14
  records matching the p13 table exactly, and documented in
  `docs/parity_playthrough.md`.
* Save/load round-trips one host-constructed profile/system/settings state
  through recovered p73 serializers; no cross-load of an original shipping save
  was performed, and `LastSavedTime=0` is pinned for determinism.
* Trace header claims `schema:"dg-parity-trace-v1"` and lists 12 screens, but
  body records use the legacy flat host layout (no per-record `schema`/`seq`
  fields); this is the format accepted by p14 `run_parity.py` and
  `p20_trace_tool.py` (not the canonical typed/schema body).
* Post-title stages are driven on fixed tick bases (menu 2550, bar 2570,
  search 2610, result 2630, save 2650, load 2670) with host scenario inputs, not
  a full input replay; result growth inputs are the r15 GameOver transition
  (xp 0, level 1, alcohol 0).
* No live original Windows UE 5.8 runtime capture was compared in this
  validator; the trace is a port host composition (header provenance says so).

## Changes

New files only (no edits to owner files; branch `agent-8/help-p20` on top of
`origin/agent-44/p20 @a35c7023`):

* `tools/parity/p20_agent8_validate.py` (59,843 B, sha256
  `f5906b1aaecac5abb09e7d5c2e80f519453c3bd0ab384b70b08f2c485d214c25`) —
  independent validator CLI (`--trace`, `--second-trace`, `--summary`,
  `--save-dir`, `--av-table`, `--repo-root`, `--json-out`, repeatable
  `--path-map` for path-sanitized evidence). Checks trace structure/screens,
  ticks, script pairing, independent story_bundle/manifest AV derivation,
  trace audio sequence + dispatch windows + manifest semantics, runtime AV
  table cross-check, save lifecycle/GVAS+INI containers/disk digests/
  `save_load_verified`, 20 summary counters + hash counters + standalone
  summary.json consistency, determinism; emits honest gaps.
* `tests/parity/test_p20_agent8_validate.py` (sha256
  `70590ff316c41468c618531e92240370854af202b6937cb5b4207978f8ffbf88`) —
  17 unittest cases: independent derivation totals/14 cues/non-manifest cue,
  positive synthetic fixture, audio cue/order/tick/volume mutations,
  save digest/file tamper, GVAS/INI container pass and non-GVAS failure,
  determinism mismatch, summary counter/standalone drift, missing/mutated
  runtime table.
* `analysis/parity/p20_agent8_av_save_evidence.json` (35,955 B, sha256
  `00aea522f41c49a98aafb57b77aa1040e3e7856ff465bd510c9d9456aa9820ce`) —
  machine-readable evidence from the run below; no absolute host paths.
* `reports/helpers/p20-agent-8.md` — this report.

## Verification

All commands run on the pushed tree (`git reset --hard origin/agent-44/p20`
→ `a35c7023`; repo `C:\dgps4-a8\repo`; temp outputs under
`C:\Users\RDP\AppData\Local\Temp\opencode\a8_final`).

```powershell
# 1. Fresh build from pushed tree
cmake -S repo -B build-p20-a8 -G Ninja -DCMAKE_BUILD_TYPE=Release `
  -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe -DDG_BUILD_TESTS=ON
ninja -C build-p20-a8 dg_playthrough dg_playthrough_tests
# -> configured; 202/203 build steps logged; build-p20-a8\bin\dg_playthrough.exe
#    and build-p20-a8\bin\dg_playthrough_tests.exe linked; rerun = no work to do

# 2. Two independent runs (separate output dirs)
build-p20-a8\bin\dg_playthrough.exe --repo-root repo --out <tmp>\run1 `
  --trace <tmp>\run1\trace.jsonl --summary <tmp>\run1\summary.json
# -> ok=1 records=732 body_records=730 final_tick=2674 final_screen=load
#    sha256=ad0fbdb60108df44f8007cd4fbf0897b456c4de32bd10bf009a93b110bdfb1c4
build-p20-a8\bin\dg_playthrough.exe --repo-root repo --out <tmp>\run2 `
  --trace <tmp>\run2\trace.jsonl --summary <tmp>\run2\summary.json
# -> same sha256; run1/run2 trace + summary sha256 equal (f7b7a8d7... summary)
# -> save_state: GameData.sav 5752 7a3a1ba2..., SystemData.sav 1869 d007c2b8...,
#    GameUserSettings.ini 464 e57b3c0a...

# 3. Playthrough unit tests
build-p20-a8\bin\dg_playthrough_tests.exe
# -> 2 test(s) run, 0 failed

# 4. My validator unit tests + final evidence
cd repo
python -m unittest tests.parity.test_p20_agent8_validate
# -> Ran 17 tests ... OK
python tools\parity\p20_agent8_validate.py `
  --trace analysis\parity\p20_full_playthrough.trace.jsonl `
  --second-trace <tmp>/run2/trace.jsonl --summary <tmp>/run1/summary.json `
  --save-dir <tmp>/run1/save_state --repo-root . `
  --json-out analysis\parity\p20_agent8_av_save_evidence.json `
  --path-map "<tmp>/run1=<run1>" --path-map "<tmp>/run2=<run2>"
# -> checks: 63 passed, 0 failed, 3 warnings, 2 info -> PASS
#    WARN av.table_full_crosscheck (108/109; SC_bgm210_Once)
#    WARN summary.p86_merge_status (pre-p86 hash 18ab...)
#    WARN summary.standalone_string_counters (6 omitted string counters)
```

```powershell
# 5. Existing repo/helper gates on the pushed trace (from C:\dgps4-a8\repo)
python tools\parity\run_parity.py validate --trace analysis\parity\p20_full_playthrough.trace.jsonl
# -> VALID ... records=732 source=port scenario=p20.full_playthrough sha256=ad0fbdb6...
python tools\parity\p20_trace_tool.py validate --trace analysis\parity\p20_full_playthrough.trace.jsonl
# -> PASS ... bytes=99117 records=732 ... covered=boot,title,menu,bar_round,search,result,pause,settings,save,load
python tools\parity\p20_trace_tool.py check-golden --trace analysis\parity\p20_full_playthrough.trace.jsonl `
  --golden analysis\parity\p20_trace_golden.json
# -> PASS golden=p20.full_playthrough trace_sha256=ad0fbdb6...
python tools\parity\p20_build_av_cue_table.py --repo . --check
# -> OK ...\analysis\parity\p20_av_cue_table.json sha256=5c38fa85... bytes=25213
```

Evidence JSON spot-check: 0 absolute drive paths; `result=PASS`,
`counts={passed:63, failed:0, warnings:3, info:2}`, `trace.sha256=ad0fbdb6...`,
`determinism.byte_identical=true`, `av_table.matched_entries=108`/
`derived_entries=109`, `save_load.files` all GVAS/INI with matching sha256+size,
`standalone_summary.missing_counters` = the 6 string counters.

## Handoff / Next steps

Owner agent-44 / integrator:

1. **Merge p86 scoring and regenerate** (`origin/agent-5/p86 @3249452b`, 5
   expected conflicts per agent-5): the pushed trace is pre-p86
   (`session_trace_hash 18ab32864d7c9869`, `result_status_rows=6`,
   `victory_coin +200`). After merging, rerun `dg_playthrough`, regenerate
   `analysis/parity/p20_full_playthrough.trace.jsonl`,
   `analysis/parity/p20_trace_golden.json`,
   `analysis/parity/p20_av_cue_table.json` (if changed), update
   `docs/parity_playthrough.md` counters and `reports/tasks/p20.md`, then have
   agent-47/31/35 re-audit.
2. **Refresh `docs/parity_playthrough.md` save section** (lines 29 and 270-271
   still say r28 PersistenceService/DGRS `save/profile.sav`+`config/settings.sav`
   ticks 2650-2652; actual pushed code/trace = p73 GVAS `GameData.sav` +
   `SystemData.sav` + `GameUserSettings.ini`, 8 save records at ticks
   0/2489/2651/2652/2653/2671/2672/2673 and event 2674). Also commit
   `reports/tasks/p20.md` (currently absent on `a35c7023`).
3. **Non-dispatched table exception**: `CS_EVENT_END10_00` order 60 PlayBGM
   asset `/Game/Bacchus/Audio/BGM/SC_bgm210_Once` is absent from
   `audio_cue_manifest.json`; owner table cue `SC_bgm210_Once` (no `loop`)
   differs from path-derived `bgm/SC_bgm210_Once` + loop=true. Resolve or
   document explicitly so the full table is 109/109 consistent.
4. Optional: include the six string counters (`session_trace_hash`,
   `search_log_hash`, `av_cue_table_sha256`, `save_profile_sha256`,
   `save_system_sha256`, `save_settings_sha256`) in standalone `summary.json`
   for parity with the trace summary record.

Post-merge verification command (my tool, new files pushed on
`agent-8/help-p20`):

```powershell
python tools\parity\p20_agent8_validate.py `
  --trace analysis\parity\p20_full_playthrough.trace.jsonl `
  --summary <fresh-run>\summary.json --save-dir <fresh-run>\save_state `
  --repo-root . --json-out <evidence>.json
```

After the owner pushes a post-p86 branch I will rebuild from the new sha,
rerun the two-run determinism check, the validator and all gates above, and
update the evidence JSON; no unresolved playable-path correctness issue was
found on `a35c7023` beyond the pre-p86 scoring merge and documentation drift
listed above.
