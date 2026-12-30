# p49 agent-53 helper evidence — fresh-launch live WARP run (original exe, a53)

This folder is a **text-only derived evidence bundle** for the agent-53 helper
slice of task `p49` ("Original runtime capture automation for menus, bar,
search, result, settings"). It documents a single live, fresh-launch run of the
**original** Windows UE 5.8 shipping executable under D3D11 WARP on agent-53
(`runnervm4wwbs`, Windows Server 2022, 1024x768 desktop, interactive session 2
user `runneradmin`), driven end-to-end through the p02 interactive capture
harness by the agent-53 closed-loop plan runner.

Raw 960x540 PNG frames (215 files, 111,526,082 bytes) stay in the capture host
work directory (`C:\dgps4-a53\work\p49\out\shots\`) and are **not** committed
(original game frames + git delivery refuses `.png`/media suffixes). Every
committed file here is JSON / JSONL / base64 text / SHA-256 text / Markdown.
Each curated shot is stored as `shots/<name>.png.b64` (exact bytes, base64,
76-col wrapped) and pinned by `shots/<name>.png.sha256` + `manifest.json`.

## Run provenance

* **Original exe:** `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
  — 151,393,064 bytes, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.
* **Game args:** `-windowed -ResX=960 -ResY=540 -d3d11 -AllowSoftwareRendering -nosplash`
  (window `Drunken Goddess Reflux` / `UnrealWindow`, client 960x540 at client
  origin `[8,31]`).
* **Fresh userdata:** the `runneradmin`/RDP `AppData\LocalLow\AllianceArts\PUKEY_GODDESS_SHOT_TRICK`
  profile had no save, so the first screen was the first-run **Language Select**.
* **Capture harness:** p02 interactive capture agent (`dg_capture_interactive.py`
  + `dg_capture_agent.py` + `run_in_session.ps1` from branch `agent-6/p02`,
  extracted to `C:\dgps4-a53\work\p49\p02`), launched as scheduled task
  `DG_A53_P49` in session 2. Real `SendInput` mouse/keyboard + BitBlt window
  screenshots + `dgps4.capture_trace/1` JSONL trace.
* **Input driver:** `tools/rev/capture/p49_agent53_plan.py` (agent-53) wrote
  incremental closed-loop plans `plan1.json` … `plan7h.json` over the p02 ctl
  channel (`command.json` / `result_<id>.json`), using 32 p02 golden frames for
  screen classification (32x18 block-mean luma, MAD/255). 46 plan files, 263
  plan steps, 344 plan-log records.
* **Run window:** env `captured_utc` 2026-12-30T10:36:36.244Z; trace first
  record `2026-12-30T10:36:36.481Z`, last record `2026-12-30T12:07:16.080Z`
  (≈90 min 40 s, WARP software rendering). Process PID 2852 terminated by the
  ctl `exit` op at 12:07:15Z (`process_terminated` at 12:07:16.080Z).
* **Trace:** 1,487 real records — `ctl_step` 375, `step_begin` 366, `step_end`
  366, `screenshot` 215, `input` 158 (139 mouse clicks, 11 key presses, 8 W
  holds; all `mode=sendinput`), `session_start` 2, `process_launch` 1,
  `window_found` 1, `window_positioned` 1, `step_result` 1,
  `process_terminated` 1. Raw CRLF trace: 369,235 bytes, sha256
  `cf583b6d8b3eb5fc2b43bc00c84262f8a5fe0adc70ca890158433a6ac40fa1d5`.
  Committed LF-normalised `trace.jsonl`: 367,748 bytes, sha256
  `0d7257e557dd36b8156ecd41661fff86e086e8822d04623a8b1977a4d1cedaba`.
* **Shots:** 215 real 960x540 PNGs, 111,526,082 bytes total, max 876,883 bytes
  (`052_23_fam_intro_cg.png`, <= 1 MiB limit), min 1,586 bytes (black fade
  frames). Every shot's sha256/bytes is in `shots.sha256`, `manifest.json`
  (`all_shots`, with mean luma, nonblack ratio and nearest p02 golden MAD) and
  cross-checked against the trace `screenshot` records' `png_sha256`/`png_bytes`.

## What the live run reached (screen path)

First-run Language Select → white boot/legal splash → logo/boot frames → Title
(New Game / Continue disabled / Settings / Quit Game) → Title Settings
General → Sound → Language → back to Title → New Game difficulty dialog →
opening story quote/CG pages → Skip confirm dialog → bar intro/walk ("Move")
→ Fam intro CG → Fam dialogue + Choose → event cutscene frame with Skip →
event frame dialogue/choice (I refuse / Okay) → Skip the event scenes? YES/NO
→ bar round tutorial ("Russian Roulette: Drink to Survive") → **bar round 1
TURN 1** idle (bottles 5 1 1, FEMME 0/6 vs YOU 0/15, Change 0, Base Score 7,
+10) → View Hand toggle → Change (costs 10 coins: 100→90, Base Score 7→11,
+16) → Lock In → **drink choose** (3 pink glasses, View Status hover →
expanded View Status → Back) → glass picked → **TURN 2 board** (FEMME 1/6,
YOU 1/15) → View Hand (Drunken Deception card at bottom center) → Lock In →
TURN 2 drink choose ("Let's make each other feel good, okay?") → glass picked →
**puke cutscene frame** → TURN 3-ish dialogue/score state (FEMME 2/6, YOU 2/15,
126) → **LEVEL tutorial popup (LEVEL 1/20)** → **LEVEL result/stats screen** →
post-round exploration dialogue ("You sense the presence of souls Femme puked
up.") → **in-game pause MENU** (Lost in 1, Level 1 Round 2, LEVEL 1/20) →
in-game Settings General → Language → Back to pause → Back into gameplay →
ESC pause → **Title Screen confirm** ("Return to the title screen? The current
round will not be saved.") → YES → **Title after autosave** (Continue enabled)
→ **Continue** load → post-round hall exploration → ESC pause → **Drunken
Deception** card collection screen → Back → ESC resume → W walk → **E Talk** →
talk dialogue ("Bottoms up.") → talk choices (Challenge Femme / Continue
Exploring / One Drink, One Chat) → "One Drink, One Chat" Fam bar scene with 3
glasses + Choose → talk dialogue lines ("Is Hell's liquor to your liking?",
"Sin taste", "Sin tastes sweeter than honey. We make it with some very special
spices, you see.") → returned to hall exploration.

## Curated screenshots (34 committed as `.png.b64` + `.sha256`)

The `curated` array in `manifest.json` carries full sha256/bytes/dims/luma/
golden top-4 for each; the `state` strings are also in
`tools/rev/capture/p49_agent53_curation.json`. Golden MAD is the 32x18 block
luma MAD/255 to the nearest p02 golden frame (raw 0-255 block MAD); 29/34
curated shots match a golden p02 frame at MAD <= 0.03 (21 at <= 0.01, 27 at
<= 0.02), 27 distinct best golden refs. The 5 shots without a close golden are
new non-p02 UI states (Fam dialogue, event choice, bar tutorial, expanded View
Status pose, puke frame).

| # | curated name | category | raw bytes | best p02 golden (MAD) | state |
|---|---|---|---|---|---|
| 01 | `01_language_select` | first_run | 55,001 | 002_probe_02 (0.00661) | First-run Language Select |
| 02 | `02_boot_splash` | boot | 61,822 | 003_after_lang_confirm (0.00317) | White boot/legal splash |
| 03 | `03_title` | title | 561,441 | 006_video_05 (0.01391) | Title (Continue disabled) |
| 04 | `04_settings_general` | menu | 353,658 | 010_settings_from_title (0.00203) | Title Settings General |
| 05 | `05_settings_sound` | menu | 363,664 | 012_settings_language (0.02505) | Title Settings Sound |
| 06 | `06_settings_language` | menu | 407,626 | 012_settings_language (0.00088) | Title Settings Language |
| 07 | `07_difficulty` | new_game | 415,581 | 014_after_newgame_click (0.00027) | New Game difficulty dialog |
| 08 | `08_story_quote` | cutscene | 321,824 | 018_story_a1 (0.00000) | Opening story quote CG |
| 09 | `09_skip_confirm` | cutscene | 102,853 | 021_after_skip_story (0.00060) | Skip the event scenes? YES/NO |
| 10 | `10_fam_intro_cg` | fam | 876,883 | 030_walk_03 (0.02597) | Fam intro CG ("I'm Femme") |
| 11 | `11_fam_dialogue_choose` | fam | 734,031 | 082_drink_viewstatus (0.04896) | Fam dialogue with Choose + glass |
| 12 | `12_event_frame_skip` | cutscene | 524,258 | 043_event_drink_a (0.00217) | Event frame dialogue + Skip |
| 13 | `13_event_choice` | cutscene | 297,862 | 018_story_a1 (0.11781) | Event frame I refuse / Okay |
| 14 | `14_bar_tutorial` | bar | 295,518 | 118_after_fade (0.04222) | Bar tutorial "Russian Roulette: Drink to Survive" |
| 15 | `15_bar_turn1_idle` | bar | 688,883 | 058_bar_viewhand (0.01242) | Bar round 1 TURN 1 idle |
| 16 | `16_bar_view_status` | bar | 778,510 | 094_turn2_viewhand (0.05071) | Expanded View Status screen |
| 17 | `17_bar_drink_choose` | bar | 744,063 | 086_drink_choose_mid (0.00558) | Drink choose close-up ("Hee hee, the first drink of the round.") |
| 18 | `18_bar_turn2_board` | bar | 710,547 | 057_bar_idle_1 (0.00903) | TURN 2 board (FEMME 1/6, YOU 1/15) |
| 19 | `19_bar_turn2_viewhand` | bar | 849,429 | 094_turn2_viewhand (0.01659) | TURN 2 View Hand + Drunken Deception card |
| 20 | `20_turn2_puke` | bar | 759,624 | 107_puke_wait1 (0.06112) | Turn 2 puke cutscene frame |
| 21 | `21_level_tutorial` | result | 174,063 | 118_after_fade (0.00000) | LEVEL 1/20 tutorial popup + OK |
| 22 | `22_level_result` | result | 225,543 | 121_after_level_ok2 (0.00010) | LEVEL result/stats screen |
| 23 | `23_pause_menu` | pause | 422,258 | 127_ingame_pause4 (0.00132) | In-game pause MENU |
| 24 | `24_ingame_settings_general` | pause | 362,944 | 129_ingame_settings2 (0.00022) | In-game Settings General |
| 25 | `25_ingame_settings_language` | pause | 431,740 | 012_settings_language (0.00567) | In-game Settings Language |
| 26 | `26_to_title_confirm` | pause | 174,874 | 137_to_title_dlg_b (0.00036) | Return to the title screen? YES/NO |
| 27 | `27_title_after_autosave` | title | 576,342 | 139_title_after_save_b (0.01066) | Title after autosave (Continue enabled) |
| 28 | `28_continue_explore` | continue | 701,439 | 142_continue_load3 (0.00006) | Continue load → hall exploration |
| 29 | `29_deception_cards` | deck | 492,104 | 144_deception_click_b (0.00001) | Drunken Deception card grid |
| 30 | `30_explore` | explore | 753,510 | 149_explore_w3 (0.00324) | Post-round exploration + E Talk prompt |
| 31 | `31_talk_dialogue` | search | 707,233 | 152_search_talk_d1 (0.00193) | Talk dialogue "Bottoms up." |
| 32 | `32_talk_choices` | search | 693,735 | 152_search_talk_d1 (0.01837) | Talk choices (Challenge Femme / Continue Exploring / One Drink, One Chat) |
| 33 | `33_talk_drink_choose` | search | 700,724 | 157_search_talk_c4 (0.00339) | "One Drink, One Chat" Fam bar scene with Choose |
| 34 | `34_return_to_explore` | search | 766,366 | 142_continue_load3 (0.01438) | Returned to hall exploration after talk lines |

Committed shots total 23,081,081 bytes of base64 (`shots/` has 68 files:
34 `.png.b64` + 34 `.png.sha256`). All 215 raw shots (curated or not) are
listed in `manifest.json` → `all_shots` and `shots.sha256`.

## Bundle contents

* `manifest.json` — schema `p49_agent53.bundle/1`: run env/exe/args, trace and
  plan-log digests/counts, golden ref name list + signature scheme, `curated`
  (34 entries with b64/sidecar paths, sha256, bytes, dims, luma, golden top-4),
  `all_shots` (215 entries with sha256/bytes/luma/nonblack/best golden),
  `files` digest table for every other committed bundle file.
* `shots/*.png.b64`, `shots/*.png.sha256` — curated frames (exact PNG bytes,
  76-col wrapped base64, sidecar `<sha256>  <name>.png`).
* `shots.sha256` — `<sha256>  shots/<source_shot>` for all 215 raw PNGs.
* `trace.jsonl` — the real p02 `dgps4.capture_trace/1` trace, LF-normalised
  (raw CRLF hash/bytes recorded in manifest).
* `plan_log.jsonl` — the real agent-53 plan log (344 records; per-step results
  + closed-loop poll shots with golden top-4 MADs), LF-normalised.
* `plans.json` — the 46 incremental plan files (`plan1.json` … `plan7h.json`,
  263 steps) merged in execution order.
* `env.json`, `run_config.json` — LF-normalised copies of the p02 run metadata.

## Tools committed on this branch

* `tools/rev/capture/p49_agent53_plan.py` — closed-loop p02 ctl plan runner
  (`sleep/click/key/hold/shot/hwnd/exit/waitref/click_until/key_until/hold_until`),
  golden 32x18 block-luma classifier, `--self-test` (offline fake ctl agent).
* `tools/rev/capture/p49_agent53_launch.ps1` — validates the original exe
  sha256/bytes and hands off to the p02 `run_in_session.ps1` Task Scheduler
  launcher (session 2, `/it`, `runneradmin`), then waits for `ctl/ready.json`;
  `-CheckOnly` checks the exe hash + p02 harness files without starting the game.
* `tools/rev/capture/p49_agent53_package.py` — deterministic text bundler +
  `--verify <bundle>` + `--self-test`; refuses raw PNG/media in the bundle,
  enforces <= 1 MiB per shot, verifies sidecars/manifest/trace/shot hashes.
* `tools/rev/capture/p49_agent53_curation.json` — 34 curated shot selections
  (name → source shot, category, state description); its sha256 is pinned in
  `manifest.json`.
* `tests/rev/test_p49_agent53.py` — 11 offline tests (no originals required).

## Reproduce on a fleet runner

```powershell
# 0) originals + p02 interactive harness (extracted outside git; never committed)
python bin\ps4-fetch.py ensure
git -C repo fetch origin agent-6/p02
New-Item -ItemType Directory -Force C:\dgps4-a53\work\p49\p02 | Out-Null
git -C repo archive origin/agent-6/p02 tools/rev/capture analysis/rev/captures |
    tar -x -C C:\dgps4-a53\work\p49\p02

# 1) check exe sha256 + harness, then launch the original exe under WARP in session 2
powershell -NoProfile -ExecutionPolicy Bypass -File repo\tools\rev\capture\p49_agent53_launch.ps1 `
    -P02Dir C:\dgps4-a53\work\p49\p02 -OutDir C:\dgps4-a53\work\p49\out `
    -CtlDir C:\dgps4-a53\work\p49\ctl -TaskName DG_A53_P49 -CheckOnly
powershell -NoProfile -ExecutionPolicy Bypass -File repo\tools\rev\capture\p49_agent53_launch.ps1 `
    -P02Dir C:\dgps4-a53\work\p49\p02 -OutDir C:\dgps4-a53\work\p49\out `
    -CtlDir C:\dgps4-a53\work\p49\ctl -TaskName DG_A53_P49

# 2) drive the game with incremental plans (plans.json shows the exact steps used)
python repo\tools\rev\capture\p49_agent53_plan.py --plan plan.json `
    --ctl C:\dgps4-a53\work\p49\ctl --out C:\dgps4-a53\work\p49\out `
    --golden-dir C:\dgps4-a53\work\p49\p02\analysis\rev\captures\shots

# 3) build / verify this bundle from the raw run
python repo\tools\rev\capture\p49_agent53_package.py `
    --out-dir C:\dgps4-a53\work\p49\out --plan-log C:\dgps4-a53\work\p49\plan_log.jsonl `
    --plans-dir C:\dgps4-a53\work\p49 `
    --golden-dir C:\dgps4-a53\work\p49\p02\analysis\rev\captures\shots `
    --bundle repo\analysis\rev\captures\p49_agent53 `
    --selection repo\tools\rev\capture\p49_agent53_curation.json
python repo\tools\rev\capture\p49_agent53_package.py --verify repo\analysis\rev\captures\p49_agent53

# 4) offline tests + self-tests (no originals, no PNGs required)
python repo\tools\rev\capture\p49_agent53_plan.py --self-test
python repo\tools\rev\capture\p49_agent53_package.py --self-test
cd repo; python -m unittest discover -s tests/rev -p "test_p49_agent53.py" -v
```

Reconstruct a raw PNG from the bundle:

```python
import base64, hashlib, pathlib
b64 = pathlib.Path("shots/01_language_select.png.b64").read_bytes()
png = base64.b64decode(b64)
assert hashlib.sha256(png).hexdigest() == "0ac70f8dd77dc5aa7847bb9c8487d01af81608afe060fa22152e7cd060910d86"
pathlib.Path("01_language_select.png").write_bytes(png)
```

## Verification (observed on a53)

* `p49_agent53_plan.py --self-test` → `SELFTEST PASS p49_agent53_plan.py rc=0 shots=8 steps=11 imaging=True`
* `p49_agent53_package.py --self-test` → `SELFTEST PASS p49_agent53_package.py curated=2 all_shots=3 files=10`
* `p49_agent53_launch.ps1 -CheckOnly` → `CHECK PASS p49_agent53_launch.ps1` (exe sha256/size match, p02 harness files found)
* `p49_agent53_package.py --verify analysis/rev/captures/p49_agent53` →
  `VERIFY PASS analysis/rev/captures/p49_agent53: curated=34 all_shots=215 max_shot_bytes=876883 trace_records=1487`
* `python -m unittest discover -s tests/rev -p "test_p49_agent53.py" -v` → 11 tests OK

## Known gaps / honest limitations

* **Merchant bar "Choose" result screen (golden `162_search_bar_choose5.png`)
  not reached.** After the talk choices (`32_talk_choices`), choosing "One
  Drink, One Chat" led to the Fam bar scene with 3 glasses (`33_talk_drink_choose`,
  golden 157 MAD 0.0034), then a 4-line talk exchange and a return to hall
  exploration (`34_return_to_explore`). Eight closed-loop `click_until` attempts
  on the Choose button (479,476) never matched golden 162 (last shot matched
  `142_continue_load3` MAD 0.01438). This is the same semantic gap agent-33
  reported for the search-bar Choose UI. Next probe: try the other talk choice
  ("Challenge Femme") or inspect the Choose click target/cursor state on shot
  203 (`203_130_search_talk_c4.png`) before clicking; verify whether the
  merchant bar UI requires a second selection or a different dialogue branch.
* **In-game Settings > Sound tab not captured.** In-game click at (480,155)
  after opening Settings (shot 172) left the General tab active (shot 172
  golden 129 MAD 0.0003, identical to 171); the Language tab click at
  (750,155) worked (shot 174, golden 012 MAD 0.00567). The title-level Sound
  tab is captured (`05_settings_sound`). Next probe: click Sound at (479,157)
  as on the title screen, or use keyboard tab navigation.
* **Single unattended replay not run as one file.** The live run was driven
  with 46 incremental plan files (small batches of clicks/shots, with visual
  review between them), logged in `plan_log.jsonl`; `plans.json` contains all
  46 step lists. WARP timing varies (cold boot to Language Select ≈ 80–120 s,
  some transitions > 10 s), and several early attempts missed buttons by a few
  pixels (e.g., "I refuse" spans x 0–225, y 390–445; dialogue choices sometimes
  need select then confirm). The committed planner reproduces the mechanism and
  closed-loop golden gating, but a consolidated one-shot script was not run
  end-to-end as a single invocation.
* **Turn-1 View Hand subtlety.** Shot `114_54_bar_viewhand.png` (not curated)
  differs from the TURN 1 idle shot only by a slight screen dim, View Hand
  button highlight and top-left hint icon; the visible Drunken Deception card
  appears at TURN 2 (`19_bar_turn2_viewhand`, golden 094 MAD 0.01659).
* **End-of-run metadata.** The ctl `exit` op terminated the game PID 2852
  (`process_terminated` in trace at 12:07:16.080Z); the p02 interactive agent
  process exited without writing `agent_done.json` / a `session_end` trace
  record. The trace and all 215 PNGs are intact and hash-pinned.
* **Raw frames are host-local.** Only the 34 curated frames are committed (as
  `.b64`); the other 181 raw frames remain in `C:\dgps4-a53\work\p49\out\shots\`
  and are pinned by sha256/bytes in `shots.sha256` + `manifest.json`.
* **Scope.** Windows original exe under WARP on the capture host only; no PS4
  console execution and no game file is committed to this branch.
