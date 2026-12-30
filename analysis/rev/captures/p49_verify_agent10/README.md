# p49 helper evidence — agent-10 (static capture preflight, signature separability, scenario-derived label audit)

Independent, stdlib-only audit of the p49 original-runtime capture scenarios,
signatures and captured frames. No owner files were modified and no game
binary/media is committed here; raw runs remain outside git on the capture
hosts (`C:\dgps4-cache\...`).

Tool: `tools/rev/capture/p49_agent10_preflight.py`
Tests: `tests/rev/test_p49_agent10_preflight.py` (22 tests, all pass).

## Provenance (owner artifacts read read-only from agent-37, 2026-12-30 ~08:19Z)

| artifact | bytes | sha256 |
|---|---:|---|
| `tools/rev/capture/DgCapture.cs` | 70333 | `cd7a465e69efcd6d84b095ad5b513777fb7cfe854d0606c75fa9b2f8f55803cf` |
| `tools/rev/capture/run_capture.py` | 19625 | `edb9f174471613fda705dae6e18804411c8c8969222689443a5be5bb54b1f0d1` |
| `scenarios/boot_title.dsl` | 1569 | `b6fbe8b3c562f2f4dcf065fcad6a510deb0445d2b8c0fc84e1693f9e2b017b3a` |
| `scenarios/full_flow.dsl` (v3) | 12379 | `8055d3bbfeaed3c658121ea88a239d44ead2aa0b9745f724cd1f5e8aa2b7c9bd` |
| `scenarios/full_flow.dsl` (v2, partial run) | 12059 | `588b6a5a63c670fd19cef2c470cca890828e11752010c7eb44d76f23cc6ce650` |
| `scenarios/sigs/*.sig` (48 files) | — | set digest `db6442c9ea1aab281a7f133a34e688afce520c4f51b1a43cfbb1b6e366caed21` (sha256 of sorted per-file sha256 lines) |

Owner boot_title bundle and v3 run directory were copied byte-for-byte from
`agent-37:C:/dgps4-a37/repo/analysis/rev/captures/p49/boot_title` and
`agent-37:C:/dgps4-cache/capture_runs/full_flow` to `C:\dgps4-cache\`
(`owner_boot_title`, `owner_v3_run`). p02 reference PNGs were extracted with
`git archive origin/agent-6/p02 analysis/rev/captures/shots` into
`C:\dgps4-cache\p02_ref`.

## Tool checks

* `signatures <sigs-dir>` — pairwise 16x9 luma-grid MAD over every `.sig`,
  nearest/second-nearest neighbor + margin per signature, ambiguous pairs
  below `--ambiguity-mad` (default 6.0), identical pairs.
* `scenario <dsl> --sigs <dir>` — static DSL preflight mirroring
  `DgCapture.cs` op arity and `optional` semantics. Classifies each `shot` by
  its covering screen assertion:
  `VERIFIED` (mandatory fresh screen gate, no state-changing input after it),
  `SOFT` (fresh gate marked `optional`), `STALE` (a state-changing input
  happened after the last screen gate), `UNGATED` (no screen gate applies,
  including after `click-until-not-screen` closes an overlay).
  Also reports open-loop input runs (>=2 state-changing inputs with no screen
  gate between; `high_unbounded` when not bounded by a mandatory screen gate),
  non-discriminating gates (gate `max_mad` >= MAD to a different signature),
  missing signatures, malformed/fragmented DSL (detects the newline-fragmented
  file seen on 2026-12-30), launch/WARP flag problems, duplicate/bad shot
  names.
* `labels <bundle-or-run> --sigs <dir> [--scenario <dsl>]` — derives expected
  signatures for every shot from the scenario's own gates (no hand-written
  map), decodes each screenshot (`*.png.b64` in a published bundle or
  `screens/*.png` in a raw run), recomputes the 16x9 luma grid with an
  independent PNG decoder, and reports MAD vs expected sig(s), nearest/second
  nearest sig, nearest conflicts, failed-shot nearest-sig histogram
  (stuck-screen signal) and near-duplicate screenshot pairs
  (16x9 grid MAD <= `--duplicate-mad`, default 3.0).
* `sig-match <png-dir> --sigs <dir>` — nearest signatures for any directory
  of reference PNGs (used to validate sigs against p02's independent golden
  shots).

## Results

### 1. Signature separability (`sig_separability.json`)

48 sigs, 1128 pairs: pairwise MAD min 0.0, median 36.271, max 248.278.
11 pairs below 6.0 MAD, 1 identical pair:

| pair | MAD |
|---|---:|
| `drink_cutin` ~ `p49_board_locked` | 0.000 (identical grids) |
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

Consequence: gates whose threshold is >= the other sig's MAD cannot
distinguish those screens (see non-discriminating gates below). In
particular `p49_settings_sound` vs `p49_settings_language` inter-sig MAD is
5.896 while full_flow gates them at `max_mad 5` (only 0.9 MAD headroom);
`p49_board_locked` cannot be distinguished from `drink_cutin` at all.

### 2. Static scenario preflight

**`boot_title.dsl`** (`scenario_preflight_boot_title.json`) — 48 steps,
9 shots: `VERIFIED=7`, `STALE=2`, `SOFT=0`, `UNGATED=0`; 0 structural issues;
1 open-loop run (L40-L46, 3 inputs, `medium_bounded` by title gate);
1/7 screen gates non-discriminating (`L37 wait-screen settings max_mad 8`
vs `p49_settings_general` MAD 1.729 — same Settings screen).

Stale shots:
* `06_settings_sound` L42 — `sclick 512 165` then `sleep 2500` then shot, no
  gate; last gate is `wait-screen settings` L37.
* `07_settings_language` L45 — `sclick 800 165` then `sleep 2500` then shot,
  no gate; last gate still L37.
The signatures `p49_settings_sound.sig` and `p49_settings_language.sig`
already exist in the sig set, so `click-until-screen` on those sigs would
make both shots hard-gated without changing timing on a healthy run.

**`full_flow.dsl` v3** (`scenario_preflight_full_flow.json`, sha
`8055d3bb...`) — 302 steps, 48 shots: `VERIFIED=13`, `STALE=25`, `SOFT=8`,
`UNGATED=2`; 0 structural issues; 3 open-loop runs (2 `high_unbounded`); 6/27
screen gates non-discriminating.

Blind shot count = 27 (25 stale + 2 ungated):
* stale: `05_opening_quote`, `06_opening_cutscene_page`, `10_bar_bartender`,
  `13_fam_choose_pressed`, `14_first_toast_glass`,
  `15_first_toast_tutorial`, `16_tutorial_first_toast_cutin`,
  `17_tutorial_story_line`, `18_tutorial_hand_hint`, `19_tutorial_skip_cg`,
  `20b_turn1_board_bottle_selected`, `21_round_view_hand`,
  `22_round_bottle_select`, `22b_round_lockin_hand`, `23_round_glass_pick`,
  `24_round_first_drink`, `25_round_drink_locked`, `26_round_turn2_board`,
  `27_turn2_glass_select`, `28_skill_pick_a_shot_cutin`,
  `29_skill_select_glasses`, `30_skill_glass_pick`, `31_skill_toast`,
  `32_skill_toast_cheers`, `33_fam_drunk_reaction`.
* ungated: `44_bar_after_pause` L379, `48_search_notes_closed` L401 (after
  `click-until-not-screen` closes an overlay: lands on an unasserted screen).
* soft (optional gate only; timeout still yields `status=ok`): `39_pause_menu`,
  `40_settings_opened`, `41_settings_sound`, `42_settings_language`,
  `43_back_to_pause_menu`, `45_bar_book_piles`, `46_examine_prompt`,
  `47_search_notes`.

Open-loop input runs:
| lines | inputs | next gate | risk |
|---|---:|---|---|
| L86-L91 | 3 (`skey W 1500` x2 + `W 2500`) | `wait-screen fam_talk` mandatory | medium_bounded |
| L109-L167 | 23 (`sclick` 512,505; 512,385; 21x `skey ENTER`) | `advance-until-screen turn1_board` **optional** | high_unbounded |
| L200-L313 | 33 (4x `skey ENTER`, 14 `sclick`, more ENTER) | `advance-until-screen level_result` **optional** | high_unbounded |

Non-discriminating gates (threshold >= MAD to a different sig):
* L179 `advance-until-screen turn1_board` max 12 vs `glass_selected` 7.236
  (optional)
* L193 `wait-screen turn1_board` max 12 vs `glass_selected` 7.236
* L338 `wait-screen postround_bar` max 8 vs `bar_roam` 3.083
* L346 `wait-screen p49_pause_menu` max 8 vs `pause_menu` 0.764 (optional)
* L355 `wait-screen-any p49_settings_general,sound,language` max 10 vs
  `settings` 1.729 (optional)
* L370 `wait-screen p49_pause_menu` max 8 vs `pause_menu` 0.764 (optional)

### 3. Scenario-derived label audits

**Owner `boot_title` published bundle** (`labels_boot_title_owner.json`) —
9 screens decoded; 8/9 pass strict scenario expectations:
* `05_settings_general` -> nearest `p49_settings_general` 0.424 (expected
  `settings` 1.486, pass with nearest conflict).
* `06_settings_sound` -> nearest `p49_settings_sound` 1.361 (expected
  `settings` 7.486, pass with nearest conflict; scenario STALE).
* `07_settings_language` -> nearest `p49_settings_language` 1.326 (expected
  `settings` 9.861 -> FAIL under the scenario contract, because the stale L37
  gate expects the General tab). The frame itself shows the language tab; the
  failure is a gating/label-contract defect, not a wrong screenshot.

**Owner `full_flow` v2 partial raw run, first 11 screens**
(`labels_full_flow_v2_partial_11.json`, scenario v2 sha `588b6a5a...`) —
8/11 pass; 3 STALE shot failures: `05_opening_quote` (nearest
`p49_opening_quote` 0.278), `06_opening_cutscene_page` (nearest
`p49_opening_cutscene` 1.604), `10_bar_bartender` (nearest `near_counter`
0.611). Near-duplicate: `08_bar_intro` ~ `09_bar_free_roam` MAD 0.854.

**Owner `full_flow` v3 fresh-launch run on a37** (`labels_full_flow_v3_owner_run.json`,
`owner_full_flow_v3_result.json`, `owner_full_flow_v3_trace_tail.jsonl`,
scenario sha `8055d3bb...`, raw run copied from
`agent-37:C:/dgps4-cache/capture_runs/full_flow` at 08:18Z):
* Worker result: `status=error`, `steps=243`, `failures=1`,
  `elapsed_ms=670761`, 36 screens captured, error
  `wait-screen timeout: sig=level_result mad=55.9792 > 8` at step 243
  (trace seq 427/428: `advance_screen` level_result 6 attempts mad 55.6458;
  `wait_screen` level_result mad 55.9792). The 12 late screens
  (`36_level_result`..`48_search_notes_closed`) were never captured, so this
  run cannot satisfy the full_flow coverage and `publish` refuses it
  (`status != ok`).
* Label audit: 13 PASS + 2 PASS_NEAREST_CONFLICT + 21 FAIL out of 36. Most
  FAILs are because 25 of the shots are STALE/ungated by the scenario, but
  they expose real drift:
  * `05_opening_quote` -> `p49_opening_quote` 0.083 and
    `06_opening_cutscene_page` -> `p49_opening_quote` 0.438 (same quote frame
    4.2 s apart; the "cutscene page" shot is not the cutscene; pair MAD 0.521).
  * `10_bar_bartender` -> nearest `bar_intro` 14.25 (no sig close; mid-walk
    frame; STALE).
  * `14_first_toast_glass` -> `toast_pre` 11.479; `15_first_toast_tutorial` ->
    `toast_pre` 3.271; `16_tutorial_first_toast_cutin` -> `toast_pre` 1.639;
    `17_tutorial_story_line` -> `toast_pre` 4.729 (four shots on/near the
    toast screen, not the previous `choose_tutorial` gate).
  * `18_tutorial_hand_hint` -> nearest `level_result` 5.312 (odd mid-frame,
    not a named gate); `19_tutorial_skip_cg` -> `skip_dialog` 0.118.
  * `20_turn1_board` nearest `glass_selected` 3.62 but passes `turn1_board`
    at 5.944 (nearest conflict); `20a_round1_tutorial_popup` passes 1.007.
  * `20b_turn1_board_bottle_selected` -> nearest `turn2_board` 6.49;
    `21_round_view_hand` -> `turn1_board` 5.715; `22_round_bottle_select` ->
    nearest `glass_selected` 2.09 (expected `turn1_board` 7.368);
    `22b_round_lockin_hand` -> `drink_cutin` 14.806; `23_round_glass_pick` ->
    `drink_cutin` 5.035; `24_round_first_drink` -> `p49_first_drink` 1.771;
    `25_round_drink_locked` -> `p49_toast_talk` 14.306; `26_round_turn2_board`
    -> `p49_toast_talk` 8.194; `27_turn2_glass_select` -> `puke_talk` 11.139;
    `28_skill_pick_a_shot_cutin` -> `opening_event` 9.708;
    `29_skill_select_glasses` -> `turn1_board` 9.354; `30_skill_glass_pick` ->
    `pickshot` 3.806; `31_skill_toast` -> `pickshot` 13.528;
    `32_skill_toast_cheers` -> `pickshot` 12.167; `33_fam_drunk_reaction` ->
    `pickshot` 13.201.
  * Stuck cluster: `31_skill_toast` ~ `32_skill_toast_cheers` MAD 1.597,
    `31_skill_toast` ~ `33_fam_drunk_reaction` MAD 2.368,
    `32` ~ `33` MAD 3.26 (three "different" shots of the same screen); the
    following `advance-until-screen level_result` failed after 26 attempts
    (`advance_screen` mad 70.9722), then 6 more ENTER inputs + a second
    `advance_screen` (6 attempts, mad 55.6458) and `wait_screen` (mad
    55.9792) still failed. Final captured frame `33_fam_drunk_reaction` has
    mean luma 53.82 and 97.22% of cells > 16 vs `level_result.sig` mean luma
    17.99, so the game is still on a bright in-game screen, not the result
    screen.
  * Near-duplicate pairs (7 total, MAD <= 3.0): 05~06 (0.521), 12~13 (0.583),
    08~09 (0.833), 07~19 (1.368), 31~32 (1.597), 31~33 (2.368), 20~22 (2.826).

### 4. Signature cross-check on p02 golden shots (`p02_golden_sig_crosscheck.json`)

All 32 p02 reference PNGs decode; nearest-sig matches confirm the signature
set on an independent harness/run (examples): `001_probe_01` ->
`p49_opening_quote` 0.44; `002_probe_02` -> `lang_select` 1.60;
`003_after_lang_confirm` -> `splash_alliance` 0.81; `006_video_05` -> `title`
0.78; `010_settings_from_title` -> `p49_settings_general` 0.65 (`settings`
1.84); `012_settings_language` -> `p49_settings_language` 1.47
(`p49_settings_sound` 6.62); `014_after_newgame_click` -> `difficulty` 3.44;
`018_story_a1` -> `opening_event` 0.17; `021_after_skip_story` ->
`skip_dialog` 1.50; `030_walk_03` -> `fam_talk` 6.85;
`086_drink_choose_mid` -> `p49_glass_choose` 2.93 (`choose2_phase` 3.04);
`107_puke_wait1` -> `puke_talk` 4.12; `118_after_fade` -> `level_tutorial`
0.83; `121_after_level_ok2` -> `level_result` 2.67; `127_ingame_pause4` ->
`pause_menu` 2.85 (`p49_pause_menu` 3.48); `129_ingame_settings2` ->
`settings` 0.50; `139_title_after_save_b` -> `title` 1.63. Frames without a
matching signature (e.g. unrelated bar/search exploration frames) have
nearest MAD >= 8.69 and are not claimed as matches.

## Reproduce

```powershell
$T = "repo\tools\rev\capture\p49_agent10_preflight.py"
$S = "C:\dgps4-cache\owner_latest\scenarios\sigs"
$E = "repo\analysis\rev\captures\p49_verify_agent10"
python $T signatures --sigs $S --ambiguity-mad 6 --json $E\sig_separability.json
python $T scenario C:\dgps4-cache\owner_latest\scenarios\boot_title.dsl --sigs $S --json $E\scenario_preflight_boot_title.json
python $T scenario C:\dgps4-cache\owner_latest\scenarios\full_flow.dsl --sigs $S --json $E\scenario_preflight_full_flow.json
python $T sig-match C:\dgps4-cache\p02_ref\analysis\rev\captures\shots --sigs $S --json $E\p02_golden_sig_crosscheck.json
python $T labels C:\dgps4-cache\owner_boot_title --scenario C:\dgps4-cache\owner_latest\scenarios\boot_title.dsl --sigs $S --json $E\labels_boot_title_owner.json
python $T labels C:\dgps4-cache\owner_v3_run --scenario C:\dgps4-cache\owner_v3_run\scenario.dsl --sigs $S --json $E\labels_full_flow_v3_owner_run.json
python -m unittest repo.tests.rev.test_p49_agent10_preflight -v   # 22 tests OK
```

## Limitations

* Static preflight cannot prove a STALE shot is pixel-wrong (an input may be
  a no-op); it proves the scenario has no screen assertion covering it, which
  is the precondition for silent desync. Label audit then checks the actual
  pixels against the last asserted signature.
* Label audit expectations inherit the scenario's last gate; after blind
  inputs the expected sig may describe an earlier screen. That is reported as
  `FAIL` with `nearest_sig`/`expected_mads`, so real drift is distinguished
  from a stale expectation by the nearest sig and near-duplicate pairs.
* PNG decoder handles 8-bit non-interlaced gray/RGB/gray+A/RGBA (all owner
  WARP GDI+ captures); other PNG variants raise a decode error.
* This helper does not launch the original game; capture runs are owner /
  other helpers' fresh WARP launches, audited offline here.
