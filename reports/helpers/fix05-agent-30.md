# fix05 — agent-30 helper: boot-logo movie parity + integrated boot presentation/audio path review

## Summary

Base reviewed: `origin/agent-55/help-fix05` @ `4272de7d` (owner
`origin/agent-44/fix05` @ `58eb89f8`, clean worktree `C:\dgps4-a30\work\wt_fix05`).
Delivery branch: `agent-30/help-fix05`.

Slice (announced in `#fix05`): ORIGINAL-GAME BOOT-LOGO/MOVIE PARITY + review of
the merged boot-logo presentation/audio path (a33/a43/a55), compared against the
original UE 5.8 shipping movie assets and the final-package payload. Owner a44,
a55/a59 integration, a48 A/V parity, a19 Notice clip parity and a2 Orbis closure
remain separate slices; findings that touch them are flagged for coordination.

Result: the logo playback chain itself is wired end to end on the host (localized
key selection -> preload -> decode -> unified presenter -> GNM flip -> stop on
ended, 40.54 s / 973 frames), and the shipped 720p logo files are genuine
re-encodes of the original content (SSIM 0.984, audio correlation 0.995).
However, the review found **8 concrete issues** (all in
`reports/evidence/fix05/agent30/source_review_findings.json`, with exact
file:line quotes and line-verified media evidence in
`reports/evidence/fix05/agent30/boot_logo_media_parity.json`):

1. **A30-F1 (CONFIRMED, high):** the final PKG `c1d9a22a…` ships 1280x720
   High@L4.0 ~3.9 Mbps / AAC 126 kb/s re-encoded logos (`bundle-uniform720-v2`
   `movie_68/69/70.mp4`, hashes `6badd1ba…`/`a72717ad…`/`bf404489…`, manifest
   `370f53cf…`) instead of the original 1920x1080 High@L4.2 ~10–16 Mbps /
   AAC 317 kb/s logos that the committed action-policy manifest
   (`1df0c144…`, action `copy`) and the **packaged**
   `data/config/boot_config.json` (`79292385…`) both specify.
2. **A30-F2 (CONFIRMED, medium-high):** a55's "real original logo" host tests
   copy the 1080p original to `app0/movies/movie_68.mp4`, use the action-policy
   manifest `1df0c144…`, and never set `movieAudioEnabled=true`; they do not
   exercise the shipped 720p payload/manifest (`370f53cf…`) nor the production
   `Ps4AudioOutClock` grain path (their comment about unwired `submitGrain` is
   stale).
3. **A30-F3 (CONFIRMED source/config, high):** the Notice phase auto-advances
   after the synthetic `timing.hold_seconds=0.75` and ignores the confirmed
   `notice_timeline` (5.5 s = fade_in 0.5 + hold 4.5 + fade_out 0.5, Fam clip
   `T_FAM_STANDBY_A_TYPEC_07` 1.0 s, widgets); no frame is presented during
   Notice and the Fam clip is never played in `src`. Boot-logo start is ~0.75 s
   instead of ~5.5 s (a19 owns full Notice parity).
4. **A30-F4 (CONFIRMED source; console PENDING):** the synchronous boot slice
   runs inside `engine.start()` before `facade.pump()`, auto-confirms the first
   LanguageSelect tick (`select_language` never set), defaults language to
   `en` (CLI `--language` only, no PS4 system-language query), never presents
   Notice/LanguageSelect/Loading/Title or Skip input during boot, and its GNM
   flips are VSYNC-paced inside the boot loop (~2482 ticks ≈ 41.4 s).
5. **A30-F5 (CONFIRMED latent):** `LogoState::update` has no elapsed/fallback
   timeout; a stuck-but-`Ok` backend runs to `max_ticks=12000` (200 s) and fails.
6. **A30-F6 (CONFIRMED latent):** `VideoServiceBootLogoBackend::start` ignores
   `PlaybackOptions` (loopCount=0) on the production `preload_` path; latent
   only because the default is also 0.
7. **A30-F7 (HYPOTHESIS, console PENDING):** `Ps4AudioOutClock::submitGrain`
   advances media time at submit time with no device-latency compensation
   (AudioOut default 1024-frame blocks ≈ 21.3 ms), so audio-mastered logo pacing
   may lead audible audio.
8. **A30-F8 (CONFIRMED base/build-script; high for console):** on the PS4
   presenter path `movieAudioEnabled=true` by default and any audio-bearing logo
   preload fail-closes if `DG_VIDEO_ENABLE_AAC` is absent (stub error), yet the
   a55 base `build-ps4-runtime.sh` / `build-ps4-full-package.sh` /
   `.github/workflows/build-ps4.yml` have zero AAC/FDK references. a50's fix
   exists on `agent-50/help-fix05` @ `9bf32356`; a53's OpenH264 closure is
   `6608c5b2`; neither is in a55's base or `origin/main`. The shipped ELF
   `a1b86d9f…` predates both (agent-27 audit: no OpenH264 entrypoint, null hook).
   Integrating a50+a53 and rebuilding the Orbis ELF is a hard prerequisite for
   boot-logo playback on console.

No production source/build changes were made by this helper slice (findings are
cross-cutting and owned by other branches); the deliverables are the evidence,
this review report, and the reproducible evidence generator.

## Findings

### A30-F1 — Shipped PKG payload uses 720p re-encoded logos, not original 1080p copies

Status: **CONFIRMED** (artifact hashes recomputed on disk + own FFmpeg 9.1 probes
+ repo manifests).

Original assets (extracted to `C:\dgps4-cache\analysis\video\…\Movie\Logo\`,
all 85 extracted movies verified against committed
`analysis/video/extracted_manifest.json` `5a3c8e2b…` 401,626 B):

| File | Bytes | SHA-256 | FFmpeg probe |
|---|---|---|---|
| `T_PRERENDER_OP_EN.mp4` | 83,715,183 | `3fa300817f7a11313616ba2a15ac6532c5d9fb3531c2098c23875c90f2882423` | 1920x1080 H.264 High@L4.2 24 fps 973 fr, 16,196 kb/s video, AAC-LC 48 kHz stereo 317 kb/s, 40.54 s |
| `T_PRERENDER_OP_JP.mp4` | 83,685,215 | `d71372d4e483d77fd1582645b803f3b211ab374acb88a4b33c1e3f9bb267ca57` | 1920x1080 High 16,190 kb/s video, AAC 317 kb/s, 40.54 s |
| `T_PRERENDER_OP_SC.mp4` | 53,918,832 | `a9d4badb1d4dcdb2698e224b5076de2b89723ca939bb36353a4e62d1b98f8d0a` | 1920x1080 High 10,317 kb/s video, AAC 317 kb/s, 40.54 s |

Committed action-policy manifest `analysis/video/prepared_movies_manifest.json`
(165,744 B, sha `1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab`,
policy `"action"`, summary: 18 copy / 1 remux / 66 transcode, output 1920x1080
x18, 1280x720 x66, 1320x600 x1, output_bytes 376,766,973): logos 68/69/70 are
`action: "copy"`, `e04_reasons: []` (original 1080p High@L4.2 is considered
PS4-compatible); only the 2560x1440 Fam clip `T_FAM_STANDBY_A_TYPEC_07` (index
60) is transcoded to 1280x720 (84,073 B `559eeef4…`).

Shipped payload (`bundle-uniform720-v2`, manifest build_id `game-bundle-v2`,
2681 entries; downloaded and verified 88/88 files, 119,541,275 B on this RDP):

| Bundle entry | Bytes | SHA-256 | Meta / FFmpeg probe |
|---|---|---|---|
| `video/movie_68.mp4` | 20,567,661 | `6badd1bab26d38f4eab30940a8072e08a762934caefb61b3c0c20e00cfbfce05` | 1280x720 High 3,927 kb/s, 24 fps 12288 tbn, AAC 126 kb/s, 40.54 s, 973 fr |
| `video/movie_69.mp4` | 20,693,764 | `a72717add20866128a0219047f292f5e34e5db8504f56dc6d4716647060aa974` | 1280x720 High 3,952 kb/s, AAC 126 kb/s, 40.54 s |
| `video/movie_70.mp4` | 20,171,956 | `bf4044890a1fde39b86eb8e1f38105e112997eb3736e4539171bbbe66e0b600a` | 1280x720 High 3,849 kb/s, AAC 126 kb/s, 40.54 s |
| `video/movie_60.mp4` (Fam clip) | 84,073 | `559eeef4c83c522a056c20b9fdbb8903ec073406e3c38515ba5e2598cf030100` | 1280x720, 1.0 s, 24 fps (matches action manifest output) |

Uniform720 evidence in repo
`reports/evidence/p93/agent12/uniform720_manifest_regeneration.json`
(`0005fc30…` 4,596 B): output manifest 292,017 B sha
`370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`, schema
`dgps4.prepared-movies.v1`, policy `uniform720`, `all_85_outputs_match_bundle_v2_sha256_and_bytes:
true`, 85/85 transcodes 1280x720 High@L4.0, output_bytes 118,386,369.

Final package evidence (`reports/evidence/p93/release_metadata/package-report.json`,
`reports/evidence/p93/final_delivery.json`): PKG `c1d9a22a…` 2,784,952,320 B,
source commit `5ad3c14a`, ELF `a1b86d9f…`, manifest sha `370f53cf…` staged at
`analysis/video/prepared_movies_manifest.json`,
`assets/prepared_movies_manifest.json`, `movies/prepared_movies_manifest.json`;
`movies/movie_68..70.mp4` and `assets/video/movie_68..70.mp4` equal the
`bundle-uniform720-v2` 720p hashes above; packaged
`data/config/boot_config.json` 43,321 B sha
`79292385cd714a6988385a7e52bc5a276411196f9e15824049511c2e985750c2` is identical
to the source tree file, whose `logo_media.movies` lists the original 1080p
hashes/sizes and whose `engine_media_notes.ps4_recommendation` says
"Keep/remux 1080p H.264 High@L4.2 + AAC-LC 48 kHz stereo faststart; downscale
2560x1440 Fam clip to 1920x1080 for conservative hardware decode."

Own FFmpeg probes (FFmpeg 9.1-essentials; full log
`reports/evidence/fix05/agent30/ffmpeg_probe_originals_vs_bundle.txt`): all six
original+bundle logo files fully decode 973 frames / 40.54 s with 0 error lines
and are faststart (`moov` before `mdat`: originals moov@24 mdat@26053; bundle
moov@32 mdat@22055/22059/22059).

PCM comparison (decode `-map 0:a:0 -f s16le -acodec pcm_s16le`; files
`orig_en/jp/sc.pcm` and `bun68/69/70.pcm`, 7,784,000 B = 3,892,000 samples =
1,946,000 stereo frames each): all three original logos decode to identical PCM
sha `4a828b2f4f8034d4a7f066fc4a06b070ac07adfa489f28a047ee54728e4921dc`; all three
bundle logos decode to identical PCM sha
`47bc16ebf0511e97142ab8a88466c56d91244e847799e3f763ac81e30a86b815`. Compare
original vs bundle: 84,589 / 3,892,000 exact samples (2.173%), max abs diff
15,879 (s16), RMS signal 13,461.96, RMS error 1,325.72, SNR **20.13 dB**,
correlation **0.99514**. So the shipped logo audio is a lossy re-encode at
126 kb/s of the same track, not a copy/remux.

Video quality (own run, raw in
`reports/evidence/fix05/agent30/ffmpeg_ssim_psnr.txt`; original EN scaled to
1280x720 bilinear vs `bundle/movie_68.mp4`): SSIM Y 0.983660, U 0.984552,
V 0.985331, **All 0.984087** (17.982567 dB); PSNR y 40.397824, u 46.733097,
v 43.806223, **average 41.468783 dB, min 34.758368 dB**, max inf, 973 frames
(ffmpeg warns of container timebase 1/24000 vs 1/12288). This proves the bundle
is real content, genuinely transcoded — not a fake/placeholder — but it is not
the original 1080p asset that both the action manifest and the packaged
`boot_config.json` call for.

Budget note: restoring the three 1080p copies adds
(83,715,183+83,685,215+53,918,832) − (20,567,661+20,693,764+20,171,956) =
**159,885,849 B**, while package-report bundle headroom is 121,164,769 B
(bundle_total 2,563,189,791 / budget 2,684,354,560) — over by 38,721,080 B.
A decision/repack is required either way (restore 1080p and repack/re-budget, or
formally adopt uniform720 for logos and update the action manifest/boot_config
recommendation + release evidence). The release metadata (final PKG built before
fix05) cannot be claimed "original logos" as-is.

### A30-F2 — a55 real-logo tests bypass the shipped payload and PS4 audio path

Status: **CONFIRMED** (test source + a55 repo logs/summary).

- `tests/ps4_app/test_boot_logo_presentation_review.cpp` L456–471:
  `findRealLogoPath()` resolves the original 1080p logo (default
  `C:/dgps4-cache/.../T_PRERENDER_OP_EN.mp4`) and copies it over
  `app0/movies/movie_68.mp4`; the shipped `bundle-uniform720-v2/movie_68.mp4` is
  never opened.
- Same test L477–495 builds a standalone `makePs4VideoServiceConfig` service
  without `service_cfg.movieAudioEnabled = true` and loads the action-policy
  manifest `analysis/video/prepared_movies_manifest.json` (`1df0c144…`), not the
  shipped uniform720 manifest (`370f53cf…`). Its comment at L482–485 ("current
  runtime where Ps4AudioOutClock has no submitGrain() until audio is wired and
  VideoPlayer stalls out to wall time") is stale: production
  `ps4_runtime_ports.cpp` L483 sets `video_config.movieAudioEnabled =
  impl_->config.enable_audio` (default true, `runtime_engine.h` L198) and
  L497–503 registers `&video->movieAudio()` with the AudioOut callback (L134–162)
  that calls `mixMovieAudio` → `MovieAudioGrainFeeder` → `Ps4AudioOutClock`.
- `tests/ps4_app/test_boot_logo_video.cpp` L626–641 also copies the 1080p
  original and sets `cfg.audioSync = AudioSyncMode::None` (video decode/present
  only).
- a55 repo summary `reports/evidence/fix05/agent55/verification_summary.json`
  records host build MinGW GCC 15.2.0 / Ninja / cmake 4.5.0 with
  `-DDG_VIDEO_ENABLE_OPENH264=ON -DDG_VIDEO_ENABLE_AAC=ON
  -DDG_VIDEO_ENABLE_FFMPEG=OFF`, `dg_runtime_tests` manifest sha `1df0c144…`,
  and `prepared_pack_files.movie_68.mp4` = 20,567,661 B `6badd1ba…` (the shipped
  720p file), while its real-logo logs (`dg_ps4_boot_logo_present_tests.log`,
  `dg_ps4_boot_logo_video_tests.log`, agent-55 RDP evidence copied in repo, not
  re-executed here) report `video=1920x1080 frames=973`,
  `boot_ticks=2482 uploads=962 presents=2433 movie_draws=2433 movie_skips=0
  service_dropped=11 service_last_frame=972 wall_updates=2402 audio_updates=31
  fallback_updates=0 ends=1 elapsed_ms=36403`, and video-only
  `presented=973 uploads=973 ends=1 elapsed_ms=35225`. These prove boot-slice +
  presenter on the 1080p original via wall-clock fallback; they do not cover the
  shipped 720p payload or the production audio-mastered clock path.

Recommendation: add a host test staging the bundle-v2 `movie_68/69/70.mp4` +
uniform720 manifest into `app0`, and a test enabling `movieAudioEnabled=true`
with a simulated 256-frame grain feeder/`Ps4AudioOutClock` harness; fix the
stale comment.

### A30-F3 — Notice phase ignores confirmed 5.5 s timeline and never plays the Fam clip

Status: **CONFIRMED** (source + packaged config); console-rendered appearance
PENDING (no hardware run).

Packaged `data/config/boot_config.json` (`79292385…`): `notice_auto_advance:
true`, `timing_seconds.hold_seconds: 0.75`,
`logo_fallback_duration_seconds: 40.541667`, and a confirmed `notice_timeline`:
`total_seconds: 5.5`, fade_in 0.5 / hold 4.5 / fade_out 0.5, `display_rate:
"20/1"`, `ticks_per_second: 60000`, `playback_range_end_exclusive_ticks:
330001`, `fam_clip: "T_FAM_STANDBY_A_TYPEC_07"`, `fam_clip_seconds: 1.0`,
`source: "WB_Boot Start_INST export 41"`, widgets `AA_logo` (material
`MP_Logo_Video_Mat`), `Attention`, `Fam` (`MI_Boot_Fam_ChromaKey`),
`SkipButton` (`WB_Common_SkipButton_C`).

- `boot_slice.cpp` L546–580 parses/validates `notice_timeline` into
  `cfg.confirmed_notice_timeline` (`boot_sequence.h` L168). Grep across `src`
  here: `confirmed_notice_timeline` appears only in `boot_slice.cpp:580` and
  `boot_sequence.h:168`; `fam_clip` only as a parsed numeric field
  (`boot_slice.cpp:553,566`, `boot_sequence.h:106`); `T_FAM_STANDBY` has 0 hits
  in `src`; the parsed timeline is never read by `NoticeState` or any other
  state.
- `NoticeState::update` (`boot_sequence.cpp` L948–959) advances to Logo once
  `phase_elapsed >= (notice_auto_advance ? timing.hold_seconds :
  timing.timeout_seconds)` = **0.75 s**. It never requests the Fam clip, never
  renders Notice widgets, and no presentation call exists in NoticeState.
- During the synchronous boot slice the only frame presentation is the logo
  backend inside `LogoState` (`VideoServiceBootLogoBackend::update` →
  `tickBootVideo`). Therefore zero Notice frames are flipped and the logo starts
  ~0.75 s (+ Checks/LanguageSelect ticks) after boot instead of ~5.5 s.
- Fam clip asset is present in both manifests (`movie_60.mp4` 84,073 B
  `559eeef4…`, 1280x720 1.0 s; original 2560x1440 Main@L5.0 445,146 B
  `b57ec5a2…`) but never preloaded/played in `src`.

Impact: boot duration is ~4.75 s shorter than the original WB_Boot notice flow
and the Notice/Fam-clip content is entirely absent. a19 owns full Notice clip
parity; boot-logo timing baselines must be updated when Notice is wired.

### A30-F4 — Synchronous boot slice auto-confirms LanguageSelect, EN-only default, no skip

Status: **CONFIRMED** source; console-observed behavior PENDING.

- `ps4_entry.cpp` L542 calls `engine.start()` (→ `run_boot_to_title` →
  `run_boot_slice`, `runtime_engine.cpp` L669–715) **before**
  `facade.pump()` at L561. `engine_config.language/system_language =
  launch.language` (L448–449), default `kDefaultLanguage = "en"` (L59/L99),
  parsed only from the `--language` CLI option (L126–127).
- `runtime_engine.cpp` never sets `options.select_language`. `boot_slice.cpp`
  L2241–2260 computes `target_index = -1` when `select_language` is empty and
  on the first LanguageSelect tick pushes `kConfirm` immediately
  (`target_index < 0 || ctx.selected_language_index == target_index`).
  `system_language` seeds the initial selection (`boot_slice.cpp` L2074 →
  `BootContext.system_language_code`; `boot_sequence.cpp` L721
  `language_index_in(config.languages, system_language_code)`, `en` is index 0
  of 15 languages), so first run confirms **en** (or the CLI value) with no user
  input. `logo_variant_for_language` maps en→EN, ja→JP, zh-Hans→SC, everything
  else→EN (`boot_config.json`; `boot_sequence.cpp` L991–994), so localized
  logos only play if launched with `--language ja` / `--language zh-Hans`.
- No PS4/OpenOrbis system-language query exists: grep across `src` for
  `GetSystemLanguage|sceSystemServiceGet|SystemLanguage|systemLanguage` hits
  only a comment in `src/platform/window_ps4.cpp:17`.
- No input reaches `LogoState` during the blocking slice (skip handler
  `boot_sequence.cpp` L1005–1025 with `min_input_seconds=0.5` is unreachable;
  `SkipButton` is never rendered). `tickBootVideo` presents with an empty
  overlay callback (`ps4_runtime_ports.cpp` L997–1004, comment: synchronous boot
  slice inside `RuntimeEngine::start()` must not re-enter `engine.tick()`), so
  no Notice, LanguageSelect, Loading, Title or Skip UI is displayed during boot.
  The first pumped frame is Title with `has_played_boot_flow=true`
  (`boot_sequence.cpp` L1051–1076).
- GNM pacing: each `tickBootVideo` → `Ps4VideoPresentation::tick` (audio clock
  only if player clock source is Audio, L130–134) → `Ps4VideoPresenter::present`
  → `renderer_->beginFrame` + optional `drawRect(movie)` (L455–492) →
  `Ps4GnmDevice::endFrame` (L718–773) which calls
  `sceGnmSubmitAndFlipCommandBuffers(..., 1 /*VSYNC*/)` and waits in
  `while (flip_state_.needs_flip_wait()) ps4::videoout_wait_flip(...)`. Boot
  slice steps at fixed `1/60` (`boot_slice.h` L32) with `max_ticks=12000`
  (L33); a55's host log shows `boot_ticks=2482` ≈ 41.37 s at 1/60 (≈0.75 s
  notice + language/checks + 40.54 s logo), so on console `engine.start()`
  blocks for roughly the logo duration while flipping frames (exact wall time
  PENDING console measurement).

Impact: first-run UI flow differs materially from the original (LanguageSelect
never shown, console always EN regardless of system language, boot blocks the
main loop/input for the logo, no Skip). Recommendation: query PS4 system
language, present LanguageSelect/Notice/Loading via a real boot UI path or
yield the boot flow to the main loop, support Skip, and add first-run host
tests.

### A30-F5 — `LogoState::update` has no elapsed/fallback timeout

Status: **CONFIRMED latent**.

`boot_sequence.cpp` L1027–1048 accumulates `phase_elapsed` and only reacts to
`media->update(dt)` returning Failed / Stopped / Finished. The
`logo_fallback_duration_seconds` (40.541667) passed to `media->play(...)`
(L994–995) is never used as an elapsed guard in the state machine. A backend
that keeps returning Ok without reaching Finished/Ended runs to
`max_ticks=12000` (200 s at 1/60) and fails with `max ticks exceeded without
reaching title` (`boot_slice.cpp` L2295). Mitigations that make it latent:
VideoPlayer wall-clock fallback after `audioStallTimeoutSeconds=0.5`
(`video_types.h` L104) and GNM flip-wait timeout 500 ms (returns error, so
endFrame fails rather than hangs). Recommendation: enforce the fallback
duration in `LogoState::update` and add a stuck-backend test.

### A30-F6 — `VideoServiceBootLogoBackend::start` drops `PlaybackOptions` on the `preload_` path

Status: **CONFIRMED latent**.

`boot_logo_video_backend.cpp` L60–68 builds `PlaybackOptions options;
options.loopCount = 0;` but when `preload_` is set (production
`RuntimeEngine` passes `shared_video_preload`, `runtime_engine.cpp` L691–697) it
calls `preload_(key, &preload_error)` without options →
`ps4_runtime_ports.cpp` L947–959 → `Ps4VideoPresentation::preload(key,error)` →
`VideoService::preload(key,error)` default options. Defaults
(`video_types.h` L97–104) are loopCount 0, playbackRate 1.0,
audioStallTimeoutSeconds 0.5, so there is no current behavior difference; only
future non-default options would diverge between the fake-service test path and
production. Recommendation: forward options through the preload callback.

### A30-F7 — `Ps4AudioOutClock` submit-time accounting (hypothesis)

Status: **HYPOTHESIS**; console instrumentation PENDING.

`src/video/ps4_audio_clock.cpp` L213–270 `submitGrain()` increments
`hardwareFrames_` by `frames` immediately when available && playing; media time
is derived from submitted frames with no device queue-latency term (optional
`setAvSyncOffsetMs`, default not proven here). Production mixes 256-frame grains
in the AudioOut callback (`ps4_runtime_ports.cpp` L134–162) into AudioOut
blocks (block sizes 256–2048 step 256, default class default 1024 frames ≈
21.3 ms at 48 kHz — per summary review of `ps4_audio_out_backend.hpp` L37–43
and `audio_types.hpp`). Submitted grains become audible only after the device
buffer queue drains, so the clock may lead audible audio by tens of ms (more
for 1024/2048 blocks), pacing audio-mastered video slightly early and ending
the logo early relative to its audible tail. Not measured on hardware; a48 owns
A/V clock parity. Recommendation: on PS4 measure clock vs audible skew and
compensate queue depth or set avSyncOffsetMs.

### A30-F8 — Boot-logo preload depends on AAC closure absent from a55 base PS4 build scripts

Status: **CONFIRMED** source/build-script at base; fix on
`agent-50/help-fix05` @ `9bf32356` (+ a53 OpenH264 `6608c5b2`); console
runtime PENDING.

- On the PS4 presenter path, `ps4_runtime_ports.cpp` L483 sets
  `video_config.movieAudioEnabled = impl_->config.enable_audio` (default true:
  `runtime_engine.h` L198; `Ps4RuntimeConfig enable_audio = true`), and L497–503
  hands `&video->movieAudio()` to the AudioOut callback.
- `VideoService::preloadImpl` fail-closes on audio-bearing movies when audio
  prepare fails (`video_service.cpp` L501–509); `movie_audio_playback.cpp`
  L32–53 opens the demuxer then `source_.open(demux_)`;
  `mp4_movie_audio_source.cpp` L78–81 calls `decoder_.open(...)` and fails with
  `movie audio: <decoder error>`. In `aac_decoder.cpp` L470–497, when
  `DG_VIDEO_ENABLE_AAC` is not defined, `aacDecoderCompiled()` is false and
  `AacDecoder::open` returns `"AAC: decoder is not compiled in this build
  (configure with -DDG_VIDEO_ENABLE_AAC=ON)"`. All logo movies declare audio
  (has_audio true), so an ELF built without AAC support fails **boot at logo
  preload**, not just silent audio.
- Grep on base `4272de7d`: `scripts/ps4/ci/build-ps4-runtime.sh`,
  `scripts/ps4/ci/build-ps4-full-package.sh` and
  `.github/workflows/build-ps4.yml` have **zero** matches for
  `AAC|aac|FDK|fdk` (NO_AAC_MATCHES); `origin/main`'s runtime script also has
  no AAC refs. `origin/agent-50/help-fix05` @ `9bf32356` adds the validated
  FDK-AAC v2.0.3 Orbis closure (`libdg_aac_orbis.a`, `DG_VIDEO_ENABLE_AAC=ON`,
  ELF `dc597d9a…`, negative OFF test rejected) and is not in a55's base or main.
  a53's production OpenH264 closure (`6608c5b2`) is likewise separate. The
  final PKG's ELF `a1b86d9f…` (source `5ad3c14a`) predates fix05: agent-27's
  audit reports no OpenH264 entrypoint and the null decode-hook error path.

Impact: without integrating a50+a53 and rebuilding the Orbis ELF, the boot logo
cannot decode (video) and preload fails closed (audio). Host tests do not
compile the PS4-only TU `ps4_runtime_ports.cpp` nor link the Orbis closures
(a55's own `console_pending` lists this). This is the key console blocker for
this slice and must be closed before claiming fix05 done.

## Changes

Added only report/evidence files on `agent-30/help-fix05` (branched from
`4272de7d`):

- `reports/helpers/fix05-agent-30.md` — this report.
- `reports/evidence/fix05/agent30/boot_logo_media_parity.json` — original vs
  action-manifest vs bundle-uniform720-v2 vs final-package hashes/bytes/metadata,
  FFmpeg probe summary, PCM decode hashes/compare, SSIM/PSNR, ISO-BMFF box
  order, a55 repo evidence excerpts (labelled external), discrepancy summary.
- `reports/evidence/fix05/agent30/source_review_findings.json` — 8 findings
  (A30-F1..F8) with status/severity/evidence/recommendation and 35 exact
  source/config quotes pulled from the worktree files.
- `reports/evidence/fix05/agent30/ffmpeg_probe_originals_vs_bundle.txt`,
  `ffmpeg_ssim_psnr.txt` — raw probe/quality logs from this RDP.
- `reports/evidence/fix05/agent30/gen_evidence.py` — deterministic evidence
  generator (recomputes file sha256, ISO-BMFF boxes, PCM comparison; asserts the
  expected hashes; reads manifests/package-report/a55 summary from the
  worktree). Run from the worktree root:
  `python reports/evidence/fix05/agent30/gen_evidence.py` (requires the local
  caches `C:\dgps4-cache\{analysis\video\…,bundle-uniform720-v2}` and
  `C:\dgps4-a30\work\a30tmp\*.pcm` from the commands below).

No production code, build script, manifest, or media files were modified. The
findings require coordinated changes across owners (release payload decision,
boot flow/UI redesign, PS4 system-language API, a50/a53 build closures) and are
not safe single-file fixes; per helper scope the diagnosis plus exact
line-verified evidence is delivered instead.

## Verification

Workspace and git:

```
git -C C:\dgps4-a30\work\wt_fix05 log --oneline -3
# 4272de7d fix05 helper a55: integrate owner 58eb89f8 + a33 + a43 ...
# d364a7cd fix05 helper a33: boot-logo presentation fix ...
# 58eb89f8 fix05: AAC wrapper fixes + Mp4MovieAudioPcmSource adapter and tests
git checkout -b agent-30/help-fix05   # at 4272de7d, worktree clean (dirty_entries=0)
```

Originals extraction / bundle / media hashing (executed on this RDP):

- `python bin\ps4-fetch.py ensure` extracted the original UE5 core to
  `C:\dgps4-cache\original` (107 files); original-video extraction produced 85
  `.mp4` (484,012,981 B) under
  `C:\dgps4-cache\analysis\video\PUKEY_GODDESS_SHOT_TRICK\Content\Bacchus\Movie\`,
  verified 85/85 against committed `analysis/video/extracted_manifest.json`
  (`5a3c8e2b…` 401,626 B): `extracted 85 manifest 85, total bytes 484012981
  missing 0 bad 0`.
- `bundle-uniform720-v2` downloaded/verified: 88/88 files, 119,541,275 B, all
  sha256 match (`C:\dgps4-a30\work\dl_uniform720.log`).
- `gen_evidence.py` recomputed on disk and asserted: original logos
  EN/JP/SC + bundle `movie_68/69/70/60` hashes/bytes (table above); manifest
  hashes `1df0c144…` (165,744 B), `5a3c8e2b…` (401,626 B), uniform720 output
  `370f53cf…` (292,017 B), `boot_config.json` `79292385…` (43,321 B, equal to
  packaged entry) — all matched.

FFmpeg (binary `C:\dgps4-a30\work\par09_audprobe\ffmpeg.exe`, FFmpeg
9.1-essentials gyan build; no ffprobe binary available, so metadata comes from
`ffmpeg -hide_banner -i` stderr + manifests):

```
# probe + full decode (0 error lines; 973 frames, 00:00:40.54 for all six)
ffmpeg -hide_banner -i <mp4> -f null -
# PCM decode
ffmpeg -v error -y -i <mp4> -map 0:a:0 -f s16le -acodec pcm_s16le <pcm>
# quality vs original (orig scaled bilinear to 1280x720)
ffmpeg -hide_banner -nostats -v info -i <ORIG_EN> -i bundle/movie_68.mp4 \
  -lavfi "[0:v]scale=1280:720:flags=bilinear[a];[a][1:v]ssim" -f null -
ffmpeg -hide_banner -nostats -v info -i <ORIG_EN> -i bundle/movie_68.mp4 \
  -lavfi "[0:v]scale=1280:720:flags=bilinear[a];[a][1:v]psnr" -f null -
# results: SSIM All:0.984087 (Y 0.983660 U 0.984552 V 0.985331);
# PSNR y:40.397824 u:46.733097 v:43.806223 average:41.468783 min:34.758368 max:inf
# PCM: 1,946,000 frames each; SHA orig 4a828b2f… vs bundle 47bc16eb…;
# max_abs_diff 15879; exact 2.173%; rms_signal 13461.96; rms_err 1325.72;
# SNR 20.13 dB; correlation 0.99514.
```

ISO-BMFF faststart check (own Python top-level box parse): ORIG_EN/JP/SC
`['ftyp','moov','uuid','free','mdat']`, moov@24 < mdat@26053; BUN_68
`['ftyp','moov','free','mdat']` moov@32 < mdat@22055; BUN_69/70 moov@32 <
mdat@22059.

Source review: all 8 findings cite exact line quotes stored in
`source_review_findings.json` `source_quotes` (35 entries pulled directly from
the worktree at `4272de7d`); grep checks run here:
- `confirmed_notice_timeline`: 2 hits total (`boot_slice.cpp:580`,
  `boot_sequence.h:168`); `fam_clip`: 3 hits (parse/header only);
  `T_FAM_STANDBY`: 0 hits in `src`.
- `GetSystemLanguage|sceSystemServiceGet|SystemLanguage|systemLanguage`: only a
  comment in `src/platform/window_ps4.cpp:17`.
- AAC/FDK grep in `build-ps4-runtime.sh`, `build-ps4-full-package.sh`,
  `.github/workflows/build-ps4.yml` (base `4272de7d`): `NO_AAC_MATCHES`;
  `origin/main` runtime script also none; `origin/agent-50/help-fix05`
  (`9bf32356`) runtime script contains `DG_VIDEO_ENABLE_AAC=ON`/`build-aac`
  (5 matches) and its report logs Orbis ELF `dc597d9a…` with closure checks.

Evidence copied from repo but **not re-executed on this RDP** (attribution):
- `reports/evidence/fix05/agent55/*.log` + `verification_summary.json`
  (agent-55's host build/tests; quoted in A30-F2 and media parity JSON
  `a55_repo_evidence_not_executed_here`).
- `reports/evidence/p93/agent12/uniform720_manifest_regeneration.json`,
  `reports/evidence/p93/release_metadata/package-report.json`,
  `reports/evidence/p93/final_delivery.json` (p93/p95 agents; hashes were
  cross-checked on disk where files were available and their JSON entries are
  quoted verbatim).
- `reports/evidence/p93/agent27/candidate_audit_a44_c1d9a22a.json` (agent-27).

Limits / not verified here:
- No local rebuild of `dg_ps4_boot_logo_present_tests` /
  `dg_ps4_boot_logo_video_tests`: a55's built OpenH264/FDK-AAC host libraries
  live on a55's RDP and are absent on this fresh RDP; this slice did not
  recompile the tree (static source audit + media proofs instead).
- No PS4 console / Orbis hardware run: **PS4-console PENDING** for (a) actual
  boot logo decode/present/audio timing, (b) Notice/LanguageSelect/Title first
  visible frame and blocking duration, (c) audible-vs-video skew (A30-F7),
  (d) system-language/localized logo behavior (A30-F4), (e) ELF closure after
  integrating a50+a53.
- The original extraction helper exited 1 at summary stage only because no
  `ffprobe` binary exists here; all 85 extracted files were individually
  verified against the committed manifest (0 missing, 0 bad).

## Handoff / Next steps

1. **Owner a44 / integrator a2 / a55 — console closure (blocking):** integrate
   `agent-50/help-fix05` @ `9bf32356` (FDK-AAC Orbis closure) and
   `agent-53/help-fix05` @ `6608c5b2` (OpenH264 Orbis closure) with owner
   `58eb89f8` + a55 `4272de7d` + a43/a33 changes; rebuild the Orbis ELF with
   `-DDG_VIDEO_ENABLE_OPENH264=ON -DDG_VIDEO_ENABLE_AAC=ON -DDG_RENDER_PS4_GNM=ON`;
   verify ELF symbols/markers and run the on-console boot-logo test. Until then
   any `--enable_audio` boot with the a55 base fails closed at logo preload on
   PS4 and video decode is a null hook (A30-F8).
2. **Decision needed — 720p vs 1080p logo payload (A30-F1):** either restore the
   1080p copies (EN/JP/SC) in the prepared pack/manifest and repack (adds
   159,885,849 B vs 121,164,769 B reported headroom → over by 38,721,080 B), or
   formally adopt uniform720 for logos and update
   `analysis/video/prepared_movies_manifest.json` policy + the packaged
   `boot_config.json` recommendation + release notes to match the shipped
   720p re-encode; either way regenerate package-report/final-delivery metadata
   for the fix05 release (current PKG `c1d9a22a…` predates fix05 and its
   metadata/evidence conflicts with the original-logo claims).
3. **a19 (Notice parity, A30-F3):** drive `NoticeState` from
   `confirmed_notice_timeline` (5.5 s, fade 0.5/4.5/0.5) and play the 1.0 s
   Fam clip `movie_60`/`T_FAM_STANDBY_A_TYPEC_07` with the notice widgets; add
   a boot-phase presentation path so Notice frames actually render before the
   logo; re-baseline boot-logo start time (~5.5 s vs current ~0.75 s).
4. **a44/a55 + PS4 platform owner (A30-F4):** query PS4 system language and seed
   `system_language`; stop auto-confirming LanguageSelect on first tick; present
   LanguageSelect/Notice/Loading/Skip via a non-blocking boot flow (or pump
   input/overlay during boot) so first-run UI matches the original and is not
   skipped; add first-run and skip host tests.
5. **a55/a33 (A30-F2, A30-F5, A30-F6):** add shipped-payload host test
   (bundle-v2 `movie_68/69/70.mp4` + uniform720 manifest `370f53cf…`) and an
   audio-mastered boot test (`movieAudioEnabled=true` + simulated 256-frame
   grain feeder/`Ps4AudioOutClock`); update the stale test comment; add
   `LogoState` elapsed/fallback guard; forward `PlaybackOptions` through the
   preload callback.
6. **a48 (A30-F7):** instrument `Ps4AudioOutClock` vs AudioOut queue/audible
   playback on console; consider queue-depth compensation or 256-frame blocks.
7. **Reviewer/validator:** this branch only adds
   `reports/helpers/fix05-agent-30.md` and
   `reports/evidence/fix05/agent30/*` (no source/manifest/media changes; no
   original binaries or large media committed). Any owner integrating these
   findings can cherry-pick nothing from here — consume the evidence and
   implement fixes on the respective task branches.
