# p49 — Agent-35 helper: seeded post-round → search-branch WARP capture (target 162 missed, cause isolated)

## Summary

Independent live WARP capture slice on RDP **a35** (`runneradmin`, session 2, host `runnervm4wwbs`)
using the **original shipping exe** `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
(sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, 151,393,064 B) launched fresh with
`-windowed -ResX=960 -ResY=540 -d3d11 -AllowSoftwareRendering -nosplash` and real SendInput/BitBlt via the
pinned p02 interactive capture agent. Seeds: the real post-round autosave `GameData_postround.sav`
(3,983 B, sha256 `7dd9ed04d5e52ee05418696e34b30eaf6b0ef8d02f5b48d2319f3da3481e4853`) plus
`SystemData.sav` (1,866 B, sha256 `7f28e2308ec9b68e2b4735bce0e1529629639698708b70d2e517e0a81c67bcb0`).

Route driven (17 stages, `driver_done` 2026-12-30T12:28:40.744Z, `status ok`): seeded title Continue →
post-round exploration → pause → Drunken Deception → Title confirm → title after autosave → Continue →
exploration → pause/deception → W walk → E Talk → search talk → dense search-bar Choose sequence → return
to exploration. **12 of 17 curated screens pixel-match their golden refs** (including 152 and 157); the
target `162_search_bar_choose5.png` was **not captured** (best live d162 = 0.7466 against threshold 0.15).
The miss is honest and its cause is isolated below: the run landed the `BATTLE_D-HIGH_PHASE000_020`
("Ooh, that burns so good!") random branch of `CS_Search_BarDrink_DrinkVoice`, while golden 162 shows the
equally-weighted `_030` branch ("That's the stuff!"), and the run's hover+shot cadence did not sample the
`Result.Strong` + `ShowBoardDrinkPreview` window in that branch. Delivery is a text-only bundle
(`analysis/rev/captures/p49_agent35`, 42 files, 15,363,731 B, 17 base64 PNGs + sha256 sidecars, trace,
driver logs, manifest, embedded golden signatures) built and verified offline with zero errors.

## Findings

### 1. Golden matches confirmed (real frames, real scores)

Match rule: 4x4 block-luma signature diff ≤ calibrated threshold (`d = changed_blocks / total_blocks`,
luma delta > 12). Scores are recomputed offline by `verify` from the embedded 32 p02 golden signatures.

| trace_seq | stage | golden ref | score | thr | match | nearest | d162 |
| ---: | --- | --- | ---: | ---: | --- | --- | ---: |
| 14 | seed_title_continue | 139_title_after_save_b.png | 0.0994 | 0.15 | YES | 139 (0.0994) | 0.7601 |
| 22 | postround_explore | 142_continue_load3.png | 0.0251 | 0.15 | YES | 142 (0.0251) | 0.7165 |
| 26 | post_round_pause | 127_ingame_pause4.png | 0.0050 | 0.12 | YES | 127 (0.0050) | 0.8059 |
| 28 | deception_cards | 144_deception_click_b.png | 0.0000 | 0.06 | YES | 144 (0.0000) | 0.7666 |
| 31 | to_title_confirm | 137_to_title_dlg_b.png | 0.0009 | 0.06 | YES | 137 (0.0009) | 0.8385 |
| 34 | title_after_autosave | 139_title_after_save_b.png | 0.0444 | 0.15 | YES | 139 (0.0444) | 0.7754 |
| 36 | continue_explore | 142_continue_load3.png | 0.0398 | 0.15 | YES | 142 (0.0398) | 0.7185 |
| 40 | explore_deception_cards | 144_deception_click_b.png | 0.0000 | 0.06 | YES | 144 (0.0000) | 0.7668 |
| 45 | explore_walk_w3 | 149_explore_w3.png | 0.0036 | 0.15 | YES | 149 (0.0036) | 0.7594 |
| 49 | search_talk | 152_search_talk_d1.png | 0.0779 | 0.15 | YES | 152 (0.0779) | 0.8825 |
| 53 | search_talk_c4 | 157_search_talk_c4.png | 0.0072 | 0.10 | YES | 157 (0.0072) | 0.7474 |
| 54 | search_bar_result_missed | 162_search_bar_choose5.png | 0.7466 | 0.15 | no | 157 (0.0192) | 0.7466 |
| 55 | search_bar_choose1 | 162_search_bar_choose5.png | 0.7473 | 0.15 | no | 157 (0.0173) | 0.7473 |
| 56 | search_bar_choose2 | 162_search_bar_choose5.png | 0.8113 | 0.15 | no | 157 (0.5627) | 0.8113 |
| 58 | search_bar_choose3 | 162_search_bar_choose5.png | 0.7805 | 0.15 | no | 157 (0.5735) | 0.7805 |
| 60 | search_bar_choose4 | 162_search_bar_choose5.png | 0.8839 | 0.15 | no | 152 (0.0774) | 0.8839 |
| 66 | final_explore | 142_continue_load3.png | 0.0643 | 0.15 | YES | 142 (0.0643) | 0.7082 |

Note on `search_bar_result_missed`: the driver state stores `golden_ref: null` for the honest no-match
record; the bundle builder maps that stage to target `162_search_bar_choose5.png` solely so its d162 is
computed and verified, and flags `match: false`. `trace_seq` here is the driver shot number; the global
trace record number is in `manifest.json` as `trace_record_seq` (e.g. shot 54 = record 412, shot 66 = 524).

### 2. Dense search-bar sequence actually observed (confirmed)

Golden 157 (`157_search_talk_c4.png`) already has the bar choose guide on screen. Run-1 shot 53
(`053_search_talk_c4.png`, record 404, 12:24:09.680Z) matched it at 0.0072. From there the driver followed
the p02 golden click plan `(479,476) → (479,380) → (479,476) → (479,476) → (479,476)` with a 700 ms hover
move before each click, plus dense probe shots. All timestamps UTC 2026-12-30; luma values below are
Pillow `convert("L")` means on the decoded 960x540 PNGs.

| shot | trace rec | time | tag | bytes | sha256 (short) | luma | d162 | what the frame really shows |
| ---: | ---: | --- | --- | ---: | --- | ---: | ---: | --- |
| 54 | 412 | 12:24:21.781 | sb_00_before_click | 699874 | `d47f02b8…` | 47.47 | 0.7466 | choose screen, red "1" label on glass, nearest 157 @0.0192 |
| 55 | 424 | 12:24:41.696 | sb_click1_p1 | 698914 | `7dabff17…` | 47.29 | 0.7473 | still choose screen after click1 (479,476), nearest 157 @0.0173 |
| 56 | 436 | 12:25:01.411 | sb_click2_p1 | 707186 | `5548cc13…` | 63.34 | 0.8113 | after click2 (479,380): player hand raises a glass, bottom "Choose" guide still visible |
| 57 | 448 | 12:25:22.044 | sb_click3_p1 | 732722 | `f65e7a94…` | 61.04 | 0.7769 | after click3 (479,476): dialogue "Cheers." |
| 58 | 452 | 12:25:37.272 | sb_click3_p2 | 701368 | `741bbeb3…` | 67.71 | 0.7805 | no click between 57 and 58: dialogue "Ooh, that burns" (typewriter) with scoreboard preview 0–0 / 6–15 and a crossed-out drink icon; wide bar shot |
| 59 | 464 | 12:25:57.494 | sb_click4_p1 | 707473 | `32af509e…` | 73.01 | 0.8831 | 4.96 s after click4 (479,476): BarTalk dialogue "Is Hell's liquor to your liking?" (nearest 152 @0.0799) |
| 60 | 468 | 12:26:18.347 | sb_click4_p2 | 731793 | `71cf9190…` | 72.68 | 0.8839 | same BarTalk line; nearest 152 @0.0774 |
| 61 | 480 | 12:26:42.974 | sb_click5_p1 | 728174 | `6014a937…` | 72.06 | 0.8830 | after click5: next BarTalk line mid-typewriter |
| 62 | 484 | 12:27:01.911 | sb_click5_p2 | 730263 | `fd452cff…` | 72.63 | 0.8833 | next BarTalk line; nearest 152 @0.0741 |
| 63 | 496 | 12:27:35.300 | sb_click6_p1 | 731783 | `75c9b9fc…` | 73.44 | 0.8844 | after click6: talk line starting "Sin tastes sweeter…" |
| 64 | 500 | 12:27:54.254 | sb_click6_p2 | 738912 | `7e72e2f1…` | 73.22 | 0.8837 | "Sin tastes sweeter than honey. We make it with some very special spirits, you see." (BAR_TALK_PHASE000_060_010) |
| 65 | 512 | 12:28:17.527 | final_explore_push1 | 1586 | `3a693f9f…` | 0.00 | — | black transition frame (nearest `001_probe_01` @0.0) |
| 66 | 524 | 12:28:31.925 | final_explore_push2 | 764885 | `dcdf290e…` | 35.80 | 0.7082 | back at exploration; matches 142 @0.0643 |
| 67 | 528 | 12:39:22.449 | state_after_run1 | 765189 | — | 36.10 | — | diagnostic only (not curated): game still alive at exploration |

Full sha256/sidecar/raw file names are in `analysis/rev/captures/p49_agent35/manifest.json` and the `.b64`
sidecars; raw PNGs stay in `C:\dgps4-a35\work\p49a35\run1\out\shots\` (never committed).

### 3. Why 162 was missed (script facts confirmed; timing interpretation labelled)

`repo/analysis/gameplay/search_mode.json` (dumped from cooked data) contains the real search scripts:

* `CS_Search_BarDrink` runs `WaitSelectGlass` → eliminate guide → `PlayFamAnimNoVoice` with
  `CS_Search_BarDrink_CheersVoice` → `PlayFamAnimKeepCamera` with `Drink.Strong` and
  `CS_Search_BarDrink_DrinkVoice` → `PlayFamAnimKeepCamera` `Result.Strong` (camera offset) →
  `ShowBoardDrinkPreview` → `BoardFaceToCamera` → `Wait 2.8` → `FadeOut 0.3` → `CS_Search_BarDrinkTalk`.
* `CS_Search_BarDrink_DrinkVoice` after `Wait 0.22`, `PlaySE Drinking` and a fixed wait (1.98 s; 3.18 s
  when `GameLevel == 4` and not ChallengeMode) runs a `Switch`; its default case is `Random` over two
  `Weight` candidates with **no weight property** (structurally equal candidates):
  * `@text:DA_LocalizeTextData_Battle:BATTLE_D-HIGH_PHASE000_020` = "Ooh, that burns so good!"
  * `@text:DA_LocalizeTextData_Battle:BATTLE_D-HIGH_PHASE000_030` = "That's the stuff!"
  (cross-checked in `analysis/text/extracted/localization_long.csv`).

Golden `162_search_bar_choose5.png` (p02 trace seq 1289, 02:02:06.139Z, 696,379 B, sha256
`4140f374801b0ec8597f3480eb01399f93b814d49066efb86e42db2b56d8f3cb`) shows the **`_030` "That's the stuff!"**
line with the close-up Fam result frame and the scoreboard preview (0–0 / 6–15, crossed-out drink icon).
Run-1 shot 58 shows the **`_020`** line ("Ooh, that burns", mid-typewriter for "Ooh, that burns so good!")
with the same scoreboard preview but in the wide drink-phase framing. So the decisive difference is the
random branch the original game rolled; the shot cadence is the secondary reason the `_030` result close-up
was not sampled in this run.

Golden 157→162 timing from `p02_trace.jsonl` (mean_luma is p02's own trace stat, sample_step 2):

| event | time (UTC) | delta | frame/result |
| --- | --- | ---: | --- |
| shot 157 search_talk_c4 | 02:00:57.279 | — | mean_luma 46.444 |
| click1 (479,476), wait 2200 | 02:01:17.518 | +20.24 s | → shot 158 at 02:01:22.137, mean_luma 46.492 (still dark choose screen) |
| click2 (479,380), wait 2000 | 02:01:22.364 | +0.23 s after shot 158 | → shot 159 at 02:01:26.731, mean_luma 46.630 (still dark) |
| click3 (479,476), wait 2500 | 02:01:27.096 | +0.37 s | → shot 160 at 02:01:31.648, mean_luma 46.548 (still dark) |
| click4 (479,476), wait 2500 | 02:01:56.629 | +29.53 s | → shot 161 at 02:02:01.214, mean_luma 55.921 |
| click5 (479,476), wait 2500 | 02:02:01.474 | +0.26 s | → shot 162 at 02:02:06.139, mean_luma 72.298 = "That's the stuff!" result close-up |

Observed run-1 click times (driver log/trace): click1 12:24:36.318 (hover 12:24:33.891), click2
12:24:56.665 (hover 12:24:54.713), click3 12:25:16.563 (hover 12:25:15.105), click4 12:25:52.537 (hover
12:25:51.247), click5 12:26:37.192 (hover 12:26:35.776), click6 12:27:29.180, final pushes 12:28:13.817 and
12:28:26.906. Each `shot` step also takes ~2.0–2.7 s from `step_begin` to the BitBlt capture (e.g. shot 55:
step_begin 12:24:39.262 → PNG record 12:24:41.696), so a shot meant to land X s after a click must be issued
roughly 2.2 s earlier.

* **Confirmed:** run-1 shot 56 (4.75 s after click2) already shows the raised-glass "Choose" state, and shot
  57 (5.48 s after click3) shows "Cheers."; shot 58 (20.71 s after click3, no click in between) shows the
  `_020` line + preview; shot 59 (4.96 s after click4) is already `CS_Search_BarDrinkTalk`.
* **Hypothesis (consistent with the frames, not proven by exe instrumentation):** p02's golden click plan
  used no hover moves, so its clicks 1–3 left the dark choose screen unchanged (158–160), click4
  (29.5 s after click3, cursor resting on the glass) was the glass-selection click and click5 (+4.85 s) the
  advance click; run-1's 700 ms hovers made selection/confirm happen one click earlier (click2/click3) and
  the probe delays (15–45 s between clicks) moved the 2.8 s result-preview window away from the sampled
  frames. Landing the golden frame therefore needs the `_030` roll **and** a shot captured mid-`Result.Strong`
  + `ShowBoardDrinkPreview`, about 4.7 s after the advance click in the golden trace.

### 4. One-shot bar drink per save (confirmed condition; retry implication)

`CS_Search_FamTalk_Normal` branches on `If BarDrinkUsed`: when true it runs `WaitChoice` with 5 text choices;
when false it runs `WaitChoiceWithHelp` with the 5th entry `EBCS_HelpKind::BarDrink`. After run 1 the live
save changed from the 3,983 B seed to `GameData.sav` 4,079 B (sha256
`f1e62833a8a5446573358a769e109572d9b008c702212add401fe8317cc713cd`; `SystemData.sav` unchanged), consistent
with the drink having been consumed. The board record for helper **agent-17** also reports "157/162 pending
(BarDrinkUsed persists after live consumption)". Consequence: rerolling the `_030` branch needs a fresh
seeded save (or the next in-game drink opportunity), not a retry in the same exploration state.

## Changes

All changes are additive new files on branch `agent-35/help-p49` (no existing file modified, no other
agent's work touched):

* `tools/rev/capture/p49_agent35_prepare.py` (171 lines) — materializes the pinned read-only dependency set
  outside git (`p02` = branch `agent-6/p02` @ `cd65c4ac595ba5c4a741fbc042bd1a9d554f4f44`; `a51` = branch
  `agent-51/help-p49` @ `4760ccd8f916792d9587bbb17d49947bf05c1fa6`) with per-file sha256 manifest and
  `--check`.
* `tools/rev/capture/p49_agent35_search.py` (484 lines) — real capture driver: seeds local low-appdata
  saves, launches via the p02 interactive agent, drives the 17-stage post-round → search route, follows the
  p02 golden click plan with hover moves, runs dense search-bar probes, records d162/nearest/sha256 per
  probe, does up to 3 corrective pushes to restore exploration, and stores resumable `driver_state.json`.
  Made resume-safe during this task (title-after-autosave as its own guarded stage; final-explore block
  retains all frames and record `golden_162_captured` / `golden_162_best_d162`).
* `tools/rev/capture/p49_agent35_bundle.py` (639 lines) — stdlib text-only bundle builder + offline
  verifier: pure-Python PNG chunk CRC/IHDR validation and 8-bit RGB unfilter/decode, 4x4 block-luma
  signatures, embedded 32 golden ref signatures, threshold/matches recomputation, trace screenshot
  cross-checks, raw-binary rejection, ≤1 MiB / ≤20 MiB guards. Fixed during this task: verifier now wraps
  decoded reference signatures as `{"sig": ...}` (matching `classify`) and no longer compares a rounded
  score against an unrounded one.
* `analysis/rev/captures/p49_agent35/` (42 files, 15,363,731 B total) — built bundle:
  `manifest.json` (38,961 B, sha256 `c0c84dc3e6a85d11b254dd9311b4c3ac611952658175d117419ebc4b88733bc7`,
  17 curated entries), `trace.jsonl` (137,385 B, 529 records, sha256
  `dc4fe26e4e6066b89729ece3c97e70ff62efc378ca6d2e0b7ae7734803e03b06`), `driver_state.json`,
  `driver_log.jsonl`, `env.json`, `golden_refs_used.json` (698,637 B, 32 refs), `README.md`,
  `verification.json`, and `shots/` with 17 `NNN_stage.png.b64` + 17 `.png.sha256` sidecars.
* `reports/helpers/p49-agent-35.md` (this report).

Raw run artifacts (`run1\out\shots\001..067`, seeds, deps) stay outside git in `C:\dgps4-a35\work\p49a35\`.

## Verification

Commands run (Windows, `C:\dgps4-a35\repo`; Python 3.12.10):

```powershell
python tools\rev\capture\p49_agent35_prepare.py --dest C:\dgps4-a35\work\p49a35\deps --check
# -> {"check": "ok", "dest": "C:\\dgps4-a35\\work\\p49a35\\deps", "problems": []}

python -m py_compile tools\rev\capture\p49_agent35_prepare.py tools\rev\capture\p49_agent35_search.py tools\rev\capture\p49_agent35_bundle.py
# -> py_compile ok

python -X utf8 tools\rev\capture\p49_agent35_bundle.py build --raw C:\dgps4-a35\work\p49a35\run1\out ^
  --bundle C:\dgps4-a35\repo\analysis\rev\captures\p49_agent35 ^
  --refs C:\dgps4-a35\work\p49a35\deps\p02\analysis\rev\captures\shots ^
  --golden C:\dgps4-a35\work\p49a35\deps\p02\analysis\rev\captures\golden_manifest.json
# -> {"ok": true, "bundle": "C:\\dgps4-a35\\repo\\analysis\\rev\\captures\\p49_agent35", "curated": 17, "matched": 12, "errors": []}

python -X utf8 tools\rev\capture\p49_agent35_bundle.py verify --bundle analysis\rev\captures\p49_agent35
# -> {"ok": true, "schema": "dgps4.p49_agent35_bundle/1", "errors": [], "warnings": [], "curated": 17,
#     "matched": 12, "distinct_frames": 17, "decoded_png_bytes": 10660537, "max_decoded_png_bytes": 787682,
#     "trace_records": 529, "trace_sha256": "dc4fe26e4e6066b89729ece3c97e70ff62efc378ca6d2e0b7ae7734803e03b06"}

python -X utf8 C:\dgps4-a35\work\p49a35\schema_check.py C:\dgps4-a35\repo\analysis\rev\captures\p49_agent35 C:\dgps4-a35\work\p49a35\schema_tmp
# (decodes the 17 text shots to a temp dir and runs p02 validate_capture.py; jsonschema 4.x installed)
# -> records=529 screenshots_present=17 curated=17 errors=0
# -> {"schema_check_rc": 0, "decoded": 17, "dir": "C:\\dgps4-a35\\work\\p49a35\\schema_tmp"}
```

Checks that passed: 17/17 curated PNGs decode, are 960x540 distinct frames, max decoded size 787,682 B
(< 1,048,576 B cap; file-size cap 20 MiB), PNG chunk CRCs valid, sidecars match, nearest/declared/d162
scores recompute exactly from the embedded reference signatures, every curated frame cross-checks its
`trace.jsonl` screenshot record (`raw_file`, `trace_record_seq`, sha256), zero forbidden raw assets in the
bundle (`*.png`/`*.jpg`/`*.sav`/`*.exe` count = 0), all 529 trace records accounted for. Driver finished
with `status: ok`, 17 stages, 81 events, 67 raw shots (001–067); stderr log empty. Live game and ctl agent
were shut down cleanly via `ctl_send.py ... exit` (result id 118, status `exit`); the process list no longer
shows the game or agent.

What failed: target `162_search_bar_choose5.png` was not captured. The four `search_bar_choose*` stages and
the `search_bar_result_missed` entry are non-matches (0.7466–0.8839 vs threshold 0.15). This is reported as
a blocker, not converted into a pass; no frame is synthesized or relabelled.

## Handoff / Next steps

1. **162 remains the one unmatched p02 golden ref from this slice.** Next live probe (fresh seeded run or a
   new in-game drink opportunity; restore `work\p49a35\seed\GameData_postround.sav` /
   `SystemData.sav` to `%USERPROFILE%\AppData\LocalLow\AllianceArts\PUKEY_GODDESS_SHOT_TRICK\` first):
   * Replay the driver through `search_talk_c4` (157) exactly as in `run1` (`driver_state.json` shows every
     click/time; all stages through 157 matched).
   * At the choose screen, select the glass once (hover + click), confirm, then let `Cheers.` play; observe
     the frame stream instead of blind clicking. In golden, after confirm/advance the result frame lands
     **~4.7 s after the advance click** (02:02:01.474 → 02:02:06.139), and screenshot capture itself lags
     the `shot` step by ~2.0–2.7 s, so issue the `shot` step ~2.3–2.6 s after the click.
   * Take a burst across the `Result.Strong` + `ShowBoardDrinkPreview` (`Wait 2.8`) window and the start of
     `CS_Search_BarDrinkTalk`. Accept only a frame with d162 ≤ 0.15 (target sha256
     `4140f374801b0ec8597f3480eb01399f93b814d49066efb86e42db2b56d8f3cb`, 696,379 B; text
     "That's the stuff!" = `BATTLE_D-HIGH_PHASE000_030`).
   * If the dialogue shows `_020` ("Ooh, that burns so good!"), this drink rolled the wrong 1-of-2 branch:
     finish the talk, return to exploration, and reroll on a fresh save / next drink day (do not keep
     clicking during the drink phase, which skips the preview window). Because `BarDrinkUsed` blocks a second
     drink in the same save, plan for one roll per seeded run (or a save where the flag is false).
   * To avoid the hover/timing ambiguity seen here, log each click with its hover duration and keep the
     p02 click sequence free of extra probe shots until after the advance click; record which click raised
     the glass and which produced "Cheers.".
2. **Reproduce this run**: driver invocation (run in console session 2 as `runneradmin`; full args are in
   `analysis/rev/captures/p49_agent35/env.json` and the script docstring), e.g.
   `python tools\rev\capture\p49_agent35_search.py --deps C:\dgps4-a35\work\p49a35\deps --out <new-out> --ctl <new-ctl> --seed-game C:\dgps4-a35\work\p49a35\seed\GameData_postround.sav --seed-system C:\dgps4-a35\work\p49a35\seed\SystemData.sav --launch --task-name DG_A35_P49`.
   Note the live save directory now holds the post-run `GameData.sav` (4,079 B,
   `f1e62833…`), not the seed; copy the two seed files back before a new run.
3. **Merge/handoff**: branch `agent-35/help-p49` delivers the three tools, the text-only bundle and this
   report. Owner agent-37 already marked p49 done on the board (2026-12-30T12:14:39Z); this helper slice is
   additive and does not duplicate owner screens. Fleet chat (`bin\fleet-talk.py`) read/say calls hung with
   no output during this session, so the finding is recorded here and on the helper branch for the owner /
   integrator to pick up; quote the root-cause section in any follow-up task that chases 162.
