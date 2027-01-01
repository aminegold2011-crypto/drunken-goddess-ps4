# fix05 agent-55 round 2 — real Orbis GNM=ON cross-build of the owner-adapter path

Round-2 slice: prove that the **owner-adapter API path** on
`agent-55/help-fix05` (`9e6a7d3b` = round-1 `4272de7d` + merge of a50
`9bf32356`) is PS4-buildable and links a real decode + GNM closure. a2/a21/a45
only built the a43 path-based `Mp4MovieAudioPcmSource` variant
(`open(const std::string&)`); this branch carries the owner (a44 `58eb89f8`)
demuxer-borrowing overload `Mp4MovieAudioPcmSource::open(const Mp4Demuxer&, std::string*)`
and a `MovieAudioPlayback` that owns the `Mp4Demuxer`.

All commands run on `C:\dgps4-a55` (Git Bash on Windows) on 2027-01-01 UTC.

## 1. Toolchain / pinned inputs

| item | version / path / hash |
|---|---|
| OpenOrbis PS4 toolchain | v0.5.4, tarball `toolchain-llvm-18.tar.gz`, sha256 `3c7cd5bb593ca74fa1c13fd59f3938dc0fc07985167f7275063019e63abe4526`, installed with `scripts/ps4/ci/install-openorbis-ci.sh` (`OPENORBIS_ROOT=/c/dgps4-a55/work/orbis/openorbis`) |
| compiler / linker | `clang version 20.1.8` / `LLD 20.1.8 (compatible with GNU linkers)` (`C:/Program Files/LLVM/bin/`) |
| CMake / Ninja | `cmake version 4.5.0`, Ninja (`C:/ProgramData/Chocolatey/bin/ninja`) |
| readelf / disassembler | GNU readelf 2.46.0 (`C:/mingw64/bin/readelf.exe`), `LLVM 20.1.8 llvm-objdump.exe` |
| glslang | 16.7.0 Windows x86_64 release (`glslang.exe`, zip sha256 `33ac52645145fe2f31f4d7bd451d9b5b8843a38d43efb8945aab49cc9fe28ae1`), `GLSLANG_VALIDATOR=/c/dgps4-a55/work/orbis/glslang-16.7.0/bin/glslang.exe` |
| OpenH264 source | v2.6.0 tree `C:/dgps4-a55/work/fix05_libs/openh264-652bdb7719f30b52b08e506645a7322ff1b2cc6f` |
| FDK-AAC source | v2.0.3 (tarball sha256 `e25671cd96b10bad896aa42ab91a695a9e573395262baed4e4a2ff178d6a3a78`), extracted by `fetch-aac-ci.sh` (`AAC_SRC=/c/dgps4-a55/work/orbis/fdk-aac-2.0.3`) |
| Python | 3.12.10 (`C:/hostedtoolcache/windows/Python/3.12.10/x64/python.exe`) + PyYAML 6.0.5, Mako 1.4.3 (needed by `build_psbc.py` Mesa codegen) |
| host C++ | MinGW `C:/mingw64/bin/g++.exe` (GCC 15.2.0) |

Setup note: `install-openorbis-ci.sh` + `fetch-aac-ci.sh` succeeded on the
first run; the first `opengnm-psbc` configure stopped asking for `yaml`/`mako`
(`python -m pip install pyyaml mako`) and the build succeeded after that.
No PS4-specific source patch was needed for the owner-adapter branch.

## 2. Branch merge

```text
git config user.name "agent-55"; git config user.email "agent-55@localhost"
git merge --no-ff 9bf32356 -m "fix05 helper a55 r2: merge a50 9bf32356 (FDK-AAC Orbis build closure) for PS4 Orbis GNM=ON build of owner-adapter path"
```

Clean merge (no conflicts; only scripts/workflow/tests/docs/evidence from a50).
`9e6a7d3b` is the merge commit; source tree of `src/`/`tests/` unchanged from
round-1 `4272de7d`.

## 3. Real Orbis GNM=ON + OpenH264 + FDK-AAC build

```bash
export OO_PS4_TOOLCHAIN=/c/dgps4-a55/work/orbis/openorbis
export OPENH264_SRC=/c/dgps4-a55/work/fix05_libs/openh264-652bdb7719f30b52b08e506645a7322ff1b2cc6f
export AAC_SRC=/c/dgps4-a55/work/orbis/fdk-aac-2.0.3
export GLSLANG_VALIDATOR=/c/dgps4-a55/work/orbis/glslang-16.7.0/bin/glslang.exe
export PS4_OUT_DIR=/c/dgps4-a55/work/orbis/out
export PS4_BUILD_ROOT=/c/dgps4-a55/work/orbis/build
export PS4_PSBC_WORK=/c/dgps4-a55/work/orbis/psbc-work
export PS4_PSBC_DIST=/c/dgps4-a55/work/orbis/psbc-dist
export PS4_JOBS=8
export PS4_RENDER_PS4_GNM=ON
bash scripts/ps4/ci/build-ps4-runtime.sh
```

Result: **exit 0**, `[ps4-runtime] runtime ELF/OELF/eboot + fake PKG complete
(28 pkg_validate checks OK)`. Key log lines (`orbis-build-console-tail.txt`):

```text
[ps4-runtime] GNM renderer enabled (DG_RENDER_PS4_GNM=ON): preparing opengnm-psbc, .sb shaders and libopengnm.a
[ps4-runtime] opengnm-psbc built: d5f0028beed5c4796b50911a3116bf8cec6c908f7f73ca979eeebf6c3a467614 (92299671 bytes)
[ps4-runtime] GNM prerequisites ready: psbc=opengnm-psbc.exe libopengnm=440932 bytes shaders=7
[ps4-runtime] OpenH264 Orbis archive ready: .../libdg_openh264_orbis.a (b6b52ad12010a8a990d556f65f7deb0d43bc0079bab174b837043ed80328aba6)
[ps4-runtime] FDK-AAC Orbis archive ready: .../libdg_aac_orbis.a (20f965bc21d2f112f14832082a7f7b5316c133f6466d516460688bc393a712e1)
[ps4-runtime] compiler: /c/Program Files/LLVM/bin/clang++ (clang version 20.1.8)
[ps4-runtime] linker:   /c/Program Files/LLVM/bin/ld.lld (LLD 20.1.8 (compatible with GNU linkers))
[ps4-runtime] configuring runtime target (cmake/toolchains/ps4.cmake, DG_RENDER_PS4_GNM=ON)
[ps4-runtime] building target drunken_goddess (8 jobs)
[ps4-runtime] running create-fself -> oelf + eboot.bin
[ps4-runtime] staged 7 .sb shaders under assets/shaders (console /app0/assets/shaders)
[ps4-runtime] packaging fake PKG with scripts/ps4/build_pkg.py
[ps4-runtime] runtime ELF/OELF/eboot + fake PKG complete (28 pkg_validate checks OK)
```

Artifacts (`build-info.txt`, `SHA256SUMS.txt`):

| artifact | bytes | sha256 |
|---|---|---|
| `drunken_goddess.elf` | 10,142,000 | `47f0e481a8566beeb69c3905f0c514b52eab5a57018139da8a0769606f301607` |
| `drunken_goddess.oelf` | 10,391,216 | `d1eeb672680acccfb387c78b2c706c99216b810e01c6af11d8b45c2290f8c2c0` |
| `drunken_goddess.eboot.bin` | 8,330,016 | `69e9e507d280a0d63b38f4de080a347377f069789cb8fd4be1b6e9a4495531a8` (fSELF magic `4f153d1d`) |
| `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` | 10,944,512 | `6591d1784b63866631a35665dde519b89376dd65df4f360f685e4b0b195296a7` |
| `libdg_openh264_orbis.a` | 680,894 | `b6b52ad12010a8a990d556f65f7deb0d43bc0079bab174b837043ed80328aba6` |
| `libdg_aac_orbis.a` | 1,384,316 | `20f965bc21d2f112f14832082a7f7b5316c133f6466d516460688bc393a712e1` |
| `shader-manifest.json` | 3,059 | `8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2` (7 `.sb` shaders) |

Comparison with peer Orbis builds of the **a43 path-based** variant:
a2 ELF `91a2b605…` 10,142,496 B (496 B larger), a21 GNM=ON ELF
`30c7db23…`; mine is the separate owner-adapter code path, so identical size
is not expected. `libdg_aac_orbis.a` / `libdg_openh264_orbis.a` /
shader-manifest hashes match a50/a2 bit-for-bit.

## 4. Closure gate (independent checker + direct ELF verification)

```bash
python -X utf8 check_elf_decode_closure.py out/drunken_goddess.elf \
  --require-openh264 --require-gnm --json-out elf_closure_a55.json
# exit 0
```

Output (`elf_closure_check.txt`, `elf_closure_a55.json`):

```text
drunken_goddess.elf: bytes=10142000 sha256=47f0e481... openh264_compiled=compiled_true
  openh264_create=non_stub_other ffmpeg_compiled=stub_false wels=True/True
  openh264_ok=True gnm_ok=True
  needed: libkernel.so, libScePad.so, libSceAudioOut.so, libSceUserService.so,
          libSceGnmDriver.so, libSceVideoOut.so
```

Direct stdlib-only ELF verification (`verify_closure.py` -> `verify_closure_out.txt`):

- `ps4OpenH264HookCompiled` @ `0x4cb220`: bytes `55 48 89 e5 b0 01 5d c3`
  (`movb $1,%al; retq`) -> compiled-in, not the OFF stub.
- `aacDecoderCompiled` @ `0x4b4660`: same bytes `55 48 89 e5 b0 01 5d c3` -> true.
- `WelsCreateDecoder` @ `0x4de8d0` size 52, `WelsDestroyDecoder` @ `0x4de910`
  size 18: defined FUNC in `.text`.
- `aacDecoder_Open` @ `0x5303d0` (495 B), `aacDecoder_ConfigRaw` @ `0x52fa80`
  (153 B), `aacDecoder_Fill` @ `0x530970` (116 B), `aacDecoder_DecodeFrame` @
  `0x5309f0` (7368 B), `aacDecoder_Close` @ `0x5308e0` (139 B),
  `aacDecoder_SetParam` @ `0x52fcf0` (1013 B), `aacDecoder_GetStreamInfo` @
  `0x5326c0` (10 B): all defined FUNC in `.text`.
- `Mp4MovieAudioPcmSource::open` overloads in `.symtab`: only
  `_ZN2dg5video22Mp4MovieAudioPcmSource4openERKNS0_10Mp4DemuxerEPNSt3__112basic_string...`
  @ `0x4c7b20` (2007 B, demuxer-borrowing owner adapter). Path-based
  `open(std::string const&)` is **not present** in the ELF.
- `_ZTVN2dg5video22Mp4MovieAudioPcmSourceE` @ `0x7a3eb8`: `.rela.dyn`
  `R_X86_64_RELATIVE` slots: `0x7a3ec8 -> ~D1 0x4c7890`, `0x7a3ed0 -> ~D0
  0x4c7af0`, `0x7a3ed8 -> seekTo 0x4c8450`, `0x7a3ee0 -> readPcm 0x4c8ba0`,
  `0x7a3ee8 -> atEnd 0x4c8d20` (virtual dispatch to the owner-adapter source).

## 5. Direct call/tail-jump xrefs (`llvm-objdump -d`, `analyze_xrefs.py`)

`elf_decode_xrefs_a55.txt` (inter-function direct branches only; 20 decode-lib
xrefs):

- OpenH264: `WelsCreateDecoder` 1 call from `OpenH264DecodeHook::resetDecoder`;
  `WelsDestroyDecoder` 3 calls from `OpenH264DecodeHook::close/resetDecoder`;
  `createPs4OpenH264DecodeHook` called from `createPs4VideoDecodeHook`
  (factory); `ps4OpenH264HookCompiled` called from
  `queryPs4VideoBackendAvailability`.
- FDK-AAC: `aacDecoder_Open` 1 (from `AacDecoder::Impl::openHandle`),
  `aacDecoder_ConfigRaw` 1 (`openHandle`), `aacDecoder_SetParam` 1
  (`openHandle`), `aacDecoder_GetStreamInfo` 2 (`openHandle`, `tryDecode`),
  `aacDecoder_Fill` 2 (`tryDecode`, `replayHistory`), `aacDecoder_DecodeFrame`
  2 (`tryDecode`, `replayHistory`), `aacDecoder_Close` 7 (wrapper dtor/close/
  open/handle errors + defensive close in `aacDecoder_Open`).
- Owner-adapter chain:
  `Ps4RuntimePorts::prepareTitle` calls `Ps4AudioRuntime::openWithCallback`
  with `&Ps4RuntimePorts::Impl::audioRenderCallback` (disasm `0xdbf06 leaq
  0xd91c0` + `0xdbf1b callq 0x42eb10`);
  `audioRenderCallback` tail-jumps to `mixMovieAudio` (`0xd9237`);
  `mixMovieAudio` calls `MovieAudioGrainFeeder::renderFloat` (`0x3d816b`);
  `VideoService::preloadImpl` -> `MovieAudioPlayback::prepare` (`0x3d7860`);
  `prepare` calls `Mp4Demuxer::openFile` (`0x3d791e`) then
  `Mp4MovieAudioPcmSource::open(Mp4Demuxer const&)` (`0x3d793c`, owner adapter)
  then `MovieAudioGrainFeeder::setSource` (`0x3d7964`);
  `Mp4MovieAudioPcmSource::open` calls `beginAtPresentationFrame` and
  `AacDecoder::open`; `readPcm` -> `decodeNextAccessUnit` ->
  `AacDecoder::decodeAccessUnit`; `AacDecoder::open`/`seekTo` call
  `aacDecoder_Open`/`ConfigRaw`/`Fill`/`DecodeFrame`.
- Boot-logo presentation (a33 fix): `main` lambda tail-jumps to
  `Ps4RuntimePorts::tickBootVideo` (`0x53e0`); `tickBootVideo` calls
  `Ps4VideoPresentation::tick` (`0xdf6b7`); `playBootLogo` calls `playMovie`.
  `focused disassembly in chain_disasm_a55.txt`.

## 6. Clean host rebuild + regression tests after the a50 merge

Host CMake/Ninja build (MinGW GCC 15.2.0, `-DDG_BUILD_TESTS=ON
-DDG_VIDEO_ENABLE_OPENH264=ON -DDG_VIDEO_ENABLE_AAC=ON
-DDG_VIDEO_ENABLE_FFMPEG=OFF`, OpenH264/FDK-AAC host archives from round 1);
`host-build-console-tail.txt`: 275 targets, exit 0. All 11 suites PASS
(`host_tests/*.log`):

```text
dg_video_tests                    PASS 1117 checks
dg_runtime_tests                  ALL TESTS PASSED
dg_movie_audio_tests              PASS 2755 checks, 0 failures
dg_movie_audio_source_tests       PASS 84 checks, 0 failures
dg_movie_audio_runtime_tests      PASS 35 checks, 0 failures (pcm_mismatches=0)
dg_movie_audio_playback_tests     checks=9780 failures=0
dg_mp4_movie_audio_source_tests   checks=16476 failures=0
dg_ps4_boot_logo_video_tests      PASS checks=168 (973 frames, 973 uploads)
dg_ps4_boot_logo_present_tests    PASS checks=126 (final_nonblack=0/2304)
dg_ps4_video_presentation_tests   Summary: 683 checks, 0 failures
dg_video_ps4_tests                PASS 7014 checks
```

Static checks after a50 merge:

```text
python scripts/ps4/ci/validate-workflow.py
  validate-workflow: checked .github\workflows\build-ps4.yml (57 steps, 4 pinned actions, toolchain v0.5.4, 0 error(s))
  validate-workflow: OK
python tests/ps4/test_bundle_reference.py
  Ran 16 tests in 5.193s -- OK
bash -n build-ps4-runtime.sh build-ps4-full-package.sh fetch-aac-ci.sh build-aac.sh  -> all OK
```

## 7. Scope / what this does and does not prove

Proven by observation: the owner-adapter branch cross-compiles and links for
PS4 (`x86_64-pc-freebsd12-elf`, Orbis libs) with GNM=ON + OpenH264 + FDK-AAC,
passes the a12 decode-closure gate with `--require-openh264 --require-gnm`,
contains defined Wels/aacDecoder code and direct call xrefs from the runtime
call chain, carries the owner demuxer-borrowing `open` overload (no path-based
overload), builds a valid fSELF eboot + fake PKG with 28/28 `pkg_validate`
checks, and all host regression suites pass after merging a50.

Explicitly **NOT** claimed: no PS4 hardware/console run was performed here
(console execution remains PENDING; same as a2/a21/a45), and this evidence is
host toolchain cross-build + static ELF verification only. The 11/973
boot-logo dropped-frame audio-clock issue remains owned by a48; this slice did
not modify the audio-clock code.
