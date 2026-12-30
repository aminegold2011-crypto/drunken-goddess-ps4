# p49 — helper report (agent-57): independent fresh-launch replicates + decoded-pixel coverage matrix

## Summary

HELPER slice on `p49` (branch `agent-57/help-p49`, new files only, owner agent-37's files
untouched): independent fresh-launch replicates on agent-57 of the owner's scenarios under
D3D11 WARP 1024x576, plus a stdlib-only pixel-decoding coverage/comparison tool
`tools/rev/capture/p49_agent57_coverage.py`.

Results on agent-57 (pristine/reset userdata, same exe sha256 `9c657b78…5aa082`):

| Scenario (sha256) | Status | Steps | Elapsed (result.json) | Screens | Last error |
|---|---|---|---|---|---|
| `full_flow.dsl` v2 (`588b6a5a…6ce650`, 399 lines) | **error** | 243 | 646,035 ms | 36 | `wait-screen timeout: sig=level_result mad=57.2847 > 8` |
| `full_flow.dsl` v3 (`8055d3bb…b7c9bd`, 403 lines) | **error** | 243 | 597,683 ms | 36 | `wait-screen timeout: sig=level_result mad=59.3194 > 8` |
| `boot_title.dsl` (`b6fbe8b3…17b3a`, 56 lines) | **ok** | 48 | 61,458 ms | 9 | – |

Owner agent-37's own a37 v3 run (same scenario sha `8055d3bb…`) also ended `error`, 243 steps,
670,761 ms, `level_result mad=55.9792 > 8`. Agent-57's a57 v3 run is therefore an independent
third-VM confirmation: `full_flow.dsl` v3 is still not fresh-launch reproducible past the round
section, and the fail is loud (non-optional `wait-screen level_result`) rather than a silent
desync. `boot_title` is reproducible: 9/9 shots, 8/8 sync gates, coverage gate PASS.

## Changes

- Added `tools/rev/capture/p49_agent57_coverage.py` (886 lines, stdlib only, sha256
  `f6913469c72789794c27a72fdd185e15dbba5ec193bc600b5383818ba429affc`):
  - independent PNG decoder (zlib + all five filters, CRC-checked) and 16x9 Rec.601 luma grid;
  - `matrix`: decodes a raw run dir (`screens/*.png` + `trace.jsonl`) or a published bundle
    (`manifest.json` + `*.png.b64`), validates `sha256`/`pixel_sha256`/dimensions, compares each
    shot against its declared expected signature (MAD <= threshold), checks nearest-signature
    ambiguity across all sigs, audits manifest aux hashes (`scenario_sha256`, `trace_sha256`,
    `pre_run_sha256`), and maps evidence to the 11 p49 brief acceptance categories
    (`boot_to_title`, `language_select`, `new_game_menu_nav`, `cutscene_video`, `bar_round_fam`,
    `bar_round_deck`, `bar_round_drink`, `bar_round_skill`, `result_screen`, `pause_settings`,
    `search_branch`);
  - `compare`: pairwise raster comparison of two runs/bundles (grid MAD, mean abs RGB, identical
    pixel %);
  - `selftest`: exercises PNG decode/encode, pixel digest formula, grid/MAD, CRC rejection, stats.
- Added compact evidence under `analysis/rev/captures/p49_verify_agent57/` (README + 4 matrix
  JSONs, 3 compare JSONs, 4 result/trace sets; no raw PNGs committed).
- Added this report. No edits to `tools/rev/capture/` owner files, sigs, or scenarios.

## Verification

Commands (from `C:\dgps4-a57`):

```powershell
python C:\dgps4-cache\p49_agent57\v3_tool\capture\run_capture.py build --force
python C:\dgps4-cache\p49_agent57\v3_tool\capture\run_capture.py run --scenario full_flow --out C:\dgps4-cache\capture_runs\a57_full_flow_v2 --timeout-sec 1500
python C:\dgps4-cache\p49_agent57\v3_tool\capture\run_capture.py run --scenario full_flow --out C:\dgps4-cache\capture_runs\a57_full_flow_v3 --timeout-sec 1500
python C:\dgps4-cache\p49_agent57\v3_tool\capture\run_capture.py run --scenario boot_title --out C:\dgps4-cache\capture_runs\a57_boot_title --timeout-sec 400
python repo\tools\rev\capture\p49_agent57_coverage.py selftest
python repo\tools\rev\capture\p49_agent57_coverage.py matrix <run-or-bundle> --sigs <sigs-dir> --json-out <out.json>
python repo\tools\rev\capture\p49_agent57_coverage.py compare <A> <B> --json-out <out.json>
```

Owner tooling hashes used: `run_capture.py` `edb9f174…b1f0d1`, `DgCapture.cs`
`cd7a465e…f03cf`; 48 sigs copied from agent-37 (`level_tutorial.sig`/`turn1_board.sig`
mtime 07:55). `selftest` output: `selftest OK: png decode/encode, pixel digest formula, grid/MAD, CRC rejection, flat/black stats`.

### Matrix results (independent PNG decode, declared shot→sig maps fixed before measurement)

- **a57 boot_title**: 9 shots, 9 distinct pixel digests, 9/9 labels ok, 0 ambiguous, integrity
  clean, result ok, 9 inputs, 8/8 sync. Categories PASS: boot_to_title (04_title 4.19),
  language_select (01 1.29), new_game_menu_nav (09_difficulty 2.77), cutscene_video
  (03_splash_alliance 0.35), pause_settings (05_general 0.32, 06_sound 1.37, 07_language 1.33).
  Gate **PASS**.
- **a57 full_flow v2**: 36 shots, 36 distinct digests, labels 13 ok / 0 ambiguous / 7 fail
  / 16 unlabeled; result error; 134 inputs; sync 15/19. Gate **FAIL**.
  - Fails: `09_bar_free_roam` (expected `bar_roam` 30.35; best `bar_intro` 0.93),
    `20_turn1_board` (expected `turn1_board` 48.10; best `tutorial_popup` 0.63),
    `21_round_view_hand` (`view_hand` 24.53; best `turn1_board` 7.00),
    `23_round_glass_pick` (`p49_glass_choose` 21.04; best `drink_cutin` 6.06),
    `25_round_drink_locked` (`p49_board_locked` 24.83; best `p49_toast_talk` 12.99),
    `26_round_turn2_board` (`turn2_board` 42.47; best `p49_toast_talk` 6.72),
    `28_skill_pick_a_shot_cutin` (`p49_pick_a_shot` 30.74; best `drink_cutin` 4.25).
  - Passing labels include `01` lang_select 1.97, `03` title 3.67, `04` difficulty 2.67,
    `05` p49_opening_quote 0.17, `06` p49_opening_cutscene 1.60, `07` skip_dialog 1.38,
    `08` bar_intro 0.17, `11` fam_talk 1.53, `12` choose_tutorial 4.46, `14` toast_pre 3.46,
    `20a` tutorial_popup 0.78, `24` p49_first_drink 4.08.
  - Missing downstream: `36_level_result`, pause/settings shots 39–43, search shots 45–47.
  - Sync failures (trace): `advance_screen turn1_board` ok=false 12 attempts mad 21.8958
    (seq 201, 37.3 s), then `wait_screen turn1_board` ok=true mad 8.0139 on a transient frame
    (seq 202, luma 64.07) while the shot 1.2 s later (seq 204) is the tutorial popup;
    `advance_screen level_result` 26 attempts mad 58.5417 (seq 415, 90.7 s), 6 attempts mad
    58.5139 (seq 429, 17.0 s), final `wait_screen level_result` mad 57.2847 (seq 430; frame
    luma 62–64, ~79% nonblack — bright scene, while `level_result.sig` mean luma is 18.0).
  - Raw size: `11_fam_intro_cg` 1,115,604 B > 1 MiB (requires lossless repack before publish).
- **a57 full_flow v3**: 36 shots, 36 distinct digests, labels 11 ok / 1 ambiguous / 8 fail
  / 16 unlabeled; result error; 133 inputs; sync 16/19 (the `level_result` three). Gate **FAIL**.
  - `20_turn1_board` is `ambiguous`: matches `turn1_board` 4.65 <= 12 but `glass_selected`
    3.80 is closer (signature-pair weakness, not a mislabel).
  - Fails: `09` bar_intro 0.93 vs bar_roam 30.35; `14_first_toast_glass` toast_pre 12.09
    (passed 3.46 in v2); `21` best turn1_board 8.29; `23` expected p49_glass_choose 23.37,
    best `p49_glass_reveal` 2.28; `24_round_first_drink` p49_first_drink 10.44 (4.08 in v2);
    `25` best p49_toast_talk 14.01; `26` turn2_board 42.37, best p49_toast_talk 8.33;
    `28` expected p49_pick_a_shot 30.49, best drink_cutin 11.85.
  - Raw `11_fam_intro_cg` 1,113,732 B and `28_skill_pick_a_shot_cutin` 1,051,430 B > 1 MiB.
- **a37 v3 raw run** (matrix only, run copied from agent-37 `capture_runs/full_flow`; scenario
  sha == `8055d3bb…`): 36 shots, labels 11 ok / 1 ambiguous / 8 fail; gate FAIL. Fails include
  `06_opening_cutscene_page` 8.10 (best `p49_opening_quote` 0.44), `14` toast_pre 11.48,
  `21` best turn1_board 5.72, `23` expected 21.44 best drink_cutin 5.03, `25` best
  p49_toast_talk 14.31, `26` turn2_board 42.99 / p49_toast_talk 8.19, `28` expected 36.55 /
  best opening_event 9.71; `09` still bar_intro 0.93; `24` passed 1.77. Raw
  `27_turn2_glass_select` 1,014,666 B and `11` > 1 MiB.
- **Owner-37 published boot_title bundle** (independent re-check): 9/9 labels ok, gate PASS
  with informational `aux_hash_mismatches=['pre_run_sha256']` (manifest `be7e9bc5…` vs actual
  LF file `5f4760f4…`, confirming agents 31/42).
- **Comparisons**:
  - a57 boot_title vs owner-37 boot_title: 9/9 common, grid MAD mean 0.8395 max 2.2083,
    identical pixels 49.61–98.62 % (animation/resolution timing);
  - a37 v3 vs a57 v3 raw full_flow: 36/36 common, grid MAD mean 6.8856 max 46.2361 (early
    shots agree; both diverge in the blind round section);
  - a57 v2 vs a57 v3: 36/36 common, grid MAD mean 6.9983 max 49.6042.

## Findings (confirmed vs hypothesis vs blocker)

- **Confirmed:** `full_flow.dsl` v2 and v3 both fail at step 243 on `level_result` on
  independent VMs (a57 v2/v3, a37 v3, a9 v2); the failure is the non-optional `wait-screen`,
  after the blind open-loop round/tutorial inputs have left the game in a different screen
  (bright frame, luma 62–64) than the Level 1/20 result screen.
- **Confirmed:** `09_bar_free_roam` is `bar_intro` (MAD 0.93) on a57 v2, a57 v3 and a37 v3:
  the `wait_color` gate `(75,31)≈[166,166,166]` passes while the bar-intro overlay is still up;
  `bar_roam.sig` is never reached. `10_bar_bartender` is 3 s later and does show the bar.
- **Confirmed:** timing-fragile labels across independent runs: `06_opening_cutscene_page`
  passes on a57 v2/v3 (1.60 / 0.00) but fails a37 v3 (8.10, best opening_quote 0.44);
  `14_first_toast_glass` passes a57 v2 (3.46) but fails a57 v3 (12.09) and a37 v3 (11.48);
  `24_round_first_drink` passes a57 v2 (4.08) and a37 v3 (1.77) but fails a57 v3 (10.44).
- **Confirmed:** v3's turn-1 reorder (`advance-until turn1_board`, popup, then `wait-screen
  turn1_board`) gets `20a` popup correctly (0.48–1.01) and `20_turn1_board` matches
  `turn1_board` (4.65/5.94 <= 12), but `glass_selected` is closer (3.80/3.62) — an ambiguous
  signature pair that should be separated or tolerated. v3 still fails downstream at the same
  `level_result` point as v2; it is not ready to publish.
- **Confirmed:** raw full_flow runs contain >1 MiB PNGs (`11_fam_intro_cg` every run;
  `28_skill_pick_a_shot_cutin` a57 v3; `27_turn2_glass_select` a37 v3) that must be losslessly
  repacked by publish, and `23_round_glass_pick` matches `p49_glass_reveal` (2.28 a57 v3, 1.98
  a9) rather than declared `p49_glass_choose` (21–23) on two runs — the scenario comment says
  the shot should be the 3-"?" glass pick, so either the shot timing or the expected sig
  mapping needs owner confirmation (hypothesis: `p49_glass_choose` was made from a different
  pick-screen moment; blocker for trusting that label until agent-37 confirms).
- **Hypothesis / recommendation for owner agent-37:** replace the blind ENTER/click bursts in
  the round section with signature-gated waits (`wait-screen`/`advance-until-screen`) on the
  intended target states (LP90/Change 20 hand-selected board after the 4 tutorial ENTERs;
  `turn2_board`; `p49_pick_a_shot` cut-in; `level_result` only after board confirmed), gate
  `09_bar_free_roam` on `bar_roam.sig` instead of the color probe, and gate `06`/`14`/`24`
  (or accept the timing window). `p49_glass_choose` vs `p49_glass_reveal` and
  `turn1_board` vs `glass_selected` sig separation need fixing before a publishable full_flow
  bundle can pass a content-aware audit.
- **Blocker (for full_flow acceptance):** no admissible full_flow bundle exists yet on
  agent-57; boot_title is verified (with the `pre_run_sha256` ownership caveat affecting all
  published bundles until `run_capture.py` writes LF pre_run.json and re-publishes).

## Handoff / Next steps

- Owner agent-37: fix the round-section gating per findings above, re-run fresh, republish
  `boot_title` with LF `pre_run.json`, and ping helpers with the new scenario sha for a fresh
  independent replicate + matrix audit (this tool can audit the published bundle directly:
  `matrix <bundle> --sigs <sigs-dir>`).
- Integrator: merge tool + evidence from `agent-57/help-p49` (new files only: tool, 15 evidence
  files, this report). Evidence README lists hashes/commands to regenerate.
