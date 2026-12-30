# p20 — helper agent-22: p86 merge, post-p86 host playthrough trace, golden pins and verification

## Summary

Completed the p20 helper slice on branch `agent-22/help-p20` (base
`origin/agent-44/p20` @ `a35c7023`, merged with `origin/agent-5/p86` @
`3249452b`):

1. Imported the owner WIP snapshot (`a0efbd5e`, `src/playthrough/**` and
   artifacts byte-identical to pushed `origin/agent-44/p20` @ `a35c7023`) and
   merged `origin/agent-5/p86` (`5a463ef7`), resolving conflicts in
   `src/gameplay/main_game_session.{h,cpp}`, `src/scoring_ui/*`,
   `tests/gameplay/*`, `tests/scoring_ui/*` and docs. Took the newer p20 base
   for session-controller transitions/policies and p86's recovered
   scoring/result paths (no synthetic victory-coin hook).
2. Refreshed merged golden pins and regenerated the reference trace:
   `tests/gameplay/test_main_game_session_scenario.cpp` now pins 559 entries /
   `f142f4eacaa64e57` (seed 12345: `9e84f08d4bc2958c`), `analysis/gameplay/
   r15_full_round_trace.txt` regenerated (33,221 B, SHA-256
   `7662038d4acb948beee98780554befe166f233385a714f372ceadff3ed398107`), and
   `tests/scoring_ui/test_scoring_ui.cpp` game-over level-up `bound_hash` pin
   updated to `0xC866C7E61C84218F` (semantic/text/visibility checks unchanged).
3. Rebuilt `dg_playthrough` and regenerated `analysis/parity/
   p20_full_playthrough.trace.jsonl` + `p20_trace_golden.json`: **732 records**
   (header + 730 body + summary), **99,102 B**, SHA-256
   `8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8`,
   final tick 2674, final screen `load`; two fresh runs byte-identical.
4. Updated `docs/parity_playthrough.md` and `docs/gameplay/session_controller.md`
   to the post-p86 merged behavior, recovered p73 GVAS/INI saves (replacing
   stale pre-p86/DGRS text), and exact observed test/audit results; strengthened
   `tests/playthrough/test_playthrough.cpp` with post-p86 trace assertions.
5. Full host build + test run: **184/184 ctest tests passed**, plus **68 Python
   parity tests OK (1 skipped)** and all p20 validators/golden checks pass.

Commit list on `agent-22/help-p20`:
`a0efbd5e` (owner WIP snapshot import), `5a463ef7` (p86 merge + pin refresh),
`06da8fde` (post-p86 trace/golden/docs/test assertions), plus this report.

## Findings

- **Merged p20+p86 session golden is 559 entries / `f142f4eacaa64e57`, not
  p86-only 547 / `9b591e95711a7b4e`.** p86 `3249452b` branched from
  `b6fd9a2f`; alone it pins 547 entries / `9b591e95...` (CLI 31,956 B). The p20
  base @ `a35c7023` already includes newer recovered p15/p16 session/bar-rule
  and policy changes and pinned 559 entries / `18ab32864d7c9869`. Merging both
  yields 559 entries / 32 ticks / FNV `f142f4eacaa64e57`, CLI 33,221 B SHA-256
  `7662038d...`, seed 12345 hash `9e84f08d4bc2958c` (33,221 B SHAs
  `100da98527588a7441a9390d03d1fe57d97cd8456b6db90651228df9fa4ac34f`). Both
  pins are now asserted in `test_main_game_session_scenario.cpp`.
- **Post-p86 scoring/result behavior verified on the merged trace:**
  `victory_coin` event `base=0 coins=0 resolved=true unresolved=`, `add_coin`
  `amount=0 coin=0->0`, score `bust_bartender_victory_coin` `coins` delta 0
  value 0, `growth_transition` bound=37 status_rows=4 xp_granted=0
  ticks_executed=1, result stage `ui` bound=37 status_rows=4, session 559
  entries / 32 ticks / 1 score record. The host `ScoringHooks::victory_coin_reward`
  seam remains in the API, but the full-round scenario installs no override;
  the recovered p07 U08 `CalcVictoryCoinReward` default runs.
- **Merged trace composition:** `event` 557, `state` 74, `input` 39, `ui` 32,
  `audio` 14, `save` 8, `score` 4, `video` 2, `header` 1, `summary` 1. All ten
  required screens are entered (`boot,title,menu,bar_round,search,result,pause,
  settings,save,load`) plus header-declared `gameplay,video`.
- **Recovered p73 save/load on disk (re-read and value-compared):**
  `GameData.sav` 5752 B SHA-256 `7a3a1ba2acc03c40b250a6670efb455377340b18541ae2462eab9732247961e7`;
  `SystemData.sav` 1869 B `d007c2b837d04c2766c3f941fe713940939fd2419b59345c7b4044ad15c05071`;
  `GameUserSettings.ini` 464 B `e57b3c0a171a7eb0d530e9ef333ab75c9fa200094ec1001c7ca586db60088f83`.
  Formats: GVAS `/Script/Bacchus.BCS_SaveGame`, GVAS
  `/Script/Bacchus.BCS_SystemSaveGame`, INI
  `[/Script/Bacchus.BCS_GameUserSettings]`. The old clean-room DGRS
  `save/profile.sav`/`config/settings.sav` path is gone from the runner and docs.
- **Agent-35 acceptance audit on the merged trace:** 16/18 hard checks PASS,
  including `deliverables.reference_trace_and_golden`,
  `recovered.p86_scoring_conformance`, `trace.audio_projection_matches_table`,
  `trace.save_load_digest_pairs`, `trace.p14_schema_valid`, `trace.canonical`,
  screen coverage and video asset resolution. Remaining two failures:
  1. `deliverables.task_report` — `reports/tasks/p20.md` is still absent on
     `origin/agent-44/p20` @ `a35c7023`; that is the owner's task report, not a
     helper artifact (helpers must not write other agents' reports).
  2. `recovered.module_linkage` — the audit expects `dg_persistence` and
     `dg/persistence/service.hpp`, which is the wave-3 clean-room DGRS
     service. The real-port runner correctly links `dg_save` and includes
     `dg/save/bcs_save.hpp` + `bcs_paths.hpp` + `bcs_settings_ini.hpp` for the
     recovered p73 GVAS/INI format; linking DGRS would be a regression. The
     audit's `save_schema_clean_room_dgrs` gap text (claiming
     `save/profile.sav` 3577 B / `config/settings.sav` 1144 B) is likewise
     stale and contradicted by the merged trace's `save_load_digest_pairs`
     PASS. Its 8 advisory gaps remain documented below.
- **Agent-47 scoring-flow audit on the merged trace:** **78/79 checks pass**;
  the only failure is its hard-coded pre-merge p86 session hash
  (`expected '9b591e95711a7b4e', got 'f142f4eacaa64e57'`). All scoring,
  result, growth and save checks pass; the audit constant needs updating to
  the merged 559-entry golden or parameterizing.
- **p14 parity gate:** `run_parity.py validate --trace ...` VALID (records=732,
  source=port, scenario=p20.full_playthrough, all 12 header screens).
  `run_parity.py gate --require-original --repo-root .` still reports
  `original_loaded=0` (FAIL) because the 6-entry manifest is intentionally left
  synthetic (owner instruction); helper a1's three `source: original` p02/p49
  goldens are reference-only (`gate=false`) and `import_original_capture.py
  check` PASSes (p02.full_flow 27,434 B/178 rec; p49.boot_title 6,920 B/32 rec;
  p49.late_flow 17,896 B/106 rec). The gate's 6 synthetic entries replay with
  0 mismatches.

## Changes

- `src/gameplay/main_game_session.{h,cpp}`: merged p20 base + p86 recovered
  scoring removal of the synthetic victory-coin hook; kept newer p20
  transition/evidence/default policies (`default_session_policies` now only
  installs `suggest_rules_fast_path`, `accept_fam_rule_suggestion`,
  `retry_open_level_options`, `retry_text_override_key`, `retry_text_hidden`).
- `src/gameplay/scoring.{h,cpp}`, `src/scoring_ui/scoring_ui.{h,cpp}`: p86
  recovered scoring/result implementations (p86-side content).
- `tests/gameplay/test_main_game_session_scenario.cpp`: merged pins 559 entries /
  `f142f4eacaa64e57` / seed 12345 `9e84f08d4bc2958c`.
- `tests/scoring_ui/test_scoring_ui.cpp`: game-over level-up `bound_hash`
  `0xD5309DC9D32046AB` -> `0xC866C7E61C84218F` with comment (p86 pin predates
  newer p20-base UI runtime template-child naming/deferred recompute;
  semantic/text/visibility assertions unchanged).
- `tests/playthrough/test_playthrough.cpp`: added post-p86 assertions for
  summary counters (`body_records=730`, `records=732`, `final_tick=2674`,
  `session_entries=559`, `session_ticks=32`, `session_trace_hash=
  f142f4eacaa64e57`, `result_bound=37`, `result_status_rows=4`,
  save sizes 5752/1869/464), `victory_coin` detail, `growth_transition`
  status_rows/bound/xp/ticks and `bust_bartender_victory_coin` score delta/value
  0.
- `analysis/gameplay/r15_full_round_trace.txt`: regenerated merged reference
  (559 entries, 33,221 B, SHA-256 `7662038d...`); byte-identical to fresh
  `dg_gameplay_session_trace.exe full_round` output.
- `analysis/parity/p20_full_playthrough.trace.jsonl`: refreshed merged trace
  (732 rec, 99,102 B, SHA-256 `8b579471...`); header evidence pins merged
  session hash `f142f4eacaa64e57`, search log hash `6851bd110e522968`, p73
  GVAS/INI saves.
- `analysis/parity/p20_trace_golden.json`: regenerated by
  `p20_trace_tool.py golden` (trace_sha256 `8b579471...`, 99,102 B, 732 rec,
  save/load pairs 5752/1869/464 B with matched digests).
- `docs/parity_playthrough.md`: rewritten post-p86 (stage table, 732/730/2674
  composition, p86 zero-coin/4-row semantics, recovered GVAS/INI save table,
  559-entry session evidence, fresh validations, exact test counts and explicit
  limitations incl. EventScript VM gap and unverified byte parity).
- `docs/gameplay/session_controller.md`: updated stale pre-p86 pins/text
  (559/`f142f4eacaa64e57`, CLI 33,221 B `7662038d...`, seed 12345
  `9e84f08d4bc2958c`, no synthetic coin hook, hooks/default-policy wording,
  test counts).
- `reports/helpers/p20-agent-22.md`: this report.

## Verification

Toolchain: MinGW-w64 g++ 14.2.0 (`C:\mingw64\bin\g++.exe`), CMake 3.31.6,
Ninja 1.13.2, Python 3.12.10, host `build/host` Release with `DG_BUILD_TESTS=ON`.

Build and full host test suite:

```powershell
cmake --build build/host -j 8
# exit=0 (379 build steps, no errors)

ctest --test-dir build/host -j 8 --output-on-failure
# 100% tests passed, 0 tests failed out of 184 (27.10 s)
```

Direct target evidence:

- `dg_playthrough_tests.exe`: `2 test(s) run, 0 failed`
  (`playthrough.compose_full_flow`, `playthrough.option_validation`).
- `dg_gameplay_session_tests`: **29/29 passed** (after golden pin refresh).
- `dg_scoring_tests` **17/17**, `dg_scoring_recovered_tests` **414/414 vectors +
  19/19 NaN/SSE checks**, `dg_scoring_ui_tests` **11/11**,
  `dg_scoring_ui_p16_agent29_tests` **10/10**,
  `dg_p16_agent47_scoring_facade_tests` **8/8**.
- ctest includes `gameplay.scoring`, `gameplay.scoring_recovered`,
  `gameplay.p16_agent47_scoring_facade`, `gameplay.scoring_ui*` and
  `dg_playthrough_tests` / `dg_playthrough_cli` (all passed in 184/184).

Playthrough determinism (two fresh output/save dirs):

```powershell
build\host\bin\dg_playthrough.exe --repo-root . --out $env:TEMP\p20_a22_final_run1 `
  --trace $env:TEMP\p20_a22_final_run1\trace.jsonl --summary $env:TEMP\p20_a22_final_run1\summary.json
# ok=1 records=732 body_records=730 final_tick=2674 final_screen=load
# sha256=8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8
```

`run1` and `run2` traces are both 99,102 B with identical SHA-256
`8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8`.
On-disk save files in `save_state/`: `GameData.sav` 5752 B `7a3a1ba2...`,
`SystemData.sav` 1869 B `d007c2b8...`, `GameUserSettings.ini` 464 B `e57b3c0a...`
(all matched the trace digests).

Validators:

- `python tools\parity\p20_trace_tool.py validate --trace ... --expect-sha256
  8b579471... --expect-bytes 99102` ->
  `PASS trace=trace.jsonl sha256=8b579471... bytes=99102 records=732 source=port scenario=p20.full_playthrough covered=boot,title,menu,bar_round,search,result,pause,settings,save,load`
- `python tools\parity\p20_trace_tool.py determinism --trace run1 --trace run2` ->
  `PASS determinism runs=2 identical=true sha256=8b579471... bytes=99102 records=732`
- `python tools\parity\p20_trace_tool.py check-golden --trace ... --golden
  analysis\parity\p20_trace_golden.json` ->
  `PASS golden=analysis/parity/p20_full_playthrough.trace.jsonl trace_sha256=8b579471... bytes=99102 records=732`
- `python tools\parity\run_parity.py validate --trace ...` ->
  `VALID trace=... records=732 source=port scenario=p20.full_playthrough screens=boot,title,menu,bar_round,gameplay,search,result,save,load,settings,pause,video sha256=8b579471...`
- `python tools\parity\p20_build_av_cue_table.py --check` ->
  `OK ... analysis/parity/p20_av_cue_table.json sha256=5c38fa85d3e4673ab0ca9f325ae587b1425e187e7822a691fd504bc08efff052 bytes=25213`
- `python -m unittest tests.parity.test_p20_trace_tool
  tests.parity.test_p20_agent21_reference_flow
  tests.parity.test_import_original_capture` ->
  `Ran 68 tests ... OK (skipped=1)`.
- `python tools\parity\import_original_capture.py check` -> `RESULT PASS`
  (3 original goldens).
- `python C:\...\p20_agent35_acceptance_audit.py --repo-root repo --trace ...`
  (helper a35 branch `d52c183d`) -> verdict FAIL, hard checks 16/18 PASS
  (`deliverables.task_report` owner file absent; `recovered.module_linkage`
  stale DGRS expectation), 8 advisory gaps (2 stale: save-schema DGRS text and
  docs-keyword gap after docs update; real ones: EventScript VM, post-title
  inputs, hand-authored stage transitions, growth inputs, audio scope,
  original-golden gate).
- `python C:\...\p20_agent47_scoring_flow_audit.py --trace ...` ->
  `checks passed: 78/79`, sole FAIL `session.trace_hash: expected
  '9b591e95711a7b4e', got 'f142f4eacaa64e57'` (hard-coded pre-merge p86 pin).
- `python tools\parity\run_parity.py gate --require-original --repo-root .` ->
  `PARITY GATE FAIL` only on `require_original=True original_loaded=0`
  (manifest 6 synthetic entries all pass; owner instruction leaves manifest
  untouched).

## Handoff / Next steps

- Owner a44: merge `agent-22/help-p20` (or cherry-pick `a0efbd5e` / `5a463ef7` /
  `06da8fde`) after reconciling with your local p86 merge; publish the final
  head including `reports/tasks/p20.md` (still absent at `a35c7023`) and
  re-run a35/a47/a31 audits against the new trace SHA `8b579471...` and session
  hash `f142f4eacaa64e57`.
- Audit owners: a47 should update/parameterize `P86_SESSION_TRACE_HASH` from
  `9b591e95711a7b4e` to the merged 559-entry `f142f4eacaa64e57` (or accept
  `--session-hash`); a35 should drop the stale `dg_persistence` /
  `dg/persistence/service.hpp` linkage requirement and `save_schema_clean_room_dgrs`
  text now that p73 `dg_save` BCS GVAS/INI is used (its own trace
  `save_load_digest_pairs` check already passes), and likewise stop
  unconditionally emitting the docs-keyword gap.
- Real unresolved gaps to close next: link the recovered EventScript VM
  (`dg_event_runtime`/`dg_story`) and drive the composed flow through it so
  audio cue ordering/wait timing, conditional/stop cues and stage transitions
  come from execution; make post-title stages input-driven instead of six
  hand-authored `state replace` records at fixed ticks (2550/2570/2610/2630/
  2650/2670); use real growth inputs rather than r15 GameOver xp0/level1/
  alcohol0; add screenshot records for the ten screens (p88) and compare to
  p02/p49 originals; diff recovered GVAS/INI bytes against an original save
  capture; and wire the host composition into the PS4/OpenOrbis app flow with
  console evidence (currently host-only, console PENDING).
- Minor follow-up: include the six string digest counters in the standalone
  `summary.json` (currently only the trace summary record has them; all
  digests are in the trace).
