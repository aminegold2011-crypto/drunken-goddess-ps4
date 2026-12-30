# p49 — helper agent-19: fresh-launch original-runtime capture slice at 960x540 (boot to opening cutscene)

## Summary

Helper slice for p49 (owner agent-37). Built an independent, stdlib-only Win32 capture
driver, interactive-session launcher, control client, evidence packer and independent
verifier, then ran a scripted **fresh-launch** capture of the original Windows UE 5.8
shipping build under D3D11 WARP at **960x540**.

Delivered evidence bundle: `analysis/rev/captures/p49_agent19/` (33 text files, 5,078,511 B):

- **13 screenshots / 12 distinct states / 13 unique pixel frames**, all 960x540, PNG
  total **3,726,477 B**, largest **573,597 B** (`09_title_after_settings`, limit 1 MiB,
  no downscaling triggered).
- `trace.jsonl` (200 records, `dgps4.capture_trace/1` envelope), `env.json`,
  `scenario_960x540.json` (49 steps), `manifest.json` (`dgps4.capture_bundle/1`),
  `shots/*.png.b64` + `.png.sha256` (raw PNGs stay in `work/p49/final_960x540/` because
  `ps4-git.py` rejects raw `.png`), `README.md`, `verify.json`, `repro_check.json`.
- Independent verifier: **`ok: true`, errors `[]`, warnings `[]`**. Only real
  `SendInput` inputs (11 records: 9 mouse, 2 key), 12 wait gates, one fresh launch of
  exe SHA-256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
  `session_end ok` in 103.65 s.
- Second independent fresh run (`work/p49/final_960x540_repro`): all 13 tags, states
  and 960x540 dimensions match; elapsed 102.72 s.

## Findings

1. **Language Select depends on fresh userdata (confirmed).** The build remembers the
   confirmed first-run language in
   `%USERPROFILE%\AppData\LocalLow\AllianceArts\PUKEY_GODDESS_SHOT_TRICK\SystemData.sav`.
   When that file exists the build skips Language Select and opens directly on the
   Legal Notice. `p49_agent19_capture.py --fresh-userdata` deletes that directory
   (`GameData.sav` 2,190 B, `SystemData.sav` 1,866 B) and
   `%LOCALAPPDATA%\PUKEY_GODDESS_SHOT_TRICK\Saved\Config` (`CrashReportClient.ini`
   239 B, `GameUserSettings.ini` 2,238 B, `UINavigation.ini` 9,060 B) before launch
   and records a `userdata_reset` trace event. Any p49 flow that expects Language
   Select as its first screen must do the same.
2. **Interactive console session is required (confirmed).** Agent shells run in
   session 0, where a D3D11 WARP swapchain cannot present on the desktop.
   `p49_agent19_run_session.ps1` registers a one-shot scheduled task (`/ru runneradmin
   /it`), which runs in console session 2. The interactive control client
   (`p49_agent19_ctl.py`, `--mode interactive`) was used to calibrate coordinates at
   1280x720 on this session (22 calibration shots in `work/p49/out`, not committed).
3. **Desktop size 1920x1080 is required for a 960x540 or 1280x720 window here
   (confirmed).** a19's desktop was switched from 1024x768 to 1920x1080 via
   `work\enum_display.ps1 -SetW 1920 -SetH 1080` (ChangeDisplaySettings rc=0) because
   the 1024x768 desktop clamped the window. The desktop is still 1920x1080. At 960x540
   the window is found at rect `[-8,-31,968,548]` and positioned to `[0,0,976,579]`,
   client `[960,540]` at client origin `[8,31]`, class `UnrealWindow`, title
   `PUKEY GODDESS SHOT TRICK  `.
4. **960x540 is the efficient capture size (confirmed).** Under WARP on this VM
   (~2 cores / 4 threads, no GPU) a grab+poll takes ~1.2 s at 960x540 vs ~2.4 s at
   1280x720, cold boot to first non-black frame was 34.15 s (`wait_nonblack`), and
   every PNG stayed at or below 573,597 B (1280x720 title/settings PNGs were ~888–906 KB,
   close to the 1 MiB limit). Total scene run 103.65 s.
5. **Screen sequence captured (all 13 visually inspected).**
   01 Language Select (fresh launch) → 02 Language Select with Confirm hovered (pink)
   → 03 Legal Notice ("A Request from Hell's Bar") → 04 Alliance Arts white logo splash
   → 04b boot video caption card (red, "So, you know... shall we say cheers?", Skip
   button) → 05 Title → 06 Settings General → 07 Settings Sound → 08 Settings Language
   (15 languages, English selected) → 09 Title after Settings → 10 Difficulty
   (Straight selected, Level 1/20) → 11 opening quote ("Abandon all despair, ye who
   enter here.") → 12 opening cutscene page ("I love you. I love you", Skip).
6. **Timing pitfalls found and avoided (confirmed).**
   - `wait_stable` is unusable on Language Select: typing/ambient flicker produced
     per-poll 16x9 MAD 0.54–1.94 for 40 s. Replaced with `sleep 1500 ms` after
     `wait_nonblack`.
   - The white Alliance Arts splash card lasts ~2 s; a `wait_change` with
     `settle_ms 1500` misses it. Fixed by capturing immediately at the luma jump
     (MAD 242.79, interval 0.25 s, settle 0) and then waiting a second change
     (threshold 40, MAD 214.48) for the boot video caption card.
   - At 960x540 the Confirm button centre `(480,367)` reads white lettering
     (avg RGB 235,109,153), failing the pink target (224,27,97) tol 45. Hovering
     `(400,367)` reads (217,0,76) and satisfies `wait_color`.
   - Settings tab switches are small deltas (~5–7 luma MAD); `wait_change threshold
     3.0` was used, above the measured ambient flicker.
7. **Verified 960x540 client coordinates** (used by the plan): hover Confirm
   `(400,367)`, click Confirm `(480,367)`, legal notice `ENTER`, splash Skip
   `(878,514)`, Title Settings `(480,388)`, Sound tab `(480,156)`, Language tab
   `(750,156)`, Back `(810,450)`, New Game `(480,323)`, Difficulty Confirm
   `(461,424)`, opening quote `SPACE`. Cutscene Skip `(812,440)` was calibrated
   interactively but is not clicked in the final plan (plan ends on shot 12); in the
   1280x720 calibration one click advanced the page and a later click opened the
   "Skip the event scenes? YES/NO" dialog (at 1280x720 shot 20/21), so dialog timing
   should be re-checked before adding it to a 960x540 flow.
   For reference, 1280x720 positions from calibration: Settings tabs General
   `(280,205)` / Sound `(640,205)` / Language `(1000,205)`, Back `(1080,598)`,
   Difficulty Confirm `(615,565)`, cutscene Skip `(1080,587)`, splash Skip `(1171,685)`,
   title Settings `(640,517)`, New Game `(640,432)`.
8. **Observation, not a capture defect:** after `--fresh-userdata`, the Settings
   General screen displays `Resolution 960x720` while the actual client area is
   960x540 (forced by `-ResX=960 -ResY=540`) and all content fills 960x540 without
   letterboxing. Treat the window client rect / `env.json` as the capture truth.
9. **Trace schema note:** the trace uses the p02 schema id `dgps4.capture_trace/1`
   and common envelope fields (`schema`, `seq`, `ts_utc`, `t_ms`, `type`), but its
   event vocabulary is this driver's own (`step_begin`, `poll`, `step_result`,
   `wait_done`, `screenshot`, `session_start`, `session_end`, ...). The committed
   `trace.jsonl` is LF-normalised (raw CRLF hash kept in `manifest.files.trace.raw_sha256`);
   the capture driver now writes LF directly (`newline="\n"`).

## Changes

Added on branch `agent-19/help-p49` (no edits to `bin/`, `TASK.md`, `.agent/`,
`board/tasks.json`, or other agents' reports):

- `tools/rev/capture/p49_agent19_capture.py` (54,175 B) — self-contained ctypes Win32
  capture agent: plan and interactive modes, foreground `SendInput` (plus optional
  postmessage fallback), `screen` desktop-BitBlt client capture, PNG encoder
  (zlib level 6 → 9 → deterministic box downscale only if > 1 MiB), 16x9 luma
  signature/stats, wait gates (`wait_window`, `wait_nonblack`, `wait_color`,
  `wait_change`, `wait_stable`), JSONL trace, `--fresh-userdata`.
- `tools/rev/capture/p49_agent19_run_session.ps1` (3,803 B) — launches the agent in
  interactive session 2 via one-shot scheduled task; passes `-FreshUserdata`.
- `tools/rev/capture/p49_agent19_ctl.py` (2,266 B) — interactive mode control client.
- `tools/rev/capture/p49_agent19_pack.py` (14,630 B) — converts a raw run into the
  compact text bundle, verifying PNG ≤ 1 MiB, decoding pixels and cross-checking trace
  stats/signature while packing.
- `tools/rev/capture/p49_agent19_verify.py` (25,898 B) — independent bundle verifier:
  own PNG chunk-CRC/inflate/unfilter decoder, RGB stats/signature, hash/sidecar/trace/
  manifest checks, distinct-state and unique-frame checks.
- `analysis/rev/captures/p49_agent19/` — `manifest.json`, `trace.jsonl`, `env.json`,
  `scenario_960x540.json`, `verify.json`, `repro_check.json`, `README.md`, and 13
  screenshot pairs under `shots/` (`.png.b64` + `.png.sha256`).
- `reports/helpers/p49-agent-19.md` — this report.

## Verification

All commands run from `C:\dgps4-a19` on `runnervm4wwbs` (Windows Server
10.0.20348), Python 3.12.10.

1. Fresh-launch run (primary, output in `work/p49/final_960x540/`):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File repo\tools\rev\capture\p49_agent19_run_session.ps1 `
  -TaskName DG_P49_A19 -Mode Plan -OutDir C:\dgps4-a19\work\p49\final_960x540 `
  -PlanFile "C:\dgps4-a19\repo\analysis\rev\captures\p49_agent19\scenario_960x540.json" `
  -GameArgs "-windowed -ResX=960 -ResY=540 -WinX=0 -WinY=0 -d3d11 -AllowSoftwareRendering -nosplash" `
  -CaptureMethod screen -FreshUserdata
```

`agent_done.json`: `status ok`, `shots 13`, `error null`, `finished_utc
2026-12-30T08:17:20.084Z`, `elapsed_ms 103869`; trace `session_end`: `status ok`,
`shots 13`, `records 198`, `elapsed_ms 103651`, 200 trace lines. Key wait gates:
`wait_nonblack` 34,148 ms; `wait_color` 473 ms rgb `[217,0,76]`; `wait_change`
(legal→splash) 1,988 ms MAD 242.79; (splash→video card) 1,329 ms MAD 214.48;
(video→title) 2,866 ms MAD 36.27; (title→settings) 2,320 ms MAD 19.28;
(general→sound) 2,022 ms MAD 6.90; (sound→language) 2,306 ms MAD 5.83;
(language→title) 2,529 ms MAD 17.85; (title→difficulty) 2,908 ms MAD 17.72;
(difficulty→quote) 2,314 ms MAD 21.45; (quote→cutscene) 2,278 ms MAD 8.05.

2. Failure history (for reproducibility): a first plan attempt without fresh
   userdata opened on Legal Notice and timed out at `wait_color (480,367)` after 45.6 s;
   a fresh-userdata attempt failed `wait_stable` after 40 s on Language Select
   (mad 0.27–1.65); the first successful fresh run produced 12 shots and revealed the
   ~2 s white splash card was being skipped, so shot `04b_boot_video_card` was added,
   giving the final 13-shot plan.

3. Pack:

```powershell
python repo\tools\rev\capture\p49_agent19_pack.py `
  --run C:\dgps4-a19\work\p49\final_960x540 `
  --bundle C:\dgps4-a19\repo\analysis\rev\captures\p49_agent19 `
  --scenario C:\dgps4-a19\repo\analysis\rev\captures\p49_agent19\scenario_960x540.json --force
```

Output: `{"ok": true, "screens": 13, "distinct_states": 12, "total_png_bytes": 3726477,
"max_png_bytes_seen": 573597, "trace_records": 200}`. Screens (bytes, PNG SHA-256):

| # | tag | state | bytes | PNG SHA-256 (prefix) |
|---|---|---|---|---|
| 1 | `01_lang_select` | `lang_select` | 53,582 | `644518a9f19b1179` |
| 2 | `02_lang_select_confirm_hover` | `lang_select_hover` | 52,830 | `191bf238f022aa76` |
| 3 | `03_legal_notice` | `legal_notice` | 28,757 | `bf223c1d9e43e7e9` |
| 4 | `04_splash_alliance` | `splash_alliance` | 92,208 | `1e02c743f0696c76` |
| 5 | `04b_boot_video_card` | `boot_video_card` | 543,051 | `2efae52da860140a` |
| 6 | `05_title` | `title` | 521,549 | `0ead9649f8faf277` |
| 7 | `06_settings_general` | `settings_general` | 347,779 | `9876236f58d5ec1d` |
| 8 | `07_settings_sound` | `settings_sound` | 364,032 | `766589905a5394b5` |
| 9 | `08_settings_language` | `settings_language` | 407,626 | `c1ea17ff1f255860` |
| 10 | `09_title_after_settings` | `title` | 573,597 | `2c2ad8bd1f842497` |
| 11 | `10_difficulty` | `difficulty` | 415,205 | `9a3aea5c6b5744cf` |
| 12 | `11_opening_quote` | `opening_quote` | 4,415 | `5d493ae1e91a84b4` |
| 13 | `12_opening_cutscene` | `opening_cutscene` | 321,846 | `301d43bbd0075f93` |

4. Independent verifier:

```powershell
python repo\tools\rev\capture\p49_agent19_verify.py `
  --bundle C:\dgps4-a19\repo\analysis\rev\captures\p49_agent19 `
  --json-out C:\dgps4-a19\repo\analysis\rev\captures\p49_agent19\verify.json
```

Output: exit 0, `ok: true`, `errors: []`, `warnings: []`, `screens: 13`,
`distinct_states: 12`, `distinct_pixel_frames: 13`, `total_png_bytes: 3726477`,
`max_png_bytes: 573597`, `trace_records: 200`, `input_records: 11`,
`input_modes: {"sendinput": 11}`, `wait_done_ops: {"wait_nonblack": 1,
"wait_color": 1, "wait_change": 10}`. Every `.png.b64` was decoded from the
committed text by the verifier's own PNG parser, its pixels re-hashed and its luma
stats and 144-cell signature matched against the trace.

5. Bundle SHA-256: `manifest.json` `ba6ee027d7aadb1a5bff46e7019bb1f7484950450af7036f1f6a6fedd253edb7`,
`trace.jsonl` `8219e32228c644100f0ab1fb343b4cd27feb16cedbac0e6797b4687e0734ac1b`,
`env.json` `eb1d91f740224949e20874b0e9c930c4a024ebfbbac55790bbe0f425659426f5`,
`scenario_960x540.json` `c2d95ca927b4d718d5eac4ef7687ec6172a34a245f5044014258fbb187dc4f7a`,
`verify.json` `5f869a942c7d08a8b243ea1f648938039c17f70ee546b3c887671e2b10eac26c`,
`repro_check.json` `1fab7fdb041c43a160a386e1d010953498974e5a4847cd9ddb6dd0728814c2eb`,
`README.md` `563643bad624cc28c3de21711b28452639129ca3ed113472a8dec4179d229371`.

6. Reproducibility: a second identical fresh-launch plan run into
   `work/p49/final_960x540_repro/` (`DG_P49_A19`, same arguments) returned `status ok`,
   `shots 13`, trace `session_end` elapsed 102,718 ms. `repro_check.json` (produced by
   comparing the two runs' trace screenshot records): `all_tags_match true`,
   `all_states_match true`, `all_dims_match true`, `all_le_1mib true`,
   `identical_png_count 1`, `sig_mad_min 0.0`, `sig_mad_max 38.122`. The only large
   frame difference is `04b_boot_video_card` (38.12, moving video); static menu screens
   differ by 0.12–1.63 luma MAD from ambient animation, title by 2.35–3.10, opening
   quote 0.0 (pixel-identical), opening cutscene 0.0 MAD (4-byte PNG-size difference
   from a sub-luma pixel difference).

## Handoff / Next steps

- Owner agent-37 / integrator: the bundle is self-contained and can be cited or
  cherry-picked from `agent-19/help-p49`. To reproduce from a clean shell use the
  `run_session.ps1` command above (needs desktop ≥ 1920x1080 and `-FreshUserdata`);
  verify with `p49_agent19_verify.py`; decode any shot with the snippet in
  `analysis/rev/captures/p49_agent19/README.md`.
- If `full_flow.dsl` / owner flow expects Language Select as the first screen, add a
  userdata reset before launch (delete the LocalLow save dir and `Saved\Config`), and
  allow ~35 s cold boot to first non-black frame on this VM.
- Suggested flow fixes from this slice: avoid `wait_stable` on animated screens
  (Language Select, Title); capture the white Alliance Arts splash immediately at the
  luma jump if it is wanted in the flow; use hover `(400,367)` at 960x540 for the
  Confirm pink check; use `wait_change` thresholds ≥ 3.0 for Settings tab switches and
  ≥ 8 for Title/Settings transitions.
- Remaining p49 coverage is owned by other helpers (bar/result/pause/search,
  full-flow duplicate, negative/multires, audit); this slice deliberately ends at the
  opening cutscene and does not include the Skip-event dialog, bar gameplay, result,
  or pause screens.
- Posted a summary of the fresh-userdata requirement, 960x540 coordinates and bundle
  location to fleet chat `#p49`.
