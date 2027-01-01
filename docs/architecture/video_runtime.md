# Runtime video service (`src/runtime/`, task r21)

Status: implemented and host-tested. Builds standalone (`tests/runtime`) and as
part of the root CMake project (`dg_video_runtime` library + `dg_runtime_tests`;
the r11 host executable target is `dg_runtime`).
No original movie payloads are committed: tests generate compact synthetic
manifest/DGFV clips in temporary directories, and the committed e10 manifest is
validated directly from `analysis/video/prepared_movies_manifest.json`.

## 1. Components

| File | Responsibility |
| --- | --- |
| `src/runtime/sha256.{h,cpp}` | Self-contained SHA-256 (hex digest) for manifest file hash and pack digest. |
| `src/runtime/video_manifest.cpp` | `dgps4.prepared-movies.v1` JSON model, strict parser, validator and e10 pack-digest computation. |
| `src/runtime/video_catalog.cpp` | `MovieCatalog` lookup tables and `resolvePreparedMoviePath()` (`/app0/movies/...` -> filesystem path). |
| `src/runtime/video_service.{h,cpp}` | `VideoService` lifecycle/fade/audio-clock/renderer-uploader integration. |
| `tests/runtime/runtime_tests.cpp` | SHA-256, manifest validation mutations, 85-movie catalog/key coverage, path resolution. |
| `tests/runtime/service_tests.cpp` | Headless lifecycle, fades, looping, errors, PS4 hook backend, software-renderer uploads. |
| `tests/runtime/audio_tests.cpp` | All five audio sync modes against synthetic manifests/clips. |

`dg_video_runtime` links `dg_avsync dg_video dg_render dg_text` (and transitively
`dg::audio`/`dg::platform` through `dg_avsync`). `scripts/build_runtime_host.*`
builds and runs the standalone `dg_runtime_tests` suite.

## 2. Prepared manifest (`dgps4.prepared-movies.v1`)

The model mirrors the e10 output in `analysis/video/prepared_movies_manifest.json`:

- `source_manifest { schema, path, sha256, videos }`,
  `output { out_dir, movies_subdir, name_pattern, app0_prefix, index_range,
  payload_committed }`, `summary { inputs, outputs, passed, failed, escalated,
  input_audio_tracks, input_bytes, output_bytes, output_ratio,
  input_duration_seconds, output_duration_seconds, wall_seconds, actions,
  output_resolutions, output_video_profiles, checks, pack_digest_sha256,
  pack_digest_recipe }`.
- Each `videos[]` entry (`PreparedMovieInfo`): `index`, `filename`, `category`,
  `source_relpath`, `logical_id`, `output_relpath`, `app0_path`, `action`,
  `e04_action`, `e04_reasons`, `input`/`output` stream metadata (`bytes`,
  `sha256`, dimensions, codec/profile/level/pix_fmt, `fps_rational`/`fps`,
  `nb_frames`, duration, bitrate, `faststart`, `has_audio`, audio stream
  metadata, output-only `has_ctts`/`sync_samples`/`top_level_boxes`), `verify`
  flags (`probe`, `decode`, `faststart`, `frames`, `fps`, `duration`, `audio`,
  nullable `no_ctts`), `ffmpeg_args` and `ok`/`errors`.
- `PreparedVerifyInfo::noCtts` is tri-state: `-1` = null (not checked for
  preserved copies/remuxes), `0` = false, `1` = true.

Committed canonical manifest checked by the tests (fix09, 2027-01-01;
`policy=uniform720`, 2-space pretty JSON with CRLF pinned in `.gitattributes`):

- 85 movies, schema `dgps4.prepared-movies.v1`, 292,017 bytes,
  SHA-256 `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`.
- Pack digest `a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa`.
- Actions: `transcode=85` (all 1280x720 High@L4.0, faststart, `ctts`-free;
  index 0 letterboxed on the 720p canvas, index 51 `-an` video-only); total
  output 118,386,369 bytes; `summary.escalated=0`.
- Categories: `Event=14`, `Fam=54`, `Logo=3`, `Player=14`; 84 output audio
  tracks; resolutions `1280x720=85`; boot logos 68/69/70 are 1280x720 24 fps
  973 frames 40.541667 s AAC-LC 48 kHz stereo (EN/JP/SC).
- `summary.checks` counts: `probe_ok=85`, `faststart_ok=85`, `decode_ok=85`,
  `frames_ok=85`, `fps_ok=85`, `duration_ok=85`, `audio_ok=85`,
  `no_ctts_ok=85` (zero-valued check counters are kept in the derived map so
  compact manifests compare equal too).
- The superseded pre-fix09 `action` manifest (18 copy + 1 remux + 66
  transcode) is no longer shipped; `policy=uniform720` above is canonical (see
  `docs/ps4/movie_preparation.md`, `reports/tasks/fix09.md`, and
  `tools/assets/check_movie_pins.py` which verifies these pins).

Validation (`validatePreparedMovieManifest` / `parsePreparedMovieManifest` /
`loadPreparedMovieManifest`) checks schema, `index` contiguity and uniqueness,
lookup-key uniqueness, path conventions, stream metadata consistency
(dimensions/fps/duration/audio), verify flags, per-entry `ok`/errors, summary
totals and optionally the pack digest:

```
SHA-256 over lines (manifest order):
  "<index>\t<action>\t<input.sha256>\t<output.sha256>\t<output.bytes>\n"
```

`PreparedManifestValidationOptions` defaults to `expectedVideoCount=85`,
`computePackDigest=true`, `requireAllVerified=true`; compact test manifests
set `expectedVideoCount=0`. `ManifestValidationReport` records all errors
(truncated to 100), counts by category/action/resolution, totals, computed vs
declared digest, manifest bytes and SHA-256; `formatManifestValidationReport()`
renders a deterministic text report. JSON parsing uses strict
`dg::text::parse_json` (duplicate keys/trailing commas/comments rejected) and
fills `*out` best-effort when validation fails.

## 3. Movie catalog and path resolution

`MovieCatalog::build(manifest, out, error)` rejects empty manifests, missing
required fields and duplicate indices/filenames/logical IDs/app0 paths/output
relpaths/source relpaths. Lookup methods:

- `byIndex`, `byFilename` (exact then ASCII case-insensitive),
  `byLogicalId` (exact then case-insensitive), `byApp0Path`,
  `byOutputRelpath`, `bySourceRelpath` (exact then case-insensitive).
- `find(key)` auto-detects: numeric index (`"0".."84"`); UE logical object path
  (`/Game/...`, accepting `.uasset`, `.mp4` and `Name.Name` forms);
  `/app0/...`; source pak-relative path containing `/Content/`; output relpath
  (e.g. `movies/movie_07.mp4`) or app0 path; original filename (case-insensitive)
  or basename of a longer path; filename stem without `.mp4`; then case-insensitive
  logical ID. Input is trimmed and backslashes are normalized for slashed checks.
- `byCategory(name)` is case-insensitive and returned in manifest index order;
  `categories()` preserves first-seen order (`Event`, `Fam`, `Logo`, `Player`);
  `categoryCounts()` returns display-name counts.

`resolvePreparedMoviePath(movie, VideoPathConfig{app0Root, app0Mount="/app0"})`
validates `app0Mount` (starts with `/`), rejects empty/NUL/backslash/drive-
qualified/absolute `output_relpath`, empty/`.`/`..` components, and any
`app0_path` not equal to `app0Mount + "/" + output_relpath`. It joins the
validated components under `app0Root` and verifies the normalized result stays
inside the root. A missing payload file is not a resolution error:
`ok=true` with `exists=false` (the backend then fails to open it). `preload()`
fails cleanly if `app0Root` is empty because payloads are not committed.

## 4. `VideoService` API

Construction: `VideoService(VideoServiceConfig)`. The constructor owns an
`AudioMasterClock` (using `audioMasterTimer` when supplied), a
`VideoAudioClockBridge`, a `HostAudioClock` and a `Ps4AudioOutClock`; it
validates `ps4AudioConfig` at construction and stores any error for preload.
If `config.uploader` is set it wins; otherwise `config.renderer` (which must
outlive the service) causes the service to own a `RendererVideoUploader`.

Key configuration fields: `paths`; `backend` (`Auto`, `HostSource`,
`HostDgfv`, `HostDirectory`, `Ps4Decode`, `Custom`); `ps4Decoder`,
`ps4HookFactory`; `hostHints`; `sourceFactory`; `renderer`/`uploader`;
`audioSync` (`None`, `AudioMaster` default, `HostAudioClock`,
`Ps4AudioOutClock`, `External`); `audioMasterConfig`/`audioMasterTimer`;
`ps4AudioConfig`; `externalAudioClock`; `advanceAudioMasterInUpdate` (default
true); `defaultPlayback`; `defaultFadeInSeconds` (default 0).

Manifest/catalog: `loadManifest(path, report, error)` validates then replaces
the catalog; `setCatalog(catalog)` stops any active movie first;
`catalog()`, `hasCatalog()`, `setPathConfig(paths)`.

Lifecycle methods:

- `preload(key, options, error)` / `preload(key, error)`: closes any previous
  movie (releasing its texture/clocks), checks configuration (uploader/renderer
  initialized, catalog, PS4 audio config, external clock, playback options),
  resolves the key and source, opens the d11 `VideoPlayer` paused at t=0
  (`autoplay` is forced off), and calls `player.update(0.0)` to upload frame 0.
  Success enters `Ready` with `opacity=0`; any failure enters `Error` with
  `lastError()` containing `video preload failed: ...` and increments
  `preloadFailures`. `stats.framesPresented` includes the preload frame upload.
- `play(fadeInSeconds=-1)`: `-1` uses `defaultFadeInSeconds`; `0` enters
  `Playing` at opacity 1; `>0` enters `FadingIn` from opacity 0. Resumes from
  `Paused`, restarts from `Ended` at t=0 with a fresh loop allowance, cancels a
  `FadingOut` (opacity 1 / `Playing` or `FadingIn`) and starts the audio clock.
  Invalid from `Idle`/`Error`, invalid fade values (NaN/`<-1`/infinite).
- `pause()`: valid from `Playing`, `FadingIn`, `FadingOut` (and no-op true
  from `Paused`); pauses player/audio clock, cancels fades and shows opacity 1
  in `Paused`. Returns false from `Idle`/`Error`/`Ready`/`Ended`.
- `stop()`: closes player (uploader `onVideoClosed` releases texture), pauses
  audio hooks, clears `lastError` and returns to `Idle`; false if already
  `Idle`/`Error`.
- `fadeOut(seconds, stopAfter=true)`: valid from `Ready`, `Playing`,
  `FadingIn`, `Paused`, `FadingOut`; invalid from `Idle`/`Error`/`Ended` or
  for negative/non-finite seconds. Playback continues if playing; a paused
  movie stays paused. Retargeting while already `FadingOut` does not increment
  `fadeOutStarts`. `seconds=0` completes immediately. On completion:
  `stopAfter=true` stops to `Idle` and sets `stoppedAfterFadeOut`; otherwise
  opacity stays 0 and the state follows the player (`Playing`/`Paused`/
  `Ended`).
- `seek(seconds)`: requires an open movie and finite seconds; the d11 player
  clamps to `[0, duration]`. From `Ended` the service returns to `Paused`
  (opacity 1) and pauses the audio clock. Target frame uploads on the next
  `update()` (including `dt=0` while paused).
- `setLooping`, `setLoopCount`, `setPlaybackRate` (also updates the audio
  master clock rate), `setAudioAvailable` (re-anchors `Ps4AudioOutClock` when
  re-enabled; recorded for the next preload in other modes).
- `update(deltaSeconds)`: see section 6.
- Accessors: `state`, `isActive`, `isPlaying`, `isFading`, `isPreloaded`,
  `opacity`, `positionSeconds`, `durationSeconds`, `currentFrameIndex`,
  `hasAudioTrack`, `videoInfo`, `playbackStats`, `playbackOptions`,
  `currentMovie`, `currentPath`, `currentKey`, `currentUri`, `player`,
  `textureId`, `rendererUploader`, `activeUploader`, `activeAudioClock`,
  `audioMasterClock`, `audioBridge`, `hostAudioClock`, `ps4AudioClock`,
  `stats`, `lastError`, and deterministic `makeReport()`.

Ownership/lifetime: the service owns the player and its sources; an injected
uploader, renderer, timers, external clock and objects referenced by
`sourceFactory`/`hostHints` are caller-owned and must outlive use. No threads
are created.

## 5. Backends and audio clocks

Backend selection in `createSource()`:

- `Auto`: uses `Custom` when `sourceFactory` is set; otherwise `Ps4Decode` when
  `__ORBIS__`/`__PS4__`/`DG_TARGET_PS4` is defined, else `HostSource`.
- `HostSource`: `openHostSource(path, hostHints)` (DGFV magic-file or directory).
- `HostDgfv`: `openDgfvFileSource(path)`.
- `HostDirectory`: `openHostDirectorySource(path, hostHints)`.
- `Ps4Decode`: `createPs4VideoDecodeSource(hook, decoderConfig)` with
  `decoderConfig.streamUri = filesystemPath`; the hook comes from
  `ps4HookFactory()` or `createPs4VideoDecodeHook()`.
- `Custom`: `sourceFactory(movie, resolved, error)`.

Audio sync modes (`AudioSyncMode`):

- `None`: no clock passed to the player (wall clock only).
- `AudioMaster`: owns `AudioMasterClock` + `VideoAudioClockBridge`; preload
  resets the clock to 0, sets audio availability to `hasAudio && runtime
  audioAvailable`, enables the bridge for audio-bearing movies and passes it to
  the player. Play starts the clock if stopped, pause pauses it, seek forwards
  `onSeek`. `update()` advances `audioMasterClock().update()` first when
  `advanceAudioMasterInUpdate` is true (disable if another owner such as r09
  `PresentationScheduler` drives it).
- `HostAudioClock`: owned `HostAudioClock`; the service resets/pauses/resumes
  it and the caller (host audio mixer) calls `hostAudioClock().advance(seconds)`.
- `Ps4AudioOutClock`: owned s05 device-timeline clock; anchored at 0 on
  preload when audio exists, played/paused by the service, fed by the PS4
  audio sink via `submitGrain()`, and marked unavailable with a reason when
  there is no audio track or audio is disabled.
- `External`: requires `config.externalAudioClock`; the caller owns
  availability/playing/media time. The service passes it to the player for
  audio-bearing movies and forwards `onSeek()` via d11; it never mutates the
  external clock's flags.

## 6. Update order and timing behavior

`update(dt)` treats non-finite and negative `dt` as 0. In `Idle`/`Error` it
returns `active=false` and `frameIndex=kInvalidFrame`. For a loaded movie:

1. `AudioMaster` mode only: `audioMasterClock().update()` (unless disabled),
   incrementing `stats.audioMasterUpdates`.
2. d11 `player.update(playerDt)`, where `playerDt = dt` only when the player
   is `Playing` and 0 otherwise (paused updates still upload a seek-pending
   frame). Service aggregates `framesPresented`, `framesDropped`, `loops`,
   `uploadFailures`, and `audioDrivenUpdates`/`wallDrivenUpdates`/
   `audioFallbackUpdates` from `clockSource`.
3. Fade envelope in real (wall) seconds, independent of playback rate:
   fade-in ramps `fadeFromOpacity -> 1` (`opacity = from + (1-from)*t`);
   fade-out ramps `fadeFromOpacity -> 0` (`opacity = from*(1-t)`). Completion
   triggers when `elapsed + 1e-9 >= duration`; fade-ins finish at opacity 1
   and enter `Playing`; fade-outs complete per `stopAfter`.
4. End-of-stream detection: once the player enters `Ended`, pause the audio
   clock, increment `stats.ends`, and report `ended=true` once (`endReported_`
   prevents duplicates). From `Playing`/`FadingIn` the service enters `Ended`
   and holds the last frame at opacity 1 (a cut-short fade-in does not count as
   a fade-in completion). A `FadingOut` movie remains `FadingOut` until its
   envelope completes, then resolves to `Ended` (stopAfter=false) or `Idle`
   (stopAfter=true).

`update()` gives `VideoServiceUpdateResult` with player update data,
`framePresented`, state transition fields, opacity, position/duration, fade
completion flags, `ended`, frame index and owned `textureId`.

## 7. Renderer uploader integration

When no injected uploader is provided, `VideoService` owns
`dg::avsync::RendererVideoUploader(config.renderer)`. Frame 0 uploads during
preload (creating the texture), subsequent presented frames update it, and
`player.close()`/`stop()`/re-preload call `onVideoClosed()`, releasing the
texture. `textureId()` exposes the owned texture; with an injected uploader it
returns `kInvalidTexture` and the caller owns the texture lifecycle. Upload
failure sets `lastError` and increments `stats.uploadFailures`.

## 8. Tests and verification

- Standalone: `cmake -S tests/runtime -B build/runtime-host -G Ninja
  -DCMAKE_BUILD_TYPE=Release && cmake --build build/runtime-host && ctest
  --test-dir build/runtime-host --output-on-failure` (or
  `scripts/build_runtime_host.ps1` / `.sh`).
- Root build: `cmake -S . -B build/host -DDG_BUILD_TESTS=ON` then CTest
  includes `dg_runtime_tests`.
- Current suite: 6701 checks, 0 failures across foundation/manifest/catalog/
  path resolution, lifecycle, fade/loop/error, renderer-upload and audio-clock
  groups; committed manifest SHA-256 and pack digest are asserted above.

## 9. Handoff and remaining PS4/hardware verification

For **r12** (real-data boot-to-title runtime slice):

- Configure `VideoServiceConfig.paths.app0Root` to the staged `/app0` root
  (host: prepared-pack output directory; PS4: `/app0`), call
  `loadManifest("analysis/video/prepared_movies_manifest.json", ...)` against
  the validated canonical manifest; in the packaged single-movie layout the
  same file ships at `/app0/movies/prepared_movies_manifest.json` (staged once
  by `scripts/ps4/package_full.py`, with the 85 payloads at
  `/app0/movies/movie_XX.mp4`). The runtime probe order already checks
  `/app0/movies/prepared_movies_manifest.json` first; `/app0/assets/video/` is
  never populated (asset registry mounts with `validate_loose_on_mount=false`
  because no video is read through the AssetRegistry). Then drive `update(dt)`
  from the fixed loop and render using `textureId()` (owned uploader) or the
  injected uploader's texture.
- Use `catalog().find()` with original filenames/logical IDs/categories, or
  `byCategory()` for boot/logo/Event/Fam sequences. Preload before showing,
  `play(fade)` for logo/movie transitions, `fadeOut()` to return to UI, and
  `stop()`/`setCatalog()` on state changes.
- Choose the audio hook that matches the active mixer: `AudioMaster` with
  `PresentationScheduler` (`advanceAudioMasterInUpdate=false` if r09 advances
  the clock), `HostAudioClock` for the host mixer, or `None` for headless
  slices. `makeReport()` provides deterministic diagnostics for golden/CI
  traces.

For **s10** (PS4 VideoOut presenter integration):

- Wire a real GNM `Renderer` or a custom `VideoFrameUploader` (for example the
  s05 `Ps4VideoOutUploader` path) into `config.renderer`/`config.uploader`.
  Keep the direct-memory/VideoOut presenter and the GNM texture path mutually
  consistent: `RendererVideoUploader` expects RGBA8 `createTexture`/
  `updateTexture` support; an injected uploader bypasses it.
- Use `backend = Ps4Decode` with s05's `createPs4VideoDecodeHook()` and the
  prepared H.264 movies from `/app0/movies/movie_XX.mp4` (canonical uniform720:
  85/85 1280x720 High@L4.0); use
  `Ps4AudioOutClock` with the real `sceAudioOut` sink or `AudioMaster` if the
  r09 scheduler feeds samples. Ensure `app0Root` resolves to the packaged
  `/app0`.
- Still unverified on hardware: real PS4/OpenOrbis compile/link of
  `dg_video_runtime` with the GNM/VideoOut/audio libraries, FFmpeg/decoder frame
  delivery and timing on console, actual 85-movie payload playback from
  `/app0/movies`, GNM texture upload format/performance, VideoOut flip
  synchronization and audio-clock drift under load. None of these can be
  confirmed by the host-only synthetic DGFV tests.
