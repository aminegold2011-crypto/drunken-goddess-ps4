# PS4 AudioOut smoke (task p64)

Real, host-testable PS4 audio smoke path built on the recovered `dg_audio`
library (`src/audio/ps4_audio_out_backend`) and real converted WAV assets from
the original game (`tools/audio`). It exercises 48 kHz S16 stereo output
through `sceAudioOut` (OpenOrbis `libSceAudioOut`), cue playback through the
real `CueController`/`Mixer`/`ConvertedWav` path, volume/fade/loop/queue
control, and the audio-sample clock hook used for video sync.

Status: **host verified with the real converted WAVs; PS4 ELF/OELF/eboot and
fake PKG build reproducibly via CMake + OpenOrbis v0.5.4. Console (PS4
hardware) execution is PENDING — see [Console-only verification](#console-only-verification).**

## What is exercised

| Layer | Code | Verified on host | Built for Orbis |
|---|---|---|---|
| Real converted WAV decoding (`ConvertedWav` / `WavAssetProvider`) | `src/audio_smoke/src/wav_asset_provider.cpp` | yes — 5 real WAVs, 3,051,964 frames, sha256-checked | yes |
| Cue/format/loop/queue control (`CueController`) | `src/audio` (unchanged) | yes — BGM loop, SE loop, SE one-shot, voice primary + queued voice | yes |
| Mixer + bus gain/mute + fade + resample (`Mixer`) | `src/audio` (unchanged) | yes — bit-exact reference comparison | yes |
| Runtime thread + command queue + clock | `src/audio/ps4_audio_out_backend/ps4_audio_runtime.cpp` | yes — pause/resume/seek/stop-all/telemetry | yes |
| 48 kHz stereo S16 1024-frame device path | `Ps4AudioOutBackend` (`ps4_audio_out.cpp`) | host blocking fake device; PS4 branch calls `sceAudioOutInit/Open/Output/SetVolume/Close` | yes — links `libSceAudioOut.so`, imports `sceAudioOut*` |
| Smoke runners | `src/audio_smoke/src/{smoke_host,smoke_ps4,smoke_main}.cpp` | host runner | PS4 runner (`#if defined(__ORBIS__)`) |

No stub device is used for the PS4 build: the smoke links the real
`src/audio` `dg_audio` library whose `__ORBIS__` branch calls
`sceAudioOutOpen(ORBIS_USER_SERVICE_USER_ID_SYSTEM, ORBIS_AUDIO_OUT_PORT_TYPE_MAIN,
portNo, 1024, 48000, ORBIS_AUDIO_OUT_PARAM_FORMAT_S16_STEREO)` and
`sceAudioOutOutput`. On the host build, the same backend uses the library's
`FakePs4AudioOutDevice` (blocking 4-block queue) so the exact same runtime,
mixer and cue path can be measured and captured.

## Real asset subset

`data/audio/audio_smoke_assets.json` (`dgps4.audio_smoke_assets/v1`, 2,530 B)
selects five real converted WAVs present in the decoded cache
(`C:\dgps4-cache\analysis\audio\decoded`, verified against
`analysis/audio/extracted_manifest.json`). The WAVs themselves are original
game media and are **never committed**; they are staged into the gitignored
`build/audio_smoke_assets/` (or the PKG staging tree) by
`tools/audio/prepare_audio_smoke_assets.py`, which checks each decoded WAV's
header, frame count, byte size and sha256 before copying it and writing the
5-record `audio_smoke_assets.tsv` the smoke binary reads.

| asset_id | role | wav_path | frames | ch | bytes | sha256 |
|---|---|---|---|---:|---:|---|
| `bgm/bgm150_2` | `bgm_loop` (`CS_Battle_Lose` ref) | `BGM/bgm150_2.wav` | 2,924,308 | 2 | 11,697,276 | `8723f376992ea1b0bebd88cf34c8b9b5109ea9e7be9dca925b3c780023a33877` |
| `se/ClickButton` | `se_loop` | `SE/ClickButton.wav` | 11,520 | 2 | 46,124 | `76ecda2cb77a142699091a0e148ee1b6ac2796985208d9c7bd1d192863ab3575` |
| `se/TextNext` | `se_oneshot` | `SE/TextNext.wav` | 9,000 | 2 | 36,044 | `0f77d286b0be1183eec4d2a71c4adeddef300cb088f37537d006da730705a14e` |
| `voice/BATTLE_B-CONFIRM_PHASE000_000` | `voice_primary` (`CS_Battle_Bottle_Confirm` ref) | `Voice/BATTLE_B-CONFIRM_PHASE000_000.wav` | 27,008 | 1 | 54,060 | `d6d6a07ad1268a8241272ae29adae76b19294d188ceea82f093e48f2ce2f44e7` |
| `voice/EVE_000_020` | `voice_queued` (`CS_EVENT_000_00` ref) | `Voice/EVE_000_020.wav` | 80,128 | 1 | 160,300 | `b1b13fbe670f234e821e67de9701ca16be0d2fd48794216ed1bf3f93978ee47c` |

Totals: **5 assets, 3,051,964 frames, 11,993,804 WAV bytes**.
Channel counts are real: BGM/SE are stereo, both voices are mono and are
upmixed by the recovered mixer. Input hashes:
`data/audio/audio_cue_manifest.json` sha256
`2d0a4858e23551807c5533aa64a36a3396aaf4e8909f71bda5042e98bafc4fa3` (125,487 B,
890 waves / 100 cues / 5 sc / 95 cs);
`data/audio/audio_smoke_assets.json` sha256
`fe4a1bf370d3f2c7b7f2312399f4940a4dd6ecaa29518124d9599ec04f32d10c`;
generated `audio_smoke_assets.tsv` sha256
`0066e0f7b8a34d07b7fc7707938a1834b2dfc41063c4778585e4a3b50e17bf28` (845 B).

### Staging / verification CLI

```powershell
# Full stage: verify decoded WAVs against the manifest and copy wav/ + TSV.
python tools/audio/prepare_audio_smoke_assets.py --decoded-dir C:/dgps4-cache/analysis/audio/decoded --out build/audio_smoke_assets
# Re-verify the staged copy (header/bytes/sha256/frames + TSV rows).
python tools/audio/prepare_audio_smoke_assets.py --verify-only --out build/audio_smoke_assets
# Metadata-only stage for CI without the original game cache (TSV only, no WAVs).
python tools/audio/prepare_audio_smoke_assets.py --tsv-only --out build/audio_smoke_assets
python tools/audio/prepare_audio_smoke_assets.py --verify-tsv-only --out build/audio_smoke_assets
```

`DG_AUDIO_SMOKE_REAL_DIR` overrides the decoded cache directory. Observed:
`verify_ok assets=5 total_wav_bytes=11993804 tsv=build\audio_smoke_assets\audio_smoke_assets.tsv`
and `verify_metadata_ok assets=5 wavs=absent total_frames=3051964 total_wav_bytes=11993804`.

## Smoke scenario

Defined once in `src/audio_smoke/include/dg/audio_smoke/smoke_scenario.hpp`
and shared by the host reference, host runtime and PS4 runner (seed
`0x6441`):

- `bgm/bgm150_2` looping (`ForceLoop`), volume 0.8, fade-in 50 ms, fade-out 100 ms, on the BGM slot.
- `se/ClickButton` looping, volume 0.7 (stays alive until stopped).
- `se/TextNext` one-shot, volume 0.9.
- `voice/BATTLE_B-CONFIRM_PHASE000_000` one-shot, volume 1.0, then
  `voice/EVE_000_020` one-shot queued behind it (promotion at frame 27,008,
  second voice finishes at frame 107,136).
- 48 kHz, stereo, 1024-frame device blocks (`kSmokeBlockFrames = 1024`, 64-frame mixer quantum in the cue manifest).

## Deterministic reference hash

The bit-exact anchor is a 140-block (143,360-frame) window rendered from the
scenario through the real `CueController` → `Mixer` → `ConvertedWav` path
using a fresh provider/controller/runtime, hashed with FNV-1a 64 over the
interleaved S16 stereo blocks (float mix → PCM16). The host runtime compares
the same 140 blocks captured from the device path against this reference
each run:

```
runtime_hash   = 0x242a34ad889cd9cb
reference_hash = 0x242a34ad889cd9cb  match=1  (blocks=140 frames=143360)
hash_window_min_peak16=70  max_peak16=24304  (non-silent, real signal)
```

The captured 143,360-frame stereo S16 WAV is 573,484 bytes (44-byte header +
143,360 × 4) and hashed identically across repeated runs:
`1ee3b859e15e3cb21171253e7a0460db27d4e15f2207e4530e452e058876b8f4`.

Runtime counters after the hash window (pause/resume/bus-mute/seek timing is
driven by host wall-clock waits, so exact block counts vary per run; the hash
window does not). One observed run:
`frames_rendered=2158592 frames_submitted=4258816 callbacks=2108 paused_blocks=2052
consumed_frames=4257792 drained_frames=1024 drain_calls=1 commands_enqueued=6
commands_applied=6 clock_base_seconds=12.500000 clock_media_time_seconds=31.721333
voice_primary_finish_frame=27008 voice_queued_start_frame=27008
voice_queued_finish_frame=107136`; controller events 11 (`bgm_started=1
bgm_stopped=1 se_started=2 se_finished=1 se_stopped=1 voice_started=2
voice_queued=1 voice_finished=2 voice_stopped=0`), `missing_assets=0`.

## Host usage (development / CI without PS4 hardware)

Build (host CMake + Ninja + g++ 14.2.0; `tests=OFF` for the standalone
runner, `tests=ON` adds the CTest `dg_ps4_audio_smoke_selftest`):

```powershell
cmake -S . -B build/host_p64 -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=g++ -DDG_BUILD_TESTS=OFF -DDG_WARNINGS_AS_ERRORS=OFF
cmake --build build/host_p64 --target dg_ps4_audio_smoke --parallel
```

Run with the real staged WAVs from the repository root (defaults:
`--manifest data/audio/audio_cue_manifest.json --assets-dir build/audio_smoke_assets`):

```powershell
.\build\host_p64\bin\dg_ps4_audio_smoke.exe --out build\p64_evidence\host_real
```

Outputs `audio_smoke_capture.wav` (140-block window, 573,484 B) and
`audio_smoke_summary.txt` (730 B) in `--out`. Exit codes: `0` PASS, `2`
`assets_missing` (default/PS4 mode with missing or incomplete staged assets),
`1` FAIL (malformed table or failed checks).

Modes:
- Default: real staged WAVs required; missing assets exit `2` with
  `assets_missing detail=cannot open smoke asset TSV: ...`.
- `--selftest`: validates the cue manifest and, if a TSV is present, the
  five-record table contract. Uses the real WAVs when all five are staged and
  byte-exact; otherwise prints `selftest_mode=metadata-only assets_mode=metadata-only
  real_assets=absent` and runs the deterministic **synthetic** provider scenario
  (labelled `assets=synthetic`). A partially staged real set fails with
  `assets_incomplete=1` rather than silently falling back.
- `--synthetic`: force the synthetic provider scenario (host only; never
  reported as real assets).

### Observed host runs

| Run | Command (abridged) | Exit | Checks | Result |
|---|---|---:|---|---|
| Real assets | `dg_ps4_audio_smoke --out build\p64_evidence\host_real` | 0 | 81 passed / 0 failed | `assets=real`, hash match `0x242a34ad889cd9cb`, capture `1ee3b859…8f4` |
| Selftest, real assets | `dg_ps4_audio_smoke --selftest --out build\p64_evidence\selftest_real` | 0 | 81 passed / 0 failed | `selftest_mode=real-assets` |
| Selftest, metadata-only (no TSV) | `dg_ps4_audio_smoke --selftest --assets-dir build\p64_evidence\empty_assets` | 0 | 78 passed / 0 failed | `selftest_mode=metadata-only real_assets=absent tsv=absent` |
| Selftest, metadata-only (TSV only) | `dg_ps4_audio_smoke --selftest --assets-dir build\p64_evidence\tsv_only_assets` | 0 | 78 passed / 0 failed | `assets_mode=metadata-only` + `asset_table_loaded`/`asset_table_contract` checks |
| Default, assets missing | `dg_ps4_audio_smoke --assets-dir build\p64_evidence\empty_assets` | 2 | — | `assets_missing detail=cannot open smoke asset TSV...` |
| CTest (tests=ON, no staged WAVs in build dir) | `ctest --test-dir build/host_p64_tests -R dg_ps4_audio_smoke_selftest --output-on-failure` | 0 | 1/1 passed (0.31 s) | metadata-only selftest |

The 81 real-asset checks cover: manifest + five-record TSV contract, presence
and loading of the 5 real WAVs, cue/format setup, all five play calls, exact
reference frame count (3,051,964) and hash, runtime open/negotiation
(`Exact` 48 kHz stereo), output gain (set/NaN-rejected/telemetry/restore),
BGM bus mute/quiet and unmute/loud block fences, pause (silence blocks,
frames frozen, observer frozen, paused blocks grow), resume, seek 12.5 s
(clock base + media time, running/playing), hardware volume
(`setVolume` 0..100, invalid rejected, restore), software mute/unmute,
StopAllVoices fade with silence, command drain accounting, telemetry block
accounting/error counters, fake-device frame conservation, observer vs
runtime probe match, final clock, close, controller frame/stats/bus/event
checks, voice promotion inside the hash window, real-provider load counters,
capture WAV + summary written.

### Clock hook for video sync

`Ps4AudioRuntime` exposes `Ps4AudioClockState clockState()` and
`double mediaTimeSeconds()` (monotonic media timeline: `baseSeconds +
(mediaFrames - seekFrame) / 48000`, frozen while paused, re-based on `seek()`)
and an audio-thread `Ps4AudioClockObserver` invoked once per non-paused
rendered block after the counters update — the intended subscriber is the
recovered `dg::avsync::AudioMasterClock::onSamplesRendered(frames)` in
`src/avsync/audio_master_clock.h`, which is how video presentation will be
slaved to the audio device timeline. The host smoke verifies the observer,
seek base (12.5 s) and media-time advance; the PS4 runner verifies the same
through `clockState()`/`telemetry()` in real time. Wiring into the video
presenter itself is out of scope for p64 (p13/avsync owns the consumer).

## PS4 build and package (OpenOrbis v0.5.4)

Script: `scripts/ps4/ci/build-ps4-audio-smoke.sh` (mirrors
`build-ps4-runtime.sh`; runs on ubuntu-latest CI and under Git Bash on
Windows). It resolves host clang/clang++/ld.lld/llvm-ar (CI: clang-18/lld-18;
local Windows: LLVM 20.1.8) and `readelf` (falls back to
`llvm-readobj --elf-output-style=GNU` if readelf is absent, as on the dev VM),
validates the toolchain files, stages `/app0/assets/audio`, configures CMake
with `cmake/toolchains/ps4.cmake` and builds target `dg_ps4_audio_smoke`.

Environment variables: `OO_PS4_TOOLCHAIN`/`OPENORBIS_ROOT` (toolchain root),
`PS4_OUT_DIR` (artifacts), `PS4_BUILD_ROOT` (scratch), `PS4_TITLE_ID`
(default `DGOD00005`), `PS4_CONTENT_ID` (default
`IV0000-DGOD00005_00-DRUNKENGODDESS00`), `PS4_TITLE` (default
`Drunken Goddess Audio Smoke`), `PS4_VERSION` (`1.00`), `PS4_COMPAT_LIBDIR`
(libssl1.1 for PkgTool.Core on Linux), `DG_AUDIO_SMOKE_REAL_DIR` (decoded WAV
cache; see assets modes below), `DG_AUDIO_SMOKE_MANIFEST` (asset manifest
override).

Local invocation used on the dev VM:

```powershell
& 'C:\Program Files\Git\bin\bash.exe' -lc 'export OO_PS4_TOOLCHAIN="C:/tools/openorbis/OpenOrbis/PS4Toolchain" PS4_OUT_DIR="C:/dgps4-a39/repo/build/p64_ci_full" PS4_BUILD_ROOT="C:/dgps4-a39/repo/build/p64_ci_full_root" DG_AUDIO_SMOKE_REAL_DIR="C:/dgps4-cache/analysis/audio/decoded" PATH="/c/Program Files/LLVM/bin:$PATH"; bash scripts/ps4/ci/build-ps4-audio-smoke.sh'
```

### Assets modes

- **full** (`DG_AUDIO_SMOKE_REAL_DIR` set): runs
  `prepare_audio_smoke_assets.py --decoded-dir ... --out <stage>/assets/audio`
  then `--verify-only`; stages `audio_cue_manifest.json`,
  `audio_smoke_assets.tsv` and `wav/BGM/bgm150_2.wav`,
  `wav/SE/{ClickButton,TextNext}.wav`,
  `wav/Voice/{BATTLE_B-CONFIRM_PHASE000_000,EVE_000_020}.wav` (11,993,804 B)
  into the fake PKG. A PS4 build from this package finds the real WAVs at
  `/app0/assets/audio`.
- **metadata-only** (`DG_AUDIO_SMOKE_REAL_DIR` unset, default in CI because the
  original game cache is not in git/CI): runs
  `prepare_audio_smoke_assets.py --tsv-only` + `--verify-tsv-only`; stages
  only the cue manifest + 5-record TSV (no WAVs). The packaged binary is the
  same real Orbis binary, but on launch it exits `2` with
  `assets_missing detail=missing staged WAV /app0/assets/audio/wav/BGM/bgm150_2.wav`
  (first missing record) — it never fakes a pass. `build-info.txt` records
  `assets_mode=metadata-only`.

### Build-info fields

`$PS4_OUT_DIR/build-info.txt` records the toolchain (`.dgps4-openorbis-ci`
marker on CI; `openorbis_version=unknown` locally where the marker is absent),
host, platform tools, compiler/linker/CMake versions, generator,
`content_id`/`title_id`/`title`/`version`, PkgTool compat libdir, dotnet
settings, target, device backend description
(`libSceAudioOut(MainPort,48000Hz,S16,stereo,1024-frame blocks)`), console
audio path `/app0/assets/audio`, `userservice_import`, `assets_mode`,
`assets_real_wav_count`, `assets_real_wav_bytes`, `assets_tsv_records`,
staging summary, sha256 of the cue manifest / smoke asset manifest / staged
TSV, ELF/OELF/eboot/PKG byte sizes, `pkg_validate_ok_checks=28`,
`packaging=ok`, and `console_verification=PENDING(...)`.
`SHA256SUMS.txt` covers the PKG, ELF, OELF, eboot, readelf/oelf headers,
imports, package log, asset-stage log, build-info, and build logs.

### Verified artifact contents

Full-asset local build (`build/p64_ci_full`, 2026-12-30):

| artifact | bytes | sha256 |
|---|---:|---|
| `dg_ps4_audio_smoke.elf` | 2,188,048 | `cb4f09a79fa46ecc572ab6650eed60e3a7b468d1edb5f56c4bde670b03b0ce28` |
| `dg_ps4_audio_smoke.oelf` | 2,267,568 | `ed2903a7dd8198bb5943759093224d1844737db418100d521b1076cfee8d16a9` |
| `dg_ps4_audio_smoke.eboot.bin` | 1,576,352 | `1a0dacd8132b374360bf8d983fd77d2b63ea7ec7b54fd3b3a462465c18d845ef` |
| `IV0000-DGOD00005_00-DRUNKENGODDESS00.pkg` | 16,318,464 | `d4125909d1cc2cdaba9285a5c1668c414b646cb8d27bf41791ea313b128886fe` |

Metadata-only local build (`build/p64_ci_meta`): ELF identical
`cb4f09a7…b0ce28`; OELF
`aa09e16fd0cd2e80e980fba8b1b8f32f3246c475be1b296b2978b8d2f64f3fa0`
(2,267,568 B); eboot
`e8aab21289063a536f07a42ca96da51eb995f38503c5561a2201ef004051ce5c`
(1,576,352 B); PKG 6,619,136 B sha256
`80eea8aa58fc30829b3e2871f1e26c94ff99df94452ee8a79796408862a566be`.
The staged GP4 lists 8 entries (`eboot.bin`, `sce_module/libc.prx`,
`sce_module/libSceFios2.prx`, `sce_sys/about/right.sprx`, `sce_sys/icon0.png`,
`sce_sys/param.sfo`, `assets/audio/audio_cue_manifest.json`,
`assets/audio/audio_smoke_assets.tsv`); the full GP4 adds the 5 real WAVs.

ELF details (`readelf`/`llvm-readobj --elf-output-style=GNU`):
ELF64, little-endian, X86-64, `DYN (Position-Independent Executable file)`,
entry `0x71a08`, `FLAGS_1 PIE`, defined global `main` at `0x20`
(FUNC, size 2504); `DT_NEEDED` = `libkernel.so`, `libSceAudioOut.so`,
`libSceUserService.so`; imported symbols include `sceAudioOutInit`,
`sceAudioOutOpen`, `sceAudioOutOutput`, `sceAudioOutSetVolume`,
`sceAudioOutClose`, `sceKernelUsleep`, `sceUserServiceInitialize`. The script
asserts `libSceAudioOut.so`, `libkernel.so`, `main` and those symbols;
`libSceUserService.so` is recorded as `present` or `dropped_as_needed` if a
linker drops the unused stub (observed: `present`).

`create-fself --paid 0x3800000000000011` produces the OELF (magic `7f454c46`,
`readoelf -h`: `Type: SCE Executable (ASLR) - 0xFE10`, `Machine: EM_X86_64`,
entry `0x71a08`) and the fSELF eboot (magic `4f153d1d`, 1,576,352 B).
Packaging via `scripts/ps4/build_pkg.py package` (sfo_new → create-gp4 →
pkg_build → pkg_validate) reports PKG magic `7f434e54` and 28 `[OK]` checks
with no `[FAIL]`. Note: the provisional manual artifacts under
`build/p64_artifacts` used the earlier `DGOD00001` title id and are superseded
by the script output `DGOD00005`.

### Reproducibility notes

- The ELF is byte-identical across full and metadata-only builds (assets are
  not compiled in) and across repeated local runs:
  `cb4f09a79fa46ecc572ab6650eed60e3a7b468d1edb5f56c4bde670b03b0ce28`.
- `create-fself` output is deterministic for a given input path (repeated
  runs with the same `-in` path gave identical OELF/eboot hashes), but the
  embedded input path differs between `PS4_BUILD_ROOT` values, so the OELF and
  eboot hashes differ between the full and metadata-only local builds above.
  Use the ELF sha256 + `build-info.txt`/`SHA256SUMS.txt` from each CI run as
  the run identity.
- `PkgTool.Core` PKG output is not byte-deterministic: two package runs from
  the same staging tree differed in 1,968 bytes (first at offset `0x100`, in
  the header digest region). PKG sha256 is therefore per-run; the workflow
  artifact `ps4-audio-smoke-<run_id>-<run_attempt>` carries `SHA256SUMS.txt`
  for that run.
- Known local caveat: the script writes an empty `create-fself.log` (the tool
  is silent on success, captured in `SHA256SUMS.txt` as the sha256 of empty
  input).

## CI job

`.github/workflows/build-ps4.yml` has a `ps4-audio-smoke` job
(`OpenOrbis PS4 AudioOut smoke ELF + fake PKG build (task p64)`,
`ubuntu-latest`, 30 min timeout) placed after `ps4-runtime`. It follows the
same pattern as `ps4-runtime`: preflight, pinned
`actions/checkout@11d5960a326750d5838078e36cf38b85af677262` (v4.4.0,
`persist-credentials: false`), cache restore/install/save of the pinned
OpenOrbis v0.5.4 archive (`install-openorbis-ci.sh`), `apt-get install clang-18
lld-18 binutils`, `scripts/ps4/ci/install-pkgtool-compat-ci.sh` (libssl1.1
compat), then `PS4_COMPAT_LIBDIR=${{ env.LIBSSL11_ROOT }}/usr/lib/x86_64-linux-gnu
bash scripts/ps4/ci/build-ps4-audio-smoke.sh`. The artifact
`ps4-audio-smoke-${{ github.run_id }}-${{ github.run_attempt }}` is uploaded on
success or on smoke-step failure (`if-no-files-found: error`, 14-day
retention) and the job summary prints `build-info.txt`, `SHA256SUMS.txt` and
the package log tail. No secrets are used. Workflow path filters now also
include `data/audio/audio_cue_manifest.json`,
`data/audio/audio_smoke_assets.json` and
`tools/audio/prepare_audio_smoke_assets.py`.

`scripts/ps4/ci/validate-workflow.py` was extended to check the new job,
script and artifact prefix and key script invariants; local run:
`validate-workflow: checked .github\workflows\build-ps4.yml (61 steps, 4
pinned actions, toolchain v0.5.4, 0 error(s))` → `validate-workflow: OK`.
`bash -n scripts/ps4/ci/build-ps4-audio-smoke.sh` passes.

Because CI has no original game WAV cache, the workflow's default run builds
a metadata-only package (UE cue manifest + TSV staged, no WAVs). To produce a
full-asset PKG in CI, provide the decoded WAVs and set
`DG_AUDIO_SMOKE_REAL_DIR`; the script then stages and re-verifies all five
WAVs by sha256.

## Console-only verification

The following are **PENDING** and cannot be claimed from host/CI evidence:

1. **Real console execution of `dg_ps4_audio_smoke.elf`/eboot** on PS4
   hardware (fake-PKG install/launch): exit code 0 and `result=PASS` from the
   PS4 runner's `ps4_*`/`cmd_*`/`clock_*`/`runtime_*` checks. All host runs
   use the blocking fake device; the Orbis binary has only been compiled,
   linked, symbol/import-verified and packaged.
2. **Audibility and routing on the MAIN audio port**: that the mixed BGM
   (loop), looping SE, one-shot SE, primary voice and queued voice are
   audible on real speakers/headphones, at 48 kHz stereo, with the expected
   volumes/fades and mono-voice upmix.
3. **Blocking cadence and DMA latency** of `sceAudioOutOutput` with
   1024-frame blocks at 48 kHz on hardware (the runner's real-time
   `sceKernelUsleep` timeline assumes ~21.3 ms/block; host timing counters are
   not a console measurement).
4. **Device error behavior**: real `sceAudioOut*` error codes (e.g.
   `0x8026xxxx` busy/port errors), re-init/already-init handling, and
   `sceAudioOutSetVolume` acceptance on hardware; only the host fake device
   error paths are exercised.
5. **Suspend/resume, port loss and audio route changes** during playback
   (untested).
6. **`/app0/assets/audio` path resolution inside the fake PKG** on hardware
   (the package layout matches `build-ps4-runtime.sh`; no console mount test
   yet). A metadata-only package is *expected* to exit `2` (`assets_missing`)
   on hardware; that negative path is also unverified on hardware.
7. **Real-time duration/behaviour of the PS4 runner** (~4.2 s sleep timeline,
   seek to 12.5 s, bus mute/unmute/gain, stop-all fade) on a console; the
   device cannot be captured from inside the process, so PS4 output
   correctness is verified indirectly via telemetry/clock/controller checks
   only — bit-exact output hashing (`0x242a34ad889cd9cb`) is a host-only
   check. Device capture on console would need an external HDMI/audio capture
   setup.
8. **CI execution of the workflow job** itself: the job definition and local
   script runs are verified on this Windows VM (Git Bash + LLVM 20.1.8 +
   OpenOrbis v0.5.4), but the `ubuntu-latest` job has not yet run in GitHub
   Actions at the time of writing (run id/hashes will come from that run).

## Files

- `src/audio_smoke/CMakeLists.txt` — host + PS4 `dg_ps4_audio_smoke` target, CTest selftest.
- `src/audio_smoke/include/dg/audio_smoke/smoke_scenario.hpp` — shared scenario + asset-table contract.
- `src/audio_smoke/include/dg/audio_smoke/wav_asset_provider.hpp`, `src/wav_asset_provider.cpp` — real WAV provider (reads only staged converted WAVs).
- `src/audio_smoke/src/smoke_scenario.cpp` — scenario setup, reference render + FNV-1a hash, provider adapters.
- `src/audio_smoke/src/smoke_host.cpp` — host real-asset/synthetic runner and 81 checks.
- `src/audio_smoke/src/smoke_ps4.cpp` — Orbis real-time runner (`libSceAudioOut`).
- `src/audio_smoke/src/smoke_main.cpp` — CLI, default paths, exit codes.
- `data/audio/audio_smoke_assets.json` — 5-asset manifest (metadata only).
- `tools/audio/prepare_audio_smoke_assets.py` — stage/verify/tsv-only tool.
- `scripts/ps4/ci/build-ps4-audio-smoke.sh` — CI/local PS4 build + package script.
- `.github/workflows/build-ps4.yml` — `ps4-audio-smoke` job.
- `scripts/ps4/ci/validate-workflow.py` — extended structural checks.
- `reports/tasks/p64.md` — task report with full evidence.

## Related tasks

- **p26** (audio backend owner): `dg_audio`/`ps4_audio_out_backend` are reused
  unchanged; this smoke is a consumer/verifier. Findings reported in `#26`:
  `deviceHandle >= 0` on Orbis (positive handle returned by `sceAudioOutOpen`,
  host fake starts at 1), `framesSubmitted` counts paused silence blocks too,
  and `libSceUserService.so` is retained in `DT_NEEDED`.
- **p13** (avsync/video): consume `Ps4AudioRuntime::setClockObserver` →
  `dg::avsync::AudioMasterClock::onSamplesRendered(frames)`; `clockState()`
  gives base/media-time for seek and paused freeze.
- **p56 / p74**: staging/packaging conventions follow `build-ps4-runtime.sh`
  and `build_pkg.py` (title id `DGOD00005` avoids clashing with runtime and
  GNM title ids).
