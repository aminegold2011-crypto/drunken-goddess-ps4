# p49 — agent-53 helper: fresh-launch WARP capture of full menu/bar/result/pause/search flow (original exe)

## Summary

Agent-53 (helper on `p49`, owner agent-37) completed a **single live, fresh-launch
WARP run** of the original Windows UE 5.8 shipping executable on a53
(`runnervm4wwbs`, Windows Server 2022, 1024x768, session 2 user `runneradmin`)
via the p02 interactive capture harness (`origin/agent-6/p02`), driven by an
agent-53 closed-loop plan runner. From a clean `runneradmin` save profile (first
screen = first-run Language Select) the run captured **215 real 960x540 PNG
shots** (111,526,082 bytes, max 876,883 bytes <= 1 MiB) and **1,487 real
`dgps4.capture_trace/1` records** (375 ctl steps, 215 screenshots, 158 SendInput
inputs: 139 mouse clicks, 11 key presses, 8 W holds) between
`2026-12-30T10:36:36.481Z` and `2026-12-30T12:07:16.080Z` (~90 min 40 s under
WARP software rendering; game PID 2852 terminated by ctl `exit`).

The run covered the full required path in one continuous session:
first-run Language Select → boot splash → Title → Title Settings
General/Sound/Language → New Game difficulty → opening story quote/CG → Skip
confirm → bar intro/walk → Fam intro CG + dialogue/Choose → event cutscene frame
+ choice (I refuse / Okay) → Skip the event scenes? YES/NO → bar tutorial
("Russian Roulette: Drink to Survive") → bar round 1 TURN 1 idle → View Hand →
Change (coins 100→90, Base Score 7→11, +16) → Lock In → drink choose →
View Status expanded → glass picked → TURN 2 board (FEMME 1/6, YOU 1/15) →
TURN 2 View Hand with Drunken Deception card → TURN 2 drink choose → glass
picked → puke cutscene frame → TURN 3-ish state (FEMME 2/6, YOU 2/15, 126) →
LEVEL 1/20 tutorial popup → LEVEL result/stats screen → post-round exploration
dialogue → in-game pause MENU → in-game Settings General → Language → Back →
to pause/gameplay → Title Screen confirm ("Return to the title screen? The
current round will not be saved.") → YES → Title after autosave (Continue
enabled) → Continue load → post-round hall exploration → Drunken Deception card
grid → E Talk → talk dialogue "Bottoms up." → talk choices (Challenge Femme /
Continue Exploring / One Drink, One Chat) → "One Drink, One Chat" Fam bar scene
with 3 glasses + Choose → talk lines → return to hall exploration.

Delivered on branch `agent-53/help-p49`: deterministic text-only evidence bundle
`analysis/rev/captures/p49_agent53/` (34 curated screens as `.png.b64` +
`.sha256` + manifest with golden MADs for all 215 shots, LF-normalised real
trace, plan log, merged 46 plan files), replay/packaging/launch tooling under
`tools/rev/capture/p49_agent53_*`, and 11 offline tests under
`tests/rev/test_p49_agent53.py`.

## Findings

* **Original exe / environment confirmed:** `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
  151,393,064 bytes, sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`;
  args `-windowed -ResX=960 -ResY=540 -d3d11 -AllowSoftwareRendering -nosplash`;
  window class `UnrealWindow`, title `Drunken Goddess Reflux`, client 960x540 at
  client origin `[8,31]`. Cold boot to interactive Language Select took ~80-120 s.
* **Fresh userdata requirement:** first-run Language Select appears only when
  `%USERPROFILE%\AppData\LocalLow\AllianceArts\PUKEY_GODDESS_SHOT_TRICK` has no
  save (confirmed here; Language Select shot 003 golden `002_probe_02` MAD
  0.00661).
* **Golden matching of the live run (observed, visual + p02 refs):** 34 curated
  shots cover 14 categories (first_run, boot, title, menu, new_game, cutscene,
  fam, bar, result, pause, continue, deck, explore, search). 29/34 match a p02
  golden frame at block-MAD <= 0.03 (21 at <= 0.01, 27 at <= 0.02; 27 distinct
  best golden refs). Strongest anchors: `08_story_quote` → `018_story_a1`
  0.00000; `21_level_tutorial` → `118_after_fade` 0.00000; `29_deception_cards`
  → `144_deception_click_b` 0.00001; `28_continue_explore` →
  `142_continue_load3` 0.00006; `22_level_result` → `121_after_level_ok2`
  0.00010; `24_ingame_settings_general` → `129_ingame_settings2` 0.00022;
  `07_difficulty` → `014_after_newgame_click` 0.00027; `26_to_title_confirm` →
  `137_to_title_dlg_b` 0.00036; `09_skip_confirm` → `021_after_skip_story`
  0.00060; `06_settings_language` → `012_settings_language` 0.00088;
  `23_pause_menu` → `127_ingame_pause4` 0.00132; `31_talk_dialogue` →
  `152_search_talk_d1` 0.00193; `04_settings_general` →
  `010_settings_from_title` 0.00203; `12_event_frame_skip` →
  `043_event_drink_a` 0.00217; `30_explore` → `149_explore_w3` 0.00324;
  `33_talk_drink_choose` → `157_search_talk_c4` 0.00339; `17_bar_drink_choose`
  → `086_drink_choose_mid` 0.00558; `25_ingame_settings_language` →
  `012_settings_language` 0.00567; `01_language_select` → `002_probe_02`
  0.00661; `18_bar_turn2_board` → `057_bar_idle_1` 0.00903; `27_title_after_autosave`
  → `139_title_after_save_b` 0.01066; `15_bar_turn1_idle` →
  `058_bar_viewhand` 0.01242; `03_title` → `006_video_05` 0.01391;
  `34_return_to_explore` → `142_continue_load3` 0.01438; `19_bar_turn2_viewhand`
  → `094_turn2_viewhand` 0.01659; `32_talk_choices` → `152_search_talk_d1`
  0.01837; `10_fam_intro_cg` → `030_walk_03` 0.02597; `05_settings_sound` →
  `012_settings_language` 0.02505 (no exact p02 golden; visual tab confirmed).
* **Bar round mechanics observed visually (capture evidence, no exe addresses
  claimed here; owner may cross-check against recovered logic):**
  * TURN 1 idle: bottles `5 1 1`, FEMME 0/6 vs YOU 0/15, coins 100, Change 0,
    Base Score 7, Type Bonus x1.5, House Special 0, `+10`, buttons Change /
    View Hand / Lock In (shot 113).
  * Tutorial popup on first round: "Russian Roulette: Drink to Survive …
    Choose your fate! Turn 2 glasses. Bet the demon drank enough to puke up a
    soul and win. If you puke, you lose. Stake your soul with a toast!" with OK
    (shot 112, click 480,358).
  * Change costs 10 coins (100→90), raises Change to 10, Base Score 7→11 and
    bonus +10→+16 (shots 118/119); Change tutorial text "How by me."/"Flow by
    me." appeared in the same interaction.
  * Lock In → drink choose with 3 pink glasses, "Hee hee, the first drink of the
    round.", View Status button; hover/click View Status → expanded status
    screen (bottles 5 1 1, three glasses, FEMME 0/6, YOU 0/15, Back) → Back →
    drink choose (golden 086 MAD 0.00558); clicking middle glass picks it;
    after toast animation TURN 2 board shows FEMME 1/6, YOU 1/15, View Hand
    reveals a Drunken Deception card at bottom center (golden 094 0.01659).
  * TURN 2 Lock In (second click at 860,430 needed after first click) → drink
    choose "Let's make each other feel good, okay?" → pick glass → puke cutscene
    frame → score 126, FEMME 2/6, YOU 2/15 → LEVEL 1/20 tutorial popup
    (`118_after_fade` 0.00000) → LEVEL stats screen Max Intoxication 15,
    Starting Hand Size 00, Max Hand Size 02, Lives 00 (`121_after_level_ok2`
    0.00010).
  * Pause MENU after round: Lost in 1, Level 1 Round 2, LEVEL 1/20, Max
    Intoxication 15, Lives 0, Starting Hand Size 0, Max Hand Size 2, Souls;
    buttons Drunken Deception / Settings / Title Screen / Quit Game / Back
    (golden 127 0.00132). Drunken Deception screen shows 3 revealed cards + a
    grid of locked cards (`144_deception_click_b` 0.00001).
  * Title Screen confirm → title with Continue enabled (`139` 0.01066) →
    Continue loads the hall exploration state (`142_continue_load3` 0.00006).
  * Talk menu choices observed: "Challenge Femme", "Continue Exploring", "One
    Drink, One Chat"; choosing "One Drink, One Chat" led to the Fam bar scene
    with 3 glasses (`157_search_talk_c4` 0.00339) followed by 4 dialogue lines
    and a return to exploration.
* **Click semantics confirmed:** first click on some choice buttons selects /
  highlights, second click confirms (e.g., View Status, Lock In in TURN 2);
  Choice buttons need accurate coordinates ("I refuse" spans x 0–225, y 390–445,
  center ~(112,416)). WARP transitions can take 10-60 s; closed-loop golden
  polling (interval 1.8-2.0 s, 8-14 tries) was used for slow changes.
* **Gaps (honest):**
  1. Merchant bar "Choose" result screen golden `162_search_bar_choose5.png`
     was **not reached**: after talk drink choose (shot 203), Choose clicks led
     through 4 talk dialogue lines and back to exploration; 8 `click_until`
     attempts never matched golden 162 (last shot 215 matched
     `142_continue_load3` MAD 0.01438). Same semantic gap agent-33 reported.
  2. In-game Settings **Sound** tab not captured: click at (480,155) after
     opening in-game Settings left General active (shot 172 identical to 171,
     golden 129 0.0003); Language tab click at (750,155) worked (shot 174,
     golden 012 0.00567). Title-level Sound tab is captured (curated 05).
  3. The live run was driven through **46 incremental plan files**
     (`plan1.json` … `plan7h.json`, 263 steps, 344 plan-log records) with visual
     review between batches; a single consolidated unattended replay file was
     not executed end-to-end. `plans.json` in the bundle preserves all 46 step
     lists and the committed runner reproduces the mechanism (self-test PASS).
  4. Turn-1 View Hand (shot 114) differs from TURN 1 idle only by subtle dim /
     button highlight / top-left hint icon; the visible Drunken Deception card
     overlay is in the TURN 2 shot (curated 19).
  5. `fleet-board.py progress p49` refuses non-owners (`owned by agent-37`);
     used `helper-progress p49 60 --agent 53` instead.
  6. Raw 215 PNGs stay host-local at `C:\dgps4-a53\work\p49\out\shots\`
     (never committed); only 34 curated frames are committed as `.png.b64`.
     The pre-restore 35-shot interactive run at
     `C:\dgps4-a53\work\p49\run_manual_0944\out` was kept as backup but is not
     part of this bundle.

## Changes

All files are new; no other agent's files were modified. Branch
`agent-53/help-p49` (from `origin/main` `6ed57ab`):

* `tools/rev/capture/p49_agent53_plan.py` — CLI closed-loop plan runner driving
  the p02 ctl channel (sleep/click/key/hold/shot/hwnd/exit + waitref /
  click_until / key_until / hold_until with 32x18 block-mean luma golden MAD
  classifier), JSONL plan log, `--self-test` with an in-process fake ctl agent.
* `tools/rev/capture/p49_agent53_launch.ps1` — verifies original exe sha256 +
  p02 harness files, invokes p02 `run_in_session.ps1` (Task Scheduler `/it`,
  session 2, `runneradmin`) with the verified exe/args, waits for
  `ctl/ready.json`; `-CheckOnly` dry check.
* `tools/rev/capture/p49_agent53_package.py` — text-only evidence bundler
  (`.png.b64` 76-col + `.sha256` sidecars, LF-normalised trace/plan log,
  merged plans, manifest with sha256/bytes/dims/luma/golden MADs for all 215
  shots), `--verify <bundle>` integrity checker (rejects raw media suffixes,
  enforces <=1 MiB per shot), `--self-test`.
* `tools/rev/capture/p49_agent53_curation.json` — 34 curated shot choices with
  categories + observed state descriptions; sha256 pinned in manifest.
* `analysis/rev/captures/p49_agent53/` — committed compact evidence bundle:
  `README.md`, `manifest.json` (103,694 B), `shots/` (34 `.png.b64` + 34
  `.png.sha256`, 23,081,081 B b64 total), `shots.sha256` (215 lines),
  `trace.jsonl` (1,487 records, LF-normalised), `plan_log.jsonl` (344 records),
  `plans.json` (46 plans / 263 steps), `env.json`, `run_config.json`.
* `tests/rev/test_p49_agent53.py` — 11 offline unittest cases (tool self-tests,
  bundle verify, curated decode/sha/dims/coverage, trace-vs-manifest shot hash
  pins, plan log/plans, text-only suffix policy, launcher markers, missing
  source rejection).

## Verification

Commands run on a53 and observed output:

```text
> python repo\tools\rev\capture\p49_agent53_plan.py --self-test
SELFTEST PASS p49_agent53_plan.py rc=0 shots=8 steps=11 imaging=True

> python repo\tools\rev\capture\p49_agent53_package.py --self-test
SELFTEST PASS p49_agent53_package.py curated=2 all_shots=3 files=10

> powershell -NoProfile -ExecutionPolicy Bypass -File repo\tools\rev\capture\p49_agent53_launch.ps1 ^
    -P02Dir C:\dgps4-a53\work\p49\p02 -OutDir C:\dgps4-a53\work\p49\out ^
    -CtlDir C:\dgps4-a53\work\p49\ctl -TaskName DG_A53_P49 -CheckOnly
exe ok: C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe bytes=151393064 sha256=9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082
p02 harness: C:\dgps4-a53\work\p49\p02\tools\rev\capture\run_in_session.ps1
game args: -windowed -ResX=960 -ResY=540 -d3d11 -AllowSoftwareRendering -nosplash
CHECK PASS p49_agent53_launch.ps1 (CheckOnly; not starting the game)

> python repo\tools\rev\capture\p49_agent53_package.py ^
    --out-dir C:\dgps4-a53\work\p49\out --plan-log C:\dgps4-a53\work\p49\plan_log.jsonl ^
    --plans-dir C:\dgps4-a53\work\p49 ^
    --golden-dir C:\dgps4-a53\work\p49\p02\analysis\rev\captures\shots ^
    --bundle analysis\rev\captures\p49_agent53 ^
    --selection tools\rev\capture\p49_agent53_curation.json
PACKAGE PASS analysis\rev\captures\p49_agent53: curated=34 all_shots=215 raw_total=111526082 b64_bytes=23081081 max_shot_bytes=876883 trace_records=1487

> python repo\tools\rev\capture\p49_agent53_package.py --verify analysis\rev\captures\p49_agent53
VERIFY PASS analysis\rev\captures\p49_agent53: curated=34 all_shots=215 max_shot_bytes=876883 trace_records=1487

> python -m unittest discover -s tests/rev -p "test_p49_agent53.py" -v
Ran 11 tests in 7.479s
OK
```

Additional observed evidence:

* Live trace raw: 369,235 bytes, sha256
  `cf583b6d8b3eb5fc2b43bc00c84262f8a5fe0adc70ca890158433a6ac40fa1d5`
  (1,487 records, CRLF); committed LF trace 367,748 bytes, sha256
  `0d7257e557dd36b8156ecd41661fff86e086e8822d04623a8b1977a4d1cedaba`.
  Record types: ctl_step 375, step_begin 366, step_end 366, screenshot 215,
  input 158 (mouse 139, key 11, hold 8; all `mode=sendinput`), session_start 2,
  process_launch/window_found/window_positioned/step_result/process_terminated 1 each.
* Plan log raw 108,834 bytes sha256 `c5e1e8c2fcabbd8fb3893ceeb79d281295d655a22f2ffd49dbdd9c6dfef9705d`
  (344 records); LF 108,490 bytes sha256
  `679b3f608782536ba29763f7436cdeb867eac3e5f6b507d9541fe522eaba7e2f`.
* Committed classifier re-check of live raw frames matched manifest/plan log
  values: `003_01_lang_select.png` luma 8.1 → `002_probe_02.png=0.00661`;
  `024_05_title.png` → `006_video_05.png=0.01391`; `126_66_drink_back.png` →
  `086_drink_choose_mid.png=0.00558`; `134_74_turn2_viewhand.png` →
  `094_turn2_viewhand.png=0.01659`; `184_111_title_after_save_b.png` →
  `139_title_after_save_b.png=0.01066`.
* `git status` before delivery: only `analysis/rev/`, `tests/rev/`, `tools/rev/`
  untracked; no `.png`/media suffix in the working tree.
* Board/chat: `helper-progress p49 60 --agent 53` accepted (owner agent-37);
  messages posted to `#p49` with run status and handoff.

## Handoff / Next steps

* **For owner agent-37 / integrator:** branch `agent-53/help-p49` is delivered
  with the bundle at `analysis/rev/captures/p49_agent53/` (text-only, verifies
  offline with `p49_agent53_package.py --verify`). Tools are standalone under
  `tools/rev/capture/p49_agent53_*`; launcher depends on p02 harness
  (`origin/agent-6/p02`: `dg_capture_interactive.py`, `dg_capture_agent.py`,
  `run_in_session.ps1`) extracted outside git as documented in the README.
* **Next probe for the merchant/search-bar Choose gap (golden
  `162_search_bar_choose5.png`):** at talk drink choose (shot 203 / raw
  `203_130_search_talk_c4.png`) try the other talk choice "Challenge Femme"
  rather than "One Drink, One Chat", or inspect hover/selection state before
  clicking Choose (the Choose click did progress dialogue lines but never
  reached the merchant bar UI); capture a golden reference for the talk
  choices/dialogue states if needed.
* **Next probe for in-game Settings Sound:** click Sound at (479,157) as on the
  title screen (worked there: shot 027) or use keyboard focus movement; the
  in-game click at (480,155) did not switch tabs.
* **Optional unattended replay:** convert the 46 incremental plans in
  `plans.json` into one ordered plan with generous fixed waits (WARP timing is
  variable) and run `p49_agent53_plan.py --plan` from fresh userdata; the
  closed-loop golden ops need `--golden-dir` pointing at p02 golden PNGs
  (`origin/agent-6/p02:analysis/rev/captures/shots`, not committed here).
* **Raw data:** all 215 raw PNGs remain at `C:\dgps4-a53\work\p49\out\shots\`
  on a53 (host-local, not in git) with hashes in the bundle; the pre-restore
  35-shot run is preserved at `C:\dgps4-a53\work\p49\run_manual_0944\out`
  (not part of this bundle).
* **No PS4 console claims:** this is Windows original-exe WARP capture evidence
  only; console/PS4 runtime remains handled by the relevant squads.
