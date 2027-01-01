# fix05 — agent-34 helper report: independent host verification + edge-case bug-hunt of owner tip 58eb89f8

## Summary

Independent helper review of the fix05 owner tip `58eb89f8` (`agent-44/fix05`,
parent `973c6bec`), performed on a separate host (agent-34 RDP) with **real**
pinned third-party decoder sources built from scratch:

- **OpenH264 v2.6.0** (source `652bdb7719f30b52b08e506645a7322ff1b2cc6f`, archive
  sha256 `7a060916a9fcb63ba51d83a4f2388660c0b58797be547c4fa5c52e8d65660a85`)
  -> `out/oh264-host/libdg_openh264.a` (586,634 B, sha256
  `a3fe5980000321662d3c3baabe3454ca992315cf4fad069473d7c31115fa0c73`).
- **FDK-AAC v2.0.3** (archive sha256
  `e25671cd96b10bad896aa42ab91a695a9e573395262baed4e4a2df178d6a3a78`)
  -> `out/aac-host/libdg_aac.a` (1,241,074 B, sha256
  `0e28f4d5e7c3b96d1f4c2c5711f9449bcdad4d384961897ca4a7a973695ffb2e`).

I reproduced all owner host tests on the 85 extracted original movies and the
prepared uniform720 pack, regenerated the FFmpeg 9.1 reference PCM independently,
fuzzed the AAC wrapper's split-AU path, swept all 85 originals through the new
`Mp4MovieAudioPcmSource` against an independent direct-decoder oracle with a
seek matrix, and audited the integration surface against the peer helper
branches (`a43`, `a47`, `a33`).

Two real fail-closed/diagnostic defects were found in
`Mp4MovieAudioPcmSource` and fixed with regression tests on branch
`agent-34/help-fix05` (2 files, +309/-19 lines):
`lastError()` was empty after every failed `open()` (including the real
no-audio movie `T_FAM_RULE_CUTIN`), and a failed `seekTo()` decoder reopen left
stale buffered PCM/state instead of failing closed. No defect was found in the
owner's rewritten `aac_decoder` wrapper; the 2,998 single-split positions and
160 three-way split combinations tested were bit-exact against continuous
decode.

The owner tip as pushed is **not yet an integrated package**: it has no
`MovieAudioPlayback` / VideoService audio wiring (a43), no boot-logo
presentation fix (a33), and no production AAC build closure (a47 `cf3b8af0`:
`build-ps4-runtime.sh`, `build-ps4-full-package.sh` and
`.github/workflows/build-ps4.yml` contain zero AAC/FDK references on
`58eb89f8`). Also a43's path-based `MovieAudioPlayback` does not compile
against the owner's demux-based `Mp4MovieAudioPcmSource`; exact errors below.

**Console / Orbis / GNM / real AudioOut playback remains PENDING** — this
host has no PS4 hardware and no Orbis build was run. Everything below is
host-side evidence only.

## Findings

### 1. Owner tip baseline host test results (before my test additions)

Built at `C:\dgps4-a34\work\fix05_a34\build` (CMake Release, Ninja, MinGW g++
`C:/mingw64/bin/g++.exe`, `DG_VIDEO_ENABLE_FFMPEG=OFF`,
`DG_VIDEO_ENABLE_OPENH264=ON`, `DG_VIDEO_ENABLE_AAC=ON`):

| Binary | Env | Result |
|---|---|---|
| `dg_movie_audio_source_tests` | originals + prepared pack | PASS 81 checks, 0 failures |
| `dg_movie_audio_source_tests` | + `DG_MOVIE_AUDIO_PCM_DIR` | PASS 84 checks, 0 failures |
| `dg_video_ps4_tests` | `DG_VIDEO_ORIGINAL_DIR` + `DG_VIDEO_MOVIE_DIR=...\movies` | PASS 24,002 checks, exit 0 |
| `dg_video_ps4_tests` | no env | PASS 1,800 checks, exit 0 |
| `dg_movie_audio_tests` | no PCM dir | PASS 2,623 checks, 0 failures |
| `dg_movie_audio_tests` | + FFmpeg 9.1 refs (logo_en/jp/sc + movie0) | PASS 2,755 checks, 0 failures |
| `dg_movie_audio_runtime_tests` | no PCM dir | SKIP (exit 0) |
| `dg_movie_audio_runtime_tests` | + FFmpeg 9.1 refs | PASS 35 checks, 0 failures |
| `dg_runtime_tests` | none | PASS, checks=6694 failures=0 |
| `dg_ps4_boot_logo_video_tests` | `DG_VIDEO_ORIGINAL_DIR` | PASS 168 checks, real-logo 973 decoded frames, frame 0 RGBA sha256 prefix `32731f4b…` |
| `dg_ps4_video_presentation_tests` | none | PASS 683 checks |

Key golden values reproduced independently:

- Logo (`T_PRERENDER_OP_EN/JP/SC.mp4`): 1,946,000 presented frames, 48 kHz
  stereo S16LE. FDK-AAC output sha256
  `ca3949c3314757d852d583cf57f9c8bd7276e61bba0c37920c0420dfcc2b7ecc`,
  hash64 `0xe744a402548cecd6`. All three localized logos decode to identical
  PCM. FDK vs FFmpeg 9.1: `max_abs_diff=4`, `exact=68.14%`, `snr_db=87.09`
  (expected FDK software-decoder rounding drift, not a mismatch in framing).
- `T_EVENT_010_090.mp4` (movie0): 52,000 frames, sha256
  `6c723ebf7fe7876c11a4f5b6703c794f060a612ff1c6f816ec2f0ac79ae97a1c`
  — **byte-identical to FFmpeg 9.1 PCM**.
- Prepared pack `movie_00`: 52,000 frames, edit=1024, headTrim=2048, sha256
  `6c723ebf7fe7876c11a4f5b6703c794f060a612ff1c6f816ec2f0ac79ae97a1c`
  (more priming trimmed, same presented content as original).
  `movie_68` (logo EN): 1,946,000 frames, edit=1024, headTrim=2048,
  `tail400Zero=1`, sha256
  `fc891522032e428b2ee8ee31fc8d114fe34ee27e375e842ee7cc820e09cfc4f4`.
- `dg_video_ps4_tests` original-movie AAC summary:
  `movies=85 with_audio=84 without_audio=1 non_lc=0 failed=0
  access_units=16642 pcm_frames=16916800
  hash64=57d6d32059f9047e`.
- `T_FAM_RULE_CUTIN.mp4` has no audio track and fails closed with
  `movie audio: movie has no audio track`.

FFmpeg 9.1 reference PCM was regenerated from the extracted originals with
`ffmpeg -v error -y -i <mp4> -vn -f s16le -acodec pcm_s16le -ac 2 -ar 48000
<s16le>`:
`logo_en/jp/sc.s16le` 7,784,000 B sha256
`4a828b2f4f8034d4a7f066fc4a06b070ac07adfa489f28a047ee54728e4921dc`;
`movie0.s16le` 208,000 B sha256
`6c723ebf7fe7876c11a4f5b6703c794f060a612ff1c6f816ec2f0ac79ae97a1c`.

Environment pitfall found while running the suite: `DG_VIDEO_MOVIE_DIR` must
point at the prepared **`movies`** subdirectory
(`C:\dgps4-cache\analysis\video_prepared_720\movies`). Pointing it at the
parent directory produced `FAIL 4840 checks, 1 failure, exit 1` in an early
`dg_video_ps4_tests` run; it was not reproduced once the env var was corrected
(so the prepared-pack path assumption in that test fails closed instead of
silently skipping).

### 2. Defects found and fixed in `Mp4MovieAudioPcmSource`

**(a) `lastError()` empty after failed `open()`** — `open()` wrote only the
optional out-`std::string*` and never updated `error_` on any failure branch,
including invalid codec/ASC/sample-rate/channels. Evidence from
`probe_aac_edge` / `probe_all85` before the fix:

- Closed demuxer: `ok=0 err='movie audio: demuxer is not open' lastError=''`
- Real no-audio movie `T_FAM_RULE_CUTIN.mp4`:
  `error='movie audio: movie has no audio track' lastError=''`

The a43 runtime pattern (`source_.lastError()` after `open()` returns false)
would therefore show an empty diagnostic. Fixed by a local `fail` lambda in
`open()` that assigns `error_` and calls `setError(error, msg)` on every
failure path. `seekTo()` now also records `error_` for the not-open and
invalid-time failures.

**(b) Failed seek reopen did not fail closed** — after `decoder_.close()` a
failed `decoder_.open()` set `failed_ = true` and returned false, but left
`queue_`/`queuePos_`/`finished_` untouched, so a caller that ignored the seek
error could still drain pre-seek PCM. Fixed by also setting `finished_ = true`
and clearing the queue before returning false. (Reopen failure was not
reproducible with valid media; this is defensive fail-closed hardening of a
reachable-by-API error path.)

No behavior changes were made to any valid-media decode path; all owner golden
hashes remain identical.

### 3. Adversarial AAC wrapper probe (`probe_aac_edge.cpp`)

Against `T_PRERENDER_OP_EN.mp4` (1,902 AUs; first 16 AU sizes 625, 677, 680,
1046, 1055, 858, 815, 890, 857, 819, 842, 860, 905, 767, 855, 849):

- **Every single split position** for AUs 0, 1, 5, 10 (2,998 split points):
  0 missing `needMoreInput` first pieces, 0 failed reassembled decodes, 0 PCM
  mismatches against continuous decode.
- **Three-way splits** at 4/10 × 5/10 × 6/10 .. 9/10 cut fractions across all
  16 AUs (160 triples): 0 failures, final PCM bit-exact.
- **Truncated AU followed by another AU**: feeding half of AU 5 returns
  `ok=false needMoreInput=true frames=0 error='AAC: incomplete access unit
  (need more input)'`; feeding full AU 6 next continues accumulating into the
  same pending unit (still `needMoreInput=true`) rather than discarding the
  partial AU or resyncing. This matches the documented split-AU streaming
  contract (bytes are concatenated until a decodable unit is complete); it is
  recorded here as an operational constraint: callers must treat
  `needMoreInput` as "feed the remainder of this AU" and must not skip ahead to
  the next AU, or the pending buffer will stay wedged. Not a defect in the
  wrapper itself.
- **ASC pre-decode info** (before any `decodeAccessUnit`):
  - 48 kHz mono `{0x11,0x88}` -> `info 48000/1 fs=1024 delay=1024`
  - explicit 1188 Hz mono `{0x17,0x80,0x02,0x52,0x08}` -> `info 1188/1 fs=1024 delay=1024`
  - `{0x11,0x10}` is parsed as 64 kHz stereo and decode fails closed on
    the first AU (`needMoreInput`); `open()` still succeeds because the ASC
    itself is structurally valid — consistent with the wrapper contract.
  - Note: `Mp4MovieAudioPcmSource::open()` correctly rejects the non-48 kHz
    mono configs with `unsupported sample rate` / `unsupported channel count`
    before reading PCM.

### 4. All-85 original sweep through `Mp4MovieAudioPcmSource` (independent oracle)

`probe_all85` and the new `testAllMoviesSourceSweep` decode every movie
directly with `AacDecoder` (head trim = `outputDelay + editMediaTime`, target
frames = `round(durationSeconds * 48000)`, zero-pad the encoder tail) and
compare byte-for-byte against the production `Mp4MovieAudioPcmSource`:

- 85 movies found: 84 with AAC-LC stereo 48 kHz audio, 1 with no audio
  (`T_FAM_RULE_CUTIN`), 0 non-LC, 16,642 access units, 16,916,800 total
  presented PCM frames. These totals match the owner's
  `dg_video_ps4_tests` `aac-original-movies` counters exactly.
- Metadata checks (`sampleRate`, `channels`, `frameSize`, `outputDelay`,
  `headTrimFrames`, `totalPresentationFrames`, `accessUnitCount`,
  `stats()`) matched the oracle for every movie.
- Full-length PCM compare was **byte-identical** for all 84 audio movies both
  from originals (headTrim=1024) and from the prepared pack (headTrim=2048).
- Seek matrix per movie (0.137 s, midpoint, duration−0.5 s, backward/forward
  0.75→0.25 s, past-end clamp to silent `atEnd()`): all slices bit-identical
  to the continuous reference PCM.
- Pre-fix probe result: 2,264 checks, 1 failure (the `lastError()` bug on
  `T_FAM_RULE_CUTIN`). After the fix, the expanded repo test passed 2,651
  checks with 0 failures on originals and 2,581 checks with 0 failures on the
  prepared pack.

### 5. Integration gaps on owner tip `58eb89f8`

1. **No production AAC build closure.** On `58eb89f8`,
   `scripts/ps4/ci/build-ps4-runtime.sh`,
   `scripts/ps4/ci/build-ps4-full-package.sh` and
   `.github/workflows/build-ps4.yml` each contain **0** lines matching
   `AAC|FDK|aac` (verified with `git grep` and `Select-String`). Building the
   owner tip as-is packages the fail-closed AAC stub (`aacDecoderBackend()`
   reports stub, `DG_VIDEO_ENABLE_AAC` never enabled). a47's `cf3b8af0` on
   `origin/agent-47/help-fix05` adds `libdg_aac_orbis.a`, enables
   `DG_VIDEO_ENABLE_AAC=ON`, pins/fetches FDK-AAC in CI and guards the ELF
   marker `ps4-fdk-aac-software-decode`, but that commit is not on the owner
   branch.
2. **No runtime playback wiring on owner tip.** `src/runtime/movie_audio_playback.*`
   and the VideoService movie-audio hooks exist only on a43
   (`origin/agent-43/help-fix05` `a676018f`), not on `58eb89f8`.
3. **No boot-logo presentation fix on owner tip.** a33's F1 work
   (`origin/agent-33/help-fix05` `d78ed761`) is not on `58eb89f8`.
4. **API collision between owner adapter and a43 runtime.** Syntax-only
   compile of a43's `src/runtime/movie_audio_playback.cpp` against the owner's
   `src/video/mp4_movie_audio_source.h` fails with 3 errors:
   - line 40: `cannot convert 'const std::string' to 'const dg::video::Mp4Demuxer&'`
     (`source_.open(mp4Path, &openError)`; owner API is
     `open(const Mp4Demuxer&, std::string*)` only)
   - line 55 and line 57: `'class dg::video::Mp4MovieAudioPcmSource' has no
     member named 'info'` (a43 expects a path-based source with
     `info().presentedFrames`; owner exposes `sampleRate()`, `channels()`,
     `frameSize()`, `outputDelay()`, `headTrimFrames()`,
     `totalPresentationFrames()`, `accessUnitCount()`, `stats()`).

   a47's report says the scratch merge of a44+a43+a33 kept a43's path-based
   source/test and dropped the owner's adapter/test; the owner must
   deliberately pick one source implementation and adapt the other side
   before merge.
5. **Split-AU contract not documented in the header**: the `needMoreInput`
   concatenation behavior noted in section 3 should be written into the
   `AacDecoder` API comment so callers do not treat a truncated AU as "skip to
   next AU".

## Changes

Branch `agent-34/help-fix05`, based on `58eb89f8`; commit message
"fix05: populate lastError on failed open/seek, fail closed on seek reopen;
add all-85 source oracle+seek sweep and contract tests". Two files:

- `src/video/mp4_movie_audio_source.cpp`
  - `open()`: new local `fail(message)` helper writes `error_` and the optional
    out-parameter on all failure paths (closed demuxer, no audio track,
    unsupported codec, missing ASC, decoder open failure, sample-rate/channel
    mismatch).
  - `seekTo()`: writes `error_` for not-open and invalid/non-finite time;
    on decoder reopen failure also sets `finished_ = true` and clears
    `queue_`/`queuePos_` so buffered pre-seek PCM cannot be emitted.
- `tests/video/movie_audio_source_tests.cpp` (+283 lines)
  - `testContractErrors()` (always runs, no media needed): closed-demux
    `open()` fails closed, `lastError() == error`, `!isOpen()`, `atEnd()`,
    `readPcm()` returns 0, `seekTo()` fails with matching `lastError()`,
    negative and NaN seeks rejected with `invalid seek time`; plus
    `lastError()` assertions in the real-media no-audio and seek paths.
  - `testAllMoviesSourceSweep()` (env-gated on `DG_VIDEO_ORIGINAL_DIR` or
    `DG_VIDEO_MOVIE_DIR`, skipped when AAC disabled): recursive `.mp4` scan,
    independent direct-`AacDecoder` oracle (`decodeReferenceTrack`), metadata +
    full PCM byte compare at 1024-frame chunks, seek slices at 0.137 s /
    midpoint / duration−0.5 s, backward-then-forward seek, past-end clamp,
    no-audio fail-closed check, per-movie failure count summary.
  - Kept existing tests unchanged except the added `lastError` assertions.

No changes to `aac_decoder.*`, no build-script edits, no placeholder code, no
original binaries/media committed (host libs, extracted videos, FFmpeg refs
and logs live under `C:\dgps4-a34\work\fix05_a34\` and `C:\dgps4-cache\`).

## Verification

All commands run on agent-34 host (Windows, MinGW g++), clean tree at
`58eb89f8` plus the two-file change:

```powershell
# host libs (built from pinned sources under work\fix05_a34)
# out\oh264-host\libdg_openh264.a  sha256 a3fe5980000321662d3c3baabe3454ca992315cf4fad069473d7c31115fa0c73
# out\aac-host\libdg_aac.a         sha256 0e28f4d5e7c3b96d1f4c2c5711f9449bcdad4d384961897ca4a7a973695ffb2e

cmake -S C:\dgps4-a34\repo -B C:\dgps4-a34\work\fix05_a34\build -G Ninja `
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe `
  -DDG_VIDEO_ENABLE_FFMPEG=OFF `
  -DDG_VIDEO_ENABLE_OPENH264=ON `
  -DDG_OPENH264_INCLUDE_DIR=C:/dgps4-a34/work/fix05_a34/openh264-652bdb7719f30b52b08e506645a7322ff1b2cc6f/codec/api/wels `
  -DDG_OPENH264_LIBRARY=C:/dgps4-a34/work/fix05_a34/out/oh264-host/libdg_openh264.a `
  -DDG_VIDEO_ENABLE_AAC=ON `
  -DDG_AAC_INCLUDE_DIR=C:/dgps4-a34/work/fix05_a34/fdk-aac-2.0.3 `
  -DDG_AAC_LIBRARY=C:/dgps4-a34/work/fix05_a34/out/aac-host/libdg_aac.a
ninja -C C:\dgps4-a34\work\fix05_a34\build dg_movie_audio_source_tests dg_video_ps4_tests dg_movie_audio_tests dg_movie_audio_runtime_tests dg_runtime_tests dg_ps4_boot_logo_video_tests dg_ps4_video_presentation_tests
```

Final results on the changed tree (all logs under `work\fix05_a34\`):

- `dg_movie_audio_source_tests` (no env): **PASS 10 checks, 0 failures**,
  exit 0 — includes `[contract] closed-demux open/seek fail closed + lastError ok`.
- `dg_movie_audio_source_tests` with
  `DG_VIDEO_ORIGINAL_DIR=C:\dgps4-cache\analysis\video`,
  `DG_VIDEO_MOVIE_DIR=C:\dgps4-cache\analysis\video_prepared_720\movies`,
  `DG_MOVIE_AUDIO_PCM_DIR=C:\dgps4-a34\work\fix05_a34\ffmpeg_refs`:
  **PASS 2,651 checks, 0 failures** (log `final_source_tests.log`), including
  `[all-movies] kind=originals movies=85 with_audio=84 no_audio=1
  pcm_frames=16916800 access_units=16642 failed_movies=0`.
- `dg_movie_audio_source_tests` with only
  `DG_VIDEO_MOVIE_DIR=C:\dgps4-cache\analysis\video_prepared_720\movies`:
  **PASS 2,581 checks, 0 failures**, including
  `[all-movies] kind=prepared movies=85 with_audio=84 no_audio=1
  pcm_frames=16916800 access_units=16642 failed_movies=0`.
- `dg_video_ps4_tests` with originals + prepared `movies`: **PASS 24,002
  checks**, exit 0 (log `video_ps4_tests.log`); no env: PASS 1,800 checks.
- `dg_movie_audio_tests`: no env PASS 2,623 checks, 0 failures; with FFmpeg
  9.1 refs PASS 2,755 checks, 0 failures.
- `dg_movie_audio_runtime_tests` with FFmpeg refs: **PASS 35 checks, 0
  failures**, `blocks=7602 frames=1946112 pcm_frames=1946000
  pcm_mismatches=0`.
- `dg_runtime_tests`: `checks=6694 failures=0` PASS.
- `dg_ps4_boot_logo_video_tests` with `DG_VIDEO_ORIGINAL_DIR`: **PASS 168
  checks** (log `boot_logo_tests.log`).
- `dg_ps4_video_presentation_tests`: **PASS 683 checks** (log
  `presentation_tests.log`).
- `DG_VIDEO_ENABLE_AAC=OFF` compile guard: `g++ -std=c++20 -Wall -Wextra
  -Wpedantic -fsyntax-only` on both `src/video/mp4_movie_audio_source.cpp` and
  `tests/video/movie_audio_source_tests.cpp` without FDK include dirs: exit 0
  for both (guards compile clean; new sweep prints the `DG_VIDEO_ENABLE_AAC=OFF`
  SKIP path at runtime).
- `probe_aac_edge.exe`: `split_fuzz: total=2998 badFirst=0 badSecond=0
  pcmMismatch=0`; `split_3way: total=160 bad=0`; after fix:
  `closed-open: ok=0 err='movie audio: demuxer is not open' lastError='movie
  audio: demuxer is not open'`.
- `probe_all85.exe` (owner tip pre-fix): `movies=85 withAudio=84 noAudio=1
  editNonZero=0 pcmFrames=16916800 accessUnits=16642 checks=2264 failures=1`
  (only the `lastError` failure).
- `a43` runtime compat probe: syntax-only compile of
  `origin/agent-43/help-fix05:src/runtime/movie_audio_playback.cpp` against
  the owner header failed with 3 errors (quoted in Findings §5 item 4).
- Owner build-closure grep on `58eb89f8`: AAC/FDK matches in
  `build-ps4-runtime.sh` = 0, `build-ps4-full-package.sh` = 0,
  `.github/workflows/build-ps4.yml` = 0.

### PENDING (not verified / out of scope on this host)

- Real PS4 console run (no hardware available here): Orbis FDK-AAC library
  build, OpenH264 orphan build, ELF `ps4-fdk-aac-software-decode` marker,
  boot-logo and movie playback through real AudioOut/VideoOut without crash.
- Integrated branch verification after owner merges a43 runtime + a33 F1 +
  a47 AAC closure; the merged tree must rerun the source/playback/runtime
  suites (my branch alone does not provide those integrations).

## Handoff / Next steps

- **Owner a44:** cherry-pick/merge the `agent-34/help-fix05` commit (touches
  only `src/video/mp4_movie_audio_source.cpp` and
  `tests/video/movie_audio_source_tests.cpp`, clean on `58eb89f8`). Keep the
  `lastError()`/seek fail-closed fixes and the all-85 sweep test.
- **API decision needed:** choose either owner's demux-based
  `Mp4MovieAudioPcmSource::open(const Mp4Demuxer&, ...)` or a43's path-based
  source; adapt `src/runtime/movie_audio_playback.{h,cpp}` (a43) to the chosen
  API (currently 3 compile errors against owner header) and keep one source
  test suite rather than dropping either side silently.
- **Integrate peer work deliberately:** a43 `a676018f` (runtime playback +
  VideoService hooks), a33 `d78ed761` (boot-logo presentation), a47 `cf3b8af0`
  (production AAC build closure + ELF marker guards) so the packaged build
  actually links FDK-AAC instead of the fail-closed stub.
- **Document the AAC split contract:** note in `aac_decoder.h` that
  `needMoreInput` concatenates pending bytes until a decodable AU completes;
  callers must feed the remainder of the AU and must not skip ahead.
- **Test env note for CI/peers:** `DG_VIDEO_MOVIE_DIR` must be the prepared
  `...\movies` directory, not its parent.
- **Next console unblock:** build the Orbis FDK-AAC static lib on the PS4 CI
  runner, link the merged runtime, and capture boot-logo + movie AudioOut
  evidence on hardware; until then console audio remains PENDING.

---

# fix05 — agent-34 helper round 2: AAC wrapper corrupt/truncated-AU poisoning fix + regression test

## Summary

Round 2 on branch `agent-34/help-fix05`. Merge commit `42428410` joins the
round-1 branch tip `481981cc` with owner tip `5659cee6` (owner stack through
a2 `50a60f91`, a39 movie-command routing, a33 boot-logo presentation, a43
production movie-audio path, a12 r2 loop-wrap fix, a26/a48 E2E tests). The
merge resolved the two expected conflicts by taking the owner/upstream version
of `src/video/mp4_movie_audio_source.cpp` (a43 path-based source, which already
contains the round-1 `lastError()`/seek fail-closed behavior) and deleting the
superseded `tests/video/movie_audio_source_tests.cpp` (replaced upstream by
`tests/video/mp4_movie_audio_source_tests.cpp`). Round-1 report content above
is preserved.

Confirmed and fixed a real decoder-wrapper defect in
`src/video/aac_decoder.cpp` (distinct from a42's D1/D2/D3/M1 contracts and
a12's loop-wrap A/V fix): one corrupt, truncated, or over-padded access unit
was buffered as an "incomplete access unit", and every following complete AU
was appended to that poisoned pending buffer and reported `needMoreInput`
(not OK, not a hard error) until the 16-piece / 32 KiB budget expired; the AU
that triggered the budget was then also dropped. On the original EN boot logo,
corrupt AU4 made valid AU5..AU11 all fail with
`AAC: incomplete access unit (need more input)` (old wrapper swallows up to
15 good AUs plus the budget-triggering AU; evidence
`reports/evidence/fix05/agent34/round2/probe_aac_before_fix.txt`).

Fix (portable C++17, no platform assumptions): when combined pending+new
bytes fail to decode, replay the clean history state and try the new bytes
alone; if they decode as a complete AU, the pending bytes were corrupt/stray,
so discard them and return the new AU's real PCM with
`discardedPending=true`. When pending bytes exceed the piece or byte budget,
abandon them and treat the call's bytes as a fresh AU instead of dropping
them too. Every non-OK return now replays history, so the FDK handle is
always clean at entry. Split/truncated AU completion (D2: 2-way and 3-way
split bit-exact) is unchanged.

Added regression test `ps4_aac_corrupt_resync` (6 scenarios A–F) with a
skip-corrupt-AU reference decoder as bit-exact oracle: **PASS** (293 new
checks; `dg_video_ps4_tests` PASS 5130 checks). Negative control against the
owner base `aac_decoder.cpp`: **rc=1, 55 failures**, all in the new test. All
five host suites re-run on the 85 original movies: **PASS**, golden hashes
unchanged. PS4/Orbis rebuild and hardware verification remain **PENDING**
(this helper session ran host verification only; no console hardware).

## Findings

1. **Corrupt AU poisoning (confirmed, fixed).** Old `decodeAccessUnit`
   (`src/video/aac_decoder.cpp` at owner base `5659cee6`) treated every
   `tryDecode` failure with `pending.empty()` and `size <= 32768` as a
   truncated/split AU: it stored the bytes in `pending`, replayed history and
   returned `needMoreInput=true`. On the next call it appended the new bytes
   to `pending` and retried the combined buffer; any failure again returned
   `needMoreInput=true` without an error, so a caller streaming complete AUs
   saw valid AUs reported as incomplete and received no PCM. At
   `pendingPieces >= 16` or combined size > 32768 it cleared `pending` and
   returned the hard error `access unit did not complete (truncated or
   corrupt)` **while dropping the current call's bytes as well**.
   Old-code probe on `T_PRERENDER_OP_EN.mp4` (AAC-LC 48 kHz stereo, 1902 AUs):

   ```text
   A corrupt AU4: ok=0 needMore=1 frames=0 err='AAC: incomplete access unit (need more input)'
   A valid AU5..AU11: ok=0 needMore=1 frames=0 same=0 err='AAC: incomplete access unit (need more input)'
   B truncated AU4 (844/1055): ok=0 needMore=1 frames=0 err='...incomplete...'
   B valid AU5..AU11: ok=0 needMore=1 frames=0 same=0 err='...incomplete...'
   C valid AU5+1000/10000/30000 zeros: ok=0 needMore=1 (poisons next AU6)
   ```

   Production `Mp4MovieAudioPcmSource` fails closed on the first `!status.ok`
   (so it did not emit fabricated PCM), but the wrapper contract itself was
   wrong for any caller that continues after a non-OK status, and the 16th
   piece's data was silently discarded even after the budget expired.

2. **FDK-AAC v2.0.3 error codes cannot distinguish a split prefix from a
   corrupt AU (why the fix uses a resync heuristic).** Raw AAC-LC (`TT_MP4_RAW`,
   MP4 AudioSpecificConfig, no ADTS length/framing) presents each packet as a
   self-contained byte blob, so FDK has no way to know intended packet length.
   Raw probe (`probe_fdk_responses.txt`):
   - half AU4 prefix -> `DecodeFrame` `OTHER`; truncated 80% -> `DECODE_FRAME_ERROR`;
   - bit flips at offsets 0/1/2/4/10/300 -> `UNSUPPORTED_PREDICTION`/`OTHER`/
     `DECODE_FRAME_ERROR`/`INVALID_CODE_BOOK`;
   - valid AU4 + 1/100/1000/10000/30000 trailing zero bytes -> `PARSE_ERROR`;
     +40000 bytes -> `aacDecoder_Fill` `AAC_DEC_UNKNOWN` (internal capacity);
   - FDK's own decoder handle recovers cleanly on the next valid packet
     (`then valid AU5: dec=OK`), proving the poisoning/loss was the wrapper's
     pending-buffer logic, not FDK state corruption.
   Therefore the wrapper keeps D2's buffering behavior on the failing call and
   resolves prefix-vs-corrupt on the next call: try combined first (split),
   then the new bytes alone from replayed history (resync if that decodes).

3. **Budget exhaustion previously dropped the triggering AU.** Even when the
   pending buffer was abandoned, the call's bytes were thrown away. The fix
   clears pending and falls through to fresh-AU handling for the current call,
   so a complete valid AU that arrives at the budget boundary decodes and
   reports `discardedPending=true`. Byte and piece budgets remain bounded
   (`kMaxPendingBytes=32768`, `kMaxPendingPieces=16`).

4. **History/state invariant.** After the fix every non-OK return leaves
   `pending` contents coupled with a handle replayed to the decoded history
   (`replayHistory` after failed decode; previously the first oversized
   `tryDecode` failure returned without replaying). This keeps subsequent
   split recovery bit-exact even after a resync (test scenario F).

## Changes

Base: `origin/agent-44/fix05` @ `5659cee6`; branch `agent-34/help-fix05`
(`42428410` merge, then fix commit). Files touched in the fix commit:

| File | Change |
| --- | --- |
| `src/video/aac_decoder.h` | `AacDecodeStatus::discardedPending` documented; `decodeAccessUnit` contract updated for resync/budget fallback. |
| `src/video/aac_decoder.cpp` | Rewrote pending handling in `decodeAccessUnit`: combined-first, replay+standalone resync (`discardedPending=true`), budget fallback to fresh AU, replay history on oversized hard failure, invariant comment, `<utility>` include for `std::move`. |
| `tests/video/aac_decode_tests.cpp` | New `testPs4AacCorruptResync` (scenarios A–F) with skip-AU4 reference oracle. |
| `tests/video/ps4_test_main.cpp` | Declare/run `ps4_aac_corrupt_resync`. |
| `reports/evidence/fix05/agent34/round2/` | Probe sources/outputs (`probe_aac.cpp`, `probe_fdk.cpp`, before/after probe text), before-fix failing log excerpt, after-fix summary, `host_tests_summary.txt` (no original media included). |
| `reports/helpers/fix05-agent-34.md` | This round-2 section appended to round-1 report. |

No changes to `Mp4MovieAudioPcmSource`, `MovieAudioPlayback`, `VideoService`,
OpenH264 hook, demuxer, or build scripts.

## Verification

Host: Windows MinGW g++ 14.2.0, CMake 3.31.6, Ninja 1.13.2; worktree
`C:\dgps4-a34\work\a34-r2`; build `C:\dgps4-a34\work\fix05_r2\build` configured
with `-DDG_BUILD_TESTS=ON -DDG_VIDEO_ENABLE_FFMPEG=OFF
-DDG_VIDEO_ENABLE_OPENH264=ON -DDG_VIDEO_ENABLE_AAC=ON` against pinned real
libs: `libdg_aac.a` sha256 `0e28f4d5…` (FDK-AAC v2.0.3), `libdg_openh264.a`
sha256 `a3fe5980…` (OpenH264 v2.6.0). Test env
`DG_VIDEO_ORIGINAL_DIR=C:\dgps4-cache\analysis\video` (85 original movies).

Build (rc=0):

```powershell
ninja dg_video_ps4_tests dg_movie_audio_tests dg_movie_audio_source_tests `
      dg_movie_audio_playback_tests dg_movie_audio_runtime_tests dg_video_tests
```

| Suite | Result |
| --- | --- |
| `dg_video_ps4_tests` | **PASS 5130 checks** (rc=0); new test sub-lines: A corrupt AU4 -> AU5..11 all ok bit-exact (resync at AU5); B truncated AU4 -> AU5/AU6 ok bit-exact; C AU4+zeros(1/1000/30000) -> AU5/AU6 ok bit-exact; D 16-piece budget exhaustion -> AU5 resync ok, AU6 ok; E 32KiB byte budget exhaustion -> AU5 resync ok, AU6 ok; F post-resync split AU6/AU7 bit-exact. `[ OK ] ps4_aac_corrupt_resync`. |
| `dg_video_ps4_tests` original-media lines | `aac-original-movies: movies=85 with_audio=84 without_audio=1 non_lc=0 failed=0 access_units=16642 pcm_frames=16916800 hash64=57d6d32059f9047e` (unchanged); `original-movies: movies=85 failed_movies=0 bframe_movies=1 frames_decoded=1665` (unchanged). |
| `dg_video_tests` | **PASS: 1117 checks** (rc=0). |
| `dg_movie_audio_tests` | **PASS 2623 checks, 0 failures** (rc=0). |
| `dg_movie_audio_source_tests` | **checks=13316 failures=0** (rc=0). |
| `dg_movie_audio_playback_tests` | **checks=9721 failures=0** (rc=0); `playback_originals: logo frames=1946000 grains=7602 sha256=ca3949c3314757d852d583cf57f9c8bd7276e61bba0c37920c0420dfcc2b7ecc` (unchanged). |
| `dg_movie_audio_runtime_tests` | rc=0, `[SKIP] DG_MOVIE_AUDIO_PCM_DIR not set` (FFmpeg PCM reference dir absent on this RDP, same as baseline). |

Negative control (same new test compiled against owner base `aac_decoder.cpp`):
saved fixed source, restored `HEAD:src/video/aac_decoder.cpp`, rebuilt
`dg_video_ps4_tests`, ran with `DG_VIDEO_ORIGINAL_DIR` -> **rc=1,
`FAIL 5130 checks, 55 failure(s)`**, all 55 failures in
`[ps4_aac_corrupt_resync]` (first:
`A AU 5 after corrupt AU4: AAC: incomplete access unit (need more input)`).
Restored fixed source, forced recompile of `aac_decoder.cpp.obj`, reran ->
**PASS 5130 checks rc=0**. Before-fix excerpt in
`reports/evidence/fix05/agent34/round2/dg_video_ps4_tests_before_fix_summary.txt`;
full per-suite details in `.../round2/host_tests_summary.txt`.

Probe artifacts (re-running against original logo, no game files committed):
`probe_aac_before_fix.txt` (old wrapper: AU5..11 poisoned),
`probe_aac_after_fix.txt` (new wrapper: AU5..11 all `ok=1`; AU5/6 differ from
continuous decode because corrupt AU4 is skipped, AU7..11 match continuous
reference; regression test asserts bit-exact against the skip-AU4 oracle),
`probe_fdk_responses.txt` (raw FDK error-code survey).

Limitations / not verified here:
- Orbis cross-build/ELF/PKG not rebuilt in this round; the changed files are
  host/Orbis-shared C++ (`aac_decoder.cpp/.h`) using only existing FDK symbols
  (`aacDecoder_Fill/DecodeFrame/Close/Open/ConfigRaw/SetParam/GetStreamInfo`) —
  symbol closure unchanged, but final ELF/PKG refresh is owner/CI work.
- No PS4 hardware: console playback, GNM present, AudioOut callback cadence
  remain **PENDING**.
- `dg_movie_audio_runtime_tests` PCM-golden portion skipped (absent
  `DG_MOVIE_AUDIO_PCM_DIR`); covered by owner/a43/a2 evidence, unchanged by
  this fix.

## Handoff / Next steps

- **Owner a44 / integrator:** merge `agent-34/help-fix05` (fast-forward-able
  over `481981cc` -> `42428410` merge of your `5659cee6` -> fix commit; no
  changes outside `src/video/aac_decoder.{h,cpp}`, `tests/video/
  aac_decode_tests.cpp`, `tests/video/ps4_test_main.cpp`, this report and
  small evidence files). Rebuild the Orbis GNM+OpenH264+FDK-AAC ELF/PKG so the
  next console candidate contains the wrapper fix; closure symbols are
  unchanged (`aacDecoder_*` call set identical).
- **Reviewers:** `discardedPending` is informational (`ok=true`); callers that
  require strict unbroken timelines can fail closed on it, while
  `Mp4MovieAudioPcmSource` remains fail-closed because the corrupt AU itself
  returns `ok=false, needMoreInput=true` on its own call. D2 split contract
  unchanged.
- **Remaining console work (PENDING, needs hardware):** PS4 boot of the
  refreshed PKG, GNM present, AudioOut callback cadence, real boot-logo and
  packaged-movie playback with the original media staged under `/app0`.
- **Parity rows:** after this fix05 helper delivery, proceed to the assigned
  P93-42 / P95-27 rows in `docs/ps4/P93_P95_BIG_TEAM_SPLIT.md` when scheduled
  by the board.
