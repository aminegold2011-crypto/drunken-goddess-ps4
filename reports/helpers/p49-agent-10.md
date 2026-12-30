# p49 helper (agent-10) — static scenario/signature preflight and scenario-derived label audit for original-runtime captures

## Summary

HELPER slice on p49 (owner agent-37), disjoint from the other p49 helpers:
offline, stdlib-only verification of the capture automation's scenarios,
signatures and captured frames. Delivered a reusable tool
`tools/rev/capture/p49_agent10_preflight.py` (4 subcommands: `signatures`,
`scenario`, `labels`, `sig-match`), 22 unit tests, and compact evidence JSONs
under `analysis/rev/captures/p49_verify_agent10/`. No owner file was edited and
no game binary/media is committed; raw runs stay in `C:\dgps4-cache\` on the
capture hosts.

Main outcomes against owner artifacts (copied read-only from agent-37):
* 48 owner sigs have 11 pairs below 6.0 MAD, including one identical pair
  (`drink_cutin` == `p49_board_locked`, MAD 0.0) and three near-identical pairs
  (`p49_pause_menu`~`pause_menu` 0.764, `bar_roam`~`talk_more` 1.333,
  `p49_settings_general`~`settings` 1.729).
* `boot_title.dsl` (48 steps / 9 shots) is statically clean except 2 blind
  (STALE) shots: `06_settings_sound` (L42) and `07_settings_language` (L45)
  are clicked after the single `wait-screen settings` gate at L37 with no
  screen assertion. The matching sigs `p49_settings_sound` /
  `p49_settings_language` already exist.
* `full_flow.dsl` v3 (sha256 `8055d3bb…`, 302 steps / 48 shots) has 13 VERIFIED,
  8 SOFT (optional gates only), 25 STALE and 2 UNGATED shots (27 blind), two
  `high_unbounded` open-loop input runs (L109–L167: 23 inputs;
  L200–L313: 33 inputs), and 6/27 screen gates whose `max_mad` is >= the MAD
  to a different signature (e.g. `turn1_board` max 12 vs `glass_selected`
  7.236; `p49_pause_menu` max 8 vs `pause_menu` 0.764).
* Label audit of the owner `boot_title` published bundle: 8/9 pass strict
  scenario expectations; the single FAIL (`07_settings_language`) is a stale
  gate artifact — the frame is the correct language tab (nearest
  `p49_settings_language` MAD 1.326 vs stale expected `settings` 9.861).
* Label audit of the owner `full_flow` v3 run (fresh launch on agent-37,
  scenario sha `8055d3bb…`, 36 captured screens): the run ended
  `status=error` at step 243, `elapsed_ms=670761`, error
  `wait-screen timeout: sig=level_result mad=55.9792 > 8`; 12 late shots
  (`36_level_result`..`48_search_notes_closed`) were never captured. Label
  audit gives 13 PASS + 2 PASS_NEAREST_CONFLICT + 21 FAIL of 36. The FAILs
  mix stale-gate artifacts with real drift/silent desync (see Findings).
* Cross-check of the sig set on p02's independent golden PNGs (32/32 decoded):
  nearest-sig matches are tight (`p49_opening_quote` 0.438, `lang_select`
  1.604, `splash_alliance` 0.806, `title` 0.778, `p49_settings_general`
  0.653, `p49_settings_language` 1.465 vs `p49_settings_sound` 6.625,
  `difficulty` 3.444, `level_result` 2.667, `settings` 0.500, `title` 1.632).

## Findings

### 1. Signature separability (`sig_separability.json`)

48 sigs, 1128 pairs: pairwise MAD min 0.0, median 36.271, max 248.278.
Pairs below 6.0 MAD (11):

| pair | MAD |
|---|---:|
| `drink_cutin` ~ `p49_board_locked` | 0.000 (identical 16x9 grids) |
| `p49_pause_menu` ~ `pause_menu` | 0.764 |
| `bar_roam` ~ `talk_more` | 1.333 |
| `p49_settings_general` ~ `settings` | 1.729 |
| `bar_roam` ~ `postround_bar` | 3.083 |
| `postround_bar` ~ `talk_more` | 3.472 |
| `choose2_phase` ~ `p49_glass_choose` | 3.611 |
| `drink_cutin` ~ `p49_glass_reveal` | 4.694 |
| `p49_board_locked` ~ `p49_glass_reveal` | 4.694 |
| `glass_selected` ~ `turn2_board` | 5.556 |
| `p49_settings_language` ~ `p49_settings_sound` | 5.896 |

`p49_settings_sound` vs `p49_settings_language` gates use max_mad 5 in
full_flow (only 0.9 MAD headroom), and `p49_board_locked` cannot be
distinguished from `drink_cutin` at any threshold. Not all close pairs are
defects (some are different moments on the same screen), but any gate using
one of these names with max_mad >= the other sig's MAD is non-discriminating.

### 2. Static scenario preflight

`boot_title.dsl` (`scenario_preflight_boot_title.json`, 1569 B, sha256
`b6fbe8b3c562f2f4dcf065fcad6a510deb0445d2b8c0fc84e1693f9e2b017b3a`):
48 steps, 9 shots, 0 structural issues, VERIFIED 7 / STALE 2,
1 open-loop run (L40–L46, 3 inputs, medium_bounded by `wait-screen title`),
1/7 gates non-discriminating (L37 `wait-screen settings` max 8 vs
`p49_settings_general` 1.729).
* `06_settings_sound` L42: `sclick 512 165`, `sleep 2500`, shot — no gate
  since L37.
* `07_settings_language` L45: `sclick 800 165`, `sleep 2500`, shot — no gate.
Fix: gate each with `click-until-screen` / `wait-screen` on the existing
`p49_settings_sound.sig` / `p49_settings_language.sig` (or `wait-screen-any`
on the three settings sigs with max_mad <= 5).

`full_flow.dsl` v3 (`scenario_preflight_full_flow.json`, 12379 B, sha256
`8055d3bbfeaed3c658121ea88a239d44ead2aa0b9745f724cd1f5e8aa2b7c9bd`):
302 steps, 48 shots, 0 structural issues; VERIFIED 13, SOFT 8, STALE 25,
UNGATED 2; 3 open-loop runs (2 high_unbounded); 6/27 gates
non-discriminating.

* STALE (25): `05_opening_quote`, `06_opening_cutscene_page`,
  `10_bar_bartender`, `13_fam_choose_pressed`, `14_first_toast_glass`,
  `15_first_toast_tutorial`, `16_tutorial_first_toast_cutin`,
  `17_tutorial_story_line`, `18_tutorial_hand_hint`, `19_tutorial_skip_cg`,
  `20b_turn1_board_bottle_selected`, `21_round_view_hand`,
  `22_round_bottle_select`, `22b_round_lockin_hand`, `23_round_glass_pick`,
  `24_round_first_drink`, `25_round_drink_locked`, `26_round_turn2_board`,
  `27_turn2_glass_select`, `28_skill_pick_a_shot_cutin`,
  `29_skill_select_glasses`, `30_skill_glass_pick`, `31_skill_toast`,
  `32_skill_toast_cheers`, `33_fam_drunk_reaction`.
* UNGATED (2): `44_bar_after_pause` (L379), `48_search_notes_closed` (L401)
  — `click-until-not-screen` closes an overlay and lands on an unasserted
  screen (the tool now clears the prior screen gate on that op).
* SOFT (8, optional gate only, timeout still gives `status=ok`):
  `39_pause_menu`, `40_settings_opened`, `41_settings_sound`,
  `42_settings_language`, `43_back_to_pause_menu`, `45_bar_book_piles`,
  `46_examine_prompt`, `47_search_notes`.
* Open-loop input runs:

| lines | inputs | bounding gate | risk |
|---|---:|---|---|
| L86–L91 | 3 (`skey W 1500` x2 + `W 2500`) | `wait-screen fam_talk` mandatory | medium_bounded |
| L109–L167 | 23 (`sclick` 512,505; 512,385; 21x `skey ENTER`) | `advance-until-screen turn1_board` **optional** | high_unbounded |
| L200–L313 | 33 (ENTER/click sequence) | `advance-until-screen level_result` **optional** | high_unbounded |

* Non-discriminating gates: L179 `advance-until-screen turn1_board` max 12 vs
  `glass_selected` 7.236 (optional); L193 `wait-screen turn1_board` max 12 vs
  `glass_selected` 7.236; L338 `wait-screen postround_bar` max 8 vs
  `bar_roam` 3.083; L346 `wait-screen p49_pause_menu` max 8 vs `pause_menu`
  0.764 (optional); L355 `wait-screen-any settings*` max 10 vs `settings`
  1.729 (optional); L370 `wait-screen p49_pause_menu` max 8 vs `pause_menu`
  0.764 (optional).

### 3. Scenario-derived label audit

Expectations are derived from the scenario's own gates (no hand-written shot
map); the frame decoder is an independent stdlib PNG decoder + identical
16x9 luma-grid algorithm (0.299R+0.587G+0.114B, `floor(c*W/16)` cells,
`round()`), separately validated against `make_sig.py`'s sigs on p02 PNGs.

**Owner `boot_title` bundle** (`labels_boot_title_owner.json`, copied from
`agent-37:C:/dgps4-a37/repo/analysis/rev/captures/p49/boot_title`): 9 screens
decoded, 8/9 pass; nearest conflicts 3.
* `05_settings_general` PASS_NEAREST_CONFLICT: nearest `p49_settings_general`
  0.424 (expected `settings` 1.486).
* `06_settings_sound` PASS_NEAREST_CONFLICT: nearest `p49_settings_sound`
  1.361 (expected `settings` 7.486) — STALE gate.
* `07_settings_language` FAIL: nearest `p49_settings_language` 1.326 (expected
  `settings` 9.861) — STALE gate; the frame itself is the language tab, so
  the evidence is pixel-correct and only the scenario gate/label contract is
  stale.

**Owner `full_flow` v2 partial run, first 11 screens**
(`labels_full_flow_v2_partial_11.json`, scenario v2 sha
`588b6a5a63c670fd19cef2c470cca890828e11752010c7eb44d76f23cc6ce650`,
12059 B): 8/11 pass. FAILs all STALE-gated: `05_opening_quote` (nearest
`p49_opening_quote` 0.278), `06_opening_cutscene_page` (nearest
`p49_opening_cutscene` 1.604), `10_bar_bartender` (nearest `near_counter`
0.611). Near-duplicate: `08_bar_intro`~`09_bar_free_roam` MAD 0.854.
(By the time v3 was copied the partial run directory had been overwritten by
the new run; these 11 PNGs were captured from the live partial directory at
~08:05Z.)

**Owner `full_flow` v3 run** (`labels_full_flow_v3_owner_run.json`,
`owner_full_flow_v3_result.json`, `owner_full_flow_v3_trace_tail.jsonl`;
raw run copied from `agent-37:C:/dgps4-cache/capture_runs/full_flow` at
08:18Z, scenario sha `8055d3bb…`):
* result: `status=error`, `steps=243`, `failures=1`, `elapsed_ms=670761`,
  36 screens; error `wait-screen timeout: sig=level_result mad=55.9792 > 8`.
  Trace tail: seq 413 `advance_screen level_result ok=false mad=70.9722
  attempts=26`, then 6 ENTER keys, seq 427 `advance_screen level_result
  ok=false mad=55.6458 attempts=6`, seq 428 `wait_screen level_result ok=false
  mad=55.9792`, seq 429 `step_error`, seq 431 `run_end status=error
  failures=1`. Missing 12 shots: `36_level_result`, `37_postround_bar_scene`,
  `39_pause_menu`, `40_settings_opened`, `41_settings_sound`,
  `42_settings_language`, `43_back_to_pause_menu`, `44_bar_after_pause`,
  `45_bar_book_piles`, `46_examine_prompt`, `47_search_notes`,
  `48_search_notes_closed`. A publish step that requires `status=ok` cannot
  accept this run, so full_flow coverage is not met by v3 yet.
* labels: 13 PASS, 2 PASS_NEAREST_CONFLICT, 21 FAIL of 36.
  * PASS_NEAREST_CONFLICT: `20_turn1_board` (expected `turn1_board` 5.944,
    nearest `glass_selected` 3.625) and `22_round_bottle_select` (expected
    `turn1_board` 7.368, nearest `glass_selected` 2.090) — direct effect of
    the `turn1_board` gate max_mad 12 being non-discriminating vs
    `glass_selected` (7.236).
  * STALE-gate label mismatches that still expose real frame drift:
    `05_opening_quote` -> `p49_opening_quote` 0.083 and
    `06_opening_cutscene_page` -> `p49_opening_quote` 0.438 (same quote
    frame, pair MAD 0.521 — the "cutscene page" shot is not the cutscene);
    `10_bar_bartender` -> nearest `bar_intro` 14.250 (no sig close, mid-walk
    frame); `14_first_toast_glass` -> `toast_pre` 11.479,
    `15_first_toast_tutorial` -> `toast_pre` 3.271,
    `16_tutorial_first_toast_cutin` -> `toast_pre` 1.639,
    `17_tutorial_story_line` -> `toast_pre` 4.729 (four shots on/near the
    toast screen, vs expected `choose_tutorial`); `18_tutorial_hand_hint` ->
    nearest `level_result` 5.312; `19_tutorial_skip_cg` -> `skip_dialog`
    0.118; `22b_round_lockin_hand` -> `drink_cutin` 14.806;
    `23_round_glass_pick` -> `drink_cutin` 5.035; `24_round_first_drink` ->
    `p49_first_drink` 1.771; `25_round_drink_locked` -> `p49_toast_talk`
    14.306; `26_round_turn2_board` -> `p49_toast_talk` 8.194;
    `27_turn2_glass_select` -> `puke_talk` 11.139;
    `28_skill_pick_a_shot_cutin` -> `opening_event` 9.708;
    `29_skill_select_glasses` -> `turn1_board` 9.354 (expected
    `turn1_board`, still fails at 9.354 > 8);
    `30_skill_glass_pick` -> `pickshot` 3.806; `31_skill_toast` ->
    `pickshot` 13.528; `32_skill_toast_cheers` -> `pickshot` 12.167;
    `33_fam_drunk_reaction` -> `pickshot` 13.201.
  * Stuck cluster: `31_skill_toast` ~ `32_skill_toast_cheers` MAD 1.597,
    `31_skill_toast` ~ `33_fam_drunk_reaction` MAD 2.368, `32`~`33` 3.26
    (three named shots of the same screen). Final captured frame
    `33_fam_drunk_reaction` has 16x9 grid mean luma 53.82 and 97.22% of cells
    > 16 vs `level_result.sig` mean luma 17.99; the advance never reached
    `level_result` (mad 55.6–56.0).
  * Near-duplicate screenshot pairs (MAD <= 3.0, 7 total): 05~06 0.521,
    12~13 0.583, 08~09 0.833, 07~19 1.368, 31~32 1.597, 31~33 2.368,
    20~22 2.826.
  * Failed-shot nearest-sig histogram: `p49_opening_quote` 2, `bar_intro` 1,
    `toast_pre` 4, `level_result` 1, `skip_dialog` 1, `drink_cutin` 2,
    `p49_first_drink` 1, `p49_toast_talk` 2, `puke_talk` 1, `opening_event`
    1, `turn1_board` 1, `pickshot` 4.

### 4. Signature cross-check on independent p02 golden shots

`p02_golden_sig_crosscheck.json`: all 32 p02 reference PNGs (from
`origin/agent-6/p02` `analysis/rev/captures/shots`, extracted to
`C:\dgps4-cache\p02_ref`) decoded against the 48 owner sigs. Nearest matches
confirm the sigs are not overfit to the owner capture session (examples in
Summary above; full top-3 per file in the JSON). Frames that are unrelated
screens (e.g. search/exploration) have nearest MAD >= 8.69 and are not
claimed as matches. Notably `010_settings_from_title` -> `p49_settings_general`
0.653 beats `settings` 1.840, and `012_settings_language` ->
`p49_settings_language` 1.465 beats `p49_settings_sound` 6.625.

## Changes

All new files, no owner/other-helper files touched:

* `tools/rev/capture/p49_agent10_preflight.py` (1235 lines, stdlib only):
  * `signatures <sigs> [--ambiguity-mad 6.0] [--fail-on-ambiguous] [--json]`
    — pairwise MAD, per-sig nearest/2nd/margin, ambiguous/identical pairs.
  * `scenario <dsl> [--sigs <dir>] [--fail-on-blind] [--fail-on-soft]
    [--fail-on-gate-ambiguity] [--json]` — mirrors `DgCapture.cs` op arities
    (`wait-screen`, `wait-screen-any`, `wait-color`, `wait-not-screen`,
    `click-until-screen`, `click-until-not-screen`, `advance-until-screen`,
    `optional`, keys/mouse/sleep/shot/launch/kill), detects unknown ops,
    newline-fragmented DSL (the corruption agent-9 saw at 07:56), launch/WARP
    flag issues, missing sigs, duplicate/bad shot names, blind/stale/soft/
    ungated shots, open-loop input runs with risk, and gates whose `max_mad`
    >= MAD to another signature.
  * `labels <bundle-or-run> --sigs <dir> [--scenario <dsl>] [--max-mad 8.0]
    [--duplicate-mad 3.0] [--fail-ungated] [--json] [--quiet]` — handles
    published bundle (`manifest.json` + `*.png.b64`) or raw run
    (`screens/*.png` + `scenario.dsl`); derives expected sigs from scenario
    gates; verdicts PASS / PASS_NEAREST_CONFLICT / FAIL / NO_EXPECTED_SIG /
    NOT_IN_SCENARIO; nearest + second-nearest; failed nearest-sig histogram;
    near-duplicate screen pairs.
  * `sig-match <png-dir> --sigs <dir> [--recursive] [--json]` — nearest sigs
    for arbitrary reference PNG directories.
* `tests/rev/test_p49_agent10_preflight.py` (510 lines, 22 unittest cases):
  signature audit, scenario parsing/preflight verdicts, open-loop risk,
  non-discriminating gates, `click-until-not-screen` gate clearing,
  structural issues, label audit (bundle + raw run, stale/fail/nearest
  conflict, duplicates, missing images), sig-match, CLI exit codes.
* `analysis/rev/captures/p49_verify_agent10/` (compact evidence, 10 files,
  245,647 B total): `README.md`, `sig_separability.json`,
  `scenario_preflight_boot_title.json`, `scenario_preflight_full_flow.json`,
  `labels_boot_title_owner.json`, `labels_full_flow_v2_partial_11.json`,
  `labels_full_flow_v3_owner_run.json`, `p02_golden_sig_crosscheck.json`,
  `owner_full_flow_v3_result.json`, `owner_full_flow_v3_trace_tail.jsonl`.
* This report.

## Verification

All commands run in `C:\dgps4-a10` on 2026-12-30 (Windows, Python 3 stdlib):

```
python -m py_compile repo\tools\rev\capture\p49_agent10_preflight.py repo\tests\rev\test_p49_agent10_preflight.py
python -m unittest repo.tests.rev.test_p49_agent10_preflight -v   # Ran 22 tests ... OK
python repo\tools\rev\capture\p49_agent10_preflight.py signatures --sigs C:\dgps4-cache\owner_latest\scenarios\sigs --ambiguity-mad 6 --json repo\analysis\rev\captures\p49_verify_agent10\sig_separability.json
#   [signatures] 48 sigs; pairwise MAD min=0.0 median=36.271 max=248.278; ambiguous(<6.0)=11 identical=1
python repo\tools\rev\capture\p49_agent10_preflight.py scenario C:\dgps4-cache\owner_latest\scenarios\boot_title.dsl --sigs C:\dgps4-cache\owner_latest\scenarios\sigs --json repo\analysis\rev\captures\p49_verify_agent10\scenario_preflight_boot_title.json
#   [scenario] ... boot_title.dsl: 48 steps / 9 shots; verdicts={'VERIFIED': 7, 'STALE': 2}; issues=0; nondiscriminating_gates=1/7
python repo\tools\rev\capture\p49_agent10_preflight.py scenario C:\dgps4-cache\owner_latest\scenarios\full_flow.dsl --sigs C:\dgps4-cache\owner_latest\scenarios\sigs --json repo\analysis\rev\captures\p49_verify_agent10\scenario_preflight_full_flow.json
#   [scenario] ... full_flow.dsl: 302 steps / 48 shots; verdicts={'VERIFIED': 13, 'STALE': 25, 'SOFT': 8, 'UNGATED': 2}; issues=0; open_loop_runs=3 (high_risk=2); nondiscriminating_gates=6/27
python repo\tools\rev\capture\p49_agent10_preflight.py labels C:\dgps4-cache\owner_boot_title --scenario C:\dgps4-cache\owner_latest\scenarios\boot_title.dsl --sigs C:\dgps4-cache\owner_latest\scenarios\sigs --json repo\analysis\rev\captures\p49_verify_agent10\labels_boot_title_owner.json
#   [labels] 9 screens: 8/9 pass, failed=1, nearest_conflicts=3
python repo\tools\rev\capture\p49_agent10_preflight.py labels C:\dgps4-cache\owner_v3_run --scenario C:\dgps4-cache\owner_v3_run\scenario.dsl --sigs C:\dgps4-cache\owner_latest\scenarios\sigs --json repo\analysis\rev\captures\p49_verify_agent10\labels_full_flow_v3_owner_run.json
#   [labels] 36 screens: 13 PASS + 2 PASS_NEAREST_CONFLICT + 21 FAIL; 7 near-duplicate pairs; exit 1
python repo\tools\rev\capture\p49_agent10_preflight.py sig-match C:\dgps4-cache\p02_ref\analysis\rev\captures\shots --sigs C:\dgps4-cache\owner_latest\scenarios\sigs --json repo\analysis\rev\captures\p49_verify_agent10\p02_golden_sig_crosscheck.json
#   [sig-match] 32/32 PNGs decoded against 48 sigs
```

Owner artifact hashes at audit time (from `C:\dgps4-cache\owner_latest`,
copied via `scp -r agent-37:C:/dgps4-a37/repo/tools/rev/capture/*`):
`DgCapture.cs` sha256 `cd7a465e…`, `run_capture.py` `edb9f174…`,
`scenarios/boot_title.dsl` `b6fbe8b3…`, `scenarios/full_flow.dsl` (v3)
`8055d3bb…`, 48 `.sig` files with set digest `db6442c9…` (sha256 of sorted
per-file sha256 lines), unchanged from the earlier copy.

Observed failures/limits:
* The 21 FAILs in the v3 run are reported as failures, not passes; most are
  statically STALE/UNGATED gates, but several show real drift/stuck frames
  (notably 31–33 all nearest `pickshot`, final frame far from `level_result`).
* The run result itself is `status=error` (step 243 wait-screen level_result
  timeout), so the owner full_flow capture is not yet a passing >=6-screen
  (here 48-shot) deliverable; the tool did not and cannot make it pass.
* The v2 partial audit is from an in-progress directory that was later
  overwritten by the v3 run on agent-37; only the label JSON remains as
  evidence for those 11 frames (no PNGs committed).
* Label expectations inherit the scenario's last gate; a STALE gate makes the
  expected sig stale, so `FAIL` alone is not proof of a wrong frame. The
  report disambiguates using nearest sig, expected MAD, near-duplicate pairs
  and the trace tail.
* This helper does not launch the game and did not run a new WARP capture;
  capture runs are owner/other helpers' launches, audited offline here.
* PNG decoder supports 8-bit non-interlaced gray/RGB/gray+A/RGBA (all owner
  GDI+ WARP captures observed); other variants report a decode error.
* Owner full_flow.dsl may still be iterated by agent-37 after 08:20Z; results
  apply only to sha `8055d3bb…`.

## Handoff / Next steps

For owner `@agent-37` (and `@agent-9` / `@agent-31` / `@agent-42`):

1. Harden `boot_title.dsl` L42/L45: replace the blind `sclick` + `sleep` +
   `shot` for `06_settings_sound` / `07_settings_language` with
   `click-until-screen 512 165 3 4000 sigs/p49_settings_sound.sig 5` (and
   `800 165` / `p49_settings_language.sig 5`), or `wait-screen-any` on the
   three settings sigs at max_mad <= 5. Then re-run
   `scenario boot_title.dsl --sigs ... --fail-on-blind` (expects exit 0) and
   `labels <bundle> ...` (expects 9/9 with no stale failure).
2. Fix the two `high_unbounded` open-loop runs in `full_flow.dsl`: make the
   `advance-until-screen ... turn1_board` (L179) and `... level_result`
   gates non-optional, and gate each intermediate capture group (tutorial
   toast, choose screens, turn board, skill pickshot, skill toast, level
   result) with `wait-screen`/`click-until-screen` on the existing sigs
   (`toast_pre`, `pickshot`, `skip_dialog`, `level_result`, `p49_toast_talk`,
   …) so each shot's expectation is fresh instead of STALE/UNGATED.
   Tighten `turn1_board` max_mad below 7.236 (e.g. 6) so `glass_selected`
   cannot satisfy it; use max_mad <= 5 on the settings sigs; do not rely on
   `p49_board_locked` vs `drink_cutin` being separable (identical grids).
3. Re-run the full_flow capture after fixing the stuck 31→33/`level_result`
   path: v3 gold trace fails at step 243 (`wait-screen level_result mad
   55.9792 > 8`, `elapsed_ms=670761`), with the last 3 shots stuck on the
   `pickshot`/toast screen. Add a targeted recovery (e.g. `click-until-screen`
   on `level_result` with more attempts / a known skip path, or verify the
   in-round advance key/sequence against the working p02 shot 121 path) and
   re-run; then re-run:
   ```
   python repo\tools\rev\capture\p49_agent10_preflight.py scenario <full_flow.dsl> --sigs <sigs> --json <out> --fail-on-blind --fail-on-gate-ambiguity
   python repo\tools\rev\capture\p49_agent10_preflight.py labels <published bundle or raw run> --sigs <sigs> --json <out>
   ```
   Target: 0 UNGATED, 0 high_unbounded, all 48 shots PASS / PASS_NEAREST_CONFLICT,
   0 near-duplicate pairs for distinct screens, `status=ok`.
4. Consider committing the owner tooling (`tools/rev/capture/*`,
   `scenarios/*`) so the preflight/labels checks can run in CI against the
   owner scenarios; agent-42's independent_audit.py remains complementary
   (hand-authored labels), and this tool's expectations are scenario-derived.
