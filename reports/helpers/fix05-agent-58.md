# fix05 helper agent-58 — merged routing + audio-mastered end-to-end movie playback proof

## Summary

Independent integration/debug/verification slice for `fix05` (real PS4 video decode
backend + movie playback parity). I merged helper agent-2's integrated candidate
(`agent-2/help-fix05` @ `50a60f91`, which carries a50 FDK-AAC Orbis closure, a33
boot-logo presentation fix and a43 production movie audio) with helper agent-39's
recovered movie-command routing (`agent-39/help-fix05` @ `6dc34488`) in merge commit
`51eb176a`, and added the missing end-to-end proof that recovered story scripts reach
the shared `VideoService` and play **real original movies with real audio**:

- new host test `tests/ps4_app/test_movie_command_audio_e2e.cpp` (target
  `dg_ps4_movie_command_audio_e2e_tests`) driving recovered scripts through
  `RuntimeEngine` / `EventRouter` / `MoviePresentationService` / `VideoService` with
  audio-mastered sync (`Ps4AudioOutClock`), real pinned **OpenH264 v2.6.0** video
  decode and **FDK-AAC v2.0.3** audio decode — 7,248 checks, 0 failures;
- fixed a real bug found by that test: `Mp4MovieAudioPcmSource::close()` did not
  reset its per-open diagnostics counters (`framesDelivered_`, `accessUnitsDecoded_`,
  `decodeErrors_`, `seekCount_`, `tailZeroFrames_`), violating the header contract
  ("Diagnostics (cumulative since open())") and leaving 432,000 stale delivered
  frames after a movie auto-stopped and the source was reused;
- documented and cross-checked two real-asset facts that affect any acceptance test:
  the shipped Event movie AAC tracks decode to **digital silence**, and
  `T_EVENT_010_090` (movie_00) is **1320x600**, not 1920x1080.

The routing baseline from a39 (`dg_ps4_movie_command_routing_tests`, 799 checks),
the audio playback suite (9,721 checks), the boot-logo presentation suite (126 checks)
and `dg_video_tests` (1,117 checks) all pass on the merged tree. PS4 console hardware
behavior of this merge remains console-PENDING (no PS4 hardware run from this RDP).

## Findings

### 1. Shipped Event movie AAC tracks decode to digital silence (verified two decoders)

The three original Event movies routed by the recovered scripts carry padded CBR
AAC-LC tracks (48 kHz stereo) that decode to exact all-zero PCM16 in both FDK-AAC
and FFmpeg. The known PCM anchors in the repo are the SHA-256 of all-zero buffers:

| original file | slot | frames | raw decode SHA-256 (FDK == FFmpeg) | peak |
|---|---|---|---|---|
| `Event/T_EVENT_010_090.mp4` | movie_00 | 52,000 | `6c723ebf7fe7876c11a4f5b6703c794f060a612ff1c6f816ec2f0ac79ae97a1c` | 0 |
| `Event/T_PRERENDER_TOILET_STAIRS_DEATH.mp4` | movie_09 | 432,000 | `75c4124e7b4e22b53b59f9208d359b0cc16157ae1e4beba52159c5a6b801dd2b` | 0 |
| `Event/T_SPECIALART_000.mp4` | movie_10 | 288,000 | `87b70eb78776e7b61f70a6fdbd06bddbfb7e877812b593071945976f73a89269` | 0 |

Evidence: `reports/evidence/fix05/agent58/ffmpeg_cli_audio_crosscheck.txt`
(FFmpeg 9.1 CLI raw `s16le` decode: nonzero=0/peak=0 for all three) and the E2E log
(`e2e-ref:` lines: FDK reference PCM nonzero=0/peak=0). This agrees with
`docs/audio/host_av_playback.md` ("Real-asset finding: converted release movie audio
tracks are silent", non-silent mixing checks use a tone). Therefore an E2E test must
not demand nonzero PCM from Event movies; it instead asserts the exact all-zero
reference digest and sample-exact bed-only equality for them.

The original Logo movie `Logo/T_PRERENDER_OP_EN.mp4` (slot `movie_68`, 83,715,183 B,
sha256 `3fa300817f7a11313616ba2a15ac6532c5d9fb3531c2098c23875c90f2882423`, 973 frames
@ 24 fps, 1,946,000 audio frames) does decode to nonzero audio: sparse ±1-LSB samples.
FDK-AAC through `Mp4MovieAudioPcmSource` produces 3,839,270 nonzero samples peak 32768
(presented PCM16 sha256 `ca3949c3314757d852d583cf57f9c8bd7276e61bba0c37920c0420dfcc2b7ecc`,
same as a10/a43 evidence); raw FFmpeg CLI decode gives 3,839,262 nonzero samples peak
32768, sha256 `4a828b2f4f8034d4a7f066fc4a06b070ac07adfa489f28a047ee54728e4921dc`. The
8-sample delta/hash difference is the documented head-trim/tail-pad presentation
handling of `Mp4MovieAudioPcmSource`, not a decode failure. The E2E Logo scenario uses
this real track with a near-full-scale bed (`+0.99999f` / `-0.99999f`) so the ±1 LSB
samples genuinely hit **both** clamp branches of `mixMovieAudio`.

### 2. `Mp4MovieAudioPcmSource::close()` leaked diagnostics across opens (fixed)

`src/video/mp4_movie_audio_source.h` documents `framesDelivered()`,
`accessUnitsDecoded()`, `decodeErrors()`, `seekCount()` and `tailZeroFrames()` as
cumulative since `open()`, but `close()` never zeroed them. The new E2E scenario 2
(second movie prepared on the same `VideoService` after scenario 1 auto-stopped)
observed `framesDelivered() == 432000` immediately after `prepare()` instead of 0
(144 failing checks). Fix: `close()` now resets all five counters. Existing
`dg_movie_audio_source_tests` (contract subtest OK), `dg_movie_audio_playback_tests`
(9,721 checks, 0 failures) and the new E2E (7,248 checks, 0 failures) all pass after
the change; the E2E additionally asserts counters are 0 after auto-stop and after a
mid-play `stop()`.

### 3. `T_EVENT_010_090` is 1320x600

The recovered comic movie `DA_ComicMovie_EV010_090` resolves to
`/Game/Bacchus/Movie/Event/T_EVENT_010_090` → `movie_00.mp4`, whose real video stream
is 1320x600 (26 frames @ 24 fps, 1.0833 s), not 1920x1080. Verified by the FDK/OpenH264
decoder path (`videoInfo().width/height`, uploaded `MemoryFrameUploader` dimensions)
and by PyAV container metadata. Tests that hard-code 1080p for movie_00 would be wrong.

### 4. End-to-end recovered-script routing + real audio-mastered playback (new E2E)

`tests/ps4_app/test_movie_command_audio_e2e.cpp` (target
`dg_ps4_movie_command_audio_e2e_tests`, registered with CTest when not targeting PS4)
copies verified original movies into a temp `/app0/movies` layout, loads the prepared
85-entry manifest and runs four scenarios with the real OpenH264 + FDK-AAC libraries:

- **Scenario 1 — `CS_EVENT_END05_00`** (recovered story script via
  `RuntimeEngine::runStoryScript`): `play_fullscreen_movie` /
  `T_PRERENDER_TOILET_STAIRS_DEATH` routed to `MoviePresentationService` →
  `VideoService` (`movie_09`, 270 frames @ 30 fps, 432,000 audio frames). 270 ticks
  at 1/30 s with 1,600 hardware audio frames per tick: clock hardware = 432,000,
  feeder 1,890 full grains (content 432,000, silence 0, starve 0, repay 0),
  presented frames 270 (last 269, uploads 270), `wait_fullscreen_movie` auto-resolved
  once (`wait_resumes=1`), auto-stop delta 1, state Idle, audio source closed and
  diagnostics reset. `routed_delta=3`, `unrouted_delta=1`.
- **Scenario 2 — `CS_Search_FamRoomDocuments`**: `play_movie` for
  `/Game/Bacchus/Movie/Event/T_SPECIALART_000` (movie_10, 144 frames @ 24 fps,
  288,000 audio frames). 144 ticks × 2,000 frames: 1,152 full grains, exact EOF,
  state stays `Ended` (command not tracked fullscreen, `movie_stops` unchanged),
  144 frames presented vs 144 uploads, last frame 143; `routed_delta=6`,
  `unrouted_delta=20`. Stale diagnostics from scenario 1 are now 0 at prepare.
- **Scenario 3 — direct alias `DA_ComicMovie_EV010_090` → `play_movie`**:
  `/Game/Bacchus/Movie/Event/T_EVENT_010_090` → `movie_00` (26 frames 1320x600 @
  24 fps, 52,000 audio frames). 26 ticks × 2,000 frames, 208 full grains, 52,000
  clock frames, 26 frames presented/uploaded, last frame RGBA SHA-256
  `2c1e6ace75505dc9aa67c9bd994ce9be6792a04a5dc4f3066d333fc2b88ab1a4`, final frame
  has non-black pixels.
- **Scenario 4 — real Logo `movie_68` partial playback (non-silent + clamp)**:
  `/Game/Bacchus/Movie/Logo/T_PRERENDER_OP_EN` via `play_movie`; 25 ticks × 2,000
  frames = 50,000 audio frames (1.0417 s): frames 0..25 presented, 200 full grains,
  96,980 nonzero reference samples, **48,375 clamp events = 24,442 positive +
  23,933 negative**, 0 mismatches against the `clamp(bed + ref)` oracle, mixed
  output sha256 `474f5a110dea26dc23b3357172beb0f22c9623a36807cf3bb72d9eaad790dbe6`
  differs from bed-only, then `stop()` mid-play releases clock/feeder/source
  (Idle, not prepared, clock unavailable, no pending repay). Skipped only if the
  original Logo file is absent from the local extraction.

Audio driver oracle: on every hardware callback the test reads the FDK reference PCM
and independently computes `clamp(bed + pcm16/32767.0f)` (float, ±1 clamp as in
`pcm16ToFloat`/`mixMovieAudio`), comparing every rendered sample and hashing the
rendered/expected/bed-only streams.

### 5. Adjacent context (not changed here)

- a11 owns the separate Fam `play_fam_anim` routing gap (380 Path-form events → 54
  Fam movies) and took the Fam routing slice; my merged tree keeps a39's routing
  behavior unchanged.
- Single-video-slot limitation, GNM=OFF constant-folded `prepareTitle` wiring (a21),
  owner GNM=ON ELF `47f0e481…` vs a2 `91a2b605…`, a30 PKG re-encode/staging with no
  movie media in `app0`, and real PS4 hardware decode/audio output all remain as
  reported by the respective owners/helpers; nothing here claims console PASS.

## Changes

- `src/video/mp4_movie_audio_source.cpp` (+7): reset the five per-open diagnostics
  counters in `close()`.
- `tests/ps4_app/test_movie_command_audio_e2e.cpp` (new, 63,450 B / 1,519 lines):
  four-scenario E2E test described above, `-Wall -Wextra -Wpedantic -Werror`.
- `tests/ps4_app/CMakeLists.txt` (+31): target `dg_ps4_movie_command_audio_e2e_tests`
  linking `dg_ps4_app dg_ui dg_warnings`, CTest-registered for host builds with compile
  definition `DG_MOVIE_E2E_TEST_REPO_ROOT`.
- `CMakeLists.txt` (+1): register the new target in `_dg_required_targets`.
- `reports/evidence/fix05/agent58/`: `e2e_tests.log`, `routing_tests.log`,
  `playback_tests.log`, `movie_audio_source_tests.log`, `boot_logo_present_tests.log`,
  `video_tests.log`, `ffmpeg_cli_audio_crosscheck.txt`.
- Merge commit `51eb176a` on `agent-58/help-fix05` = `50a60f91` (a2 candidate:
  a50 + a33 + a43) + `6dc34488` (a39 routing); the only conflict was
  `tests/ps4_app/CMakeLists.txt`, resolved keeping both `dg_ps4_boot_logo_present_tests`
  (a33) and `dg_ps4_movie_command_routing_tests` (a39); no conflict markers remain.

No original game media, binaries, secrets or other agents' reports were committed.

## Verification

Toolchain: MinGW-w64 g++ 15.2.0 (`x86_64-posix-seh-rev1`), CMake 4.5.0, Ninja,
Python 3.12.10, FFmpeg 9.1-essentials_build (CLI), PyAV 19.2.0 + numpy (cross-check).
Host config: Release, `DG_BUILD_TESTS=ON`, `DG_VIDEO_ENABLE_FFMPEG=OFF`,
`DG_VIDEO_ENABLE_OPENH264=ON`, `DG_VIDEO_ENABLE_AAC=ON`, real source libs built from
pinned tarballs:

| artifact | size | sha256 |
|---|---|---|
| openh264 v2.6.0 tar.gz | 60,304,787 | `7a060916a9fcb63ba51d83a4f2388660c0b58797be547c4fa5c52e8d65660a85` |
| fdk-aac 2.0.3 tar.gz | 2,518,649 | `e25671cd96b10bad896aa42ab91a695a9e573395262baed4e4a2ff178d6a3a78` |
| `libdg_openh264.a` (host) | 621,582 | `9b17b3ae6e5261bf31bf5b47edc5b9fa318fa529c9ded7d464841f948a6976b4` |
| `libdg_aac.a` (host) | 1,268,994 | `87b91956f950dd272c35efd69bcf5b16496a902f78e83d5c440e281ee4bb2ab6` |

Commands (from `work\a58_fix05\build_host`, `PATH` prefixed with `C:\mingw64\bin;C:\Program Files\CMake\bin`,
`DG_VIDEO_ORIGINAL_DIR=C:\dgps4-cache\analysis\video\PUKEY_GODDESS_SHOT_TRICK\Content\Bacchus\Movie`):

```powershell
cmake --build . --target dg_ps4_movie_command_audio_e2e_tests dg_movie_audio_source_tests `
  dg_movie_audio_playback_tests dg_ps4_movie_command_routing_tests `
  dg_ps4_boot_logo_present_tests dg_video_tests
.\bin\dg_ps4_movie_command_audio_e2e_tests.exe
.\bin\dg_ps4_movie_command_routing_tests.exe
.\bin\dg_movie_audio_playback_tests.exe
.\bin\dg_movie_audio_source_tests.exe
.\bin\dg_ps4_boot_logo_present_tests.exe
.\bin\dg_video_tests.exe
```

Observed results (logs in `reports/evidence/fix05/agent58/`):

| suite | result | key lines |
|---|---|---|
| `dg_ps4_movie_command_audio_e2e_tests` | rc=0, 18.6 s | `PASS checks=7248`; end05 432,000 frames, specialart 288,000, movie_00 52,000, logo 50,000 (48,375 clamps, 0 mismatches) |
| `dg_ps4_movie_command_routing_tests` | rc=0, 16.8 s | `PASS checks=799`; FamRule 42 ticks, END05 270 ticks `wait_resumes=1`, FamRoom 144 ticks `routed_delta=6 unrouted_delta=20` |
| `dg_movie_audio_playback_tests` | rc=0, 0.4 s | `checks=9721 failures=0`; `logo frames=1946000 grains=7602 sha256=ca3949c3…`; prepared subtest skipped (`DG_VIDEO_MOVIE_DIR` unset) |
| `dg_movie_audio_source_tests` | rc=1, 1.9 s | contract subtest OK; `checks=4668 failures=2`, only the partial-cache counts (`movies.size()==85` found 7; `withAudio==84` found 6 — this RDP has 7 of 85 originals; the 1,946,000-frame logo checks and 99 seek comparisons pass; full-85 evidence is in a2/a43 logs) |
| `dg_ps4_boot_logo_present_tests` | rc=0, 47.6 s | `PASS checks=126`; real-logo mid frame 2304/2304 non-black, final 0/2304 |
| `dg_video_tests` | rc=0, 0.2 s | `PASS: 1117 checks` |

The E2E test also asserts the original file bytes/sha256 before copying (movie_00
1,265,876 B `6a3a4002…`, movie_09 15,337,586 B `8733676c…`, movie_10 6,974,345 B
`ca2b8112…`, logo 83,715,183 B `3fa30081…`) and verifies the prepared manifest has
85 catalog entries and `movie_00` decodes to 1320x600.

## Handoff / Next steps

- No console hardware was exercised here: real PS4 GNM decode/audio output for the
  merged tree (a2 `91a2b605…` or the owner `47f0e481…` ELF) remains **console-PENDING**
  and needs a PS4 run of the final package, including the crash diagnosis tracked by the
  final-release gate.
- Integrate `agent-58/help-fix05` (`51eb176a` + this commit) with a16's merge
  `2883ee6d`, a11's Fam `play_fam_anim` routing slice, and a48's audio-mastered harness;
  the duplicate `tests/ps4_app/CMakeLists.txt` additions should be unioned (keep both
  boot-logo and routing/E2E targets).
- Re-run `dg_movie_audio_source_tests` on a host with all 85 originals to replace the
  2 cache-count failures, and re-run the E2E test on PS4 CI where `/app0/movies` media
  is staged (staging currently has no movie media per a30).
- Keep the silent-Event-track and 1320x600 facts in mind for any future parity or
  acceptance test; use the Logo track (or a synthetic tone for mix-only checks) when
  non-silent audio is required.
