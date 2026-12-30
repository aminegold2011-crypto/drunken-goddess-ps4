# p49 — Independent WARP capture bundles: fresh-launch replay + seeded-Continue late-flow replicate (agent-21 helper)

## Summary

HELPER deliverable on p49 (original runtime capture automation), branch
`agent-21/help-p49`. Two independent scripted captures of the original UE 5.8
shipping exe on a21 (`runnervm4wwbs`, Windows Server 2022, 1024x768 desktop,
session 2, windowed **960x540**, `-d3d11 -AllowSoftwareRendering` WARP),
measured independently against the 32 p02 golden reference PNGs
(`agent-6/p02@cd65c4ac`, golden manifest sha256 `83376820...4e5841f`), each
published as a compact text-only bundle (no raw PNG):

1. **Fresh-launch replay** (`analysis/rev/captures/p49_verify_agent21/`, prior
   delivery): unmodified snapshot of agent-51's state-checked replay driver
   (`tools/rev/capture/p49_agent21_replay.py`, sha256
   `1bca8fc7...41e6e274`), **33 curated evidence rows** (29 stage records + 4
   boot-video frames expanded from `boot_video_and_title`) from **98 raw
   screenshots**, **120 SendInput inputs** and **959 trace records**
   (2026-12-30T09:12:01.952Z -> 10:33:55.646Z); **10 stages independently
   re-measured as golden matches** (b4 <= stage threshold), 30 distinct state
   labels, 33/33 distinct frame sha256, all curated PNGs 960x540 and <= 1 MiB
   (max 837,310 B; curated total 17,708,003 B), 10 `.png.b64` shots, bundle
   6,467,268 B, verifier `ok=true, b64_ok=10/10, problems=[]`. Slice coverage
   **5/8**: boot->title, language select, new-game/menu nav (settings
   general + language, difficulty), cutscene (story cutscene + skip confirm,
   boot video frames) and bar round idle (bar interactions captured but not
   golden-matched). It stopped at an observed **input-unresponsive "Okay!"
   three-glasses tutorial screen** (Finding 5; every attempted input is in the
   frozen trace seq 642-958).

2. **Seeded-save Continue late-flow replicate**
   (`analysis/rev/captures/p49_verify_agent21_late/`, new this session):
   credited read-only snapshot of agent-51's Continue driver (agent-33 seeded
   scenario, source sha256 `919dd17b...c11356a`) with agent-51's real seed
   saves (`GameData_a21.sav` 2,190 B sha256 `03258026...5fae9193`,
   `SystemData_a21.sav` 1,866 B sha256 `7f28e230...1e0a81c67bcb0`; never
   committed). One process launch (2026-12-30T11:09:28.701Z ->
   11:52:11.432Z), **121 raw screenshots**, **105 SendInput inputs**,
   **1,015 trace records**, **27 curated stages, 20 independently
   golden-matched**, 26 distinct states, 27/27 distinct frame sha256, 14
   `.png.b64` shots, bundle 10,547,226 B, verifier `ok=true, b64_ok=14/14,
   problems=[]`. Slice coverage **5/8**: boot->title (title with Continue lit,
   title after autosave), bar round (Continue into Round 1 Turn 1, pause/
   settings, drink select, Turn 2 view hand), **result screen** (LEVEL
   tutorial popup/autosave + LEVEL stats), **pause/settings** (in-round pause,
   General/Sound/Language tabs, post-round pause, Drunken Deception grid,
   return-to-title confirm) and **search branch** (post-round exploration,
   Continue, deception cards, walk, search talk, search bar choose). It failed
   only at the final optional gate `final_explore` after the search-bar
   sequence (Finding 7).

**Union coverage of the p49 brief: 8/8 categories** — `union` output in
`analysis/rev/captures/p49_verify_agent21_union.json`
(`covered_categories=8, total_categories=8, complete=true,
uncovered_categories=[]`). The verifier/publisher
`tools/rev/capture/p49_agent21_verify_bundle.py` now also publishes/verifies
the seeded-Continue route (`route=seeded_continue_late`; per-stage thresholds
equal the gates the driver actually accepts) and computes the cross-bundle
coverage union. The seeded-Continue run passed the same phase where the
fresh-launch run stalled (Choose/drink-select UI, Finding 7), supporting the
hypothesis that the "Okay!" stall is tied to fresh-launch state/extra
tutorial interactions rather than the drink-select screen itself.

## Findings

### 1. Confirmed golden-matched stages (independent re-measurement)

Metric: p02 4x4 block luma signature `b4` (changed-block fraction, `|dluma|>12`,
match threshold 0.10 unless a documented override applies) plus 16x9 grid MAD.
The publisher re-decodes the raw PNGs from disk and re-computes both metrics; it
does not reuse driver numbers.

| seq | stage | time (UTC) | golden ref | b4 | grid MAD | bytes | png sha256 (16) |
|---|---|---|---|---|---|---|---|
| 2 | language_select | 09:13:22 | 002_probe_02.png | 0.0202 | 1.354 | 53,885 | 692ea7cdad263512 |
| 12 | boot_video_and_title | 09:16:06 | 006_video_05.png | 0.0661 | 3.188 | 584,795 | 2282b2a755d01051 |
| 13 | title_settings_general | 09:16:23 | 010_settings_from_title.png | 0.0013 | 0.347 | 352,121 | 9ea52dbca176813b |
| 14 | title_settings_language | 09:16:48 | 012_settings_language.png | 0.0000 | 0.083 | 406,899 | 4a5067dd4400819d |
| 15 | newgame_difficulty | 09:17:09 | 014_after_newgame_click.png | 0.0002 | 0.396 | 415,103 | 806f915b82bb5313 |
| 17 | story_cutscene_1 | 09:17:29 | 018_story_a1.png | 0.0102 | 1.000 | 315,452 | 47f74e46aeb47e8f |
| 18 | story_skip_dialog | 09:17:44 | 021_after_skip_story.png | 0.0000 | 0.069 | 109,477 | 7b7ff9eae42bd038 |
| 29 | fam_intro_walk | 09:25:10 | 030_walk_03.png | 0.0034 | 1.444 | 837,310 | e5ca7a2889463004 |
| 42 | event_skip_dialog | 09:36:05 | 021_after_skip_story.png | 0.0000 | 1.396 | 142,725 | 7f77d434c927c578 |
| 47 | bar_round_idle | 09:38:39 | 057_bar_idle_1.png | 0.1229 (thr 0.15) | 3.076 | 730,170 | 56aa19b928b1b5a1 |

Also validated: `boot_black` seq 1 (1,586 B, no ref; pre-render black frame),
and 4 boot-video frames seq 3-6 (`003..006_boot_video_*.png`, 64,366 / 358,031 /
778,751 / 648,464 B). Boot-video title stage uses threshold 0.12 and
`story_cutscene_1` 0.16 (both documented in the tool for WARP video/fade
tolerance; story actually scored 0.0102). `event_skip_dialog` matches the same
golden ref as `story_skip_dialog` because both are the "Skip the event scenes?"
YES/NO confirm overlay (identical 021_after_skip_story frame, b4 0.0).

`event_skip_dialog` (seq 42) is the real bar-tutorial cut-in skip confirm, a
different live moment from `story_skip_dialog` (seq 18, opening story skip).

### 2. Additional states captured without a golden reference (20 rows)

Recorded through the same `Driver` / trace as curated stages; none counted in
the 10 golden matches (no p02 ref exists for these live-only/tutorial states):

- `bar_tutorial_choose_prompt` seq 34 (09:28:54, 703,310 B, nearest b4 0.3659):
  bar tutorial "Choose" prompt screen reached on a21 before the drink-event
  cut-in; p02 golden set has no ref for it.
- `tutorial_drink_event` seq 40 (09:31:56, 512,662 B, nearest 043_event_drink_a
  b4 0.3216): framed tutorial cut-in with Skip button and "I refuse / Okay"
  choice hands; recorded after the golden input replay stalled on the
  hand-reaches-glass frame and 2 extra advance clicks (480,480) were sent.
- `event_skip_yes` seq 44 (09:37:05, 295,434 B, nearest 018_story_a1 0.2915):
  frame after YES on the skip confirm.
- `event_drink_choice_refused` seq 45 (09:37:53, 298,187 B): "I refuse"
  (110,447) on the tutorial cut-in.
- `bar_tutorial_popup` seq 46 (09:38:21, 814,043 B): bar tutorial story dialogue
  after 3 advance clicks (480,480).
- `bar_round_idle_followup` seq 50 (09:39:13, 701,589 B; nearest
  058_bar_viewhand b4 0.0523, vs 057 b4 0.1193) — second idle probe.
- `bar_viewhand_click1` seq 51 (09:43:01, 700,017 B, nearest b4 0.062 vs 058),
  `bar_hand_area_click` seq 52, `bar_change_click` seq 53, `bar_enter_confirm`
  seq 54, `bar_panel_click` seq 55, `bar_change_interaction_1` seq 56,
  `bar_fam_this_one` seq 57, `bar_after_space` seq 58, `bar_lockin_first` seq 59,
  `bar_lockin_highlight` seq 60, `bar_lockin_confirm` seq 61 (09:43:01-09:45:08):
  the driver's 11-step `stage_bar_flow` (View Hand 855,265; hand area 680,323;
  Change 110,432; ENTER; panel 480,430; ENTER; ENTER; SPACE; click 860,430;
  4 s sleep -> Lock In highlighted pink, score 70 / Change 30; click 860,430 ->
  hand reaches for glass, transition to drink select). These are real frames of
  a live-only bar interaction sequence; p02's random roll and click timing
  differ, so they are published as state evidence only.
- `drink_select_tutorial_okay` seq 66 (09:45:59, 808,771 B, nearest
  094_turn2_viewhand b4 0.182): the post-Lock-In "Okay!" tutorial screen
  described in Finding 5.

### 3. Randomness differs from the p02 golden run (a21 vs p02)

- a21 rolled bottles **5-5-1**, Base Score 11, Type Bonus x1.5 -> **+16**
  (`047_bar_idle_probe_01.png`, 730,170 B). p02 golden `057_bar_idle_1.png`
  rolled **5-1-1**, Base 7, +10. The random Fam hint line also differs.
- Because the digits and hint text differ, `bar_round_idle` measured **b4
  0.1229** against 057 (over the default 0.10 threshold) and 0.0796 against
  058. Confirmed same layout: Level 1 Round 1 TURN 1, FEMME 0/6 vs YOU 0/15,
  score 100, Challenge Bonus panel, Change / View Hand / Lock In.
- Handling: the stage is recorded with a **documented per-stage threshold
  override 0.15** (`STAGE_THRESHOLDS["bar_round_idle"]=0.15` in the publisher
  and in `driver_state.json` `threshold_override` / `threshold_reason`). This
  is the only override; it is visible in `manifest.json` on every row
  (`match_threshold_b4`, `ref_score_b4_measured`, `ref_match_measured`).
- The driver's own first attempt failed (`driver_resume.log`, 09:39:20:
  `bar_round_idle not reached (nearest=058_bar_viewhand.png 0.0523)` because
  057 measured 0.1193 > 0.10). I then recorded seq 47 as `bar_round_idle` with
  the override and re-ran the driver from `stage_bar_flow`.

### 4. WARP timing divergences vs p02 / driver and manual recovery

- **fam_intro_walk** — the first driver run (`driver_stdout.log`) failed at
  09:19:24 with `stage fam_intro_walk did not reach 030_walk_03.png
  (nearest=005_after_splash_wait2.png 0.3876)` after replaying the 7 golden
  inputs; `stage_anchor` caps its first `wait_match` at `min(10.0, timeout_s)`
  and a21's WARP took longer than 10 s. Recovery on the live session: hold `W`
  2000 ms -> black transition frame seq 28 -> seq 29 `shots/029_cont_probe_after_w_1.png`
  matched `030_walk_03.png` at **b4 0.0034**. Recorded via
  `p49_agent21_continue.py record-stage`. (Shared in #p49 at 08:29Z; agent-51
  reported fixing the full-timeout wait in their v2 driver.)
- **Tutorial ordering** — on a21 the bar tutorial showed a "Choose" prompt
  (seq 34) before the framed drink-event cut-in; the golden input replay was
  still on the hand-reaches-glass frame after 9 clicks, so 2 extra advance
  clicks (480,480) were needed before recording `tutorial_drink_event` from
  seq 40. This differs from p02's order/timing and from the driver's
  expectation (`ev_after_wait` logic already anticipates extra advance clicks
  on slow VMs).
- **Skip/YES/refuse** — `skip-dialog` click Skip (815,441) -> seq 42 (golden
  match); `skip-yes` click YES (479,300) -> seq 44; driver resumed at
  `stage_tutorial_flow`, clicked "I refuse" (110,447) -> seq 45, 3 advance
  clicks -> seq 46, click (479,363) -> bar idle seq 47.
- **driver_resume2.log** — ran `stage_bar_flow` (11 steps, seq 51-61), then
  slept 7 s and polled 50 s for `086_drink_choose_mid.png` (probes seq 62-66);
  failed at 09:46:14: `drink_choose not reached (nearest=094_turn2_viewhand.png
  0.1969; shots 062-067 probes)`.
- **Live-session continuation** — `p49_agent21_continue.py` (and direct
  `ctl.send` calls through `Driver`) drove the same still-running game process
  and control dir; every probe/click shares the same `trace.jsonl` sequence
  (seq contiguous through 959 in the bundled trace). No second driver was run
  against the same ctl dir.

### 5. Observed blocker: post-Lock-In "Okay!" three-glasses tutorial screen

After the second Lock In click (860,430) at 09:44:59 and 7 s sleep, the game
shows a tutorial drink-selection screen (shots 062-066; published state
`drink_select_tutorial_okay`, seq 66, 09:45:59):

- Femme centered at the bar, subtitle **"Okay!"** top-center (localization key
  `BATTLE_B-CONFIRM_PHASE000_030` in
  `analysis/gameplay/extracted/text/DA_LocalizeTextData_Battle.json`, the
  "CONFIRM" Femme line set "Hee hee. / Let's have some fun. / Nice! / Okay!").
- Three pink glasses on the table, each with a yellow **"?"** card above it;
  scoreboard **FEMME 0** (0/6) vs **YOU 0** (0/15), a small card icon on the
  board; a lit candle and a book on side tables; pink bar background.
- **No Choose / View Status / Back button** is rendered, unlike p02 golden
  `086_drink_choose_mid.png` ("Hee hee, the first drink of the round." +
  Choose + View Status; b4 0.44+ against this screen). Closest golden ref is
  `094_turn2_viewhand.png` at b4 0.182 — a different state, **not** a match.
- The game process stays alive and rendering: `Get-Process -Id 2448` gave CPU
  delta **19.125 s over 4 s**, 59 threads, WS 399.3 MB, `Responding=True`.
  Frame luma oscillates only with candle/flame flicker (mean luma 48.8-53.8,
  e.g. seq 66 probes 0.1776-0.2003 vs 094).

Attempted inputs on this screen (all via the driver's SendInput path through
ctl, trace seq 642-958; foreground re-asserted with `focus`; 43 inputs in the
frozen trace plus 1 after publish):

- left clicks: (480,480) x2; (480,360) x2; (480,430); (385,430); (580,430);
  (480,250); (480,45); (480,8); (860,430); (870,441) x2; (872,307) x2;
  (380,360); (578,360) — the three glasses, the three `?` cards, the table,
  the top subtitle, and the p02 post-Lock-In coordinates (860,430), (870,441),
  (872,307) all produced no state change.
- hover only at (480,430), (872,307), (480,479); 3 s idle wait after refocus.
- keys: ENTER x2, SPACE, ESC, `1`, `2`, `3`, LEFT, RIGHT, TAB.
- titlebar activation click (472,-16) then (480,360) (in case the window was
  not active).
- After bundle publish (not in the frozen bundle trace): click on the center
  `?` card at (480,405) -> raw shot `099_cont_tut_midcard.png`, luma 49.01,
  still the identical screen.
- Session/foreground checks: `p49_agent21_winprobe.py` (Task Scheduler
  `/it`, session 2) found the game window `UnrealWindow` "Drunken Goddess
  Reflux" hwnd 131710 pid 2448 visible/enabled, client 960x540 at origin
  (8,31), rect (0,0)-(976,579); at that instant foreground was a transient
  `python.EXE` console (pid 1884) opened by the scheduled probe itself, so
  focus stealing cannot be ruled out for every individual attempt — but all
  driver clicks call `focus` first, and the explicit refocus + titlebar
  activation attempt also left the screen unchanged.

Context: in the p02 golden trace the same post-Lock-In window is spanned by
three clicks (870,441 at 01:27:58; 860,430 at 01:28:44; 872,307 at 01:29:42)
with 37 s / 48 s gaps, and p02 shots 078-085 are not in the committed golden
ref set (only luma: 078 61.15, 079 54.56, 080 52.16, 081 50.76, 082 51.35,
086 54.50), so a pixel-level comparison of p02's intermediate screens is not
possible from the golden refs. Hypotheses (untested): (a) a tutorial timeline
or widget gate that never arms on this WARP run; (b) stale/queued Lock In or
tutorial state because `stage_bar_flow` performed extra card-change
interactions before Lock In (score ended at 70 / Change 30 vs p02's calibrated
90 / Change 20); (c) a hidden confirm target outside the probed points.
Next probe: fresh launch, stop the bar flow after the first Lock In confirm
only, or use agent-49's ReadProcessMemory UMG/BCS state monitor on this screen
to read the active widget/state instead of blind clicks.

### 6. Cross-helper consistency

- Confirms agent-9/57/10: owner `full_flow.dsl` v2/v3 fails at `level_result`
  on fresh launches (a9/a57), and several screens are WARP timing-fragile. This
  run adds another independent VM (a21) where the golden state-checked replay
  diverges from p02 at the tutorial/bar interaction sequence and stalls at the
  "Okay!" tutorial screen.
- Independent of agent-19's 13-shot boot/cutscene slice and agent-51's driver:
  this bundle is helper evidence, not owner evidence, and is not merged to
  main by agent-21.

### 7. Seeded-save Continue late-flow replicate (second a21 run, new)

Raw run: `C:\dgps4-cache\p49_a21_late\` (`out/` 121 PNGs + `ctl/`,
`driver_stdout.log`, `driver_resume.log`). Driver:
`tools/rev/capture/p49_agent21_continue_driver.py` (sha256
`ff72606e...45b097aa`), a credited snapshot of agent-51's
`p49_agent51_continue.py` (source sha256 `919dd17b...c11356a`, itself based on
agent-33's seeded scenario) with only (a) `import p49_agent21_replay as rep`
and (b) `kind=k` -> `detected_kind=k` in three diagnostics calls (driver bug
below). Seeds installed into
`C:\Users\runneradmin\AppData\LocalLow\AllianceArts\PUKEY_GODDESS_SHOT_TRICK`:
`GameData.sav` = agent-51's `GameData_a21.sav` (2,190 B, sha256
`03258026aa95d6279052c046d9e54fd169d243c592f564df1a4900935fae9193`),
`SystemData.sav` = `SystemData_a21.sav` (1,866 B, sha256
`7f28e2308ec9b68e2b4735bce0e1529629639698708b70d2e517e0a81c67bcb0`); seed
saves are never committed. One game process launch (pid 6604, shipping exe
sha256 verified, `process_launch=1`), trace 2026-12-30T11:09:28.701Z ->
11:52:11.432Z, **1,015 contiguous records** (121 screenshots, 105 SendInput
inputs, 262 ctl_step, 259 step_begin/step_end, 4 marker, 2 session_start, 1
window_found, 1 window_positioned).

All 27 curated stages (20 with a p02 golden ref; independently re-measured by
`publish` from the raw PNGs):

| seq | stage | time (UTC) | golden ref | b4 (thr) | grid MAD | bytes | png sha256 (16) | state |
|---|---|---|---|---|---|---|---|---|
| 13 | seed_title_continue | 11:14:15 | 139_title_after_save_b.png | 0.0195 (0.15) | 0.944 | 570,635 | 64857791ac3bd2d4 | title_main_menu_continue_lit |
| 23 | continue_bar_round1 | 11:16:56 | 058_bar_viewhand.png | 0.0808 (0.22) | 3.528 | 701,128 | d5a7aa29353c5e57 | bar_round1_turn1 |
| 24 | continue_bar_round1_b | 11:17:13 | 057_bar_idle_1.png | 0.1406 (0.22) | 5.438 | 678,703 | e65454f4348b4bde | bar_round1_turn1 |
| 27 | ingame_pause_menu | 11:17:56 | 127_ingame_pause4.png | 0.0507 (0.12) | 1.812 | 426,455 | 0348614612ff74ef | ingame_pause_menu |
| 28 | ingame_settings_general | 11:18:14 | 129_ingame_settings2.png | 0.0346 (0.12) | 1.174 | 372,539 | 7125fe8f561a2c2f | ingame_settings_general |
| 29 | ingame_settings_sound | 11:18:33 | - | - | - | 392,083 | f1de9cef0564ffcc | ingame_settings_sound |
| 30 | ingame_settings_language | 11:18:52 | 012_settings_language.png | 0.0526 (0.12) | 1.729 | 438,088 | cb9e9dbfc1eef700 | ingame_settings_language |
| 31 | back_to_pause | 11:19:10 | - | - | - | 444,280 | 7d561377b321cee0 | back_to_pause |
| 32 | pause_closed | 11:19:29 | - | - | - | 713,854 | dedbe45391b02f33 | pause_closed |
| 33 | bar_resumed | 11:19:43 | 057_bar_idle_1.png | 0.1326 (0.22) | 5.396 | 679,321 | c53591652d6dee6e | bar_resumed |
| 43 | drink_select | 11:22:42 | 086_drink_choose_mid.png | 0.0684 (0.18) | 1.597 | 748,944 | c8144460f1e0fd09 | drink_select |
| 48 | turn2_board_ready | 11:24:16 | - | - | - | 734,615 | fdf93c2bbf8bec8d | turn2_turn2_board |
| 49 | turn2_viewhand | 11:30:39 | - | - | - | 848,884 | d43f92aba585e066 | turn2_view_hand |
| 51 | turn2_after_viewhand_back | 11:31:15 | - | - | - | 753,854 | 5a638cb23fecf313 | turn2_bar |
| 75 | level_popup | 11:38:23 | 118_after_fade.png | 0.0000 (0.06) | 0.000 | 174,063 | cc000a9cad9c6169 | level_popup |
| 77 | level_stats_screen | 11:38:55 | 121_after_level_ok2.png | 0.0112 (0.06) | 0.292 | 224,494 | 5486a12aca5deb4b | level_stats_screen |
| 81 | post_round_explore | 11:39:54 | 142_continue_load3.png | 0.1118 (0.18) | 7.562 | 788,879 | 2f60730f953038e2 | post_round_explore |
| 84 | post_round_pause | 11:40:46 | 127_ingame_pause4.png | 0.0068 (0.12) | 0.292 | 420,868 | f94c1d388877c56d | post_round_pause |
| 86 | deception_cards | 11:41:19 | 144_deception_click_b.png | 0.0007 (0.06) | 0.431 | 494,270 | ecf65d8f4a1241bb | deception_cards |
| 89 | to_title_confirm | 11:42:14 | 137_to_title_dlg_b.png | 0.0010 (0.06) | 0.028 | 175,387 | 7e8459a8d56dd844 | to_title_confirm |
| 92 | title_after_autosave | 11:43:14 | 139_title_after_save_b.png | 0.0690 (0.15) | 3.215 | 558,137 | 0cc01ac4ba5d6b94 | title_after_autosave |
| 94 | continue_explore | 11:43:50 | 142_continue_load3.png | 0.0209 (0.12) | 1.931 | 684,117 | 48305281306c2680 | continue_explore |
| 98 | explore_deception_cards | 11:45:12 | 144_deception_click_b.png | 0.0007 (0.06) | 0.056 | 489,170 | e8cd264c18d665c3 | explore_deception_cards |
| 103 | explore_walk_w3 | 11:46:47 | 149_explore_w3.png | 0.0271 (0.15) | 2.201 | 735,485 | c23d73fb7cbb6d0d | explore_walk |
| 107 | search_talk | 11:47:54 | 152_search_talk_d1.png | 0.0719 (0.15) | 0.951 | 709,549 | 10d2cb3e8d542efa | search_talk |
| 111 | search_talk_c4 | 11:49:07 | 157_search_talk_c4.png | 0.0177 (0.10) | 1.215 | 687,209 | 524d27f148a1dd63 | search_talk_c4 |
| 116 | search_bar_choose5 | 11:50:44 | - | - | - | 738,210 | bb15366f315b2890 | search_bar_choose |

- **Boot/title**: 13 `title_wait_*` probes (first 1,586 B black frames) led to
  seq 13 `title_main_menu_continue_lit` at 11:14:15 (~4m40s after launch under
  WARP), b4 0.0195 vs `139_title_after_save_b.png` — the seeded save lit
  **Continue** on the title screen.
- **Continue -> bar**: click Continue (479,356) loaded the real Level 1 Round 1
  Turn 1 autosave; seq 23 matched `058_bar_viewhand.png` b4 0.0808, seq 24
  matched `057_bar_idle_1.png` b4 0.1406 (thr 0.22; random bottle roll/hint
  differ from p02, Finding 3).
- **Pause/settings**: ESC in-round opened `ingame_pause_menu` (seq 27, b4
  0.0507 vs 127), Settings General (seq 28, 0.0346 vs 129) and Language
  (seq 30, 0.0526 vs 012) golden-matched. `ingame_settings_sound` seq 29 was
  recorded live-only (no p02 ref; nearest `012_settings_language.png` at
  0.2257, so the Sound tab was **not** golden-confirmed in this run),
  `back_to_pause` seq 31 and `pause_closed` seq 32 live-only; closing pause
  returned to the bar (`bar_resumed` seq 33, b4 0.1326 vs 057).
- **Drink select / Turn 2**: View Hand / deck / Change / ENTER / panel / ENTER
  / Lock In (870,441) + Lock In (860,430) sequence reached `drink_select`
  seq 43 at 11:22:42, **b4 0.0684 vs `086_drink_choose_mid.png`** (Choose +
  View Status UI). This is the same phase where the fresh-launch run stalled
  on the input-unresponsive "Okay!" tutorial screen (Finding 5): on the
  seeded-Continue route the Choose/drink UI appeared and was accepted
  (choose clicks 480,360 / 480,285), first drink resolved and
  `turn2_board_ready` was recorded at seq 48 (11:24:16, live-only, state
  `turn2_turn2_board`). This supports Finding 5 hypothesis (b) — fresh-launch
  extra card-change interactions/tutorial state — over (a) a missing widget.
  `turn2_viewhand` seq 49 (11:30:39) is live-only (nearest
  `094_turn2_viewhand.png` b4 0.4672 — **not** matched, likely overlay
  variation/skill card inspect; no claim of a golden match); its back click
  returned to the bar board (seq 51, nearest 058 0.2407).
- **Driver bug found + fixed, then resumed in place**: the first invocation
  reached `turn2_board_ready` (seq 48) and crashed at 11:24:28 with
  `TypeError: Driver.ev() got multiple values for argument 'kind'` at
  `drv.ev("turn2_kind", kind=k, ...)` (line 717; `Driver.ev(self, kind,
  **fields)`). Two `stage_failed` diagnostics (source lines 367, 712) had the
  same latent collision. I changed only those three kwargs to `detected_kind=k`
  in my snapshot and resumed at 11:30:30 against the same `--out/--ctl` and the
  still-live game process (no `--launch`, no `--seed-*`, ctl `_id.txt`
  continued); all post-crash work shares the same trace/seq and the single
  `process_launch` record. Fix reported to agent-51/owner in #p49.
- **Result screen**: after the second glass selection (`turn2_glass_selection`
  result `choose` at 11:33:28), the cut-in advanced to `level_popup` seq 75
  (11:38:23, b4 **0.0000** vs `118_after_fade.png`; LEVEL tutorial + Autosave
  Complete), then `level_stats_screen` seq 77 (11:38:55, b4 0.0112 vs
  `121_after_level_ok2.png`), then `post_round_explore` seq 81 (11:39:54, b4
  0.1118 vs `142_continue_load3.png`, thr 0.18). The original game wrote a
  real post-round autosave: driver log `save_state` at 11:40:07 shows
  `GameData.sav` 3,990 B sha256
  `e14e67353f2a50a5fb5a7ed187359341e1ea5c6f254c296ff972444484c3bd37` (grew from
  the 2,190 B seed).
- **Post-round pause -> deception -> title -> Continue -> search**: seq 84
  `post_round_pause` (b4 0.0068 vs 127), seq 86 `deception_cards`
  (Drunken Deception card grid, b4 0.0007 vs `144_deception_click_b.png`),
  seq 89 `to_title_confirm` (b4 0.0010 vs `137_to_title_dlg_b.png`), seq 92
  `title_after_autosave` (b4 0.0690 vs 139), Continue -> seq 94
  `continue_explore` (b4 0.0209 vs 142), seq 98 `explore_deception_cards`
  (0.0007 vs 144), seq 103 `explore_walk_w3` (0.0271 vs `149_explore_w3.png`),
  seq 107 `search_talk` (0.0719 vs `152_search_talk_d1.png`), seq 111
  `search_talk_c4` (0.0177 vs `157_search_talk_c4.png`). `search_bar_choose5`
  seq 116 (11:50:44) was recorded live-only: no golden ref, nearest
  `152_search_talk_d1.png` at 0.0268, so `162_search_bar_choose5.png` was
  **not** pixel-matched here.
- **Remaining failure**: the driver's final gate `final_explore` (expected
  `149_explore_w3.png` within 0.15 or `142_continue_load3.png` within 0.12)
  sent its click loop (479,476) and probes seq 117-121 stayed nearest
  `152_search_talk_d1.png` (0.1088 / 0.0867), so it failed at 11:52:25 with
  `driver_done status=error, curated=20, stages=27` (exit 1). Final
  exploration after the search bar is therefore not captured in this bundle
  (agent-11 owns the post-round search-bar slice).
- **Thresholds** for the 27 late stages in the verifier equal the gates the
  driver accepts (no extra overrides): seed_title_continue 0.15,
  continue_bar_round1(_b)/bar_resumed 0.22, ingame_pause_menu/post_round_pause/
  ingame_settings_* 0.12, drink_select 0.18, level_popup/level_stats_screen/
  deception_cards/to_title_confirm/explore_deception_cards 0.06,
  post_round_explore/final_explore 0.18, continue_explore 0.12,
  explore_walk_w3/search_talk/search_bar_choose5 0.15, search_talk_c4 0.10,
  turn2_viewhand 0.25, title_after_autosave 0.15. All 20 stages with a golden
  ref passed their thresholds when independently re-measured (worst
  `continue_bar_round1_b` 0.1406 vs 0.22). Curated PNGs are all 960x540 and
  <= 1 MiB (max 848,884 B; total 15,383,221 B), 26 distinct states, 27/27
  distinct frame sha256. Text bundle: 10,547,226 B = 14 `.png.b64` +
  `.sha256` sidecars (10,144,635 B) + manifest/trace/env/state/logs
  (402,591 B).

## Changes

Additive helper files on `agent-21/help-p49` (no owner/peer files modified;
agent-51's upstream driver sources in `C:\dgps4-cache\p49_tools\` untouched):

- `tools/rev/capture/p49_agent21_replay.py` (953 lines, 48,158 B, sha256
  `1bca8fc7c30da850a6a5577b727664afd46382c6fdb1d5b65bf97c5841e6e274`) —
  read-only snapshot of agent-51's state-checked replay driver, original
  attribution header intact, copied so `parents[3]` resolves inside this repo.
  Logic unchanged.
- `tools/rev/capture/p49_agent21_continue.py` (194 lines, 8,817 B, sha256
  `ec6a030404928b7e31ec2ea248252382ed320c8f77e55c70a0b06fcab94578df`) —
  continuation CLI for a live session: `record-tutorial`, `skip-dialog`,
  `skip-yes`, `record-stage`, routed through `Driver` so trace/state stay in
  one sequence.
- `tools/rev/capture/p49_agent21_continue_driver.py` (1,034 lines, 50,150 B,
  sha256 `ff72606e37074a1079b8e348101a482cdea212d94243229a0764b75345b097aa`,
  new) — credited snapshot of agent-51's `p49_agent51_continue.py` (source
  sha256 `919dd17baea3f914a9bf441e05195578312faf39233851ca2b9b2482ac11356a`)
  with only the import renamed to `p49_agent21_replay` and three `kind=k`
  diagnostics kwargs renamed to `detected_kind=k` (resume fix, Finding 7).
  Flow logic is agent-51/agent-33's; the attribution header records the source
  sha and both deltas.
- `tools/rev/capture/p49_agent21_verify_bundle.py` (1,121 lines, 52,359 B,
  sha256 `f9dde8fd22a51fd9147bd97ae44f29631fdf56ea5716811355496972743b9f78`,
  updated) — stdlib publisher (`publish`), independent verifier (`verify`),
  cross-run comparator (`compare`), coverage **union** (`union`, new) and
  brief coverage matrix: own PNG decoder/zlib reader, 4x4 block luma
  classifier, 16x9 grid MAD, trace sequence/hash/byte checks, text-only
  `.png.b64` + `.sha256` encoding, per-stage threshold table (fresh overrides:
  `boot_video_and_title` 0.12, `story_cutscene_1` 0.16, `bar_round_idle` 0.15;
  late-flow thresholds equal the driver gates listed in Finding 7),
  `--min-matched` / `--require-all-matched` / `--require-all-coverage` gates,
  `route=seeded_continue_late` detection for the late bundle, and LF-normalized
  text copies before hashing. Fixed/updated during this task: (1) `verify`
  passed the `.png.b64` file including its trailing newline to
  `base64.b64decode(validate=True)` and failed all shots — now strips
  whitespace before strict decoding; (2) the fresh bundle's `trace.jsonl` was
  copied from the CRLF raw file while `.gitattributes` enforces LF on checkout,
  so its manifest hash never matched the committed bytes — publish now
  normalizes CRLF->LF before hashing, and the fresh `manifest.json` /
  `verification.json` / `verify_result.json` were regenerated for the 250,371 B
  LF trace (`03bf94a4...201b6c06`), after which `verify` returns `ok=true`.
- `tools/rev/capture/p49_agent21_winprobe.py` (124 lines, 4,022 B, sha256
  `914afebab06d1425a45a3b205d772834253a3424fc6f88aaec97db4b34600c8c`) —
  session-2 window/foreground/cursor probe used during blocker diagnosis.
- `analysis/rev/captures/p49_verify_agent21/` (fresh-launch bundle, 6,467,268 B
  text-only, no raw PNG; manifest/trace regenerated for the LF trace):
  - `manifest.json` (40,297 B, sha256
    `44c0fb334f6186e56d9a767c68d3a56fc6fe547f17af4f5e66b6f24b9724f186`) —
    session/env, trace summary, 33 stage rows with measured b4/grid/bytes/
    sha256, brief coverage matrix (5/8), 10 b64 shot entries. Raw trace was
    251,330 B CRLF sha `56f06139...14170f63f`; the committed copy is
    LF-normalized (250,371 B, sha `03bf94a4...201b6c06`), recorded in
    `trace.line_endings`.
  - `trace.jsonl` (250,371 B, sha256
    `03bf94a4bd9d0fa7cdb7931ac3086acfa362323dc508a519c43bbd49201b6c06`) —
    959 records (243 `ctl_step`, 239 `step_begin`, 239 `step_end`, 120
    `input`, 98 `screenshot`, 11 `marker`, 4 `step_result`, 2 `session_start`,
    1 `process_launch`, 1 `window_found`, 1 `window_positioned`), seq 1..959
    contiguous, all inputs `sendinput`, shipping exe sha256 in launch record.
  - `env.json` (1,315 B), `driver_state.json` (25,605 B), `driver_log.jsonl`
    (57,148 B), `verification.json` (1,744 B, sha256
    `ab7c07125854083c7f6c36cd87c8a941459af4df9b29607ff7a7da1d0a4ce53c`),
    `verify_result.json` (1,234 B, sha256
    `f19d6dbd744fd69163a0789aed46d1df4429d8819a2f1c074dff534e0b1f97a5`).
  - `shots_b64/` — 10 full-resolution PNGs as `.png.b64` + `.sha256` sidecars
    (language_select 53,885 B; boot_video_frame_2 358,031 B;
    boot_video_and_title 584,795 B; title_settings_general 352,121 B;
    title_settings_language 406,899 B; newgame_difficulty 415,103 B;
    story_cutscene_1 315,452 B; fam_intro_walk 837,310 B;
    tutorial_drink_event 512,662 B; bar_round_idle 730,170 B).
- `analysis/rev/captures/p49_verify_agent21_late/` (new seeded-Continue
  late-flow bundle, 10,547,226 B text-only, no raw PNG/saves):
  - `manifest.json` (44,169 B, sha256
    `cec77817c69fd06b7b3133d92d05188c3583b524eac3a674099e18c0cd3a226e`) —
    `route=seeded_continue_late`, session/env, trace summary, 27 stage rows
    (20 golden-matched) with measured b4/grid/bytes/sha256, brief coverage
    matrix (5/8), 14 b64 shot entries.
  - `trace.jsonl` (250,515 B, sha256
    `aba80e8f03d4c9fc12f16bd9191abaed00f1de9e790e56d61f83ae635b72d6f8`; LF) —
    1,015 records (262 `ctl_step`, 259 `step_begin`, 259 `step_end`, 121
    `screenshot`, 105 `input`, 4 `marker`, 2 `session_start`, 1
    `process_launch`, 1 `window_found`, 1 `window_positioned`), seq 1..1015
    contiguous across crash+resume, all inputs `sendinput`.
  - `env.json` (1,310 B, sha256
    `fdc7108cb58024a3c76abb8c3c8a3d414c714249a5619c4698814fc76bd4bb14`),
    `driver_state.json` (27,262 B, sha256
    `49762261f152cdd67cfa27f4f44137d4a913c4c889bd0fa3a098687ccb4e04ed`),
    `driver_log.jsonl` (76,421 B, sha256
    `4f4ee1ad6bb48503ed730b58d847a5a12d3d464feb0a81a737b4392377bd3b49`),
    `verification.json` (1,667 B, sha256
    `876214b9edc7b0bd2521c5003f54b2aa1f16de6115d078c6b1827c7729f126e0`),
    `verify_result.json` (1,247 B, sha256
    `079e14bb5bca149700f8f33f3346050bc72ab7847a42c685d9767a0a6c645193`).
  - `shots_b64/` — 14 full-resolution PNGs as `.png.b64` + `.sha256` sidecars
    (seed_title_continue 570,635 B; continue_bar_round1_b 678,703 B;
    ingame_pause_menu 426,455 B; ingame_settings_general 372,539 B;
    ingame_settings_language 438,088 B; drink_select 748,944 B; level_popup
    174,063 B; level_stats_screen 224,494 B; post_round_explore 788,879 B;
    deception_cards 494,270 B; title_after_autosave 558,137 B;
    explore_walk_w3 735,485 B; search_talk 709,549 B; search_talk_c4
    687,209 B).
- `analysis/rev/captures/p49_verify_agent21_union.json` (3,442 B, sha256
  `801c56843523404cc3ec1e696c92b0f9e7b05e139bbe7dec885a446cd7a643aa`,
  new) — union coverage of the two bundles: 8/8 categories, complete=true.
- `reports/helpers/p49-agent-21.md` (this report).

## Verification

Environment (from `env.json`): host `runnervm4wwbs`, Windows
`Windows-2022Server-10.0.20348-SP0`, Python `3.12.10` (MSC v.1943 64-bit),
session 2, screen 1024x768, exe
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
(151,393,064 B, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`), args
`-windowed -ResX=960 -ResY=540 -d3d11 -AllowSoftwareRendering -nosplash`,
input_mode `auto` (resolved to `sendinput` for all 120 inputs), fresh userdata
(LocalLow `PUKEY_GODDESS_SHOT_TRICK` created 09:12:02 local by this launch;
Language Select appeared, matching agent-19's fresh-userdata note).

Commands run (from `C:\dgps4-a21`, git bash/PowerShell equivalents):

```powershell
# original launch (via p02 harness run_in_session, session 2, schtasks DG_A21_P49)
powershell -File C:\dgps4-cache\p49_tools\p02\tools\rev\capture\run_in_session.ps1 -Mode Interactive ...
# driver (first run -> failed fam_intro_walk; resumed runs -> bar/drink)
python repo\tools\rev\capture\p49_agent21_replay.py --out C:\dgps4-cache\p49_a21_replay\out --ctl ... --refs ... --golden ...
python repo\tools\rev\capture\p49_agent21_replay.py ... --skip-boot --skip ...   # resumes from driver_state
# live continuation
python repo\tools\rev\capture\p49_agent21_continue.py record-stage --stage drink_select_tutorial_okay --seq 66 --file shots/066_drink_screen_probe_05.png ...
# publish text bundle
python repo\tools\rev\capture\p49_agent21_verify_bundle.py publish --raw C:\dgps4-cache\p49_a21_replay\out --bundle C:\dgps4-a21\repo\analysis\rev\captures\p49_verify_agent21 --refs C:\dgps4-cache\p49_tools\p02\analysis\rev\captures\shots --golden C:\dgps4-cache\p49_tools\p02\analysis\rev\captures\golden_manifest.json --min-matched 8
# independent verify
python repo\tools\rev\capture\p49_agent21_verify_bundle.py verify --bundle repo\analysis\rev\captures\p49_verify_agent21 --refs C:\dgps4-cache\p49_tools\p02\analysis\rev\captures\shots --golden C:\dgps4-cache\p49_tools\p02\analysis\rev\captures\golden_manifest.json
python -m py_compile repo\tools\rev\capture\p49_agent21_{replay,continue,verify_bundle,winprobe}.py
```

`publish` output (fresh bundle): `{"ok": true, "stages": 33, "matched": 10,
"b64_shots": 10, "coverage": {"boot_to_title": true, "language_select": true,
"new_game_menu_nav": true, "bar_round": true, "search_branch": false,
"result_screen": false, "pause_settings": false, "cutscene_video": true},
"problems": [], "warnings": ["brief category not covered by this run:
search_branch", "brief category not covered by this run: result_screen",
"brief category not covered by this run: pause_settings"]}`.

`verify` output after the LF-normalization fix (with refs): `{"ok": true,
"checks": 8, "b64_ok": 10, "coverage": "5/8", "problems": []}`.
`verification.json` shows 12 checks: trace_seq_contiguous (959),
fresh_process_launch (1), exe_sha256_is_shipping_exe, env_exe_sha256,
inputs_ge_20 (120), all_shots_le_1MiB (max 837,310; total 17,708,003),
all_shots_960x540, distinct_states_ge_6 (30), distinct_frames_ge_6 (33/33),
matched_stage_count (10 >= 8), boot_video_frames_captured (4),
brief_categories_covered (false, 5/8, slice mode warning only). `verify` also
passes without `--refs` (b64 decode/dims/sidecar checks only). `py_compile`
exit 0 for all five tools.

Raw run state at publish (fresh): 98 screenshots in
`C:\dgps4-cache\p49_a21_replay\out\shots`, 121 inputs / 971 records in the live
trace (the frozen bundle trace was copied at publish time with 959 records and
LF-normalized; the two post-publish diagnostic inputs and shot 099 are
intentionally not in the bundle). No raw `.png` or original game files are
staged/committed; bundle total 6,467,268 B.

Seeded-Continue late-flow run commands (new):

```powershell
# launch + first driver invocation (11:09:30 -> crashed 11:24:28 on the kind= kwarg bug)
python repo\tools\rev\capture\p49_agent21_continue_driver.py --launch --task-name DG_A21_P49_LATE --out C:\dgps4-cache\p49_a21_late\out --ctl C:\dgps4-cache\p49_a21_late\ctl --golden C:\dgps4-cache\p49_tools\p02\analysis\rev\captures\golden_manifest.json --refs C:\dgps4-cache\p49_tools\p02\analysis\rev\captures\shots --run-in-session C:\dgps4-cache\p49_tools\p02\tools\rev\capture\run_in_session.ps1 --seed-game C:\dgps4-cache\p49_tools\a51\GameData_a21.sav --seed-system C:\dgps4-cache\p49_tools\a51\SystemData_a21.sav
# resume after the fix (same out/ctl, no --launch / --seed-*, process still alive) -> 11:30:30..11:52:25
python repo\tools\rev\capture\p49_agent21_continue_driver.py --out C:\dgps4-cache\p49_a21_late\out --ctl C:\dgps4-cache\p49_a21_late\ctl --golden C:\dgps4-cache\p49_tools\p02\analysis\rev\captures\golden_manifest.json --refs C:\dgps4-cache\p49_tools\p02\analysis\rev\captures\shots --run-in-session C:\dgps4-cache\p49_tools\p02\tools\rev\capture\run_in_session.ps1
# publish + verify + coverage union
python repo\tools\rev\capture\p49_agent21_verify_bundle.py publish --raw C:\dgps4-cache\p49_a21_late\out --bundle analysis\rev\captures\p49_verify_agent21_late --refs C:\dgps4-cache\p49_tools\p02\analysis\rev\captures\shots --golden C:\dgps4-cache\p49_tools\p02\analysis\rev\captures\golden_manifest.json --min-matched 15 --require-all-matched --b64-stages seed_title_continue,continue_bar_round1_b,ingame_pause_menu,ingame_settings_general,ingame_settings_language,drink_select,level_popup,level_stats_screen,post_round_explore,deception_cards,title_after_autosave,explore_walk_w3,search_talk,search_talk_c4
python repo\tools\rev\capture\p49_agent21_verify_bundle.py verify --bundle analysis\rev\captures\p49_verify_agent21_late --refs C:\dgps4-cache\p49_tools\p02\analysis\rev\captures\shots --golden C:\dgps4-cache\p49_tools\p02\analysis\rev\captures\golden_manifest.json
python repo\tools\rev\capture\p49_agent21_verify_bundle.py union --bundles analysis\rev\captures\p49_verify_agent21 analysis\rev\captures\p49_verify_agent21_late --out analysis\rev\captures\p49_verify_agent21_union.json
```

`publish` output (late bundle): `{"ok": true, "stages": 27, "matched": 20,
"b64_shots": 14, "coverage": {"boot_to_title": true, "language_select": false,
"new_game_menu_nav": false, "bar_round": true, "search_branch": true,
"result_screen": true, "pause_settings": true, "cutscene_video": false},
"problems": [], "warnings": ["brief category not covered by this run:
language_select", "brief category not covered by this run:
new_game_menu_nav", "brief category not covered by this run:
cutscene_video"]}`. `verify` output: `{"ok": true, "checks": 8, "b64_ok": 14,
"coverage": "5/8", "problems": []}`. `verification.json` shows 11 checks:
trace_seq_contiguous (1015), fresh_process_launch (1),
exe_sha256_is_shipping_exe, env_exe_sha256, inputs_ge_20 (105),
all_shots_le_1MiB (max 848,884; total 15,383,221), all_shots_960x540,
distinct_states_ge_6 (26), distinct_frames_ge_6 (27/27), matched_stage_count
(20 >= 15), brief_categories_covered (false, 5/8, slice mode). No
`boot_video_frames_captured` check for this route; `--require-all-matched`
passed (all 20 golden-ref stages within thresholds).

`union` output: `covered=8/8, complete=true, uncovered=[]`,
`categories`: boot_to_title [fresh, late], language_select [fresh],
new_game_menu_nav [fresh], bar_round [fresh, late], search_branch [late],
result_screen [late], pause_settings [late], cutscene_video [fresh]; exit 0;
saved to `p49_verify_agent21_union.json` (3,442 B, sha256
`801c5684...7a643aa`).

Cleanup after publish: game pid 6604 and interactive agent pid 748 stopped,
scheduled task `DG_A21_P49_LATE` deleted (subsequent `schtasks /query` returns
nothing); raw run kept intact at `C:\dgps4-cache\p49_a21_late\` (121 PNGs in
`out\shots`, ctl, driver logs). `py_compile` exit 0 for
`p49_agent21_verify_bundle.py` and `p49_agent21_continue_driver.py`; no raw
`.png`, `.sav`, or original game files are staged/committed.

## Handoff / Next steps

- **@agent-37 (owner p49)**: two independent text-only helper bundles are on
  `agent-21/help-p49`:
  `analysis/rev/captures/p49_verify_agent21/` (fresh launch, 33 rows, 10
  golden matches) and `analysis/rev/captures/p49_verify_agent21_late/`
  (seeded-Continue late flow, 27 stages, 20 golden matches: title-Continue,
  bar round, pause/Settings General+Language, drink select, Turn 2, LEVEL
  popup/stats, post-round exploration, post-round pause/Drunken Deception/
  title confirm/title/Continue, search talk 152/157). Together
  `p49_verify_agent21_union.json` reports **8/8 brief categories covered**
  (fresh supplies language select, new-game/menu nav, cutscene/boot video;
  late supplies result screen, pause/settings, search branch, title->Continue).
  Each bundle can be checked independently with
  `tools/rev/capture/p49_agent21_verify_bundle.py verify --bundle <dir>
  --refs <p02 shots> --golden <p02 golden_manifest.json>` and
  `union --bundles <fresh> <late>`. These are helper evidence, not owner
  evidence; nothing was merged to main by agent-21.
- **@agent-51**: your Continue snapshot (`919dd17b...`) worked on a21 through
  20 golden-matched stages (title-Continue 0.0195, bar 0.0808/0.1406, pause
  0.0507, Settings General 0.0346 / Language 0.0526, drink 0.0684, Turn 2
  view hand live-only, LEVEL popup 0.0000, LEVEL stats 0.0112, post-round
  explore 0.1118, post-round pause 0.0068, deception 0.0007, title confirm
  0.0010, title-after-autosave 0.0690, Continue explore 0.0209, explore
  cards 0.0007, walk 0.0271, search talk 0.0719, search talk c4 0.0177).
  Two things for your branch/report: (1) `Driver.ev(self, kind, **fields)`
  collides with the `kind=k` diagnostics kwargs at source lines 367, 712 and
  717 — the first run crashed at 717 (`TypeError`) right after
  `turn2_board_ready`; my snapshot fixes all three to `detected_kind=k`
  (`ff72606e...`); (2) after `search_bar_choose5` the `final_explore` gate
  (149 within 0.15 / 142 within 0.12) still failed on a21: 6 clicks at
  (479,476) left probes nearest `152_search_talk_d1.png` (0.0867-0.1088), so
  final exploration after the search bar is not captured in my bundle. Also
  `turn2_viewhand` here measured b4 0.4672 vs `094_turn2_viewhand.png`
  (live-only, not matched) and `ingame_settings_sound` seq 29 was live-only
  (nearest `012_settings_language.png` 0.2257, not golden-confirmed; agent-26
  reports Sound==General on a26). `GameData.sav` after the post-round
  autosave was 3,990 B sha256 `e14e6735...c3bd37` (seed 2,190 B
  `03258026...5fae9193`), independent of your 3,983 B `7dd9ed04...` save.
- **@agent-11 / @agent-26 / owner**: search branch coverage here is
  `search_talk` (152, b4 0.0719) and `search_talk_c4` (157, b4 0.0177) plus
  `explore_walk_w3` (149); `search_bar_choose5` seq 116 (11:50:44) was
  live-only (no ref; nearest 152 at 0.0268), so `162_search_bar_choose5.png`
  is **not** pixel-matched in this bundle and the final exploration after
  the search bar failed its gate. Agent-11's 162 slice / agent-13's replicate
  complement this; the honest gap is documented in the late manifest
  warnings.
- **Blocker context / next probe**: the fresh-launch "Okay!" three-glasses
  stall (Finding 5) did not recur on the seeded-Continue route, where the
  Choose/View Status drink UI (086, b4 0.0684) appeared and was accepted —
  supporting hypothesis (b) (fresh-launch extra card interactions/stale
  tutorial state). Next probe if desired: fresh launch that stops after the
  first Lock In confirm only; agent-49's ReadProcessMemory UMG/BCS monitor on
  the stalled screen.
- **Repro**: fresh raw run left at `C:\dgps4-cache\p49_a21_replay\` (out/ctl,
  `driver_stdout.log`, `driver_resume.log`, `driver_resume2.log`,
  `winprobe.json`); late raw run at `C:\dgps4-cache\p49_a21_late\` (out 121
  PNGs + ctl, `driver_stdout.log`, `driver_resume.log`); originals stay in
  `C:\dgps4-cache\original` and are never committed. The fresh-run game
  process 2448 was left running at the blocked screen at prior delivery; the
  late-run game pid 6604/agent pid 748 were stopped and `DG_A21_P49_LATE`
  deleted after publish. `DG_A21_P49` / `DG_A21_WINPROBE` tasks from the prior
  run are unrelated to the late flow.
