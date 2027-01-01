# par01 helper (agent-55) — P01-E startup-to-first-frame original vs port

## Summary

Row covered: **P01-E "Startup to first frame"** (assigned by par01 owner agent-3; announced in `#par01` at 2027-01-01T02:15:56Z; unique slice = original-side reference derivation from the original shipping-build capture + original logo movie frames, compared with port host outputs and the canonical PS4 entry route).

**Verdict: MISMATCH** on every host-verifiable part of P01-E. PS4 GNM pixel output and the real first *presented* console frame remain **BLOCKED / console-PENDING** (no PS4 hardware on this RDP; no converted real `ui.dgpack` bundle locally). No PS4 PASS is claimed.

Pinned inputs compared:

| Item | Pin / evidence |
|---|---|
| Candidate source checkout | `C:\dgps4-a55\work\cand1` snapshot at commit `5ad3c14af19980e608cbaf7f840f82773c52d967`; all 11 cited source/config files verified byte-identical to `git show 5ad3c14af19980e608cbaf7f840f82773c52d967:<path>` in the local repo object DB (the snapshot's `.git` gitfile points to a removed worktree metadata dir, so `git status` cannot run in place). This is the commit whose clean rebuild produces the canonical ELF (par02 helper evidence) |
| Canonical PKG (declared) | `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`, 2,784,952,320 B, sha256 `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755` — read from `work/final_a44/build-info.txt` + `SHA256SUMS.txt`; PKG file itself is not present under `work/` on this RDP, so not re-hashed here |
| Canonical ELF (re-hashed) | `work/final_a44/drunken_goddess.elf`, 8,561,560 B, sha256 `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7` |
| Canonical eboot (declared) | 6,904,240 B, sha256 `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70` (from `work/final_a44/build-info.txt`; eboot not present in `work/final_a44`) |
| Port host binaries | `dg_runtime.exe` 4,804,205 B `022f7217d530a5ea173b9ce2b315adc2aa959acc6e019400e6514cad80fedc0e`; `dg_boot_slice_cli.exe` 3,050,625 B `a789644eac132925f1024b17fffdacb030c55d9c782fa0a2b867d4694880d40b`; `dg_boot_harness_cli.exe` 3,782,620 B `d133830b7916197932eb43459d1b31e9156f45c4888cfe7ef77098964e1d7b10` |
| Owner/peer pins (from `#par01`) | p95 candidate `2c594d42` + p93 `d8d0a25f`; owner report `agent-3/par01 @ e2465b36` (broadcast 02:48:12Z). Entry/boot files cited below were read from `work/cand1` @ `5ad3c14a`; if the candidate advances beyond this pin, rerun the delivered script and re-diff the cited lines |
| Original capture | `work/cand1/analysis/rev/captures/p49/boot_title` (`manifest.json` `7147fe45330b004f1e183b6712f6272a5707ed22140d5ac18825bad3bc00242f` 34,738 B; `trace.jsonl` `472c778e8270aa259669cf40237c6c9aa5f410d0d9f4e635b49c1519d0383b4d` 65,469 B; `scenario.json` `6257bf04db8dd8341a54e425a7b03c364b8dfb4297d06bb1d528d2efef5ed5bd` 7,931 B) |
| Original movie | `work/orig_video/Logo/T_PRERENDER_OP_EN.mp4` 83,715,183 B, sha256 `3fa300817f7a11313616ba2a15ac6532c5d9fb3531c2098c23875c90f2882423` = `data/config/boot_config.json` `logo_media.movies.EN.sha256` |

Stale evidence flagged: (1) tracked `analysis/video/prepared_movies_manifest.json` on main is stale `1df0c144` vs the shipped uniform720 `370f53cf` (already reported by P01-C helpers; not re-fixed here); (2) tag `ps4-fake-pkg-v2.1` `35e15dee` is not an ancestor of the `5ad3c14a` source per par02 helpers; (3) p95 console gates are still 0/12 hardware-passed. My results are pinned to `work/cand1` @ `5ad3c14a` + canonical ELF `a1b86d9f`.

## Findings

### 1. Original startup-to-first-frame reference (fresh-launch WARP capture p49)

All 13 original shots were base64-decoded and checked: every PNG sha256 matches both its `.sha256` file and `manifest.json` (`sha256_file_matches=true`, `png_sha256_matches_manifest=true`), and every PNG's decoded RGB frame hash matches the capture trace's `frame_decoded_sha16`. Capture identity: exe `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, 151,393,064 B, args `-windowed -ResX=960 -ResY=540 -WinX=0 -WinY=0 -d3d11 -AllowSoftwareRendering -nosplash`, `fresh_userdata=true`, 960x540 client, 216 trace records.

Original timeline (trace `t_ms`, fresh userdata, no save):

| t_ms | Event |
|---:|---|
| 308 | `process_launch` pid 7888 |
| 831 | `window_found` UnrealWindow `"PUKEY GODDESS SHOT TRICK  "`, client 960x540 |
| 2360–33947 | `wait_nonblack`: 10 black polls (mean_luma 0.0) then first non-black poll at **33,932 ms** (mean 6.427, lit_ratio 0.05552); `wait_done` at **33,947 ms** elapsed 30,210 ms — 30.2 s black WARP startup |
| 34415 | first screen match `01_lang_select` (mad 1.121, 426 ms poll) |
| 37248 | shot `001_01_lang_select`: **Language Selection**, 15 languages, Confirm button; decoded mean luma 7.904, lit16 0.06921, nonzero 0.07559, max 231, png `79c7631ac35c…`, frame `875016ea9ad5d607` |
| 37682 / 38090 | hover mouse (400,367); `wait_color` hit rgb [217,0,76] vs target [224,27,97] |
| 40113 | shot `002_lang_select_confirm_hover` |
| 40899 | mouse left click (480,367) Confirm |
| 41775 | match `03_legal_notice` (mad 0.793, 384 ms after click) |
| 43308 | shot `003_legal_notice`: "A Request from Hell's Bar" notice; mean luma 6.308, lit16 0.04094, nonzero 0.04744, max 255, png `136adc8e5700…`, frame `3269dee90e7b727a` |
| 43536 | ENTER key (notice skipped ~1.76 s after it matched) |
| 44999 / 46371 / 47812 | fade polls: mean luma 0.32 → 0.209 → 248.642 (lit 1.0); `wait_change` done 48373 |
| 49700 | shot `004_splash_alliance`: white Alliance Arts logo card; mean luma **249.610**, lit16 **1.0**, nonzero 1.0, max 255, png `48a1394c02c5…`, frame `14a4a2497b4e77c9` |
| 59217 | `wait_change` done after white card ends (mean 110.418, lit 0.93467) |
| 61333 | shot `005_04b_boot_video_card`: red/black stylized "Drunk" card + Skip button bottom-right; mean luma 49.487, lit16 0.66792, nonzero 0.99891, max 237, png `4a0d91beff90…`, frame `f2b514d1167aa1e8` |
| 61857 | mouse left click (878,514) Skip |
| 63886 | match `05_title` (mad 1.399, 1552 ms poll) |
| 66506 | shot `006_05_title`: ornate framed title (logo, New Game focused, Continue disabled, Settings, Quit Game, Ver.1.0.2, side buttons, © Alliance Arts Inc.), mean luma 39.464, lit16 0.88197, nonzero 0.96765, png `599f6f9594f8…`, frame `22b27bf3cdb14d33` |
| 66506–102399 | Settings General/Sound/Language (`007–009`), Title (`010`), Difficulty (`011`), opening quote (`012`), opening cutscene (`013`); 11 inputs total (9 mouse, 2 key: ENTER 43536, SPACE 98124) |
| 102434 | `session_end` status `ok`, shots 13, elapsed 102,262 ms (`process_terminated` rc 1 at 102588) |

Original logo movie frame check (`T_PRERENDER_OP_EN.mp4`, 81 PNG frames extracted at 0.5 s steps with imageio-ffmpeg ffmpeg 9.0.2 to `work/par01_e_agent55/logo_scan/f001..f081.png`, not committed):

- Shot `004_04_splash_alliance` best matches the **opening white card of the EN logo movie**: t=0.0 s MAD 3.861 (mean 249.69), t=1.0 s 4.561, t=0.5 s 5.367, t=1.5 s 9.822; next best t=20.5 s MAD 93.266. So the "Alliance Arts splash" seen at 49.7 s is the white opening segment of the same boot logo movie stream, not a separate asset.
- Shot `005_04b_boot_video_card` best matches in-flight movie frames t=30.5 s MAD 37.429 (mean 37.414), t=35.0 s 37.533, t=3.5 s 39.264, t=12.5 s 39.971, t=31.5 s 41.374 — consistent with the boot logo movie playing live when captured (not pixel-identical because of WARP 960x540 scaling and capture timing uncertainty).
- Original confirmed notice timing stored in port config provenance: WB_Boot `Start_INST` 5.5 s (fade-in 0.5 + hold 4.5 + fade-out 0.5) plus `T_FAM_STANDBY_A_TYPEC_07` 1.0 s clip (`boot_config.logo_media.fam_clip.duration_seconds=1.0`); see `docs/gameplay/boot_state_machine.md`.

### 2. Port host startup outputs (reproduced this session)

| Run | Result | State / timing evidence |
|---|---|---|
| `dg_boot_slice_cli.exe --repo-root work/cand1 --output-dir work/par01_e_agent55/boot_slice --fresh --max-ticks 12000 --verify-golden work/cand1/tests/bootslice/golden/boot_slice_golden.txt` (g06 BootFlow library; same library PS4 `RuntimeEngine` calls) | rc 0, `ok=true reached_title=true final_phase=title` | `entered_states=boot_checks,loading,boot_notice,boot_logo,language_select,title`; `ticks=2482`, `simulated_seconds=41.366667`, `active_language=en`, `trace_hash=f476557f2ade1144`, `assets_loaded=12/12`, `logo_uri=Movie/Logo/T_PRERENDER_OP_EN.mp4`, `logo_played=true`, `save_mode=memory`, `save_writes=2`, golden entries 319. Trace: tick 1 `boot_checks`/loading, tick 3 `boot_notice`, tick 48 `advance|boot_notice|hold_time` → `boot_logo` (play_media EN), tick 2481 `logo_finished elapsed=40.55` → `language_select`, tick 2482 `language_selected en` → `title`. No splash state; language auto-confirmed. |
| `dg_boot_slice_cli.exe … --fresh --memory-save --no-write-outputs --max-ticks 12000` (timed, three runs) | rc 0 | Same summary (`ticks=2482`, trace `f476557f…`); host wall **144.2 ms**, **209.8 ms**, **260.3 ms** → the 41.37 simulated seconds execute as a synchronous CPU loop, not a real-time paced presentation. |
| `dg_runtime.exe --ticks 60 --data-root work/cand1 --width 960 --height 540 --framebuffer … --trace … --golden … --no-telemetry --log-level warn` | rc 0 | `ticks_run=60 final_state=boot_logo`, `boot_trace_hash=caec8c5e85396d0a`, `audio_blocks=60 audio_nonzero_blocks=0`, framebuffer sha256 `3af3c3a5…`, trace sha256 `7814dc7b…`; states tick 1 `loading`, tick 3 `boot_notice`, tick 48 `boot_logo`. Re-run reproduced identical golden/trace hashes. |
| same, `--ticks 2500` | rc 0 | `ticks_run=2500 final_state=language_select`, `boot_trace_hash=c170469fddbd6295`, `confirms=0`, `boot_title_reached=0`, `audio_nonzero_blocks=0`, framebuffer `6296010b…`, trace `ed07c8bf…`; states tick 1 `loading`, 3 `boot_notice`, 48 `boot_logo`, 2481 `language_select`; trace header `backend=software … assets=none save=memory boot_flow=1 skip_boot_flow=0 … video_manifest=none`. |
| same, `--ticks 5 --skip-boot-flow` | rc 0 | `final_state=title`, `boot_trace_hash=cd83aba9915eee77`, `boot_title_reached=1`, `audio_nonzero_blocks=0`, framebuffer `1eb191fa…`, trace `12a761bf…`; tick 1 `loading` → tick 3 `title`; trace header `skip_boot_flow=1 … video_manifest=none`. |
| `dg_boot_harness_cli.exe --repo-root work/cand1 --output-dir … --scenario first_run --fresh` (p75 host-only harness) | rc 0, `result=quit ok=true final_state=title final_screen=title ticks=161 last_tick=160 records=131 trace_sha256=33eaadf0b9d24bf9f07eb7fe8312aecde9e04842ccb6bed2ba76910d79859764` | State sequence `boot_checks(t0) → language_select(t11) → boot_notice(t31) → boot_logo(t61) → title(t91) → settings(t98) → title(t153)`; tool selects `ja`, so logo is `T_PRERENDER_OP_JP` (duration_ticks 2433); snapshots are widget-tree JSON, not pixels: 01 lang 84 nodes, 02 notice 12, 03 logo 4, 04 title 73, 05 settings 143, 06 title 73. `git grep boot_harness -- src/ps4_app` = 0 hits → **not wired into the PS4 entry**. |

Port host software frames (`work/par01_e_agent55/frames/t*/frame.ppm`, `dg_runtime_2500/frame.ppm`, `dg_runtime_title_skip/frame.ppm`, 960x540 P6, re-statted by the script): all have lit16 ratio 0.504–0.509 and nonzero RGB ratio 1.0, mean luma 28.4–36.25 (t0001/t0002 34.373, t0003 32.607, t0010 32.931, t0047 34.635, t0048 28.4, t0060 28.407, dg_runtime_2500 33.005, title_skip 36.252). The renderer is the host schematic debug-card renderer `card_for_state` (`src/runtime/runtime_app.cpp:147`, called at :1143), not the widget renderer.

### 3. Canonical PS4 entry route and ELF (source + binary evidence)

Source facts in `work/cand1` @ `5ad3c14a`:

- `src/ps4_app/ps4_entry.cpp:463`: `engine_config.enable_boot_slice = true;` (unconditional); `skip_splash` is never set in `ps4_entry.cpp`.
- `src/ps4_app/ps4_entry.cpp:486`: `facade.start(ports, …)` runs platform/package/title/interactive setup only — `RuntimeFacade::start` (`runtime_facade.cpp:42–112`) never opens or presents a frame. `ps4_entry.cpp:522` calls `engine.start(&engine_error)`; `ps4_entry.cpp:541` calls `facade.pump(ports, options.max_frames)` afterwards.
- `RuntimeFacade::pump` (`runtime_facade.cpp:114–125`) is the only frame loop: `ports.beginFrame()` at :120 → `stepFrame`; `Ps4RuntimePorts::beginFrame` (`ps4_runtime_ports.cpp:528`), `stepFrame` (:533), and the only `presenter->present(...)` call (:588) all live inside pump.
- `RuntimeEngine::Impl::run_boot_to_title` (`runtime_engine.cpp:648–695`): with `enable_boot_slice` true it builds `BootSliceOptions` (`skip_splash = config.skip_splash` :657, `replay_boot_flow = config.replay_boot_flow` :656, `use_persistence_save = false`, `system_language = …`, **no `select_language`**) and calls `dg::bootslice::run_boot_slice(options)` **synchronously** at :662, then enters `RuntimeFlowState::Title` at :695. `RuntimeEngineConfig` defaults: `bool skip_splash = true;` (`runtime_engine.h:159`), `bool enable_boot_slice = true;` (`:169`).
- `src/bootslice/boot_slice.cpp:2205,2217`: `const int target_index = options.select_language.empty() ? …`; `if (target_index < 0 || ctx.selected_language_index == target_index)` pushes `kConfirm`. Because the PS4 route leaves `select_language` empty, the highlighted default language (`en`) is auto-confirmed at tick 2482; observed in the boot-slice trace `22|2482|language_selected|language_select|en` → `25|2482|enter|title`.
- `src/bootslice/boot_slice.cpp:1341–1350`: `ConvertedBootMediaPlayer::update(dt)` only does `if (dt > 0.0) d.elapsed += dt;` — `play()` validates movie metadata/record/duration, it never decodes or presents video or audio. The boot logo "played=true finished=true duration 40.541667" in the summary is this timer.
- `data/config/boot_config.json`: `show_splash=false`; `timing_seconds = {fade_in_seconds:0.25, hold_seconds:0.75, load_timeout_seconds:10.0, logo_fallback_duration_seconds:40.541667, min_input_seconds:0.5, min_loading_seconds:0.05, splash_seconds:0.1, timeout_seconds:5.0}`.

Code-route conclusion (PS4 GNM capture still console-PENDING): on the canonical PS4 entry, `engine.start()` synchronously completes the whole 2482-tick boot flow — auto-confirming EN, and without showing splash — and enters Title **before** `facade.pump` presents the first GNM frame. Therefore the first *presented* PS4 frame would be the Title UI, and the language selector, notice, splash and boot logo are never shown to the player. This is a direct consequence of the call order above, not an inference about pixels.

Canonical ELF decode state (`work/final_a44/drunken_goddess.elf` sha256 `a1b86d9f…`, disassembled with pyelftools 0.33 + capstone 5.0.7):

| Symbol | Address | Size | Bytes | Disassembly result |
|---|---|---:|---|---|
| `_ZN2dg5video21ps4FfmpegHookCompiledEv` | `0x4b8df0` | 8 | `554889e531c05dc3` | `push rbp; mov rbp,rsp; xor eax,eax; pop rbp; ret` → returns **false** |
| `_ZN2dg5video23ps4OpenH264HookCompiledEv` | `0x4b8e10` | 8 | `554889e531c05dc3` | same → returns **false** |
| `_ZN2dg5video25createPs4FfmpegDecodeHookEv` | `0x4b8e00` | 16 | `554889e54889f848c707000000005dc3` | stores null at `[rdi]`, returns rdi → no hook |
| `_ZN2dg5video27createPs4OpenH264DecodeHookEv` | `0x4b8e20` | 16 | `554889e54889f848c707000000005dc3` | same → no hook |

So the canonical ELF has **neither** software video decode backend compiled in (both compiled-predicates false, both factories null); hardware videodec2 is not enabled in the selection code. The boot logo movie cannot be decoded/presented/audio-played by this ELF on PS4. This corroborates a39's P01-B note and adds the concrete canonical-ELF addresses/bytes.

### 4. Mismatch list (expected original vs actual port)

| ID | Aspect | Original (p49 / original cache) | Port actual (candidate `5ad3c14a` host + PS4 route) | Severity | Root cause / fix location |
|---|---|---|---|---|---|
| P01E-M1 | Boot state order + language choice | Fresh launch: `language_select` is the first visible screen and waits for user Confirm (click at 40,899 ms); then legal notice; then white Alliance splash; then logo video card; then Title | PS4/g06 order `boot_checks → loading → boot_notice → boot_logo → language_select(auto-confirm en) → title`; splash absent (`show_splash=false`, `skip_splash=true`); language select never waits for input on PS4 route. p75 harness order is closer (`language_select → notice → logo → title`) but is host-only, lacks splash, uses scripted ja | Critical | `runtime_engine.cpp:648–664`, `runtime_engine.h:159`, `boot_slice.cpp:2217`; `src/boot_harness` unused by `src/ps4_app` |
| P01E-M2 | Startup-to-first-frame timing / what is presented first | First non-black frame 33.947 s after launch; Language Select matched 34.415 s; title matched 63.886 s and title screenshot 66.506 s (WARP; 30.2 s black wait) | PS4 `engine.start()` runs 2482 ticks (41.3667 simulated s) synchronously in start before pump (host wall 144.2–260.3 ms), auto-confirms en and enters Title; first presented frame would be Title. Host `dg_runtime` starts rendering at tick 1 (`loading` card) and stops at `language_select` at tick 2481 (41.35 s simulated) with `confirms=0` (`--skip-boot-flow`: tick 3 `title`) | Critical | synchronous `run_boot_slice` in `RuntimeEngine::start`; no real-time pacing or interactive boot presentation before first frame |
| P01E-M3 | Alliance Arts white splash | Shot 004 at 49.700 s: mean luma 249.610, lit16 1.0, matches EN logo movie opening white card t=0–1.5 s (MAD 3.861–9.822) | No splash state in boot-slice `entered_states`; `show_splash=false`, `skip_splash=true`; no equivalent frame in `dg_runtime` (tick 1 is loading card, MAD 215.264 vs orig 004) | High | splash not modelled as rendered state; flag/config defaults; the white card lives in the logo movie opening, which is never decoded |
| P01E-M4 | Legal notice timing/advance | Notice matches 384 ms after Confirm at 41.775 s; ENTER skip at 43.536 s; confirmed WB_Boot `Start_INST` 5.5 s (0.5/4.5/0.5) + Fam clip 1.0 s | `hold_seconds=0.75`, `fade_in_seconds=0.25`, `min_input_seconds=0.5`, `timeout_seconds=5.0`; g06/boot-slice enters notice tick 3 and auto-advances at tick 48 (45 ticks = 0.75 s) to logo; harness skips notice at tick 61 via scripted Enter after 30-tick min | High | synthetic `timing_seconds` in `data/config/boot_config.json` + notice gate (`boot_sequence.cpp:935–953`) |
| P01E-M5 | Boot logo movie video + audio | Shot 005: red/black "Drunk" card + Skip button; EN movie 1920x1080 H.264 High@L4.2, 24 fps, 973 frames, 40.541667 s, AAC-LC 48 kHz stereo, 83,715,183 B; user clicked Skip at 61.857 s | `ConvertedBootMediaPlayer::update` only advances simulated `elapsed`; boot-slice `logo_played=true` is a timer; `dg_runtime` `video_manifest=none`, `audio_nonzero_blocks=0` in all runs (60/2500/5 ticks; audio_blocks 60/2500); canonical ELF FFmpeg+OpenH264 hooks both return false/null | Critical | PS4 decode backend not compiled (`DG_VIDEO_ENABLE_OPENH264=OFF`, no FFmpeg) + boot path never calls video decode/presenter/audio; also movies are uniform720 transcodes (original logos 1080p) |
| P01E-M6 | First-frame pixels / rendering | Original shots at 960x540: lang 7.904 mean luma, notice 6.308, splash 249.610, logo card 49.487, title 39.464; lit16 0.069–0.882 (splash 1.0) | Port host software frames are schematic debug cards (`card_for_state`): mean luma 28.4–36.25, lit16 0.504–0.509, nonzero RGB 1.0; RGB different from every original counterpart: MAD luma 38.465 (lang), 37.858 (notice), 47.528 (logo), 36.999 (title), 215.264 (splash vs loading); changed_rgb_ratio 1.0/1.0/1.0/1.0/0.99968; mad_rgb3 38.672/39.43/67.708/39.752/216.328 | High (host evidence; PS4 pixels console-PENDING) | host `dg_runtime` is a debug card stub, not the real widget/GNM renderer; real-UI host demo blocked by missing `C:/dgps4-cache/bundle/ui.dgpack`; PS4 GNM output cannot be captured here |
| P01E-M7 | Loading/black startup timing | 30.2 s black WARP wait before first non-black; notice/logo/Title transitions gated by real rendering and user input | `min_loading_seconds=0.05` (loading lasts ticks 1–2, 0.033–0.05 s), tick 3 notice; boot slice runs 41.37 simulated s in ~0.14–0.26 s CPU; dg_runtime `loading` card is visible from tick 1 | Medium (WARP part is environment-specific; real PS4 timing unmeasured) | synthetic timing model; needs real console timing capture vs original reference |

Additional observations (not separate mismatches): original manifest `run_result.records=217` vs trace file 216 records and `session_end.records=214` — the trace hashes/records in `trace.jsonl` are intact; noted for capture-integrity honesty. Original trace stats use `sample_step=2` subsampling, so trace poll numbers (e.g. 001 mean 8.185) differ slightly from decoded full-frame stats quoted above (7.904); all report numbers for shot stats are full-frame decoded stats from the delivered script.

## Changes

Added on branch `agent-55/help-par01` (no game originals/binaries/frames/media committed; temp run outputs stay under `work/par01_e_agent55` and `work/cand1/analysis/rev/captures/p49/boot_title`):

- `tools/parity/p01e_agent55_first_frame_compare.py` — 30,621 B, sha256 `bea6e6c9df17c6d42239b17dd388b8a2361e3b2ce21c586b91684d653757e3b2`; stdlib-only (self-contained PNG/PPM decoders, hashes, luma/RGB diff stats, timeline extraction, boot_slice/dg_runtime/harness parsers, optional movie-frame match). No dependency on candidate `dgimage.py`.
- `analysis/parity/p01e_agent55_boot_first_frame.json` — 144,826 B, sha256 `65b72588c7cc837d701db2a78620a0d77563703eb75d8389ba93d50bd8acff6f`; generated deterministic derived evidence (all input paths/hashes, 13 original shot entries, timeline, port run outputs, 9 port frames, 5 diff pairs, 81 movie-frame scores, harness snapshots, ELF/movie hashes).
- `reports/helpers/par01-agent-55.md` — this report.

No main/other-agent files were modified. The tracked stale manifest `analysis/video/prepared_movies_manifest.json` (`1df0c144`) is intentionally untouched (owner/P01-C fix).

## Verification

All commands below were run on this RDP (agent-55, `C:\dgps4-a55`) in this session unless explicitly marked "previous season"; exact command lines and outputs:

1. Regenerate the evidence JSON (stdlib script) from the original p49 capture and port host outputs:
   ```
   cd C:\dgps4-a55\repo
   python tools\parity\p01e_agent55_first_frame_compare.py --repo C:\dgps4-a55\work\cand1 ^
     --capture C:\dgps4-a55\work\cand1\analysis\rev\captures\p49\boot_title ^
     --port-dir C:\dgps4-a55\work\par01_e_agent55 ^
     --movie-frames-dir C:\dgps4-a55\work\par01_e_agent55\logo_scan ^
     --build-bin C:\dgps4-a55\work\build-cand1\bin ^
     --elf C:\dgps4-a55\work\final_a44\drunken_goddess.elf ^
     --orig-movie C:\dgps4-a55\work\orig_video\Logo\T_PRERENDER_OP_EN.mp4 ^
     --out analysis\parity\p01e_agent55_boot_first_frame.json
   ```
   Output: `wrote analysis\parity\p01e_agent55_boot_first_frame.json 144826 bytes`. JSON self-check: 13/13 shots `sha256_file_matches=true` and `png_sha256_matches_manifest=true`; trace/manifest/scenario hashes match manifest; 216 trace records; `first_nonblack t_ms=33947 mean_luma=6.427`; 9 state matches; 11 inputs; 5 diff pairs; 81 movie frames; 9 port frames; 5 host runs parsed.

2. Positive boot-slice + timed synchronous run (current session):
   ```
   work\build-cand1\bin\dg_boot_slice_cli.exe --repo-root C:\dgps4-a55\work\cand1 --output-dir C:\dgps4-a55\work\par01_e_agent55\boot_slice_timed --fresh --memory-save --no-write-outputs --max-ticks 12000
   ```
   Output: `ok=true | reached_title=true | final_phase=title | entered_states=boot_checks,loading,boot_notice,boot_logo,language_select,title | ticks=2482 | trace_lines=35 | trace_hash=f476557f2ade1144 | assets_loaded=12/12 | active_language=en | ui_language=en | logo_uri=Movie/Logo/T_PRERENDER_OP_EN.mp4 | logo_played=true | save_mode=memory | save_recovered=false | save_writes=2`; rc 0. Timed runs: host wall 260.3 ms, 209.8 ms (fresh shell timing) and 144.2 ms (previous season) for the same 41.3667-simulated-second run. Existing full-output run under `work\par01_e_agent55\boot_slice`: summary sha256 `f76a703d…`, `trace.txt` `1e64558c…`, `golden.txt` `1f09f574…`, `golden_entry_count=319`.

3. `dg_runtime` re-runs (current session, `work\par01_e_agent55\rerun_dg_runtime_60` and `rerun_dg_runtime_2500`):
   ```
   work\build-cand1\bin\dg_runtime.exe --ticks 60 --data-root C:\dgps4-a55\work\cand1 --width 960 --height 540 --framebuffer ...\frame.ppm --trace ...\trace.txt --golden ...\golden.txt --no-telemetry --log-level warn
   ```
   Output 60 ticks: `ticks_run=60 final_state=boot_logo final_stack=boot_logo boot_error=None boot_trace_hash=caec8c5e85396d0a audio_blocks=60 audio_nonzero_blocks=0 framebuffer_sha256=3af3c3a58202f3f2160119a4f17039b371aefb3242049da3b6199e0278cb8318 trace_sha256=7814dc7b280811162f071dbd54bb7d5bbb658ac1a10c082eef2661924a8f5b17`; output 2500 ticks: `final_state=language_select boot_trace_hash=c170469fddbd6295 audio_blocks=2500 audio_nonzero_blocks=0 framebuffer_sha256=6296010b4ee9b86edba24c15780538d1198b019b9da86c0d66a3f068e128e8f4 trace_sha256=ed07c8bf29e8eb0e89b005cc0a018bd870b31a1dbc7c7522af4149072474d7ed`. Both match the hashes recorded in the evidence JSON.

4. p75 harness re-run (current session):
   ```
   work\build-cand1\bin\dg_boot_harness_cli.exe --repo-root C:\dgps4-a55\work\cand1 --output-dir work\par01_e_agent55\rerun_harness --scenario first_run --fresh
   ```
   Output: `scenario=first_run result=quit ok=true final_state=title final_screen=title ticks=161 last_tick=160 records=131 trace_sha256=33eaadf0b9d24bf9f07eb7fe8312aecde9e04842ccb6bed2ba76910d79859764 snapshot=01_language_select screen=boot tick=11 nodes=84 sha256=7d217734607e6ecdb5e4d04a2a77959db1b94ce075bbf408f878ed7c6ddb1e71 snapshot=02_boot_notice screen=boot tick=31 nodes=12 sha256=4581e5f67ea783f260a428ec4e7512b95d0fa77b220c9189421717a02a5c080a snapshot=03_boot_logo screen=video tick=61 nodes=4 …` rc 0.

5. Canonical ELF decode-hook disassembly (pyelftools 0.33 + capstone 5.0.7):
   ```
   C:\hostedtoolcache\windows\Python\3.12.10\x64\python.exe -c "<pyelftools/capstone script reading work/final_a44/drunken_goddess.elf>"
   ```
   Output: ELF 8,561,560 B `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`; `_ZN2dg5video21ps4FfmpegHookCompiledEv 0x4b8df0 size 8 bytes 554889e531c05dc3` (`xor eax,eax; ret`); `_ZN2dg5video23ps4OpenH264HookCompiledEv 0x4b8e10 size 8 bytes 554889e531c05dc3`; both factories `0x4b8e00`/`0x4b8e20` size 16 bytes `554889e54889f848c707000000005dc3` (write null, return).

6. Candidate unit tests re-run (all rc 0): `dg_ps4_runtime_engine_tests.exe` → `PASS`; `dg_ps4_runtime_entry_flow_tests.exe` → `PASS`; `dg_boot_slice_tests.exe` → `12 test(s) run, 0 failed`; `dg_boot_harness_tests.exe` → `7 test(s) run, 0 failed`; `dg_boot_sequence_tests.exe` → `47/47 tests passed, 0 failed checks`.

7. Real-UI host demo blocker re-checked:
   ```
   work\build-cand1\bin\dg_ui_real_flow_demo.exe --scenario boot
   ```
   Output: rc 1, `texture library open failed: cannot open C:/dgps4-cache/bundle/ui.dgpack (cannot open pack file: C:/dgps4-cache/bundle/ui.dgpack) or C:/dgps4-cache/bundle/packs/ui.dgpack`. 28 scenarios are listed including `boot`, `language_select`, `title_default`; 47 font atlas pages exist at `work\uroot_partial_a44\analysis\fonts\atlas`, but no converted `ui.dgpack` bundle is staged at `C:/dgps4-cache/bundle`.

8. Source-line citations re-checked directly from `work/cand1` @ `5ad3c14a`: `ps4_entry.cpp:463/486/522/541`, `runtime_facade.cpp:42/114/120`, `ps4_runtime_ports.cpp:494/528/533/588`, `runtime_engine.h:159/169`, `runtime_engine.cpp:648/656/657/662/695`, `boot_slice.cpp:1341/1350/2205/2217`, `runtime_app.cpp:147/1143`, `boot_sequence.cpp:952-956`; `git grep boot_harness -- src/ps4_app` returned no hits. Additionally, sha256 of the 11 cited files (`ps4_entry.cpp`, `runtime_engine.cpp`, `runtime_engine.h`, `runtime_facade.cpp`, `ps4_runtime_ports.cpp`, `boot_slice.cpp`, `boot_sequence.cpp`, `runtime_app.cpp`, `ps4_decode_hook.cpp`, `boot_harness.cpp`, `data/config/boot_config.json`) matched `git show 5ad3c14af19980e608cbaf7f840f82773c52d967:<path>` 11/11 in the local `repo` object DB; against the local `repo` HEAD `eb38eb2d671d5b76367386ca4295f88bed61cb78` (origin/main base) 4 differ (`ps4_entry.cpp`, `ps4_runtime_ports.cpp`, `runtime_app.cpp`, `ps4_decode_hook.cpp`) and 3 are absent (`runtime_engine.cpp/.h`, `boot_harness.cpp`) — so this evidence is pinned to the shipped-ELF source commit, not main tip.

**PS4 console/GNM status: BLOCKED / console-PENDING.** No PS4 hardware is attached to this RDP and no real `ui.dgpack` render is possible here, so neither the first presented GNM frame nor PS4 boot timing/audio could be captured. The MISMATCH verdict is supported by the original p49 capture, host boot-slice/dg_runtime/harness runs, canonical source call order and canonical ELF bytes.

## Handoff / Next steps

Priority fixes for the owner/integrator (candidate `5ad3c14a` source, canonical ELF `a1b86d9f`):

1. **Present the boot flow interactively on PS4 instead of running `boot_slice` synchronously in `start()`.** In `RuntimeEngine::Impl::run_boot_to_title` (`src/ps4_app/runtime_engine.cpp:648–664`), `enable_boot_slice` runs the whole 2482-tick g06 BootFlow inside `engine.start()` before `facade.pump` presents any GNM frame, and `boot_slice.cpp:2217` auto-confirms the default language when `select_language` is empty. Make the PS4 route drive `BootFlow` in the frame loop so LanguageSelect is presented and waits for Confirm; restrict auto-confirm to golden/CLI runs (`dg_boot_slice_cli` with explicit `--select-language`/test flag); set `RuntimeEngineConfig::skip_splash=false` (`runtime_engine.h:159`) and model the white Alliance splash (or decode the logo movie from its t=0 white card); gate Title on real completion.
2. **Replace synthetic boot timings.** `data/config/boot_config.json` `hold_seconds=0.75`, `min_loading_seconds=0.05`, `splash_seconds=0.1` do not match the confirmed original WB_Boot `Start_INST` 5.5 s (0.5/4.5/0.5) + `T_FAM_STANDBY_A_TYPEC_07` 1.0 s clip, nor the original capture (Language Select at 34.415 s, notice 384 ms after Confirm, Title 63.886 s). Re-derive/confirm timings from the original exe/cooked data and re-run the original-vs-port timeline diff (p49 trace: state matches, luma changes, inputs).
3. **Compile and wire a real PS4 video/audio backend for the boot logo movie.** Canonical ELF `a1b86d9f` has `ps4FfmpegHookCompiled()` @`0x4b8df0` and `ps4OpenH264HookCompiled()` @`0x4b8e10` returning false (`31 c0`) and both factories returning null; `ConvertedBootMediaPlayer::update` only advances a timer; `dg_runtime` runs show `video_manifest=none`, `audio_nonzero_blocks=0`. Rebuild with `DG_VIDEO_ENABLE_OPENH264=ON` (or FFmpeg) and link the video presenter + audio clock into the boot logo step; verify the rebuilt ELF predicates return true, the boot logo actually decodes/presents 973 frames with AAC audio, and Skip input works. Note the uniform720 movie transcode vs original 1080p logos (`T_PRERENDER_OP_{EN,JP,SC}`) must be resolved for faithful boot video (overlaps P01-B/P01-C).
4. **Unblock host real-UI pixel parity.** Stage the converted `ui.dgpack` + pack directory at `C:/dgps4-cache/bundle` (from canonical `bundle_v2`, manifest `e74af7a2…`) with the 47 font atlas pages, then run `dg_ui_real_flow_demo.exe` scenarios `language_select`, `boot`, `title_default` at 960x540 and diff against the p49 original shots (`001_lang_select`, `003_legal_notice`, `004_splash_alliance`, `005_04b_boot_video_card`, `006_05_title`). Until then `dg_runtime` software frames are only debug cards and are not parity evidence.
5. **Console closure remains a separate gate.** Capture on PS4 hardware: first non-black frame time, first presented GNM frame (expected Title if current synchronous route is kept), each boot state/timing, boot logo video/audio and Skip behavior; compare with the p49 reference numbers in this report. Do not mark P01-E console PASS without hardware evidence.
6. **Owner consolidation.** Merge this P01-E helper report with agent-50's host trace report; the independent original-side numbers, canonical ELF decode-hook proof and PS4 call-order evidence agree. Owner still needs to fix the tracked stale manifest `1df0c144` → shipped `370f53cf`. If the candidate head advances beyond `work/cand1` @ `5ad3c14a`, rerun `tools/parity/p01e_agent55_first_frame_compare.py` with the new checkout/build outputs and refresh `analysis/parity/p01e_agent55_boot_first_frame.json`; otherwise this evidence is pinned to `5ad3c14a` + ELF `a1b86d9f`.
