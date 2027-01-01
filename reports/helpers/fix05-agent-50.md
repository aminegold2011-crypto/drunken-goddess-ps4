# fix05 — helper agent-50: production FDK-AAC closure for PS4 runtime/full-package builds

## Summary

Branch `agent-50/help-fix05`, based on owner snapshot `origin/agent-44/fix05`
@ `58eb89f855b82ab05df3da43f07bc35754390bfb` (owner tip verified unchanged with
`git ls-remote origin refs/heads/agent-44/fix05` before delivery).

This slice closes the remaining production **movie-audio decode closure**
(owner gap D6): the pinned FDK-AAC v2.0.3 Orbis decoder subset is now fetched
and pinned by the PS4 workflow, built/reused as `libdg_aac_orbis.a` by both
`build-ps4-runtime.sh` and `build-ps4-full-package.sh`, linked into the ELF
with `DG_VIDEO_ENABLE_AAC=ON`, and verified fail-closed in the resulting ELF
(`aacDecoder_*` symbols defined, no `DG_VIDEO_ENABLE_AAC=OFF` stub diagnostic)
before any PS4 PKG can be produced. `validate-workflow.py` rejects any
regression of these invariants, and `write_reproduce.py`/`reproduce.sh` now
record and re-export `OPENH264_SRC`/`AAC_SRC` so a replayed build keeps both
decode closures.

Proven with real Orbis cross-builds on OpenOrbis v0.5.4 + LLVM/clang 20.1.8:

- `build-ps4-runtime.sh`: exit 0, runtime ELF 9,806,760 B sha256
  `dc597d9af896fca994f9db0a07ea49272666903e183a71a416a09fd0f5b290fd`,
  `aac-closure.txt` emitted, PKG `pkg_validate` 28/28 OK.
- `build-ps4-full-package.sh` (mode=fixture): exit 0, independently rebuilt ELF
  with the **same** sha256 `dc597d9a…`, 28/28 pkg_validate OK, extract 15/15.
- Negative: an ELF built with `DG_VIDEO_ENABLE_AAC=OFF` (no FDK symbols) is
  rejected by the full-package gate with exit 1; 9 validator mutations each
  rejected.
- The generated `reproduce.sh` replays cleanly under `env -i` (fresh output
  and build dirs): the script's exported defaults supply `OPENH264_SRC` and
  `AAC_SRC`, both Orbis libraries are rebuilt from the pinned sources with
  identical hashes, the ELF is byte-identical (`dc597d9a…`), and packaging
  finishes 28/28 `pkg_validate` OK with extract 15/15 (`replay-summary.txt`).

Evidence is committed under `reports/evidence/fix05/agent50/` (commands,
closure files, build-info, SHA256SUMS, ELF symbol dumps, negative logs,
determinism probe, replay logs). No original media/binaries are committed.

## Findings

### D6 gap confirmed on the owner tip

On `58eb89f8` the owner branch already carried `scripts/ps4/ci/fetch-aac-ci.sh`,
`build-aac.sh`, `build_aac.py` (100-source decoder subset, `--variant orbis`)
and the CMake option `DG_VIDEO_ENABLE_AAC` (default OFF -> `aac_decoder.cpp`
compiles the fail-closed stub). But there were **zero** AAC references in
`build-ps4-runtime.sh`, `build-ps4-full-package.sh`,
`.github/workflows/build-ps4.yml` and `validate-workflow.py` (only OpenH264
closure lines were present), so every production PS4 ELF built from the owner
branch contained the AAC stub, not FDK-AAC.

### What the closure now does

- **Workflow (`.github/workflows/build-ps4.yml`)** pins `AAC_VERSION=v2.0.3`,
  `AAC_SHA256=e25671cd96b10bad896aa42ab91a695a9e573395262baed4e4a2ff178d6a3a78`,
  `AAC_URL=https://github.com/mstorsjo/fdk-aac/archive/refs/tags/v2.0.3.tar.gz`,
  `AAC_SRC=/opt/pacbrew/ps4/fdk-aac-2.0.3` and runs `fetch-aac-ci.sh` in both
  `ps4-runtime` and `ps4-full-package` jobs (57 steps total, still passes
  `validate-workflow.py`).
- **Both PS4 builders** require `AAC_SRC` (checked for
  `libAACdec/include/aacdecoder_lib.h`), accept an optional prebuilt
  `AAC_ORBIS_LIBRARY`, otherwise build `libdg_aac.a` through
  `build_aac.py --variant orbis` (100 sources, raw decoder API only), copy it
  to `$OUT_DIR/libdg_aac_orbis.a` (+ `aac-orbis-build-info.txt`/log), and
  configure CMake with:
  - `-DDG_VIDEO_ENABLE_AAC=ON`
  - `-DDG_AAC_INCLUDE_DIR=$AAC_SRC` and `-DDG_AAC_LIBRARY=$LIBAAC`
  - `-DPS4_EXTRA_LINK_LIBRARIES=--undefined=aacDecoder_Open;--undefined=_ZN2dg5video10AacDecoderC1Ev`
- **Why the two link anchors:** the PS4 toolchain invokes `ld.lld` directly as
  `CMAKE_LINKER`, so flags are raw `--undefined=` (not `-Wl,-u,`). No runtime
  caller of `AacDecoder` exists yet on the owner tip, so archives would not be
  pulled by reference alone. `--undefined=_ZN2dg5video10AacDecoderC1Ev` pulls
  the `AacDecoder` wrapper object from `libdg_video.a`;
  `--undefined=aacDecoder_Open` pulls the single FDK archive member
  `libAACdec__src__aacdecoder_lib.cpp.o` that defines all seven
  `aacDecoder_*` entry points. These anchors become harmless once a production
  caller references `AacDecoder`.
- **Fail-closed ELF gate (built or supplied `PS4_ELF`):** after the existing
  OpenH264 checks, both builders require defined symbols
  `aacDecoder_Open`, `aacDecoder_ConfigRaw`, `aacDecoder_Fill`,
  `aacDecoder_DecodeFrame`, `aacDecoder_Close` and reject any ELF containing
  the stub diagnostic `AAC: decoder is not compiled in this build`. On success
  they write `aac-closure.txt` (`audio_decoder_backend=fdk-aac-v2.0.3-orbis`,
  `symbol_aacDecoder_*=defined`, `aac_stub_diagnostic=absent`,
  `libdg_aac_orbis_{bytes,sha256}`, `elf_{bytes,sha256}`) and `build-info.txt`
  records `audio_decoder_backend=fdk-aac-v2.0.3-orbis` and
  `libdg_aac_orbis_{bytes,sha256}`. A prebuilt-eboot-only package records
  `audio_decoder_backend=not-checked-prebuilt-eboot`. SHA256SUMS includes
  `libdg_aac_orbis.a`, `aac-closure.txt` and the aac build logs/info.
- **Validator (`validate-workflow.py`)** checks the AAC pins against
  `fetch-aac-ci.sh` defaults and URL construction, requires the AAC fetch step
  in both jobs, requires `build-aac.sh`/`build_aac.py` to exist and reference
  the decoder archive, requires both builders to contain the AAC closure
  needles (`AAC_SRC`, `build_aac.py`, `-DDG_VIDEO_ENABLE_AAC=ON`, both
  `--undefined=` anchors, `aacDecoder_DecodeFrame`, the stub diagnostic,
  `aac-closure.txt`), and now requires the full-package builder + reproduce
  writer to propagate `OPENH264_SRC`/`AAC_SRC`.

### Negative evidence for the gate (not a rubber stamp)

- Plain `DG_VIDEO_ENABLE_AAC=OFF` ELF (`neg-aac-off.elf`, 8,792,864 B): zero
  `aacDecoder_*` symbols, zero `AacDecoder` symbols. Because nothing
  references the wrapper, the stub object is not linked either, so the stub
  diagnostic count is 0; the gate catches it on missing `aacDecoder_Open`.
- `DG_VIDEO_ENABLE_AAC=OFF` **with** the wrapper anchor
  (`neg-aac-off-stub-linked.elf`, 8,793,736 B): links successfully, defines
  `_ZN2dg5video10AacDecoderC{1,2}Ev` / `D{1,2}Ev`, contains the stub
  diagnostic (`AAC: decoder is not compiled in this build (configure with
  -DDG_VIDEO_ENABLE_AAC=ON)`, count 1), still zero FDK `aacDecoder_*` symbols.
- Supplying the AAC-OFF ELF to `build-ps4-full-package.sh` via `PS4_ELF`
  exits 1 with `ERROR: .../drunken_goddess.elf does not define aacDecoder_Open
  (libdg_aac was not linked; DG_VIDEO_ENABLE_AAC=ON not active)`; no
  `aac-closure.txt`, `package-report.json` or PKG is written.
- Real ELF (`dc597d9a…`): all seven `aacDecoder_*`
  (`Open/ConfigRaw/Fill/DecodeFrame/Close/SetParam/GetStreamInfo`) are defined
  (`defined=1 undefined=0`), all `AacDecoder` ctor/dtor symbols are defined,
  the stub diagnostic occurs 0 times, and OpenH264 symbols
  (`WelsCreateDecoder`, `WelsDestroyDecoder`,
  `_ZN2dg5video27createPs4OpenH264DecodeHookEv`) remain defined as well
  (`createPs4OpenH264DecodeHook` is matched mangled). `DT_NEEDED` is
  `libkernel`, `libScePad`, `libSceAudioOut`, `libSceUserService`,
  `libSceVideoOut`, `libSceGnmDriver` — both decoders are software (no
  `libSceVideodec2`/`libSceAudiodec` imports).

### Reproducer gap fixed (OpenH264 + AAC)

`write_reproduce.py` did not record or export `OPENH264_SRC` (pre-existing
since the a53 OpenH264 closure) or `AAC_SRC`. A generated `reproduce.sh` would
therefore fail the closure requirement on replay in a clean environment. Fixed
by adding `--openh264-src`/`--aac-src`, exporting `OPENH264_SRC`/`AAC_SRC`
with overridable defaults, validating the propagation, and adding
`test_closure_source_dirs_exported` in `tests/ps4/test_bundle_reference.py`.

### Determinism (D5) update

The owner prerequisite D5 said a "deterministic" archive needed
`SOURCE_DATE_EPOCH`. Verified with clang++ 20.1.8 on this host: clang **does**
honor `SOURCE_DATE_EPOCH` for `__DATE__`/`__TIME__` (SDE=0 -> `Jan  1 1970
00:00:00`; SDE=1700000000 -> `Nov 14 2023 22:13:20`; unset -> current time).
`build_aac.py` already sets `SOURCE_DATE_EPOCH=0` before compiling, so the
FDK objects embed `Jan  1 1970`/`00:00:00`. Three independent `--variant orbis`
builds (two standalone `det/orbis1`, `det/orbis2` plus the runtime build)
produced byte-identical `libdg_aac.a`, sha256
`20f965bc21d2f112f14832082a7f7b5316c133f6466d516460688bc393a712e1`
(1,384,316 B). The runtime and full-package CMake build trees also produced
the identical ELF sha256 `dc597d9a…`. Caveat: two native host COFF probe
`.o` files compiled with SDE=0 differed byte-wise (COFF metadata), so no
byte-identity claim is made for native host COFF objects; the PS4 ELF
archive and ELF were identical here.

### Runtime caller status (truthful boundary)

On owner tip `58eb89f8`, `src/video/` contains `AacDecoder`,
`Mp4MovieAudioPcmSource`, `MovieAudioGrainFeeder` and `MovieAudioOutput`, but
there is still **no production caller** outside `src/video` (a43's
`MovieAudioPlayback`/`mixMovieAudio`/`VideoService` integration is not merged
into the owner branch yet; `git grep` over `src/runtime`, `src/ps4_app`
finds none). This slice guarantees the production ELF carries the real
FDK-AAC decoder and fails closed otherwise; wiring decoded movie PCM into the
running playback/audio path remains the owner/a43 handoff item. Host decode
parity vs original media is covered by a42/a43/a44/a47/a34 evidence and was
not duplicated here.

## Changes

| file | change |
|---|---|
| `.github/workflows/build-ps4.yml` | `AAC_VERSION/SHA256/URL/SRC` env pins; `fetch-aac-ci.sh` step in `ps4-runtime` and `ps4-full-package` |
| `scripts/ps4/ci/build-ps4-runtime.sh` | docs/env; `AAC_SRC` validation; build/reuse `libdg_aac_orbis.a`; CMake `DG_VIDEO_ENABLE_AAC=ON` + include/lib + anchors; ELF closure check + `aac-closure.txt`; `build-info.txt` audio decoder fields; SHA256SUMS additions |
| `scripts/ps4/ci/build-ps4-full-package.sh` | docs/env; build/reuse AAC archive when building ELF; CMake AAC flags/anchors; closure check for built or supplied `PS4_ELF` + `aac-closure.txt`; `audio_decoder_backend` in `build-info.txt`; passes `--openh264-src`/`--aac-src` to `write_reproduce.py` |
| `scripts/ps4/ci/validate-workflow.py` | AAC pins vs fetch defaults/URL; script existence; fetch step in both jobs; closure needles in both builders; reproduce source propagation checks |
| `scripts/ps4/ci/write_reproduce.py` | `--openh264-src`/`--aac-src`; provenance comments; exports `OPENH264_SRC`/`AAC_SRC` in `reproduce.sh` |
| `tests/ps4/test_bundle_reference.py` | `test_closure_source_dirs_exported` (exports present with override defaults, bash `-n` clean, absent when flags omitted) |
| `docs/ps4/packaging.md` | runbook `fetch-aac-ci.sh` + `AAC_SRC`; closure/evidence/`build-info` description; `reproduce.sh` records `OPENH264_SRC`/`AAC_SRC` |
| `docs/ps4/video_backend_v2.md` | AAC closure section updated: both link anchors, fail-closed checks, evidence, validator, reproduce propagation |
| `reports/helpers/fix05-agent-50.md`, `reports/evidence/fix05/agent50/*` | this report and evidence bundle (~30 small text files) |

Per-file diff stat: 8 tracked files changed, 369 insertions(+), 9 deletions(-).
No production/owner source, tests outside the reproduce writer, or other
agents' reports were modified.

## Verification

All commands and environment are recorded in
`reports/evidence/fix05/agent50/commands.md`; raw outputs in the same folder.

| check | result |
|---|---|
| `bash -n` on `build-ps4-runtime.sh`, `build-ps4-full-package.sh`, `fetch-aac-ci.sh`, `build-aac.sh` | all OK |
| `py_compile` on `validate-workflow.py`, `write_reproduce.py`, `test_bundle_reference.py` | OK |
| `python scripts/ps4/ci/validate-workflow.py` | `57 steps, 4 pinned actions, toolchain v0.5.4, 0 error(s)`, `OK` |
| `python tests/ps4/test_bundle_reference.py` | `Ran 16 tests in 13.299s ... OK` (WriteReproduceTests 5/5) |
| validator negative tests (9 mutations) | baseline rc=0; every mutation rc=1 with the expected `ERROR:` (see `validate-workflow-negative-tests.txt`) |
| `build-ps4-runtime.sh` (GNM OFF, OpenOrbis v0.5.4, clang 20.1.8) | exit 0; ELF 9,806,760 B sha256 `dc597d9a…`; `libdg_aac_orbis.a` 1,384,316 B sha256 `20f965bc…`; PKG 10,420,224 B sha256 `8dfe6cd4…`; `pkg_validate` 28 OK |
| `runtime-aac-closure.txt` / `runtime-video-closure.txt` | `audio_decoder_backend=fdk-aac-v2.0.3-orbis`, 5 symbols defined, stub absent; OpenH264 backend/marker/symbols/error path present; `elf_sha256=dc597d9a…` |
| runtime ELF symbols (`elf-symbols-runtime.txt`) | 7 `aacDecoder_*` defined (0 undefined); `AacDecoder` C1/C2/D1/D2 defined; `WelsCreateDecoder`, `WelsDestroyDecoder`, mangled OpenH264 hook defined; stub string count 0 |
| `build-ps4-full-package.sh` mode=fixture with prebuilt Orbis archives | exit 0; `status=ok`; ELF sha256 `dc597d9a…` (identical); PKG 10,944,512 B sha256 `3ba303e4…`; `pkg_validate` 28 `[OK]` 0 `[FAIL]`; `pkg_extract` 15/15 matched; `audio_decoder_backend=fdk-aac-v2.0.3-orbis` |
| negative gate: `PS4_ELF=neg-aac-off.elf` (built `DG_VIDEO_ENABLE_AAC=OFF`) | exit 1, `does not define aacDecoder_Open`; no `aac-closure.txt`/package/report produced |
| negative ELF symbols (`elf-symbols-neg-aac-off.txt`) | plain AAC-OFF: 0 FDK symbols, 0 stub string; stub-linked AAC-OFF: 0 FDK symbols, wrapper symbols defined, stub diagnostic count 1 |
| determinism (`determinism-probe.txt`) | clang 20.1.8 honors `SOURCE_DATE_EPOCH`; 3 independent AAC builds byte-identical (`20f965bc…`); two ELF build trees byte-identical (`dc597d9a…`) |
| `reproduce.sh` exports (`full-reproduce.sh`) | `export OPENH264_SRC="${OPENH264_SRC:-…}"`, `export AAC_SRC="${AAC_SRC:-…}"` present; provenance comments recorded |
| `reproduce.sh` replay (`replay-summary.txt`, `replay-console.log`) | exit 0 under `env -i` with clean output/build dirs; script defaults supplied `OO_PS4_TOOLCHAIN`/`OPENH264_SRC`/`AAC_SRC`; both Orbis libs rebuilt from source with identical hashes (`20f965bc…`, `b6b52ad1…`); ELF identical (`dc597d9a…`); PKG sha256 `80226c3b…` (timestamps differ as expected); 28/28 pkg_validate OK, extract 15/15 |

### Limits (Console / hardware PENDING)

- No physical PS4 hardware was available. All results are host-side
  cross-compile, ELF symbol/string inspection, and fake-PKG validation.
- These builds used `PS4_RENDER_PS4_GNM=OFF`; the GNM renderer path was not
  exercised (unchanged by this slice).
- Actual FDK-AAC decoding on the PS4 CPU, `sceAudioOut` playback, and
  end-to-end movie A/V sync on console are **console-PENDING**; no console
  PASS is claimed here. Software decode parity on host is owner/a42/a43/a47/
  a34 evidence.
- PKG/eboot bytes vary between builds (embedded timestamps); hashes above are
  from the recorded runs in `reports/evidence/fix05/agent50/`.

## Handoff / Next steps

- Integrate `agent-50/help-fix05` on top of `origin/agent-44/fix05`
  (`58eb89f8`) or cherry-pick the 8 tracked files; the change is confined to
  CI scripts, workflow, validator, docs and the reproduce writer test.
- Owner/a43 follow-up: land the production `MovieAudioPlayback` /
  `mixMovieAudio` / `VideoService` caller (and `Ps4AudioRuntime::openWithCallback`
  wiring) so runtime ELFs actually feed decoded movie PCM to `AudioOut`; the
  closure gate already accepts such ELFs and will not require dummy calls.
- On the next Linux CI run, confirm the two jobs fetch FDK-AAC v2.0.3
  (`AAC_SHA256=e25671cd…`) and emit `aac-closure.txt` with
  `elf_sha256`/`libdg_aac_orbis_sha256` in the uploaded artifacts.
- Console verification checklist (when hardware is available): install the
  runtime/full-package fSELF, verify a movie with an AAC track plays audio
  through `AudioOut` in sync, and confirm the ELF still carries the FDK
  symbols from the built artifact.
- Keep `SOURCE_DATE_EPOCH=0` pinning in `build_aac.py` if new FDK sources with
  `__DATE__`/`__TIME__` are added, to preserve the observed archive
  reproducibility.
