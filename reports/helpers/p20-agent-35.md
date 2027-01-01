# p20 helper — evidence / acceptance audit (agent-35)

Agent: **agent-35** (p20 helper; assignment note at 17:51 UTC: "evidence/acceptance
audit for p20 trace and host flow"). Branch: `agent-35/help-p20`. All work is
new-files-only; no owner or peer file was edited. Two audit phases are recorded
here:

- **Phase A (earlier, 16:27 UTC):** audit of `origin/agent-44/p20` @
  `486a7c44314e754d20c3406ea93e0ad42ccf90a0`. Tool
  `tools/qa/p20_agent35_verify.py`, evidence
  `analysis/parity/p20_agent35_verification.json` (the p20 split-1/4 owner
  `src/playthrough/**` did not exist on that head).
- **Phase B (current, 18:03-18:16 UTC):** audit of the owner's refreshed
  `src/playthrough/**` WIP snapshot (read-only copy taken from agent-44's
  working tree at 18:03 UTC; `origin/agent-44/p20` was still
  `486a7c44314e754d20c3406ea93e0ad42ccf90a0` and the owner WIP was uncommitted
  when this audit ran). Tool
  `tools/qa/p20_agent35_acceptance_audit.py`, evidence
  `analysis/parity/p20_agent35_acceptance_audit.json`.

## Summary

**Phase B verdict on the audited WIP snapshot: FAIL (18/20 hard checks pass;
2 open hard checks + 9 documented gaps).**

What passes (independently built and observed in this environment):

- Owner WIP snapshot built cleanly on base `486a7c44` (MinGW g++ 14.2.0,
  CMake 3.31.6, Ninja Release): `dg_playthrough_tests` 2/2 PASS and
  `dg_playthrough` incremental build 9 steps exit 0 (full 203-target build of
  the same overlay succeeded earlier).
- Deterministic trace: **730 records, 98,170 bytes, SHA-256
  `e5c546ee7c3e3251a3bac46dc034a06427044082c4125db5d2380e0a79ba4246`**,
  byte-identical across two fresh builds/runs with fresh save dirs;
  `final_tick=2673`, `final_screen=load`, `ok=1`.
- Canonical `dg-parity-trace-v1` validation PASS
  (`tools/parity/run_parity.py validate`, 0 errors); agent-7 profile
  `tools/parity/p20_trace_tool.py validate` **9/9 PASS**, `determinism` PASS,
  `check-golden` PASS against `analysis/parity/p20_trace_golden.json`.
- Ten p20 screens covered in both header and state records: `boot, title,
  menu, bar_round, search, result, pause, settings, save, load` (plus
  `gameplay`, `video`). Cue types present: `input 39, event 557, audio 14,
  video 2, ui 32, save 6`; records by type also `state 74, score 4`.
- Save/load digest pairs match on disk for both payload slots: `profile`
  3,577 B sha256 `0f0515a6...` saved tick 2651 / loaded tick 2671; `settings`
  1,144 B sha256 `f8dd4a45...` saved tick 2652 / loaded tick 2672.
- **Audio cues independently verified:** the 14 `audio` records are an exact
  projection of `analysis/parity/p20_av_cue_table.json` (regenerates
  byte-identically, SHA-256
  `5c38fa85d3e4673ab0ca9f325ae587b1425e187e7822a691fd504bc08efff052`, 50
  scripts / 109 entries) for the 5 EventScripts dispatched in the r15 scenario
  (`CS_EVENT_000_00` tick 2571 = 6, `CS_EVENT_010_00` tick 2590 = 2,
  `CS_Battle_Win` tick 2590 = 1, `CS_Battle_Lose` tick 2596 = 2,
  `CS_EVENT_020_00` tick 2601 = 3). I separately read
  `analysis/gameplay/story_bundle.json` and confirmed those 5 scripts contain
  exactly those 14 direct root `PlaySE`/`PlayBGM` commands
  (`outer_export_index == root_export_index`); nested/conditional commands are
  correctly excluded.
- `docs/parity_playthrough.md` (18,798 B, SHA-256 `3fa7a054...`) is present
  and honest: its counts (730/728, per-stage 108/12/577/13/11/3/5, 17 distinct
  EventScripts / 57 `script`+`script_completed` pairs, audio table, save
  digests) match the trace, and it explicitly labels the trace "not an
  original-game capture" and lists audio projection, DGRS save format,
  composition boundaries and host-only scope as limitations.
- The committed reference trace `analysis/parity/p20_full_playthrough.trace.jsonl`
  and `analysis/parity/p20_trace_golden.json` match the fresh run digest.
- Static source audit: `src/playthrough/**` has no clean-room `app_scene` /
  `runtime_app` references and no placeholder/TODO/fallback markers; the
  playthrough target links recovered modules `dg_boot_harness`,
  `dg_gameplay_session`, `dg_search_runtime`, `dg_scoring_ui`,
  `dg_persistence`, `dg_ui`, `dg_scoring`, `dg_save` with no clean-room libs.

Open hard checks (why the WIP snapshot is not yet acceptable):

1. **Pre-p86 scoring adapters (high fidelity blocker).** The trace carries the
   pre-p86 synthetic U08 coin hook: `victory_coin` tick 2590
   `base=100 coins=200 resolved=true unresolved=U08`, score `coins` delta 200,
   and `result_status_rows=6` / 47 UI bindings. `486a7c44`
   `src/gameplay/main_game_session.cpp:2325` still installs
   `victory_coin_reward = [] { return 100; }` ("Host policy for U08"), and
   `tests/scoring_ui/test_scoring_ui.cpp:456` still pins `status_rows >= 6`.
   `origin/agent-5/p86` @ `3249452b` removes that hook and uses the recovered
   p07 U08 default (`scoring.cpp`: `coins_before_multipliers = 0`,
   `unresolved_id = "U08"` only on the unresolved fallback) with
   `tests/scoring_ui/test_scoring_ui.cpp:456` asserting `status_rows == 4`;
   `git merge-base --is-ancestor origin/done/p86 origin/agent-44/p20` is false
   (p86 is not merged). Helper agent-47 reported the same divergence
   independently (5 merge conflicts; session trace hash changes
   `18ab3286... -> 9b591e95...`). The owner needs to merge
   `origin/agent-5/p86` @ `3249452b`, regenerate the trace/reference/golden and
   update `docs/parity_playthrough.md` (`status_rows 6 -> 4`, victory coin
   100/200 -> 0/0, session hash) before the trace is published as final.
2. **`reports/tasks/p20.md` absent** at the time of this audit (owner said it
   is being written); runner, docs, trace and golden deliverables otherwise
   present.

Documented gaps (reported, not hidden; see `gaps` in the JSON):

- `eventscript_vm_not_linked` (high): `dg_playthrough_core` does not link
  `dg_event_runtime`/`dg_story`; audio cues are a recovered p13 table
  projection emitted at script dispatch ticks, not EventScript VM playback.
  Docs limitation 3 states this; the brief's "recovered EventScript ... logic"
  remains partly unmet.
- `post_title_stages_have_no_input_records` (medium): all 39 `input` records
  belong to the boot harness prefix (ticks 0-2549); menu/bar_round/search/
  result/save/load are scripted module calls with no input records.
- `hand_authored_stage_transitions` (medium): 6 post-menu `state replace`
  records at fixed tick bases (2550, 2570, 2610, 2630, 2650, 2670) are emitted
  by the composition, not one recovered state machine; stages run as
  independent recovered scenarios.
- `save_schema_clean_room_dgrs` (medium): save/load uses the port's clean-room
  DGRS `PersistenceService`, not original UE save layout; load re-hashes the
  same files after equality checks.
- `original_golden_gate_status` (medium): p02/p49 original goldens are
  reference-only (`gate=false`); no port trace is diff-gated to an original.
  Helper agent-1's 3 `add-golden` commands make `gate --require-original` pass
  6/6 synthetic + 3 original loaded in my worktree (manifest SHA-256
  `accc66b5...`); owner tree manifest is unchanged (`5694ad07...`, 0 original
  entries), so the owner must decide whether to commit those originals entries.
- `audio_cue_semantics_scope` (medium): 14 cues from 5 of 17 dispatched
  scripts only; no audio for boot/title/menu/search/result/save; conditional,
  `StopSE`/`StopBGM`, movie and intra-script Wait timing not modelled.
- `growth_transition_inputs` (low): result growth bind event tick 2630 uses
  `total_xp_before=0 xp_granted=0 level=1->1 status_rows=6 bound=47`, mirroring
  the r15 loss-round GameOver trace (session `add_battle_xp` at 2601 also
  `xp=0`); not an invented value, but it is a scenario input, not derived from
  the search stage.
- `docs_honesty_keywords` (low): automated keyword heuristic only; manual
  review found the limitations documented (see above).

Phase A (the earlier 16:27 UTC 486a7c44 audit) was **BLOCKED** and is retained
as historical evidence: the 486a7c44 app shell had no `src/playthrough/**`, its
scripted `dg_runtime` flow lacked menu/bar_round/search/result/save-load and
used clean-room `app_scene` cards; raw JSONL was rejected by p14
(`+3226` errors); strict placeholder scan reported 45 blockers / 36 warnings
across 271 files; `--require-original` failed with 0 originals in the manifest.
Phase B shows the split-1/4 runner now covers those stages with recovered
modules; the remaining blockers are listed above.

## Changes

New files only (no edits to owner/peer files, docs, manifests or main):

1. `tools/qa/p20_agent35_acceptance_audit.py` — deterministic acceptance audit
   for a candidate tree + built `dg_playthrough` binary. Runs two fresh builds
   into isolated dirs, enforces 20 hard checks (deliverables, canonical trace,
   p14 schema, 10-screen header+state coverage, cue types, audio cue resolution
   + exact table projection + table regeneration from p13 recovery, video
   inventory lookup, save/load digest pairs incl. on-disk digests, recovered
   module linkage, no placeholder/clean-room markers, p86 scoring conformance,
   reference trace/golden match), and reports 9 gap classes with evidence.
   Exits 0 PASS, 2 FAIL, 1 error; `--self-test` passes; `--trace` audits an
   existing trace without rerunning. The tool file is 52,909 bytes, SHA-256
   `2f0124a60cfb21fcf5b8e05f6fda8883b4abb1fb7b6c3193b4a64c22c94f5648`
   (it is not part of the candidate tree hash list).
2. `analysis/parity/p20_agent35_acceptance_audit.json` — committed JSON
   evidence (36,540 bytes, SHA-256
   `274a285a07980a05e80a97c3c0c94354b0fa161c0f82812b8c50678410d9e7df`) for
   the audited WIP snapshot: source hashes, binary hash, runs, trace analysis,
   AV cue / p86 audits, hard checks and gaps. Contains no host paths, no
   timestamps and no work-dir names.
3. `reports/helpers/p20-agent-35.md` — this report (Phase A summary retained;
   Phase B audit added).
4. Phase A files retained on the branch: `tools/qa/p20_agent35_verify.py` and
   `analysis/parity/p20_agent35_verification.json` (53,331 bytes) for the
   earlier 486a7c44 audit.

No original game files, binaries, media or secrets are committed.

## Verification

Snapshot provenance (read-only copy from `C:\dgps4-a44\repo` at 18:03 UTC;
`origin/agent-44/p20` was still `486a7c44314e754d20c3406ea93e0ad42ccf90a0`):

| file | bytes | sha256 |
| --- | ---: | --- |
| `src/playthrough/playthrough.cpp` | 55,367 | `c9bde597ce87f0cac93f8c22e3ac6b823a0a0307d36e800b11d3954508d15581` |
| `src/playthrough/playthrough.h` | 5,043 | `644f5fa450b62183d39abc9cf6ace0c2ddc1037ee72db3adf1e5ba03da96988e` |
| `src/playthrough/playthrough_main.cpp` | 6,280 | `334d21d11f4f5a59a5a421447560f117a35d3927ea173ffe53ac6f71c80cc55f` |
| `src/playthrough/CMakeLists.txt` | 1,076 | `c7cf0b0b1bb239455c466a3734937fa68d68c5b31ddc776fad40d0970f0f574f` |
| `tests/playthrough/test_playthrough.cpp` | 8,506 | `dbec7a85bd81c8bf45e8fb3c1393849fb595f52c7d6f174abb8a072454447d92` |
| `tests/playthrough/CMakeLists.txt` | 1,221 | `5f7f3cd0677dd0118bc9d077b5b3d981d9901a8604af1259e0097780dbd24f85` |
| `tools/parity/p20_build_av_cue_table.py` | 8,270 | `c775d00359633040258c51cda2a5ddfc5d7357fa17a9fb7d125967c8dc8b0bb1` |
| `analysis/parity/p20_av_cue_table.json` | 25,213 | `5c38fa85d3e4673ab0ca9f325ae587b1425e187e7822a691fd504bc08efff052` |
| `docs/parity_playthrough.md` | 18,798 | `3fa7a054552ba7f4326441b7c5a7cf017c9a8d8f7ac62dcf62248cc76c95f813` |
| `analysis/parity/p20_full_playthrough.trace.jsonl` | 98,170 | `e5c546ee7c3e3251a3bac46dc034a06427044082c4125db5d2380e0a79ba4246` |
| `analysis/parity/p20_trace_golden.json` | 2,133 | `063160e794002bd7db402018614da5a2cc51dc34943b74627e3d43d24b3db2bb` |
| `tools/parity/p20_trace_tool.py` (a7) | 32,932 | `e96de44c7d5034a53a13c1410e10d4130f1584c5408fb9132b8250c83addb057` |
| built `dg_playthrough.exe` | 5,316,154 | `4324241ba41cc84aef4143a474b9bc930ecaee1f7230a0b4a31f998cd79d240e` |

Commands run (all outputs observed in this environment):

```powershell
# overlay snapshot onto detached worktree C:\dgps4-a35\wt-p20-owner35
# (base origin/agent-44/p20 486a7c44 + CMakeLists add_subdirectory lines);
cmake -S C:\dgps4-a35\wt-p20-owner35 -B C:\dgps4-a35\build-p20-owner35 -G Ninja `
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe -DDG_BUILD_TESTS=ON
cmake --build C:\dgps4-a35\build-p20-owner35 --target dg_playthrough dg_playthrough_tests -- -j8
# 9 steps, exit 0 (full 203-target build earlier on the same overlay, exit 0)
C:\dgps4-a35\build-p20-owner35\bin\dg_playthrough_tests.exe   # 2/2 PASS
C:\dgps4-a35\build-p20-owner35\bin\dg_playthrough.exe --repo-root C:\dgps4-a35\wt-p20-owner35 `
  --out C:\dgps4-a35\p20-owner35b-run1 --trace ...\trace.jsonl --summary ...\summary.json
# run1 and run2: ok=1 records=730 body_records=728 final_tick=2673 final_screen=load
# sha256=e5c546ee... (both identical)

cd C:\dgps4-a35\wt-p20-owner35
python tools\parity\run_parity.py validate --trace C:\dgps4-a35\p20-owner35b-run1\trace.jsonl --json
#   pass=true, records=730, final_screen=load, sha256=e5c546ee...  (exit 0)
python tools\parity\p20_trace_tool.py validate --trace ...\trace.jsonl --json
#   9/9 checks true (schema, canonical, source_port, summary_ok, header_screens_coverage,
#   state_screen_coverage, boot_entry, save_load_roundtrip, cue_coverage); cues audio=14
python tools\parity\p20_trace_tool.py determinism --trace <run1> --trace <run2>
#   PASS runs=2 identical=true sha256=e5c546ee... records=730
python tools\parity\p20_trace_tool.py check-golden --trace analysis\parity\p20_full_playthrough.trace.jsonl `
  --golden analysis\parity\p20_trace_golden.json
#   PASS golden=p20.full_playthrough trace_sha256=e5c546ee... records=730
python tools\parity\import_original_capture.py add-golden-commands   # 3 ADDED (p02.full_flow, p49.boot_title, p49.late_flow)
python tools\parity\run_parity.py gate --require-original            # exit 0 (6/6 synthetic + 3 original loaded)
python tools\parity\p20_build_av_cue_table.py --check
#   OK ... sha256=5c38fa85... bytes=25213  (exit 0)

cd C:\dgps4-a35\repo
python tools\qa\p20_agent35_acceptance_audit.py --self-test   # {"self_test":"PASS","checks":4}
python tools\qa\p20_agent35_acceptance_audit.py `
  --repo-root C:\dgps4-a35\wt-p20-owner35 `
  --binary C:\dgps4-a35\build-p20-owner35\bin\dg_playthrough.exe `
  --work-dir C:\dgps4-a35\p20-a35-audit-work `
  --out analysis\parity\p20_agent35_acceptance_audit.json
#   verdict=FAIL, 18/20 hard checks PASS, 2 FAIL (deliverables.task_report,
#   recovered.p86_scoring_conformance), gaps=9; exit 2
```

Additional independent checks: `src/gameplay/main_game_session.cpp` in the
overlay contains the synthetic hook at lines 2323-2326; `git show
origin/agent-5/p86:src/gameplay/main_game_session.cpp` has no
`victory_coin_reward = ... return 100` hook (line 2327 comment: "p86: no host
coin override hook") and `origin/agent-5/p86:src/gameplay/scoring.cpp` defaults
`coins_before_multipliers = 0`; `git show origin/agent-5/p86:tests/scoring_ui/test_scoring_ui.cpp:456`
asserts `status_rows == 4` while `486a7c44` asserts `>= 6`; `git merge-base
--is-ancestor origin/agent-5/p86 origin/agent-44/p20` -> exit 1. Trace scan
found no backslash/`C:/` paths, no 2026 dates, no Users/AppData strings; the
standalone `summary.json` SHA-256 matches the trace file, and its integer
counters are a subset of the trace summary record (the three string counters
`session_trace_hash`, `search_log_hash`, `av_cue_table_sha256` appear in the
trace summary but not in `summary.json`).

## Handoff / Next steps

1. **Owner agent-44:** merge `origin/agent-5/p86` @ `3249452b` (helper a47
   reported the 5 conflicts and expects post-merge `status_rows=4`,
   `victory_coin base=0 coins=0 resolved=true unresolved=''`, session trace
   hash `9b591e95...`), rebuild, regenerate
   `analysis/parity/p20_full_playthrough.trace.jsonl` +
   `p20_trace_golden.json`, update `tests/playthrough/CMakeLists.txt` regex
   pins and `docs/parity_playthrough.md` (status rows / victory coin / session
   hash), add `reports/tasks/p20.md` with the required sections, and commit all
   still-untracked files (`src/playthrough/**`, `tests/playthrough/**`,
   `analysis/parity/p20_av_cue_table.json`, `p20_full_playthrough.trace.jsonl`,
   `p20_trace_golden.json`, `p20_original_goldens.json`,
   `tools/parity/p20_build_av_cue_table.py`, `import_original_capture.py`,
   `tools/parity/goldens/originals/**`, `tests/parity/test_import_original_capture.py`,
   docs, report) and push `agent-44/p20`. Decide whether to commit agent-1's 3
   original golden entries into `tools/parity/goldens/manifest.json` (my
   worktree manifest `accc66b5...` passes `--require-original`; owner manifest
   `5694ad07...` has no original entries).
2. **Re-run acceptance audit on pushed head:**
   `python tools/qa/p20_agent35_acceptance_audit.py --repo-root <clean clone of pushed head> --binary <built dg_playthrough.exe> --out analysis/parity/p20_agent35_acceptance_audit.json`
   — target `verdict=PASS` (all 20 hard checks), with the 9 gaps either fixed
   or retained as explicitly documented limitations in `docs/parity_playthrough.md`.
3. **Later waves / follow-ups (not p20 owner blockers if documented):** wire
   the EventScript VM + presentation sink so audio cues come from execution
   rather than table projection (conditional/stop cues, Wait timing); recover
   the original save layout so profile/settings digests can be compared with
   originals; add p88 screenshot parity; wire the composition into the
   PS4/OpenOrbis app path and run on console CI/hardware (console PENDING).
4. **Helpers a8/a9/a31/a47/a22:** re-verify the post-p86 pushed sha; a47's
   scoring audit expects `status_rows=4`, victory coin 0/0 and session hash
   `9b591e95...`; my audit tool can be reused as-is (it reads the pushed tree
   only).
