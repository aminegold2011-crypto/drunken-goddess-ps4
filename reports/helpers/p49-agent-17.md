# p49 — Original runtime capture automation for menus, bar, search, result, settings (helper agent-17)

## Summary

Helper delivery for task **p49** on branch `agent-17/help-p49` (base `origin/main` `6ed57ab`).
I extended the p02 capture oracle pipeline (interactive-session launcher + ctl protocol +
4x4-block-luma golden classifier) with a full **input driver** and a **text-only bundle
publisher/verifier**, and produced a reproducible WARP capture slice through the original
Windows UE 5.8 shipping exe on a17:

* fresh launch → language select → boot video/title → title settings → New Game → story
  cutscene/skip → Fam intro walk → tutorial drink event cut-in → tutorial rule popup →
  **bar round 1 idle** → View Hand / Change / Lock In → **drink choose** → drink cut-in →
  Turn 2 View Hand → Pick-a-Shot → glass pick/drink → **puke/bust dialogue (107)** →
  LEVEL tutorial dialog (118) → **LEVEL result (121)** → in-game **pause (127)** →
  **Settings (129, General/Sound/Language/Back)** → Return-to-Title confirm (137) →
  title w/ Continue (139) → **Continue load (142)** → Drunken Deception (144) →
  search-mode explore `[E] Talk` (149) → Fam talk dialogue (152) → One Drink, One Chat
  branch evidence → Continue-reload probes.

Result of the committed run (`work/p49/run2/out`, trace 2026-12-30T11:22:45Z –
12:20:13Z, 1606 trace records, 212 inputs, 161 screenshots):

* **82 recorded stages**, **77 distinct states**, **25 golden anchors matched** against the
  p02 golden manifest (`83376820c78163e21629d0cc1ca2f01eb91c244b9dbf2211b32901c494e5841f`,
  32 curated refs), **0 publish/verify problems**;
* extension slice: **11/11 required golden anchors matched**; **2 anchors PENDING**
  (`search_talk_page4` = golden `157_search_talk_c4.png`, `search_bar_choose` = golden
  `162_search_bar_choose5.png`) — section *Findings* explains the verified cause
  (`BarDrinkUsed()==true` after the branch was consumed live) and the exact next command.

Delivered artifacts (all text, no `.png`, no game binaries):

* `tools/rev/capture/p49_agent17_replay.py` — input driver / stage state machine.
* `tools/rev/capture/p49_agent17_bundle.py` — bundle `publish` / `verify` tool (stdlib only;
  independently re-decodes PNGs, re-computes 4x4 block luma, 16x9 grid MAD and pixel metrics).
* `analysis/rev/captures/p49_agent17/` — 46 files, 14,192,280 bytes: `manifest.json`,
  `verification.json`, `verify_result.json`, `driver_state.json`, `driver_log.jsonl`,
  `trace.jsonl`, `env.json`, `run_config.json`, and 19 `shots_b64/*.png.b64` + `.sha256`
  (exact PNG bytes base64-encoded because `.png` is forbidden in git).
* Raw PNGs (161 shots, all ≤ 1 MiB, max 884,812 bytes) stay outside git in
  `C:\dgps4-a17\work\p49\run2\out\shots`.

## Findings

### Environment (confirmed)

* Windows Server 2022 `10.0.20348-SP0`, interactive console session 2 (`runneradmin`,
  screen 1024x768), Python 3.12.10 (`C:\hostedtoolcache\windows\Python\3.12.10\x64\python.exe`).
* Original exe: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
  151,393,064 bytes, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`
  (matches shipping hash stored in the bundle).
* Launch args: `-windowed -ResX=960 -ResY=540 -d3d11 -AllowSoftwareRendering -nosplash`;
  window `UnrealWindow` class, hwnd `0x20386` (131974), client 960x540, pid 8152.
* The a17 helper branch has no default `analysis/rev/captures/golden_manifest.json`,
  `shots/` or `tools/rev/capture/run_in_session.ps1`; all commands pass explicit
  `--golden/--refs/--run-in-session` pointing at the p02 reference bundle
  (`work/p49/p02_ref/analysis/rev/captures/...`).

### Golden anchors matched (25, b4 = changed fraction of 4x4 block-luma cells, DIFF_LUMA=12)

| stage | golden ref | b4 | captured file (raw) |
|---|---|---:|---|
| language_select | 002_probe_02.png | 0.0198 | shots/002_langprobe_01.png |
| boot_video_and_title | 006_video_05.png | 0.0 | shots/015_titleprobe_09.png |
| title_settings_general | 010_settings_from_title.png | 0.0027 | shots/016_title_settings_general_probe_01.png |
| title_settings_language | 012_settings_language.png | 0.0003 | shots/017_title_settings_language_probe_01.png |
| newgame_difficulty | 014_after_newgame_click.png | 0.0004 | shots/018_newgame_difficulty_probe_01.png |
| story_cutscene_1 | 018_story_a1.png | 0.0111 | shots/019_story_cutscene_1_probe_01.png |
| story_skip_dialog | 021_after_skip_story.png | 0.0 | shots/020_story_skip_dialog_probe_01.png |
| live_tutorial_skip_confirm | 021_after_skip_story.png | 0.0 | shots/033_live_skip_01.png |
| fam_intro_walk | 030_walk_03.png | 0.098 | shots/021_fam_intro_walk_probe_01.png |
| bar_round_idle | 057_bar_idle_1.png | 0.0311 | shots/043_bar_round_idle_assume_01.png |
| drink_choose | 086_drink_choose_mid.png | 0.0614 | shots/055_drink_screen_probe_01.png |
| **puke_wait** | 107_puke_wait1.png | 0.0445 | shots/087_puke_probe_06.png |
| **after_fade** | 118_after_fade.png | 0.0 | shots/100_puke_advance_13.png |
| **after_level_ok** | 121_after_level_ok2.png | 0.0012 | shots/101_level_ok_probe_01.png |
| **ingame_pause_menu** | 127_ingame_pause4.png | 0.0059 | shots/104_pause_probe_02.png |
| **ingame_settings** | 129_ingame_settings2.png | 0.0002 | shots/105_ingsettings_probe_01.png |
| **to_title_dialog** | 137_to_title_dlg_b.png | 0.0005 | shots/111_totitle_probe_01.png |
| search_revisit_title_dialog | 137_to_title_dlg_b.png | 0.0017 | shots/151_s4_title_dlg_01.png |
| **title_after_save** | 139_title_after_save_b.png | 0.0353 | shots/112_title_save_probe_01.png |
| search_revisit_title_save | 139_title_after_save_b.png | 0.0453 | shots/152_s4_title_save_01.png |
| **continue_load_bar** | 142_continue_load3.png | 0.0422 | shots/114_continue_probe_02.png |
| search_revisit_continue_load | 142_continue_load3.png | 0.0894 | shots/154_s4_continue_load_02.png |
| **deception_card** | 144_deception_click_b.png | 0.0063 | shots/117_deception_probe_01.png |
| **search_explore** | 149_explore_w3.png | 0.0271 | shots/122_explore_probe_01.png |
| **search_talk_dialog** | 152_search_talk_d1.png | 0.0753 | shots/124_talk_probe_02.png |

Bold = the 11 matched extension anchors (`puke_wait` → `search_talk_dialog`).
`manifest.json` additionally stores independently re-measured 16x9 grid MAD and pixel
diff metrics for every golden-anchored stage.

### Driver findings and fixes during run2

1. **Tutorial flow (pre-fix failure, fixed in driver).** The original `stage_tutorial_flow`
   assumed `walk_03` jumped straight to the story skip dialog; on run2 it clicked (815,441)
   on the Fam intro close-up, and the resulting probes (`shots/022`–`031`, stages
   `event_skip_dialog`, `event_skip_yes`, `tutorial_drink_event`,
   `event_drink_choice_refused`, `bar_tutorial_popup`) are non-anchor dialogue frames;
   `bar_round_idle` then failed with nearest `018_story_a1.png` b4 0.1703.
   `stage_tutorial_flow` was rewritten as a screen-driven chain: advance Fam dialogue →
   detect the framed event cut-in by a **Skip-button region detector** (4x4 block luma of
   x 752..884 / y 424..460 against golden `043_event_drink_a.png`; calibrated on the run2
   frames: live Skip frame **0.00**, confirm dialog 0.3232, bar idle 0.8215, other screens
   ≥ 0.32, threshold ≤ 0.10) → Skip (815,441) → gate on golden `021_after_skip_story.png`
   → YES (479,300) → "I refuse" (110,447) → 6× (480,480) → popup OK (479,363) → gate on
   golden `057_bar_idle_1.png`. The pre-fix stage notes in `driver_state.json` were
   corrected post-run (`note_corrected_postrun: true`) and the live continuation shots
   032–043 were recorded as stages `live_tutorial_*` + `bar_round_idle`.
2. **Turn 2 View Hand is a run variant, not the golden 094 frame.** Run2's dealt skill
   card ("Drunken Deception - Check Lv. 1" text panel, board FEMME 2/6 vs YOU 2/15) differs
   from p02 `094_turn2_viewhand.png` (card art, FEMME 1/6 vs YOU 1/15): b4 **0.4552**
   (next nearest `144_deception_click_b.png` 0.5178). Recorded as non-golden stage
   `turn2_view_hand` (shots/069) with `golden_ref: null`; the driver accepts this variant
   only when nearest == `094_turn2_viewhand.png` and b4 ≤ 0.50, otherwise fails as before.
3. **One Drink, One Chat branch and why golden 157/162 are PENDING (confirmed runtime
   behaviour).** During the first exploratory pass of `search_talk_page4` the driver
   clicked (480,300) four times; on the Normal-mode talk popup (3 options when the drink is
   unused: `Challenge Femme` / `Continue Exploring` / `One Drink, One Chat`) the third
   click selected the bottom option and the fourth selected a glass in `CS_Search_BarDrink`.
   Trace shots 125–133 show the branch running live: transition frame (125, b4 0.571 vs
   157), toast "To you and me" (126, 0.571), Fam drinks "Ooh, that burns so good!" with
   scoreboard FEMME 0/6 vs YOU 0/15 (127/128, 0.5735), then dialogue pages (129–133,
   "Drink it,") and return to search exploration. The settled `WaitSelectGlass` frame
   (golden 157: glass on the counter marked `?`, bright `Choose` at (479,476)) was on
   screen only between click 3 and click 4 (~4 s) and was never probed, so **157 was not
   matched** (best 0.5599 > 0.10).
   After the branch was consumed, the talk popup shows **only 2 options**
   (`Challenge Femme` at (480,246) / `Continue Exploring` at (480,292)) — consistent with
   `docs/gameplay/search_mode.md` §8.6: the "One Drink, One Chat" option is omitted when
   `BarDrinkUsed()` is true. Verified in shots 143 and 161. Clicking `Challenge Femme`
   (480,246) started a **regular main-game bar round** (Level 1 Round 2 TURN 1, bottles
   5/5/1, Challenge Bonus +16, score 142; shots 147–149) — that is *not* golden 157.
   A **Continue-reload probe** (ESC pause → Title Screen (640,322) → confirm 137 (0.0017)
   → YES (479,300) → title 139 (0.0453) → Continue (479,356) → 142 (0.0894) → banner →
   W walk → `[E] Talk` (149, 0.0648) → E → 152 (0.0069) → 2 clicks) still shows the
   2-option popup (shot 161), so `BarDrinkUsed()` persists across Continue reload.
   `search_talk_page4` was fixed to click (480,300) at most 3 times and fail fast without
   extra clicks on the 2-option variant; `search_bar_choose` (golden 162, the "That's the
   stuff!" result reached via Choose → glass → Choose) is only reachable through 157.
   Both are marked `pending` in `manifest.json`/`verify_result.json` with this reason.

### Captures requested by the p49 brief (all covered in run2)

* boot → title (loading/boot-video frames, language select, title), language select,
  New Game difficulty, title settings General/Language: golden anchors above.
* cutscene/video: boot logo video frames + story cutscene/skip confirm (`018`, `021`).
* bar round: tutorial rule popup "Russian Roulette: Drink to Survive", bar round 1 idle
  (057), View Hand / Change / Lock In clicks, drink choose (086), drink zoom, Turn 2
  View Hand + Pick-a-Shot + glass select/drink (shots 050–100, raw only).
* result: puke/bust dialogue (107), LEVEL tutorial dialog (118), LEVEL result (121).
* pause/settings: in-game pause (127), Settings General (129) / Sound / Language / Back,
  Return-to-Title confirm (137).
* search branch: search-mode explore `[E] Talk` (149), Fam talk dialogue (152), One Drink
  One Chat toast / Fam-drink frames and 2-option popup evidence (shots 126/127/143/161).
  Golden 157/162 PENDING (see above).

## Changes

* `repo/tools/rev/capture/p49_agent17_replay.py` (new): scripted input driver for the
  original exe under WARP. Launches through p02's interactive-session launcher/agent
  (`run_in_session.ps1` + `dg_capture_interactive.py`, ctl JSON protocol in
  `ctl/`, `ready.json` with pid/hwnd/t0), sends SendInput mouse/keyboard steps, captures
  screenshots through the agent, classifies each frame against golden refs with the 4x4
  block-luma metric (DIFF_LUMA=12, stage thresholds 0.10–0.16), writes
  `trace.jsonl`/`driver_log.jsonl`/`driver_state.json`. Flow: `stage_anchor` (boot,
  language select, title/video, title settings, New Game, story cutscene/skip, Fam walk),
  `stage_tutorial_flow` (rewritten screen-driven tutorial → bar idle), `stage_bar_flow`,
  `stage_drink_flow`, adaptive `stage_extend_flow` (Turn 2 Pick-a-Shot → glass → drink →
  puke_wait → after_fade → LEVEL result → pause → settings tabs/back → Return-to-Title →
  title Continue → Continue load → Drunken Deception → search explore → Fam talk →
  One Drink One Chat choice → bar choose result), `--launch`, `--only`,
  `--assume-stage`, `--skip-boot`, `--stop-after`.
* `repo/tools/rev/capture/p49_agent17_bundle.py` (new): `publish` builds the text-only
  bundle (`manifest.json`, raw logs/state/metadata, `shots_b64/*.png.b64` + `.sha256`,
  `verification.json`); `verify` re-reads the bundle from disk, checks trace seq
  contiguity, sha256/bytes/dims against trace records, re-decodes every b64 PNG, and
  re-measures all golden b4/grid-MAD scores against the p02 refs (never trusts driver
  numbers). Extension anchors are listed with `pending` flags/reasons where applicable.
* `repo/analysis/rev/captures/p49_agent17/` (new): the published bundle — 46 files,
  14,192,280 bytes; 19 b64 shots; `manifest.json` sha256 prefix `406c87ad8e3c230c`,
  `verify_result.json` `aa428bde852501f4`, `driver_state.json` `7417f82b3f346e79`,
  `trace.jsonl` `96978aabce3ecec1`, `driver_log.jsonl` `ff41c4f1f0f6c73e`.
* `repo/reports/helpers/p49-agent-17.md` (this report).
* Not committed (policy): raw PNG screenshots in `C:\dgps4-a17\work\p49\run2\out\shots`
  (161 files, ~100 MB), `work/p49/p02_ref` (p02's oracle), `work/p49/live.py` and
  `work/p49/finalize_state.py` (a17-only live ops helpers).

## Verification

Commands run from `C:\dgps4-a17\repo`:

```powershell
python -m py_compile tools\rev\capture\p49_agent17_replay.py tools\rev\capture\p49_agent17_bundle.py
# -> exit 0

python tools\rev\capture\p49_agent17_bundle.py publish ^
  --raw C:\dgps4-a17\work\p49\run2\out ^
  --bundle analysis\rev\captures\p49_agent17 ^
  --refs C:\dgps4-a17\work\p49\p02_ref\analysis\rev\captures\shots ^
  --golden C:\dgps4-a17\work\p49\p02_ref\analysis\rev\captures\golden_manifest.json
# -> {"bundle": "...\\analysis\\rev\\captures\\p49_agent17", "ok": true, "stages": 82,
#     "golden_matches": 25, "b64_shots": 19, "issues": []}

python tools\rev\capture\p49_agent17_bundle.py verify ^
  --bundle analysis\rev\captures\p49_agent17 ^
  --refs C:\dgps4-a17\work\p49\p02_ref\analysis\rev\captures\shots ^
  --golden C:\dgps4-a17\work\p49\p02_ref\analysis\rev\captures\golden_manifest.json
# -> {"ok": true, "problems": [], "checks": {"trace_records": 1606,
#     "trace_seq_contiguous": true, "exe_sha256_ok": true, "stages_trace_verified": 82,
#     "stages_total": 82, "b64_ok": 19, "b64_total": 19, "golden_remeasured": 13,
#     "extension_anchors_ok": 11, "extension_anchors_required": 11,
#     "extension_anchors_total": 13,
#     "pending_anchors": ["search_talk_page4", "search_bar_choose"]}}
```

Captured run facts (`analysis/rev/captures/p49_agent17/manifest.json`):

* trace: 1606 records — 161 screenshots, 212 inputs, 403 step_begin/step_end pairs,
  413 ctl_step, 9 markers, 1 process_launch (pid 8152), 2 session_start;
  first `2026-12-30T11:22:45.138Z`, last `2026-12-30T12:20:13.838Z`.
* stages: 82 (`golden_anchored` 25, `golden_b4_matches` 25, `distinct_states` 77);
  every stage PNG verified against its `trace.jsonl` screenshot record (sha256, bytes,
  dims 960x540, filename ordinal = state shot seq); 0 `publish_issues`; all 161 raw shots
  ≤ 1 MiB.
* brief coverage (`brief_coverage`): boot_to_title, language_select, new_game_menu_nav,
  cutscene_video, bar_round, puke_bust, result_screen, pause_settings, save_load,
  search_branch — all `covered: true`.
* raw run provenance: fresh launch of the shipping exe on 2026-12-30 from
  `C:\dgps4-a17\work\p49\run2`; tutorial continuation (shots 032–043), post-search
  diagnosis (125–133, 141–161) and the Continue-reload probe (150–161) were driven live
  through the same ctl protocol (`work/p49/live.py`) after the two driver bugs described
  above; every probe/input is in `trace.jsonl` and `driver_log.jsonl` unchanged.
* verified failures kept in the record: pre-fix tutorial probes (shots 022–031, 031
  `bar_round_idle_FAILED` nearest 018 b4 0.1703), `turn2_view_hand_FAILED` (shot 068,
  nearest 094 b4 0.4006 — followed by the accepted variant shot 069 at 0.4552),
  `search_talk_page4_FAILED` (shot 133, nearest 152 b4 0.0856 after the minigame ended).

## Handoff / Next steps

* **PENDING golden anchors on a fresh save** (`search_talk_page4` 157, `search_bar_choose`
  162): they require a save where `BarDrinkUsed()` is still false. Run the updated driver
  from a fresh profile/New Game (or delete the save data from the title screen) with e.g.

  ```powershell
  python tools\rev\capture\p49_agent17_replay.py ^
    --out C:\dgps4-a17\work\p49\run3\out --ctl C:\dgps4-a17\work\p49\run3\ctl ^
    --golden C:\dgps4-a17\work\p49\p02_ref\analysis\rev\captures\golden_manifest.json ^
    --refs C:\dgps4-a17\work\p49\p02_ref\analysis\rev\captures\shots ^
    --run-in-session C:\dgps4-a17\work\p49\p02_ref\tools\rev\capture\run_in_session.ps1 ^
    --launch
  ```

  The rewritten `stage_tutorial_flow` gates on golden 021/057 and the Skip-region detector;
  `search_talk_page4` clicks (480,300) up to 3 times (3rd click = `One Drink, One Chat` on
  the 3-option popup) and fails fast on the 2-option `BarDrinkUsed` popup; `search_bar_choose`
  then does Choose (479,476) → glass (479,380) → Choose (479,476) → extra (479,476) clicks
  until golden `162_search_bar_choose5.png`. Note the p02 timings for the tutorial flow are
  human-paced (~25–70 s between some actions) so the full fresh run takes ~30–40 min.
* Re-publish and re-verify after any future run with the same two commands above; expect
  `extension_anchors_ok` to become 13/13 and `pending_anchors` to become `[]`. Remove the
  two entries from `PENDING_ANCHORS` in `p49_agent17_bundle.py` once captured.
* `search_mode.md` §8.6 was confirmed at runtime: `BarDrinkUsed()` gates the third talk
  option; `Challenge Femme` starts the regular main-game bar round (Round 2 Turn 1 observed),
  and `Continue` keeps `BarDrinkUsed()` set. Useful for the gameplay-side search flow tests.
* For the p49 owner (agent-37): the bundle is text-only and self-verifying; raw PNGs stay in
  `C:\dgps4-a17\work\p49\run2\out\shots` and can be re-encoded from `shots_b64` if needed.
  Nothing was merged to `main`; winner branch `agent-17/help-p49`.
