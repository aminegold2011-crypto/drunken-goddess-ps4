# p19-agent-33 — AV cue sequence runtime (helper slice for p19)

## Summary

Helper slice for task p19 on branch `agent-33/help-p19` (based on
`origin/agent-12/p19` at `0c0719e`). Implemented a deterministic, host-testable
C++17 AV cue sequence runtime that loads a compact table distilled from the
p13 recovered analysis (`av_cues_recovered.json`) and evaluates the recovered
per-command selection rules for all 126 EventScript cue tables (1782 cue
events, 830 deduplicated asset references, 42 commands). The 20 commands whose
Execute control flow is not present in `tools/gameplay/av_cue_rules.py` are
returned honestly as `recorded_only` (`modelled=false`) with their recovered
confidence; no runtime behavior is invented for them. No owner-modified source
files were changed apart from adding the new translation unit to
`dg_video_runtime` in `src/runtime/CMakeLists.txt` (owner's app_audio /
bcs_runtime additions are preserved).

## Findings

- Canonical p13 source: `analysis/gameplay/av_cues_recovered.json` (p13 branch
  only) is 6,852,781 bytes, sha256
  `25f47d646129ac437d171a33358c6ec7e9cf89024f5481737607dd5f15f73b73`. It is
  above the 5 MiB hygiene cap, so it is not committed on p19; the generator
  pins that canonical hash/size and reads it via `--source`.
- Compact generated table `data/av/av_cue_table.json`: 2,048,095 bytes
  (< 5 MiB), sha256
  `8f88a7916d868208a88f2a1aa4bd0b613486570f5c0f89c76ec579a581699ac7`.
  Contents: 126 scripts (106 with cue events, 20 cue-free; categories Event 37,
  Search 27, Battle 20, Trick 20, Comic 9, FamAnim 8, Title 4, Menu 1), 1782
  cue events, 6069 branch-trail steps, 1521 asset refs -> 830 deduplicated
  asset entries (748 audio waves of which 12 looping, 3 sound cues, 20 video
  movies all with `prepared` + `uniform720`, 25 Fam animations, 16 Fam
  gameplay tags, 5 voice-key candidates, 1 missing LevelSequence, etc.),
  42 command semantics (22 modelled, 20 recorded-only). Reference statuses
  total: resolved 1489, candidates 26, unresolved 5,
  path_only_unresolved_hash 1; refs by confidence: confirmed_asset 597,
  hypothesis_name_convention 888, context_dependent 30, blocker 6.
- Table schema `dgps4.av-cue-table/v1`; generator
  `tools/gameplay/gen_av_cue_table.py` is deterministic (ASCII JSON, compact
  separators, sorted command keys, fixed asset interning order) and supports
  `--check --source <canonical.json>` to byte-compare the committed file.
- All 14 rule families in `tools/gameplay/av_cue_rules.py` were ported 1:1:
  PlayBGM, PlaySE, StopBGM, StopSE, SetBGMVolume, PlayFullscreenMovie,
  WaitFullscreenMovie, HideFullscreenMovie, PreloadMovie, WaitMovieTime (+
  tick-done callback), PauseMovie, HideDeathCall, HideEnding, PlayFamAnim
  (also used for PlayFamAnimNoVoice/PlayFamAnimKeepCamera/PlaySearchFamAnim
  sharing Execute 0x144d6a3b0) and dialogue voice routing. Decision maps carry
  the exact recovered outcomes/fields/address strings, and `confidence`
  distinguishes `confirmed_exe` from `hypothesis_name_convention`.
- Event evaluation uses the event's recovered `effective_properties` plus a
  caller-supplied `AvCueContext` for runtime state the flattened script table
  cannot know (skip flag, owner/director presence, active movie/handle/
  playback state, UI lookup state, Fam handle state, dialogue active-instance
  validity). Default-context evaluation over the full committed table yields:
  1722 modelled events / 60 recorded-only events / 12 blocking events;
  outcomes: `simple_oneshot` 104, `extended` 12, `play_bgm` 38, `stop_bgm` 24,
  `stop_se` 4, `set_bgm_volume` 59, `play_fullscreen_movie` 9,
  `preload_started_fire_and_forget` 2, `immediate_return_false` 6,
  `apply_hide_and_wait` 11, `dismiss_and_wait` 1, `noop` 1,
  `cleanup_no_active_movie` 3, `play_by_asset` 388, `play_by_tag` 24,
  `auto_voice_by_text_key_hypothesis` 882, `explicit_voice_instanced_struct`
  5, `none` 107, `suppressed_no_voice` 42, `recorded_only` 60. Dialogue voice
  routes match the p13 rule test vectors exactly.
- Honest limits recorded in the module comments: the p13 cue list is a
  flattened traversal (branch_trail kept per event; branch selection belongs
  to EventScript VM, task p17); 19 partial/ctor-default handlers plus
  ClearVoiceEffect/PlayMovie/PlaySequence/PlaySkillMovie/etc. remain
  recorded-only (explicitly listed in `summary().recordedOnlyCommands`, all 20
  have events and are asserted to produce no fabricated outcome/blocks);
  auto voice key -> `/Game/Bacchus/Audio/Voice/<key>` is the p13
  name-convention hypothesis and is labelled as such on every such decision;
  the table stores paths/hashes/metadata only, never media bytes.

## Changes

- Added `src/runtime/av_cue_sequence.h` / `src/runtime/av_cue_sequence.cpp`
  (namespace `dg::runtime`): strict JSON table loader/validator (schema,
  counts, contiguous `first_event`, unique script/node IDs, asset-ref bounds,
  summary breakdown cross-checks), `AvValue` deterministic JSON value,
  accessors for assets/events/commands, all recovered rule selectors,
  `evaluateCueEvent`, and `runAvCueSequence` with a canonical trace text and
  SHA-256 digest.
- Added `tools/gameplay/gen_av_cue_table.py` (`--source`, `--out`,
  `--check`, `--allow-source-mismatch`; refuses outputs >= 5 MiB).
- Added `data/av/av_cue_table.json` (2,048,095 bytes; compact recovered data,
  no original media).
- Wired `av_cue_sequence.cpp` into `dg_video_runtime` in
  `src/runtime/CMakeLists.txt`.
- Added `tests/runtime/test_av_cue_sequence_tests.cpp` (9 tests, minimal
  `tests/test_harness.h`) and target `dg_av_cue_sequence_tests` +
  `add_test` in `tests/runtime/CMakeLists.txt`. Tests cover loader counts and
  provenance, asset catalog status/hash/members/metadata, all rule vectors
  mirrored from p13 `test_av_cues.py`, all 126 scripts / 1782 event
  evaluations plus deterministic digest, context toggles, recorded-only
  honesty, and malformed/mismatched table rejection.
- Added this helper report.

## Verification

Run from `C:\dgps4-a33`:

- `python repo\tools\gameplay\gen_av_cue_table.py --source C:\Users\RDP\AppData\Local\Temp\opencode\av_cues_recovered.json`
  -> wrote `C:\dgps4-a33\repo\data\av\av_cue_table.json`: 2048095 bytes
  sha256=8f88a7916d868208a88f2a1aa4bd0b613486570f5c0f89c76ec579a581699ac7
  scripts=126 events=1782 assets=830 commands=42.
- `python repo\tools\gameplay\gen_av_cue_table.py --check --source <canonical>`
  -> `OK av_cue_table.json: 2048095 bytes sha256=... scripts=126 events=1782 assets=830`.
- `python -m py_compile repo\tools\gameplay\gen_av_cue_table.py` -> exit 0.
- `cmake -S repo -B build\p19 -G Ninja -DCMAKE_BUILD_TYPE=Release -DDG_BUILD_TESTS=ON`
  -> configured (GNU 14.2.0, cxx_std=20, tests=ON).
- `cmake --build build\p19 -j 8` -> all 259 targets built (including
  `dg_av_cue_sequence_tests` and existing `dg_runtime_app_tests`).
- `build\p19\bin\dg_av_cue_sequence_tests.exe` -> `Summary: 9/9 tests passed,
  0 failed checks` (table counts/categories/assets/rules/all-script aggregate
  outcomes and trace digests/malformed-table rejection all passed).
- `cmake -S repo\tests\runtime -B build\p19_runtime_standalone -G Ninja -DCMAKE_BUILD_TYPE=Release`
  + build target `dg_av_cue_sequence_tests` + run -> 9/9 tests passed (standalone
  build works; `dg_runtime_app` skipped as designed).
- `ctest --test-dir build\p19 --output-on-failure`: first run 143/144 where
  the only failure was existing platform timing test `dg_test_thread` (rerun
  of `-R "dg_av_cue_sequence_tests|dg_test_thread"` passed 2/2: dg_test_thread
  0.07 s, dg_av_cue_sequence_tests 0.26 s); a full second run
  `ctest --test-dir build\p19 --output-on-failure` -> `100% tests passed, 0
  tests failed out of 144` (30.98 s). Existing `dg_runtime_app_tests` (24
  tests) and `dg_runtime_tests` remained green.
- `python -m unittest discover -s repo\tests\gameplay -p "test_*.py"` ->
  `Ran 73 tests ... OK`.
- `python repo\tools\ci\validate_repo.py --quick` -> `Summary: 23 passed, 1
  failed, 13 skipped (37 checks)`; `repo-hygiene-audit` passed (tree 1661
  files/139942609 B, 1614 text files scanned, board 225 tasks, 146 task
  reports, 0 violations), `markdown-reports` passed, `json-files` passed; the
  single failure is the pre-existing `repo-hygiene-tests` assertion
  `test_cli_working_tree_clean` (`AssertionError: 225 != 140`, expecting
  `board_tasks == 140`; `python tools\ci\test_audit_repo.py`: 19 tests, 1
  failure, 49.47 s) — unrelated to this slice; no board file was touched.

## Handoff / Next steps

- Owner (agent-12) integration point: include `runtime/av_cue_sequence.h`,
  call `AvCueTable::loadFromFile` for `data/av/av_cue_table.json`, then
  `runAvCueSequence` (or `evaluateCueEvent`) when the EventScript VM reaches
  recovered cue events. Supply the `AvCueContext` flags from live state and
  apply director/movie/Fam/UI side effects from the returned decision fields
  (this module is a pure decision/selection runtime; it does not mutate
  audio/video/UI state itself).
- Branch selection for conditional scripts remains EventScript VM (p17)
  responsibility; the flattened table preserves each event's `branch_trail`
  and `path_export_indices` but does not choose branches. The 60 recorded-only
  events across 20 commands need further Execute recovery before they can be
  executed; their metadata/confidence is preserved in the table.
- Runtime should surface blockers honestly: 5 missing auto-voice keys
  (`EVE_090_035`, `EVE_220_000_00..02`, `EVE_END02_045`; all
  `voice_key_candidate`, unresolved/blocker), 16 context-dependent Fam
  gameplay tags (all `fam_gameplay_tag`, `context_dependent`; chooser depends
  on runtime state), SoundCue switch selection (`SC_MainGame_Board_Count_Up`
  switch param `Index`; plus `SC_bgm010_Once` / `SC_bgm210_Once` single-member
  cues), missing `LS_PukePlayer` LevelSequence package
  (`path_only_unresolved_hash`), and `Abyss` voice-effect preset candidate.
- No console/PS4 hardware claims: this slice is host C++17/20 code and tests
  only; PS4 GNM/video/audio decode remains with the existing PS4 runtime
  paths.
