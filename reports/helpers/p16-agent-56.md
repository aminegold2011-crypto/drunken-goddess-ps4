# p16 - Agent-56 helper: independent conformance matrix + residual clean-room gap audit

## Summary

Independent verification and residual-gap audit of the p16 owner head
`origin/agent-60/p16` @ `82049320af660877495aec987cf447d9341f760f`
(branch `agent-56/help-p16`). This head includes the agent-46 C02/B01 + C09
search merge, the owner's strict agent-29 adapter wiring, and the agent-12
recovered-FAM session adapter merge. No files owned by other helpers or the
owner were edited; all artifacts use the new `p16_agent56_*` prefix plus this
report.

Result: the full CTest suite passes **152/152** and every executable
conformance suite passes, including strict agent-29 search conformance
**73/73 with 0 known-open** (the 7 previous B01/final-level known-open cases
are closed), agent-51 search **200/200**, p07 scoring **414/414**, agent-5
scoring **414 + 72/72 (486 records)**, agent-15 FAM parity **136/136**,
agent-32 FAM **867/867**, agent-59 FAM **275/275**, agent-7 result-UI
crosscheck **121/121**, and recovered scoring **414/414 + 10/10 Overkill**.

Three concrete stale-artifact/test gaps were found at this head:

1. `tests/gameplay/test_p16_agent52_generated_data_literals.py` fails 3 of 75
   `test_p16_*.py` tests because it still asserts `files == 5`; the
   `src/gameplay/*_data.inc` glob now has 6 files after agent-12 added
   `p16_agent12_fam_levels_data.inc`. The audit tool itself passes
   (`PASS files=6 raw_literals=14 ... violations=0`).
2. `tools/gameplay/p16_agent59_fam_data_audit.py` reports **21/22 checks**
   with `FAIL dossier_pin`: it pins
   `5d908cc6e22194e0b23206c1ae44cdd335c1ac5e1c55424189bef103108e196a` while
   `analysis/gameplay/fam_runtime_recovered.json` is now `136636` bytes,
   SHA-256 `eeeb9a50d289a86eb28467c1acb44d281eb4408c0d12c4510178395845afe8da`.
3. `p16_agent57_cleanroom_audit.py --diff` reports baseline 231 / current 231
   findings (34 anchors removed/resolved, 112 moved, 0 new findings) but
   **15 new unclassified generic markers** and 180 drift items; the committed
   inventory baseline `0b1f537` is stale (`unittest` skips 1 test).

Residual clean-room wiring gaps (reported, not edited):

- `main_game_session.cpp` now uses the recovered FAM bridge for 3 calls
  (`select_fam_session_skill`, `apply_fam_session_rule_activation`,
  `fam_session_rule_coin_multiplier`) but still calls **9 clean-room `bar::`
  functions** and **7 clean-room `scoring::` functions** on the default path.
- The recovered `scoring.cpp` rebind is still absent at this head (no
  `origin/agent-24/help-p16` branch; owner chat at 12:56:58Z reassigned it to
  agent-44, not merged at audit time). `scoring.cpp` only calls
  `recovered::resolve_retry_button_text` at line 1386.
- Of the **21 recovered FAM functions** declared in `fam_skill_runtime.h`,
  **13 have zero production callers**; the recovered `FamRuleGauge` class has
  zero references outside `fam_skill_runtime.*`. Old g04 FAM runtime
  (`fam_runtime.*`, `fam_runtime_host.*`, `fam_asset_catalog.*`,
  `fam_manifest.cpp`, `fam_render_bridge.*`) remains in the tree with its
  documented chooser/media-loop/render reconstruction fallbacks.
- Search B02 host placement policies, legacy SplitMix64 test RNG, the
  signed-idiv truncation assumption, host `level_win_count` policy, and the
  unresolved glass-label placeholder remain; C09 exact process-wide CRT
  `rand()` call order is still not live-traced (limits stated by agent-46 and
  in `search_collection.cpp:459-461`).

## Findings

### Conformance matrix at owner head `8204932` (all observed on this head)

Full machine-readable evidence is in
`analysis/gameplay/p16_agent56_conformance_matrix.json`.

- Shipping exe pin: `151393064` bytes, SHA-256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
  image base `0x140000000`.
- Build: fresh CMake configure + Ninja Release rebuild of `8204932` in
  `C:\Users\RDP\AppData\Local\Temp\opencode\a56_owner_fresh`
  (152 CTest entries after agent-12/46 additions).
- `ctest -j 8 --output-on-failure`: **100% tests passed, 0 failed out of 152**;
  real 12.57s.
- `python -m unittest tests.parity.test_p16_agent38_parity
  tests.parity.test_p16_agent38_host tests.parity.test_p16_agent38_runner`:
  **Ran 37 tests, OK** (92.113s); the earlier host-compile/stale-pin failures
  are fixed by the agent-50 parity merge.
- `python -m unittest discover -s tests/gameplay -p "test_p16_*.py"`:
  **Ran 75 tests, failures=3, skipped=1**. The 3 failures are all agent-52
  stale file-count assertions (`summary["files"]` expected `5`, actual `6`,
  `PASS files=5` not found in `PASS files=6 ...`). The 1 skip is
  `test_scan_matches_committed_inventory_when_baseline_unchanged` (target
  files changed since baseline `0b1f537`).
- `python tools/gameplay/p07_validate.py --exe`: data hashes 5/5; vectors
  **414/414** units=30; dossier 30/30 (resolved=15 partial=15 blocked=0,
  referenced_vectors=414); constants 106/106; exe 81/81 + data_checks 14/14;
  **OVERALL PASS**.
- `python tools/gameplay/p16_agent4_result_ui_oracle.py --check`: crosschecked
  107 p07 vectors, differences=0 known=0 unexpected=0, **oracle check OK**.
- `python tools/gameplay/p16_agent4_static_audit.py`: **363 checks, 0 failed**
  (layout 99, dossier 80, exe 5, functions 33, ctor 20, overkill 75, signed
  20, level 31).
- `python tools/gameplay/p16_agent5_scoring_conformance.py --harness
  <build>/bin/dg_p16_agent5_scoring_conformance.exe --extra-vectors
  analysis/gameplay/p16_agent5_extra_vectors.json`: harness exit=0
  records=486 parse_errors=0; p07_414 **414/414** PASS; extra **72/72** PASS;
  `[result] PASS`.
- `python tools/gameplay/p16_agent15_fam_parity.py --cpp-exe
  <build>/bin/dg_fam_runtime_tests.exe`: catalog skills=19 levels=5 rounds=111
  drinks=12 cutins=9; vectors=136 groups=14; python 136/136; cpp 136/136;
  **parity ok**; p15 vectors SHA-256
  `1f54e6cd7da042034db0c0a34021cd24f2919a8e91e212807eb9d13f8088c7e8`;
  include SHA-256
  `c0923c7dde1913fda684481033d6b5114c4d380e53068bc11559a622f961c5b3`.
- `<build>/bin/dg_p16_agent32_fam_conformance.exe`: **total=867 passed=867
  failed=0** (alcohol_max 238, cost_scaler 234, weight_scaling 150,
  compare_op64 104, compare_op32 104, combine_categories 37).
- `<build>/bin/dg_p16_agent59_fam_conformance.exe
  analysis/gameplay/p16_agent59_fam_edge_vectors.json`: vector_count=275
  pass_native=275 known_open_divergence=0 unexpected=0; negative controls
  rejected 275/275.
- `<build>/bin/dg_scoring_ui_p16_agent7_crosscheck.exe`: 2/2 tests, 0 failed
  checks; **121/121 handled vectors matched, 0 mismatched** (118 executable +
  3 contract/metadata; 24/145 outside `recovered_result_composition`).
- `<build>/bin/dg_scoring_ui_recovered_tests.exe`: 2/2 tests; **94/414 slice**
  matched (deck=13 signed=9 excess=4 overkill=8 retry=5 levelup=4 setlevel=3
  challenge=5 options=10 plans=3 seq=16 coin_step=6 coin_tick=3 snapshots=5;
  320 out-of-slice).
- `<build>/bin/dg_scoring_recovered_tests.exe`: **414/414 matched, 0 failed**;
  Overkill NaN/SSE checks 10/10.
- `python tools/gameplay/p16_agent51_search_conformance.py --harness
  <build>/bin/dg_p16_agent51_search_conformance.exe --extra-vectors
  analysis/gameplay/p16_agent51_extra_vectors.json`: **passed=200 failed=0**
  (extra_agent51 160, native_agent50 40; groups acquire 45, build 10,
  can_resume_from_save 10, clear_search_count 8, draw 37, eligibility 43,
  on_update_alcohol 18, reduce_search_count 10, required_coin 19);
  `RESULT: PASS`.
- `python tools/gameplay/p16_agent29_search_conformance.py --harness
  <build>/bin/dg_p16_agent29_search_exe_conformance.exe` (strict, no
  `--allow-known-open`): provenance vectors=88 passed=88 anchors=40/40
  p06_oracle=65 match/8 divergence; vectors_sha256
  `695b97e92e0dc97d9ec84b71c35cbe2a1a11a29163f7aa6a90ac37abb3807b0a`,
  probe_sha256
  `fdf0ca2b2a7fe5c50d7d6e900e4e0c913128d62a198a6ccbd18b2077dfceb589`;
  compared=73 matched=73 (stub_coincidence=0) **known_open=0**
  unexpected=0 parse_errors=0 skipped_no_api=15; **PASS (STRICT)**.
- `<build>/bin/dg_search_p16_agent46_vectors_tests.exe`: **8/8 tests passed**;
  `<build>/bin/dg_p16_agent12_fam_session_test.exe`: **12/12 tests passed**;
  `<build>/bin/dg_search_p06_vectors_tests.exe`: **5/5 tests passed**.
- `python tools/rev/p16_agent47_scoring_exe_probe.py`: static descriptor table
  + 9 fingerprints + 46 tick byte anchors PASS; capstone 84 insns, anchors
  37/37, ret@0x144e762ba=True; **PROBE PASS**.
- `python tools/rev/p16_agent32_fam_exe_probe.py --check`: total=867,
  vectors SHA-256
  `10c987b2d1961a9d58d17574fe7423117aa5e08c7a45fd93b19cdf4f7231220a`;
  **CHECK OK**.
- `python tools/gameplay/p16_agent52_literal_audit.py --check`: **PASS files=6
  raw_literals=14 max_raw_literal=12017 max_line=12021 violations=0**.
- `python tools/gameplay/p16_agent59_fam_native_evidence.py`: exe pin PASS;
  static_checks 27/27; alcohol_max shipped distinct 49/105 rounds 49/111;
  cost_scaler native-vs-agent15 samples divergent 5/9.
- `python tools/gameplay/p16_agent59_fam_data_audit.py`: **checks=22
  failures=1**; `FAIL dossier_pin: bytes=136636
  sha256=eeeb9a50d289a86eb28467c1acb44d281eb4408c0d12c4510178395845afe8da`;
  the other 21 checks pass and the tool notes runtime files
  (`fam_skill_runtime.cpp/.h/_data.inc`) changed since the audit slice was
  authored.
- `python tools/gameplay/p16_agent57_cleanroom_audit.py --diff`: findings
  baseline=231 current=231; anchors removed/resolved=34; moved=112; new=0;
  drift items=180; 15 new unclassified generic markers:
  - `src/gameplay/search_collection.cpp:853` [host_policy] SplitMix64
    host-only test stream
  - `src/gameplay/search_collection.h:535` [host_policy] legacy SplitMix64
    stream for host-only tests
  - `src/gameplay/search_collection.h:543` [host_policy] `next_u64()`
    SplitMix64 host-only test policy (not native)
  - `src/gameplay/search_runtime.cpp:375` [assumption] signed idiv truncation
  - `src/gameplay/search_runtime.h:54` [fallback] recent-list fallback
  - `src/gameplay/search_runtime.h:113` [host_policy] B02 placement mapping
  - `src/scoring_ui/scoring_ui.cpp:550` [placeholder] "+28" placeholder
  - `src/scoring_ui/scoring_ui.cpp:610` [fallback] U13 fallback
  - `src/scoring_ui/scoring_ui.cpp:612` [unresolved] B_BOARD_DURATION
  - `src/scoring_ui/scoring_ui.h:190` [placeholder] "+28" placeholder
  - `src/scoring_ui/scoring_ui.h:228` [fallback] recovered U13 fallback
  - `src/scoring_ui/scoring_ui.h:229` [unresolved] B_BOARD_DURATION
  - `src/scoring_ui/scoring_ui.h:236` [fallback] recovered 1.0 fallback
  - `src/gameplay/main_game_session.cpp:506` [host_policy] continue/blocked
    flags host policy inputs
  - `src/gameplay/main_game_session.cpp:742` [host_policy] agent-12 FAM bridge
    weighted-pick host policy

### Residual clean-room call sites and markers at `8204932`

From `python tools/gameplay/p16_agent56_gap_audit.py` (JSON evidence
`analysis/gameplay/p16_agent56_gap_audit.json`, tool
`tools/gameplay/p16_agent56_gap_audit.py`):

- `main_game_session.cpp` (includes `gameplay/bar_rules.h` at
  `main_game_session.h:37` and `gameplay/scoring.h` at `:38`):
  - **FAM recovered bridge (3):**
    `select_fam_session_skill` line 1264,
    `apply_fam_session_rule_activation` line 1290,
    `fam_session_rule_coin_multiplier` line 1730. The old clean-room
    `bar::select_fam_rule`, `bar::apply_fam_rule_activation`, and
    `bar::describe_fam_rule` calls are gone from this file.
  - **Host-policy bridge:** `make_fam_selection_input` (lines 740-756)
    derives `rand15_combo`/`rand15_single` from `bar::DeterministicRng`
    (SplitMix64), documented as host policy because native seedless CRT
    `rand()` cannot be replayed.
  - **Remaining `bar::` calls (9 functions):**
    `default_catalog` 542, `build_turn_glasses` 759, `adjust_coin_amount`
    786, `resolve_glass_intoxication` 1548/1550,
    `evaluate_femme_blessing` 1552, `apply_intoxication_delta` 1566/1568,
    `bust_outcome_name` 1578/1584, `advance_fam_rule_gauge` 1589,
    `DeterministicRng` 2099.
  - **Remaining `scoring::` calls (7 functions):**
    `default_catalog` 547, `player_level_for_total_xp` 349,
    `evaluate_victory_coin_reward` 1733, `result_screen_layout` 1801/1857,
    `simulate_growth_transition` 1815, `resolve_ending_presentation` 1941,
    `initial_unlocked_drinks` 2147.
  - Other residual assumptions/host policies in this file: T06/T08/T10/T19/
    T23/T24/T25/T27/T29/G09/G13 hypothesized transitions and traces
    (lines 182-218, 1120, 1280, 1508, 1672, 1987, 2067), gauge-reset
    assumption lines 1304-1310, `total_tp = 1` host default line 1338,
    synthetic scenario policies lines 2288-2305 (including injected
    `victory_coin_reward = 100` at 2295), and host continue/blocked retry
    flags line 506.
- **Recovered FAM API call-site coverage:** 21 symbols parsed from
  `src/gameplay/fam_skill_runtime.h`.
  - Non-zero production callers (8): `combine_cutin_categories`
    (`fam_manifest.cpp:1121`), `fam_cutin_category_from_string`
    (`fam_manifest.cpp:522,1113`), `fam_cutin_key_for_category`
    (`fam_manifest.cpp:1126`, `fam_runtime.cpp:1881`,
    `fam_runtime_host.cpp:813`), `fam_skill_item_eligible`
    (`fam_manifest.cpp:1094`), `fam_table_level_evaluate`
    (`fam_runtime.cpp:1968`), `fam_trick_category_name`
    (`condition_providers.cpp:505`, `model.cpp:46`, `model.h:71`),
    `fam_trick_cutin_evaluate` (`fam_runtime.cpp:1827`,
    `fam_runtime_host.cpp:806`), `select_fam_skill`
    (`p16_agent12_fam_session.cpp:153`).
  - **Zero production callers (13):** `fam_bless_drink_by_id`,
    `fam_blessed_alcohol`, `fam_compare_op`, `fam_cost_scaler`,
    `fam_current_alcohol_max`, `fam_cutin_script_branch`,
    `fam_drink_blessing_count`, `fam_reroll_cost`, `fam_rng_state_next`,
    `fam_rule_change_cost`, `fam_skill_item_eligible_inner`,
    `fam_weight_scaling`, `fam_weighted_pick`. The recovered `FamRuleGauge`
    class also has zero references outside `fam_skill_runtime.*`.
- **Legacy FAM runtime still present:** `fam_runtime.h/.cpp`,
  `fam_runtime_host.h/.cpp`, `fam_asset_catalog.h/.cpp`,
  `fam_manifest.cpp`, `fam_render_bridge.h/.cpp`. `fam_runtime_host` is only
  referenced by `tests/test_fam_integration.cpp`; `condition_providers.cpp`
  includes `fam_runtime.h` for the manifest cut-in overload;
  `fam_runtime.cpp` still carries the manifest/trick-cut-in reconstruction
  with `use_recovered_conditions` opt-in, chooser fallback
  `DA_FamAnim_Idle_A_00` (`fam_asset_catalog.h:284-285`,
  `fam_asset_catalog.cpp:977`, `fam_manifest.cpp:855`),
  `media_player_setting_unresolved` loop source (`fam_manifest.cpp:290`), and
  render-bridge coordinate reconstruction (`fam_render_bridge.h:13`).
  `analysis/gameplay/fam_runtime_recovered.json` lists 10 open blockers:
  `blueprint_bodies`, `engine_media_flipbook`, `chooser_execution`,
  `audio_voice`, `deck_source`, `callers_save`,
  `periodic_animation_loop_curves`, `fullscreen_movie_layer`,
  `blueprint_rig_lipsync`, `blocking_timing`.
- **Search residuals:** C02/B01 and C09 FixedSeed are merged
  (`search_collection.cpp:469-471` records C02/B01 closed; strict agent-29
  73/73). Remaining: B02 host placement mapping (`search_runtime.h:80,102,
  113`; `search_runtime.cpp:646,697`), signed-idiv truncation assumption
  (`search_runtime.cpp:375`), host `level_win_count` policy
  (`search_runtime.cpp:1203`), legacy SplitMix64 host-only test stream
  (`search_collection.h:535,543`; `search_collection.cpp:853`), unresolved
  glass-label placeholder (`search_collection.h:1273`;
  `search_collection.cpp:2679`), B03 residual note
  (`search_collection.cpp:459-461`: exact process-wide CRT `rand()` call
  order not live-traced), and legacy wrapper aliases
  (`challenge_gate_blocked` retained false, `final_level_flag` challenge-mode
  host input; `search_collection.cpp:470-471`).
- **Scoring residuals:** `scoring.cpp` is still the clean-room g02
  implementation (44 active agent-57 scoring findings; its only recovered
  call is `recovered::resolve_retry_button_text` at line 1386).
  `scoring_ui.cpp`/`.h` carry the recovered adapter (121/121 handled
  vectors) but retain the "+28" placeholder notes, U13 fallback /
  `B_BOARD_DURATION` unresolved note (lines 550/610/612 and header
  190/228/229/236), and 320/414 out-of-slice vectors handled by the
  agent-36 runner.
- **Marker scan:** 128 comment markers across `main_game_session.{h,cpp}`
  (30), `search_runtime/search_collection*` (45), old FAM files (17),
  `scoring.{h,cpp}` (28), and `scoring_ui.{h,cpp}` (8). This is comment-only;
  agent-57 inventory remains the code-anchor source (231 findings, 34
  resolved anchors vs baseline).
- **Branch merge status observed at audit time:** owner head includes agent-1,
  agent-12 (`1f5b02e`), agent-15, agent-29, agent-32, agent-34, agent-36,
  agent-38, agent-4, agent-47, agent-48, agent-5, agent-50, agent-51,
  agent-52, agent-57, agent-59, agent-7 code (`9736a22`), and agent-46 code
  (`4ee7e6f`). Not merged: `origin/agent-24/help-p16` does not exist (owner
  chat reassigned scoring rebind to agent-44; no agent-44 branch seen);
  `origin/agent-46/help-p16` tip `ad56cea` is a report cross-check note only
  (code commit `4ee7e6f` is an ancestor); `origin/agent-7/help-p16` tip
  `d045727` differs from owner only in its report file; `origin/agent-12`
  merge commit is `8204932`.

## Changes

New files only (no existing files modified):

- `tools/gameplay/p16_agent56_gap_audit.py` - deterministic stdlib-only
  audit generator (`--root`, optional `--exe`, `--json-out`); pins, recovered
  FAM/search/scoring call-site maps, session clean-room call sites, 128
  comment markers, and stale-pin checks. SHA-256
  `09f79f6a88aa4ce276b598fdf450376d7c6895be8e6247e8db7fa46edfb0fd6f`,
  21729 bytes.
- `analysis/gameplay/p16_agent56_gap_audit.json` - generated audit at
  `8204932`; SHA-256
  `b2987b3af92b3d140ec4475799f669e2c38f35507ea88d3573a1368bd2ae0bb1`,
  46650 bytes.
- `analysis/gameplay/p16_agent56_conformance_matrix.json` - observed
  conformance matrix at `8204932`; SHA-256
  `5fa77e0a5783425aa0fd55897c281cc9906bb5cdafe9b9b25ec1c1d6721655ca`,
  9063 bytes.
- `reports/helpers/p16-agent-56.md` - this report.

## Verification

All numbers in this report were re-observed at owner head `8204932` on this
VM (branch `agent-56/help-p16` reset to `origin/agent-60/p16`), not copied
from the earlier `1e49c53` run:

- `git fetch origin` / `git reset --hard origin/agent-60/p16` -> `8204932`.
- `cmake -S . -B C:\Users\RDP\AppData\Local\Temp\opencode\a56_owner_fresh -G
  Ninja -DCMAKE_BUILD_TYPE=Release` and `cmake --build ... -j 8` -> 42 build
  steps, success.
- `ctest --test-dir <build> -j 8 --output-on-failure` -> 152/152 passed,
  0 failed, 12.57s (log
  `C:\Users\RDP\AppData\Local\Temp\opencode\a56_final_ctest_8204932.txt`).
- `python -m unittest tests.parity.test_p16_agent38_parity
  tests.parity.test_p16_agent38_host tests.parity.test_p16_agent38_runner` ->
  Ran 37, OK.
- `python -m unittest discover -s tests\gameplay -p "test_p16_*.py"` -> Ran
  75, failures=3 (all agent-52 file-count stale assertions), skipped=1
  (agent-57 baseline drift).
- Full executable conformance commands listed in Findings above: p07
  validate, agent-4 oracle/static, agent-5, agent-15, agent-32 (both),
  agent-59 conformance/evidence/data audit, agent-7 crosscheck, recovered UI
  and scoring tests, agent-51, agent-29 strict, agent-46 direct, agent-12
  direct, p06 vectors, agent-47 probe, agent-52 literal audit, agent-57
  `--diff`.
- `python tools/gameplay/p16_agent56_gap_audit.py --exe
  C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe
  --json-out analysis\gameplay\p16_agent56_gap_audit.json` -> head `8204932`,
  21 FAM symbols / 13 zero-caller, session calls bar=9 / scoring=7 /
  fam_session=3, 128 markers, both stale pins detected, exe pin matches.
- `python -m py_compile tools/gameplay/p16_agent56_gap_audit.py` and JSON
  parse check -> OK.

No original game binaries/assets, secrets, or large dumps are committed; the
only exe bytes read were from `C:\dgps4-cache\original` for hashing.

## Handoff / Next steps

Owner actions before p16 integration:

1. Fix the agent-52 unittest expectations (`files == 5` -> derive from glob or
   `6`) so `tests/gameplay/test_p16_*.py` is green; the literal audit tool
   itself already passes `files=6 violations=0`.
2. Refresh `tools/gameplay/p16_agent59_fam_data_audit.py` dossier pin (and
   re-author or note the runtime files changed since its slice) so the data
   audit is 22/22 instead of 21/22.
3. Refresh `analysis/gameplay/p16_agent57_cleanroom_inventory.json` baseline
   (or have agent-57 classify the 15 new generic markers) to clear the
   skipped inventory test.
4. Land the legacy scoring rebind (agent-44 per owner chat; agent-24 branch
   absent): replace `main_game_session.cpp`'s 7 clean-room `scoring::`
   functions with the recovered p07 runtime/adapters while preserving
   `ScoringHooks` overrides, then re-run p07 414 + agent-5 486 + agent-7
   121 + parity 37.
5. For FAM, either wire the 13 zero-caller recovered functions and the
   recovered `FamRuleGauge` into the default session/bar flow or record them
   as explicit blockers; retire or gate the old g04 `fam_runtime` /
   `bar_rules` FAM duplicates (`fam_runtime_host` is test-only); do not
   remove the 10 dossier open blockers (BP bodies, engine flipbook/media,
   audio/voice, timing) without new exe/data evidence.
6. For search, keep the agent-29 strict 73/73 gate in CI; remaining explicit
   work is B02 placement mapping, host `level_win_count` policy, legacy
   SplitMix64 test-RNG removal, signed-idiv truncation assumption, unresolved
   glass-label placeholder, and C09 exact CRT `rand()` order live trace.
7. For result UI, agent-7/agent-4/agent-45 own the remaining "+28"
   placeholder / `B_BOARD_DURATION` / U13 / signed-number questions and the
   320/414 out-of-slice vectors.

The three new `p16_agent56_*` artifacts and this report are additive and
conflict-free with the owner branch; merge whichever are useful.
