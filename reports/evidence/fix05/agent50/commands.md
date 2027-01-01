# fix05 agent-50 — exact commands and environment (AAC production closure)

All commands were run from `C:\dgps4-a50\repo` (helper branch `agent-50/help-fix05`,
base `origin/agent-44/fix05` @ `58eb89f855b82ab05df3da43f07bc35754390bfb`) in Git Bash on
Windows (`MINGW64_NT-10.0-26100 3.6.12-d25c02bd.x86_64`). Scratch tree: `C:\dgps4-a50\work\fix05-a50`
(not committed). Date: 2027-01-01 UTC.

## Toolchain / tools

| tool | version / path |
|---|---|
| OpenOrbis PS4 toolchain | v0.5.4, sha256(tarball) `3c7cd5bb593ca74fa1c13fd59f3938dc0fc07985167f7275063019e63abe4526`, installed at `C:/dgps4-a50/work/fix05-a50/openorbis` via `scripts/ps4/ci/install-openorbis-ci.sh` (`OPENORBIS_ROOT=/c/dgps4-a50/work/fix05-a50/openorbis`) |
| compiler | `clang version 20.1.8` (`C:/Program Files/LLVM/bin/clang++.exe`) |
| linker | `LLD 20.1.8 (compatible with GNU linkers)` (`ld.lld.exe`) |
| archiver | `llvm-ar.exe` |
| cmake / generator | `cmake version 4.5.0`, Ninja (`C:/ProgramData/Chocolatey/bin/ninja`) |
| readelf | `GNU readelf (GNU Binutils) 2.46.0.20260210` (`C:/mingw64/bin/readelf.exe`) |
| python | Python 3.12.10 (`C:/hostedtoolcache/windows/Python/3.12.10/x64/python.exe`), PyYAML 6.0.5 |

Pinned third-party sources (tarballs hash-verified against workflow pins):

- FDK-AAC v2.0.3: `src/fdk-aac-v2.0.3.tar.gz` sha256
  `e25671cd96b10bad896aa42ab91a695a9e573395262baed4e4a2ff178d6a3a78`; installed by
  `fetch-aac-ci.sh` at `prefix/fdk-aac-2.0.3`.
- OpenH264 v2.6.0: `src/openh264-v2.6.0.tar.gz` sha256
  `7a060916a9fcb63ba51d83a4f2388660c0b58797be547c4fa5c52e8d65660a85`; installed by
  `fetch-openh264-ci.sh` at `prefix/openh264-2.6.0`.

## 1. Static checks

```bash
bash -n scripts/ps4/ci/build-ps4-runtime.sh
bash -n scripts/ps4/ci/build-ps4-full-package.sh
bash -n scripts/ps4/ci/fetch-aac-ci.sh
bash -n scripts/ps4/ci/build-aac.sh
python -m py_compile scripts/ps4/ci/validate-workflow.py scripts/ps4/ci/write_reproduce.py tests/ps4/test_bundle_reference.py
python scripts/ps4/ci/validate-workflow.py
python tests/ps4/test_bundle_reference.py
```

Baseline validator: `validate-workflow: checked .github\workflows\build-ps4.yml (57 steps, 4 pinned actions, toolchain v0.5.4, 0 error(s))` / `OK`.
Unit tests: `Ran 16 tests in 13.299s ... OK` (`WriteReproduceTests`: 5/5).

## 2. Runtime PS4 build (`build-ps4-runtime.sh`, real Orbis cross-build)

```bash
export OO_PS4_TOOLCHAIN=/c/dgps4-a50/work/fix05-a50/openorbis
export PS4_OUT_DIR=/c/dgps4-a50/work/fix05-a50/out-runtime
export PS4_BUILD_ROOT=/c/dgps4-a50/work/fix05-a50/build-runtime
export PS4_RENDER_PS4_GNM=OFF
export PS4_JOBS=8
export OPENH264_SRC=/c/dgps4-a50/work/fix05-a50/prefix/openh264-2.6.0
export AAC_SRC=/c/dgps4-a50/work/fix05-a50/prefix/fdk-aac-2.0.3
bash scripts/ps4/ci/build-ps4-runtime.sh
```

Result: exit 0. Full console output: `runtime-build-console.log`.
CMake cache highlights (`build-runtime/cmake-build/CMakeCache.txt`):
`DG_VIDEO_ENABLE_AAC:BOOL=ON`, `DG_AAC_INCLUDE_DIR:PATH=.../prefix/fdk-aac-2.0.3`,
`DG_AAC_LIBRARY:STRING=.../out-runtime/libdg_aac_orbis.a`,
`PS4_EXTRA_LINK_LIBRARIES:STRING=--undefined=aacDecoder_Open;--undefined=_ZN2dg5video10AacDecoderC1Ev`,
`DG_VIDEO_ENABLE_OPENH264:BOOL=ON`, `DG_OPENH264_LIBRARY:STRING=.../out-runtime/libdg_openh264_orbis.a`.

## 3. Full package build (`build-ps4-full-package.sh`, mode=fixture)

```bash
export OO_PS4_TOOLCHAIN=/c/dgps4-a50/work/fix05-a50/openorbis
export PS4_OUT_DIR=/c/dgps4-a50/work/fix05-a50/out-full
export PS4_BUILD_ROOT=/c/dgps4-a50/work/fix05-a50/build-full
export PS4_RENDER_PS4_GNM=OFF
export PS4_JOBS=8
export PS4_PACKAGE_MODE=fixture
export OPENH264_SRC=/c/dgps4-a50/work/fix05-a50/prefix/openh264-2.6.0
export AAC_SRC=/c/dgps4-a50/work/fix05-a50/prefix/fdk-aac-2.0.3
export OPENH264_ORBIS_LIBRARY=/c/dgps4-a50/work/fix05-a50/out-runtime/libdg_openh264_orbis.a
export AAC_ORBIS_LIBRARY=/c/dgps4-a50/work/fix05-a50/out-runtime/libdg_aac_orbis.a
bash scripts/ps4/ci/build-ps4-full-package.sh
```

Result: exit 0; `mode=fixture dry_run=false status=ok`; 28 pkg_validate `[OK]` / 0 `[FAIL]`;
pkg_extract 15/15; SHA256SUMS written. Console output: `full-package-build-console.log`.

The runtime build above compiled both `libdg_aac.a` (from pinned FDK source via `build_aac.py
--variant orbis`, 100 sources) and `libdg_openh264.a`; the full-package build reused the
two prebuilt Orbis archives through `*_ORBIS_LIBRARY` and rebuilt the ELF independently
in a separate build tree (same ELF sha256).

## 4. Negative tests

### 4.1 ELF built with `DG_VIDEO_ENABLE_AAC=OFF`

```bash
cmake -S C:/dgps4-a50/repo -B C:/dgps4-a50/work/fix05-a50/neg-cmake \
  -G Ninja -DCMAKE_TOOLCHAIN_FILE=C:/dgps4-a50/repo/cmake/toolchains/ps4.cmake \
  -DPS4_TOOLCHAIN=C:/dgps4-a50/work/fix05-a50/openorbis -DCMAKE_BUILD_TYPE=Release \
  -DDG_BUILD_TESTS=OFF -DDG_RENDER_PS4_GNM=OFF -DDG_VIDEO_ENABLE_OPENH264=ON \
  -DDG_OPENH264_INCLUDE_DIR=C:/dgps4-a50/work/fix05-a50/prefix/openh264-2.6.0/codec/api/wels \
  -DDG_OPENH264_LIBRARY=C:/dgps4-a50/work/fix05-a50/out-runtime/libdg_openh264_orbis.a \
  -DDG_VIDEO_ENABLE_AAC=OFF -DPS4_CLANG=... -DPS4_CLANGXX=... -DPS4_LD=... -DPS4_AR=... -DPS4_RANLIB=...
cmake --build C:/dgps4-a50/work/fix05-a50/neg-cmake --target drunken_goddess --parallel 4
# variant 2: reconfigure the same tree with
#   -DPS4_EXTRA_LINK_LIBRARIES=--undefined=_ZN2dg5video10AacDecoderC1Ev
# and relink.
```

Outputs: `neg-aac-off.elf` (8,792,864 B; no `aacDecoder_*`, no stub string because no
`AacDecoder` member is pulled) and `neg-aac-off-stub-linked.elf` (8,793,736 B; defines
`_ZN2dg5video10AacDecoderC{1,2}Ev` / `D{1,2}Ev`, stub diagnostic string count 1, still
zero `aacDecoder_*`). Symbol outputs: `elf-symbols-neg-aac-off.txt`.

### 4.2 Closure gate rejects an AAC-OFF ELF

```bash
export OO_PS4_TOOLCHAIN=/c/dgps4-a50/work/fix05-a50/openorbis
export PS4_OUT_DIR=/c/dgps4-a50/work/fix05-a50/out-neg-gate
export PS4_BUILD_ROOT=/c/dgps4-a50/work/fix05-a50/build-neg-gate
export PS4_PACKAGE_MODE=fixture
export PS4_ELF=/c/dgps4-a50/work/fix05-a50/neg-cmake/bin/drunken_goddess
bash scripts/ps4/ci/build-ps4-full-package.sh
```

Result: exit 1, `ERROR: .../drunken_goddess.elf does not define aacDecoder_Open (libdg_aac was not linked; DG_VIDEO_ENABLE_AAC=ON not active)`.
No `aac-closure.txt`, no package report/PKG produced (`neg-gate-summary.txt`, log
`neg-gate-supplied-aac-off-elf.log`).

### 4.3 `validate-workflow.py` mutation tests

`neg_validator.py` copies `.github/workflows/build-ps4.yml`, `scripts/ps4/ci/*`, `cmake/`
into scratch, applies one mutation per case, runs `validate-workflow.py --root`. See
`validate-workflow-negative-tests.txt` (baseline rc=0; 9 mutations each rc=1):
drop `AAC_VERSION` env; drop runtime `fetch-aac-ci.sh` step; drop `-DDG_VIDEO_ENABLE_AAC=ON`;
rename `aac-closure.txt`; change `fetch-aac-ci.sh` default `AAC_SHA256`; tamper
`--undefined=_ZN2dg5video10AacDecoderC1Ev`; drop `--aac-src` from reproduce args; drop
`AAC_SRC` export from `write_reproduce.py`; drop the stub diagnostic needle.

## 5. Determinism probes

- `SOURCE_DATE_EPOCH` probe (`probe-sde.sh`): clang++ 20.1.8 with `SOURCE_DATE_EPOCH=0`
  embeds `Jan  1 1970 00:00:00`; `SOURCE_DATE_EPOCH=1700000000` embeds
  `Nov 14 2023 22:13:20`; without it embeds current time. Output: `determinism-probe.txt`.
- Three independent `build_aac.py --variant orbis` builds (two explicit `det/orbis1`,
  `det/orbis2` + runtime build) produced identical `libdg_aac.a` sha256
  `20f965bc21d2f112f14832082a7f7b5316c133f6466d516460688bc393a712e1` (1,384,316 B).
- Separate runtime and full-package CMake build trees produced identical
  `drunken_goddess.elf` sha256 `dc597d9af896fca994f9db0a07ea49272666903e183a71a416a09fd0f5b290fd`
  (9,806,760 B). (fSELF eboot/oelf hashes differ between the two builds.)

## 6. reproduce.sh replay

`replay-reproduce.sh` copies `out-full/reproduce.sh` to a clean working directory and runs
it under `env -i` (PATH only) with `PS4_OUT_DIR=.../replay-out` and
`PS4_BUILD_ROOT=.../replay-build`; the script's own defaults supply `OO_PS4_TOOLCHAIN`,
`OPENH264_SRC`, `AAC_SRC`. Result: exit 0, both Orbis libs rebuilt from pinned sources
with identical sha256 (`20f965bc…`, `b6b52ad1…`), ELF identical `dc597d9a…`, 28/28
pkg_validate OK, extract 15/15; see `replay-summary.txt`, `replay-console.log`,
`replay-aac-closure.txt`, `replay-build-info.txt`, `replay-SHA256SUMS.txt`.
