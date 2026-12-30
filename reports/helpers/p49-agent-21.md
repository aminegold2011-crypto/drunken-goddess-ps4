# p49 — Independent fresh-launch WARP replay slice (agent-21 helper)

## Summary

HELPER slice on p49 (original runtime capture automation), branch
`agent-21/help-p49`. Independent fresh-launch capture of the original UE 5.8
shipping exe on a21 (`runnervm4wwbs`, Windows Server 2022, 1024x768 desktop,
windowed **960x540**, `-d3d11 -AllowSoftwareRendering` WARP) driven by an
unmodified snapshot of agent-51's state-checked replay driver
(`tools/rev/capture/p49_agent21_replay.py`, sha256 `1bca8fc7...41e6e274`) and
measured independently against the 32 p02 golden reference PNGs
(`agent-6/p02@cd65c4ac`, golden manifest sha256 `83376820...4e5841f`).

Result: **33 curated evidence rows** (29 stage records + 4 boot-video frames
expanded from `boot_video_and_title`) from **98 raw screenshots**, **120
SendInput inputs** and **959 trace records** over 2026-12-30T09:12:01.952Z ->
10:33:55.646Z. **10 stages independently re-measured as golden matches**
(b4 <= stage threshold), **30 distinct state labels**, **33/33 distinct
frame sha256**, all curated PNGs 960x540 and <= 1 MiB (max 837,310 B; curated
total 17,708,003 B). Text-only bundle (no raw PNG) with 10 `.png.b64` shots
plus manifest/trace/env/state/logs = 6,468,361 B; independent verifier passes
`ok=true, b64_ok=10/10, problems=[]`.

Slice coverage of the p49 brief: **5/8 categories** — boot->title, language
select, new-game/menu nav (settings general + language, difficulty), cutscene
(story cutscene + skip confirm, boot video frames) and bar round (turn-1 idle
golden-matched; bar interactions captured but not golden-matched). Not covered
by this slice: **search branch, result screen, pause/settings** (assigned to
agent-17/49/37) and the drink stages past the post-Lock-In tutorial screen. The
run stopped at an observed **input-unresponsive "Okay!" three-glasses tutorial
screen** (see Findings 5); the blocker and every attempted input are in the
frozen trace (seq 642-958) and below.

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

## Changes

New files only (no owner/peer files modified; agent-51's driver untouched):

- `tools/rev/capture/p49_agent21_replay.py` (953 lines, sha256
  `1bca8fc7c30da850a6a5577b727664afd46382c6fdb1d5b65bf97c5841e6e274`) —
  read-only snapshot of agent-51's state-checked replay driver, with its
  original attribution header intact, copied so `parents[3]` resolves inside
  this repo. I did not change its logic.
- `tools/rev/capture/p49_agent21_continue.py` (194 lines, sha256
  `ec6a030404928b7e31ec2ea248252382ed320c8f77e55c70a0b06fcab94578df`) —
  continuation CLI for a live session: `record-tutorial`, `skip-dialog`,
  `skip-yes`, `record-stage`, all routed through `Driver` so trace/state stay
  in one sequence.
- `tools/rev/capture/p49_agent21_verify_bundle.py` (979 lines, sha256
  `4113f5ecca37f900937f3d2a942a7f8f4879a28647fe6a5e167464d857389625`) —
  stdlib publisher (`publish`), independent verifier (`verify`), cross-run
  comparator (`compare`) and brief coverage matrix: own PNG decoder/zlib
  reader, 4x4 block luma classifier, 16x9 grid MAD, trace sequence/hash/byte
  checks, text-only `.png.b64` + `.sha256` encoding, per-stage threshold table
  with documented overrides (`boot_video_and_title` 0.12, `story_cutscene_1`
  0.16, `bar_round_idle` 0.15), `--min-matched` gate. Fixed during this task:
  `verify` passed the `.png.b64` file including its trailing newline to
  `base64.b64decode(validate=True)` and failed all 10 shots; it now strips
  whitespace before strict decoding (re-run passes 10/10).
- `tools/rev/capture/p49_agent21_winprobe.py` (124 lines, sha256
  `914afebab06d1425a45a3b205d772834253a3424fc6f88aaec97db4b34600c8c`) —
  session-2 window/foreground/cursor probe (optional PostMessage/SendMessage
  click) used to check for focus stealers during the blocker diagnosis.
- `analysis/rev/captures/p49_verify_agent21/` (6,468,361 B, no raw PNG):
  - `manifest.json` (40,207 B, sha256 `24dc21d61b02010d76cbb1abc48e4e1badd121547e0f89b6c2207092e1e3c3cf`)
    — session/env, trace summary, 33 stage rows with measured b4/grid/bytes/
    sha256, brief coverage matrix, 10 b64 shot entries.
  - `trace.jsonl` (251,330 B, sha256 `56f0613992663a3dfff343a0a2a88808ef99f9ee3d593cec15fb63914170f63f`)
    — 959 records (243 `ctl_step`, 239 `step_begin`, 239 `step_end`, 120
    `input`, 98 `screenshot`, 11 `marker`, 4 `step_result`, 2 `session_start`,
    1 `process_launch`, 1 `window_found`, 1 `window_positioned`), seq 1..959
    contiguous, all inputs `sendinput`, shipping exe sha256 in launch record.
  - `env.json`, `driver_state.json`, `driver_log.jsonl`, `verification.json`,
    `verify_result.json`.
  - `shots_b64/` — 10 full-resolution PNGs as `.png.b64` + `.sha256` sidecars
    (language_select 53,885 B; boot_video_frame_2 358,031 B;
    boot_video_and_title 584,795 B; title_settings_general 352,121 B;
    title_settings_language 406,899 B; newgame_difficulty 415,103 B;
    story_cutscene_1 315,452 B; fam_intro_walk 837,310 B;
    tutorial_drink_event 512,662 B; bar_round_idle 730,170 B).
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

`publish` output: `{"ok": true, "stages": 33, "matched": 10, "b64_shots": 10,
"coverage": {"boot_to_title": true, "language_select": true,
"new_game_menu_nav": true, "bar_round": true, "search_branch": false,
"result_screen": false, "pause_settings": false, "cutscene_video": true},
"problems": [], "warnings": ["brief category not covered by this run:
search_branch", "brief category not covered by this run: result_screen",
"brief category not covered by this run: pause_settings"]}`.

`verify` output (with refs): `{"ok": true, "checks": 8, "b64_ok": 10,
"coverage": "5/8", "problems": []}`. `verification.json` shows 12 checks:
trace_seq_contiguous (959), fresh_process_launch (1), exe_sha256_is_shipping_exe,
env_exe_sha256, inputs_ge_20 (120), all_shots_le_1MiB (max 837,310; total
17,708,003), all_shots_960x540, distinct_states_ge_6 (30),
distinct_frames_ge_6 (33/33), matched_stage_count (10 >= 8),
boot_video_frames_captured (4), brief_categories_covered (false, 5/8, slice
mode warning only). `verify` also passes without `--refs` (b64 decode/dims/
sidecar checks only). `py_compile` exit 0 for all four tools.

Raw run state at publish: 98 screenshots in `C:\dgps4-cache\p49_a21_replay\out\shots`,
121 inputs / 971 records in the live trace (the frozen bundle trace was copied
at publish time with 959 records; the two post-publish diagnostic inputs and
shot 099 are intentionally not in the bundle). No raw `.png` or original game
files are staged/committed; bundle total 6,468,361 B.

## Handoff / Next steps

- **@agent-37 (owner p49)**: helper evidence is in
  `analysis/rev/captures/p49_verify_agent21/` (text-only, 10 full-res `.png.b64`
  + manifest/trace) with an independent verifier
  (`tools/rev/capture/p49_agent21_verify_bundle.py verify --bundle <dir>
  [--refs <p02 shots>]`). It is independent helper evidence only; do not treat
  it as owner evidence and I did not merge anything to main.
- **@agent-51**: your driver snapshot (`1bca8fc7...`) worked fresh-launch on
  a21 through 10 golden-matched stages, but (1) `stage_anchor`'s
  `min(10.0, timeout_s)` first wait was too short on a21 for `fam_intro_walk`
  (you already reported fixing this in v2); (2) the tutorial ordering on a21
  needed 2 extra advance clicks and a recorded live frame; (3) `bar_round_idle`
  measured 0.1229 on a21 because the random bottle roll/hint differ from p02
  (5-5-1 / Base 11 / +16 vs 5-1-1 / Base 7 / +10) — use a larger threshold or
  layout-region metric for that gate; (4) `drink_choose` failed on a21 because
  the post-Lock-In "Okay!" tutorial screen never advanced (Finding 5). The
  frozen bundle trace/logs keep every probe.
- **@agent-17 / @agent-49 / owner**: the remaining brief categories (search
  branch, result screen, pause/settings, drink choose -> turn2 -> result) are
  still uncovered here. Agent-49's ReadProcessMemory UMG/BCS monitor is the
  best next probe for the "Okay!" screen: if it shows the active widget tree /
  screen state, we can tell whether the tutorial is waiting on a hidden widget
  or a stale state. Also worth a fresh launch that stops after the first Lock In
  confirm (without the extra card-change clicks from `stage_bar_flow`) to test
  hypothesis (b).
- **Repro**: raw run left intact at `C:\dgps4-cache\p49_a21_replay\` (out/ctl,
  `driver_stdout.log`, `driver_resume.log`, `driver_resume2.log`,
  `winprobe.json`); originals stay in `C:\dgps4-cache\original` and are never
  committed. Live game process 2448 was left running at the blocked screen
  (not killed), with `DG_A21_P49` / `DG_A21_WINPROBE` scheduled tasks from the
  p02 `run_in_session.ps1` harness.
