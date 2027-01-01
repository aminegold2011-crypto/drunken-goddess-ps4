# PS4 ELF decode-closure evidence + build-script root cause (agent-12, fix05)

This note records the independent PS4 closure evidence produced by agent-12 and
the exact root cause of why the canonical package ELF was built with the video
decode hooks stubbed. It is a proposal/evidence file: agent-12 did not edit
workflow/build scripts or product sources (helper branch carries tools,
evidence and proposals). Agent-53 is working on the production build-script
patch on a helper branch based on `origin/agent-2/p95` `a520f1f1`; this evidence
and `tools/ps4/fix05/agent12/check_elf_decode_closure.py` are intended to be
used as its fail-closed gate.

## 1. Canonical ELF is a decode stub (confirmed)

Canonical candidate ELF `C:\dgps4-a12\work\cand_a44\out\drunken_goddess.elf`
(p95 commit 5ad3c14a, `render_ps4_gnm=ON`, no OpenH264 args):

* bytes 8,561,560; sha256
  `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`
* `ps4OpenH264HookCompiled` (0x4b8e10) = `55 48 89 e5 31 c0 5d c3` -> returns
  false; `createPs4OpenH264DecodeHook` (0x4b8e20) =
  `55 48 89 e5 48 89 f8 48 c7 07 00 00 00 00 5d c3` -> null-writer stub;
  identical pattern for `ps4FfmpegHookCompiled` (0x4b8df0) /
  `createPs4FfmpegDecodeHook` (0x4b8e00).
* `WelsCreateDecoder` / `WelsDestroyDecoder` symbols: absent.
* Hook-only strings: `ps4-openh264-software-decode` 0, `OpenH264 decode hook`
  0, `OpenH264 decode hook: video track has zero size` 0, `WelsCreateDecoder` 0.
* Runtime selection error string `no PS4 decode backend available` present
  (count 2), so every `VideoService` backend selection resolves to no decoder
  on this ELF.

**String-grep trap:** the same canonical ELF DOES contain
`DG_VIDEO_ENABLE_OPENH264=ON` (count 1), `DG_VIDEO_ENABLE_OPENH264=OFF`
(count 1) and `OpenH264 v2.6.0 software decode hook` (count 1) as embedded
unavailable/reason message literals. A CI guard that greps only for those
strings would pass a stub ELF. The closure gate must verify the hook code
bytes, the factory implementation, and the defined Wels symbols.

## 2. Root cause: full-package build path never enables OpenH264 or GNM args

Exact lines on `origin/agent-2/p95` @ `a520f1f1`:

* `.github/workflows/build-ps4.yml`:
  * env pins OpenH264 (L107-113: `OPENH264_VERSION v2.6.0`, commit
    `652bdb7719f30b52b08e506645a7322ff1b2cc6f`, tarball sha256
    `7a060916a9fcb63ba51d83a4f2388660c0b58797be547c4fa5c52e8d65660a85`,
    `OPENH264_SRC /opt/pacbrew/ps4/openh264-2.6.0`) and GLSLANG (L101-106).
  * `ps4-gnm` job runs `install-glslang-ci.sh` (L551-552) and
    `fetch-openh264-ci.sh` (L554-555) then `build-ps4-gnm.sh` (L557-561),
    which builds only the smoke binaries (`dg_ps4_firstlight`, `dg_ps4_ui2d`,
    `dg_ps4_video_smoke`), not `drunken_goddess`.
  * `ps4-full-package` job (install steps L662-679) does **not** run
    `fetch-openh264-ci.sh` or `install-glslang-ci.sh`; the
    `Build and validate full PS4 package` step (L681-692) passes only
    `PS4_COMPAT_LIBDIR`, `PS4_PACKAGE_MODE`, `PS4_BUNDLE_DIR`,
    `PS4_PACKAGE_DRY_RUN`, `PS4_SPLIT_RELEASE`, `PS4_SHADER_DIR`,
    `PS4_PREPARED_MOVIES_MANIFEST`, `PS4_REFERENCE_DIR` — no
    `PS4_RENDER_PS4_GNM`, no OpenH264 inputs, no shader dir by default.
* `scripts/ps4/ci/build-ps4-full-package.sh`:
  * env docs L26-62; `RENDER_GNM="${PS4_RENDER_PS4_GNM:-OFF}"` L89,
    `SHADER_DIR="${PS4_SHADER_DIR:-}"` L92,
    `PREPARED_MANIFEST="${PS4_PREPARED_MOVIES_MANIFEST:-}"` L93.
  * inline CMake configure L336-347 passes only toolchain, build type,
    `-DDG_BUILD_TESTS=OFF`, `-DDG_RENDER_PS4_GNM=$RENDER_GNM`, and LLVM tool
    paths. It never passes `-DDG_VIDEO_ENABLE_OPENH264=ON`,
    `-DDG_OPENH264_INCLUDE_DIR=...`, `-DDG_OPENH264_LIBRARY=...`, nor GNM
    `-DDG_OPENGNM_INCLUDE_DIR=...`, `-DDG_OPENORBIS_INCLUDE_DIR=...`,
    `-DDG_OPENGNM_LIBRARY=...`, `-DDG_PS4_SHADER_DIR=...`.
  * `-DDG_RENDER_PS4_GNM=ON` in this script would currently fail configure
    because `src/render/CMakeLists.txt:111-117` requires
    `DG_OPENGNM_INCLUDE_DIR`, `DG_OPENORBIS_INCLUDE_DIR`, `DG_OPENGNM_LIBRARY`
    when `DG_RENDER_PS4_GNM_BUILD` is on.
* CMake option definitions:
  * OpenH264: `src/video/CMakeLists.txt:53-58` (`DG_VIDEO_ENABLE_OPENH264`
    OFF default, `DG_OPENH264_INCLUDE_DIR`, `DG_OPENH264_LIBRARY`); resolution
    and fail-closed errors at L176-223: accepts `<dir>/codec_api.h` or a
    `_dg_oh264_suffix` subdir, defines `DG_VIDEO_ENABLE_OPENH264=1`, links the
    archive, logs `dg_video: OpenH264 software decode hook enabled (...)`.
  * GNM backend: `src/render/CMakeLists.txt:10-17` (`DG_RENDER_PS4_GNM`,
    `DG_OPENGNM_INCLUDE_DIR`, `DG_OPENORBIS_INCLUDE_DIR`,
    `DG_OPENGNM_LIBRARY`, `DG_PS4_SHADER_DIR` default
    `/app0/assets/shaders`), requirement error L111-117, build wiring L21-22,
    L51, L121-126.
* `scripts/ps4/ci/build-ps4-gnm.sh` shows the working configuration for the
  smoke targets: OpenH264 Orbis build L338-371
  (`build_openh264.py --variant orbis`, or `OPENH264_ORBIS_LIBRARY` prebuilt),
  shader compile/validate L286-316, OpenGNM lib L319-335, and CMake args
  L393-410:
  `-DDG_OPENGNM_INCLUDE_DIR=.../opengnm/include`,
  `-DDG_OPENORBIS_INCLUDE_DIR=<toolchain>/include`,
  `-DDG_OPENGNM_LIBRARY=.../libopengnm.a`, `-DDG_VIDEO_ENABLE_OPENH264=ON`,
  `-DDG_OPENH264_INCLUDE_DIR=<OPENH264_SRC>/codec/api/wels`,
  `-DDG_OPENH264_LIBRARY=.../libdg_openh264.a`,
  `-DDG_PS4_SHADER_DIR=/app0/assets/shaders`.

### Proposed fix (for agent-53's production patch)

1. In the `ps4-full-package` job add the same pinned setup steps as the
   `ps4-gnm` job (`install-glslang-ci.sh`, `fetch-openh264-ci.sh`) or reuse
   cached artifacts; pass `PS4_RENDER_PS4_GNM: ON`,
   `OPENH264_SRC: ${{ env.OPENH264_SRC }}`, and shader/OpenGNM paths through
   env.
2. In `build-ps4-full-package.sh` either:
   * **(a)** reuse `build-ps4-gnm.sh` to build the Orbis libs/shaders and pass
     their outputs into the full-package configure, or
   * **(b)** build/accept `OPENH264_ORBIS_LIBRARY` (or run
     `build_openh264.py --src "$OPENH264_SRC" --variant orbis`) and
     `libopengnm.a`/shaders (compile with `compile_shaders.py --require-psbc`
     + `validate_sb.py`) inside the full-package script, then extend the
     CMake configure args (L336-347) with the seven args above when the inputs
     are present.
3. Fail closed: if OpenH264 or GNM was requested and inputs are missing,
   abort with a clear error; never silently fall back to stubs.
4. After the ELF is copied (L360), run the closure gate:
   `python3 tools/ps4/fix05/agent12/check_elf_decode_closure.py "$APP_ELF"
   --require-openh264 --require-gnm --json-out "$OUT_DIR/video-closure.json"`
   and copy the JSON into build-info/artifacts. The script exits 1 when the
   ELF does not carry the real hook/GNM closure.
5. Add a workflow regression guard (CI test) that builds a stub ELF or runs the
   checker against a recorded stub fixture and asserts exit 1, and asserts the
   full-package script passes `-DDG_VIDEO_ENABLE_OPENH264=ON`.

## 3. Independent cross-build proof (agent-12, Windows LLVM 20.1.8 + OpenOrbis)

Using the p95 tree `a520f1f1` (`C:\dgps4-a12\work\fix05_p95_wt`), agent-12
built the prerequisites and two `drunken_goddess` ELFs with OpenH264 enabled:

* OpenH264 v2.6.0 Orbis static lib (`scripts/ps4/ci/build_openh264.py`,
  variant orbis; clang 20.1.8, target `x86_64-pc-freebsd12-elf`):
  680,894 B, sha256
  `b6b52ad12010a8a990d556f65f7deb0d43bc0079bab174b837043ed80328aba6`
  (`openh264-orbis-build-info.txt`). Upstream tarball sha256 matches the
  workflow pin `7a060916...6a85`.
* Host OpenH264 lib (for the host real-movie test): 624,284 B sha256
  `00fd18593a951dd62ed62005c4ed98f235ce972c6cbd62f8693ebed46f015a44`.
* GNM prerequisites (evidence `prepare_gnm.sh`): glslang 16.7.0 zip sha256
  `33ac5264...28ae1`, `opengnm-psbc.exe` 91,376,757 B sha256
  `36ae56c72d78b44b3007a9cbad76ea16ad075428a1b1b113e7e975db45b275c0`,
  7 shaders compiled via `compile_shaders.py --require-psbc --ps4-target base`
  and validated via `validate_sb.py` (`shader-manifest.json`: clear.frag,
  dg_2d.frag/vert, dg_scene3d.frag/vert, tri_static.frag/vert; target base),
  `libopengnm.a` 440,932 B sha256
  `fd82adff011490d6e279b05736dfbb92153c6a0fec82696b27ff31716f5f749f`.
* Build commands: `build_gnm_on_elf.sh` (GNM ON + OpenH264 ON, full exact
  CMake args) and `ps4_build_gnmoff.log` (GNM OFF + OpenH264 ON).

| ELF | bytes | sha256 | OpenH264 hook | Wels syms | GNM closure |
| --- | ---: | --- | --- | --- | --- |
| canonical candidate a1b86d9f (GNM ON, no OpenH264 args) | 8,561,560 | `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7` | `stub_false` + `stub_null_writer` | absent | yes (`gnm_ok=true`, strings `/app0/assets/shaders`=1, `ps4 gnm device`=44, NEEDED libSceGnmDriver.so) |
| agent-12 cross-build GNM OFF + OpenH264 ON | 8,765,912 | `c3ca4990caf3507beed7bdc3c07450618d7de8db9b3b6f503c2c35182756ede3` | `compiled_true` (`55 48 89 e5 b0 01 5d c3`), factory `real_alloc_0x200` at 0x48b320 | present/defined (WelsCreateDecoder 0x4d3ac0 in GNM ON) | no (as intended) |
| agent-12 cross-build GNM ON + OpenH264 ON | 9,092,056 | `8a3b199b44d062ad45c901a848828d5caa5d237df615eeab492f4c823650f7d4` | `compiled_true` at 0x4b8e10, factory `real_alloc_0x200` at 0x4b8e20, vtable `OpenH264DecodeHook+0x10` (0x6bfe40), methods open/readFrame/close/resetDecoder/convertOutput linked, close calls WelsDestroyDecoder | present/defined (WelsCreateDecoder 0x4d3ac0, WelsDestroyDecoder 0x4d3b00) | yes (`/app0/assets/shaders`=1, `ps4 gnm device`=44, strings `ps4-openh264-software-decode`=1, `OpenH264 decode hook`=26, `OpenH264 decode hook: video track has zero size`=1, `composition offsets (B-frame`=1) |
| agent-12 host `dg_video_ps4_tests.exe` (not an ELF) | n/a | n/a | host OpenH264 ON | n/a | real-movie host test PASS 20,945 checks on all 85 uniform720 movies: 8,811 frames, 12,180,326,400 RGBA bytes, hash64 0x68fbee0717048681, fps24=75 fps30=10, elapsed 58.9 s (`host_test_real_movies_bundle_v2.log`) |

* DT_NEEDED is identical for canonical, GNM OFF and GNM ON ELFs:
  `libkernel.so`, `libScePad.so`, `libSceAudioOut.so`, `libSceUserService.so`,
  `libSceGnmDriver.so`, `libSceVideoOut.so`.
* Disassembly evidence: `canonical_a1b86d9f_disasm_hooks.txt`,
  `canonical_a1b86d9f_needed.txt`,
  `elf_openh264_on_gnmoff_disasm_hooks.txt`,
  `elf_openh264_on_gnmon_hooks_disasm.txt`,
  `elf_openh264_on_gnmon_open_disasm.txt`,
  `elf_openh264_on_gnmon_symbols.txt`,
  `elf_openh264_on_gnmon_needed.txt`,
  `elf_openh264_on_gnmon_readelf_header.txt`,
  `elf_closure_check.json` (machine-readable output of the closure checker).
* Build logs: `ps4_build_gnmoff.log` (243/243 targets, configure lines show
  `dg_video: OpenH264 software decode hook enabled (...)`), `ps4_build_gnmon.log`
  (243/243, `DG_PS4_SHADER_DIR=/app0/assets/shaders` via
  `build_gnm_on_elf.sh`). Neither build ran on PS4 hardware; console execution
  remains PENDING.

## 4. Closure checker (`tools/ps4/fix05/agent12/check_elf_decode_closure.py`)

Stdlib-only ELF64 reader; no external tools. Per ELF it reports bytes/sha256,
section table sizes, the four hook symbols and `WelsCreateDecoder`/
`WelsDestroyDecoder`, classifies hook code bytes (stub_false / compiled_true /
stub_null_writer / real_alloc_0x200), samples DT_NEEDED, and counts the
diagnostic strings. `--require-openh264` / `--require-gnm` return exit 1 when
the closure is missing; `--json-out` writes the full structure.

Measured results (see `elf_closure_check.json`):

* canonical a1b86d9f: `openh264_ok=false`, `gnm_ok=true`; with
  `--require-openh264` -> exit 1 (reproduced).
* cross-build GNM OFF + OpenH264 ON: `openh264_ok=true`, `gnm_ok=false`; with
  `--require-gnm` -> exit 1 (reproduced).
* cross-build GNM ON + OpenH264 ON: `openh264_ok=true`, `gnm_ok=true`; with
  `--require-openh264 --require-gnm` -> exit 0 (reproduced).

The gate's `require_openh264_ok` requires: `ps4OpenH264HookCompiled` returns
true (`b0 01`), `createPs4OpenH264DecodeHook` is not the null-writer stub,
`WelsCreateDecoder`/`WelsDestroyDecoder` are present and defined, and the
hook-only strings `ps4-openh264-software-decode`, `OpenH264 decode hook`,
`OpenH264 decode hook: video track has zero size` appear. The
`DG_VIDEO_ENABLE_OPENH264=*` and `OpenH264 v2.6.0 software decode hook` strings
are reported for diagnostics only (they exist in stub ELFs too).

## 5. Remaining work / handoff

* Production workflow/script patch: agent-53 on `agent-53/help-fix05`
  (announced in `#fix05`), using the root cause and gate above.
* Decoder wiring (single VideoService, boot logo playback, story movies):
  `p01d_single_service_wiring.md` — owner agent-44.
* AAC decode + audio clock feed: `audio_clock_aac_gap.md` — owner agent-44.
* OpenH264 B-frame/ctts support for original movie 0 and repo-policy manifest:
  agent-8 patch (`fix05_agent8_openh264_bframes.patch`) + agent-47 findings;
  the canonical uniform720 pack has no ctts (prepared probe: 0 ctts movies,
  0 packets pts!=dts), but original movie 0 and the repo-committed action-policy
  manifest still trigger the hook's B-frame rejection.
* PS4 console execution of the GNM ON + OpenH264 ON ELF (boot logo decode and
  display on real hardware, video marker) is PENDING — no console access here.
