# PS4 GNM shader pipeline activation (task p21)

Status: **implemented and verified on the host build path** (Windows Git Bash,
MinGW + OpenOrbis v0.5.4 + OpenGNM + glslang 16.7.0). `opengnm-psbc` builds
from its pinned upstream sources, compiles the five real GNM `.sb` shaders via
`glslang` + `opengnm-psbc`, and `validate_sb.py` proves the container headers,
stage, GPU target, GCN code size, shader hash and PS4 CRC32. The real runtime
and full-package build scripts now default to `DG_RENDER_PS4_GNM=ON`, prepare
PSBC/shaders/`libopengnm.a` through one shared helper, link the OpenGNM backend
into the runtime ELF, stage the `.sb` files at `assets/shaders/` (console
`/app0/assets/shaders`), and produce ELF/OELF/eboot/fake-PKG artifacts with
recorded hashes.

**Not verified on hardware:** no PS4 console is available in the fleet. The
ELF/OELF/eboot/PKG artifacts are statically verified only; console install,
launch and on-screen frames remain pending (see `docs/ps4/shaders.md` section 6
and `docs/ps4/release_signoff.md`).

## 1. Toolchain inputs

| Component | Pin / version | Verified hash / notes |
| --- | --- | --- |
| `PS4-OpenGNM/opengnm-psbc` | `28697f007862427ebec54388ec972ce6e3545912` | fetched by `scripts/ps4/opengnm/build_psbc.py` |
| `PS4-OpenGNM/opengnm` | `4b295ca54c82c83acf308d1c646a2dfa9ae57350` | headers + Orbis `libopengnm.a` sources |
| `KhronosGroup/SPIRV-Headers` | `ce4f29cd5a7b810166292fcf2bb0f7fb9918c60e` | fetched by `build_psbc.py` |
| `KhronosGroup/Vulkan-Headers` | `b32b336a4e540ca06c830c48deee337b6f5bca20` | fetched by `build_psbc.py` |
| Khronos `glslang` | `16.7.0` | Windows CLI `glslang.exe`: 5,184,512 bytes, sha256 `df70126aa068f81fcd6e09103465e558d440756d9aedddf7195c57ad077685d66`; `glslang --version` prints `Glslang Version: 11:16.7.0`. Linux CI uses `scripts/ps4/ci/install-glslang-ci.sh` (sha256 `d0b5b4e5c49555481787cbe609dc1852e5b3c2c077d2ff2c1c1286f2d8697b9c`). |
| OpenOrbis PS4 Toolchain | `v0.5.4` | `toolchain-llvm-18.tar.gz` 158,688,666 bytes, sha256 `3c7cd5bb593ca74fa1c13fd59f3938dc0fc07985167f7275063019e63abe4526` |
| PSBC build host tools | MinGW `gcc`/`g++` 14.2.0, GNU make, Python 3.12.10, PyYAML 6.0.5, Mako 1.4.3 | PSBC's Mesa SPIR-V->NIR codegen is generated with Mako/YAML at build time |
| PS4 app host tools | clang/clang++ 20.1.8, LLD 20.1.8, CMake 3.31.6, Ninja 1.13.2, `readelf` | `cmake/toolchains/ps4.cmake` cross target |

### 1.1 `opengnm-psbc` build and deterministic hash

`scripts/ps4/opengnm/build_psbc.py` checks out the four pinned repositories,
verifies each HEAD, applies the minimal portability patches, runs `make`, and
writes `psbc-build-info.txt`.

The first local rebuilds produced a different `opengnm-psbc.exe` hash every
run (all 91,384,437 bytes; observed `0930de06…`, `8c773d9b…`, `71fdd13b…`)
because MinGW's PE linker writes the wall-clock link timestamp into the COFF
header. `build_psbc.py` now adds `-Wl,--no-insert-timestamp` to `LDFLAGS` on
Windows. Two consecutive clean rebuilds from the same work directory then
produced the same binary:

| Build | Bytes | SHA-256 | PE `Time/Date` |
| --- | ---: | --- | --- |
| run 1 (after patch) | 91,384,437 | `2f4bd85a6daee572ce91558842abbcddd79db151629e8213e5b7c26c453217ed` | `Thu Jan  1 00:00:00 1970` |
| run 2 (after patch) | 91,384,437 | `2f4bd85a6daee572ce91558842abbcddd79db151629e8213e5b7c26c453217ed` | `Thu Jan  1 00:00:00 1970` |

The Linux CI (clang-18) PSBC binary from s08 is 48,018,040 bytes, sha256
`4a7eeb845425afd288f4a27debd1725d13d72504a55d0aa487e2d6869a833c04`; both host
builds emit byte-identical `.sb` shaders (section 2).

### 1.2 `libopengnm.a` (Orbis static library)

`scripts/ps4/opengnm/build_opengnm_ps4.py` compiles the 27 pinned OpenGNM Orbis
C sources with `clang --target=x86_64-pc-freebsd12-elf` and archives with
`llvm-ar`. This Windows build (clang 20.1.8):

| Item | Bytes | SHA-256 |
| --- | ---: | --- |
| `libopengnm.a` | 440,932 | `fd82adff011490d6e279b05736dfbb92153c6a0fec82696b27ff31716f5f749f` |

The s08 Linux CI archive built with clang-18 is 443,116 bytes, sha256
`a92b8e7915bde1863cd95506c729cfdd1559b8eea56b9e32485635ad5b3b8ebb`; the size/hash
difference is compiler/archive metadata, not source. The linked ELFs are
therefore host-compiler specific and are recorded with their hashes below.

## 2. GNM shader set and validation

`src/render/ps4/scripts/compile_shaders.py --require-psbc --ps4-target base`
compiles all 9 GLSL sources in `src/render/ps4/shaders/` to SPIR-V with glslang
and feeds the 5 GNM shaders to `opengnm-psbc -4` (PS4 base, GFX7); the 4
RADV/Vulkan prototype shaders are SPIR-V only. `scripts/ps4/opengnm/validate_sb.py
--target base --manifest shader-manifest.json` validates every `.sb`.

Output set (`shader-manifest.json` schema 1, target `base`, GNM target mode 1,
sha256 `604c4ca89e5b971cc2f485aea58580ab4a712ac14f82412fb706db6766322da2`):

| File | Bytes | SHA-256 | Stage / GNM type | GCN code | Shader hash | CRC32 | Used by |
| --- | ---: | --- | --- | ---: | --- | --- | --- |
| `clear.frag.sb` | 240 | `be391a2b3606e4bc9d4142727384b420062429ca7346000ea4d17cfdaf1c2630` | PS / 2 | 68 | `16e03e8c383d5214` | `0xeb175efc` | `ps4_gnm_device_ps4.cpp` clear pass |
| `dg_2d.frag.sb` | 340 | `411de9fafa40b7ab4b07e1575cb021db0677ad91e871522bd7fef83167030192` | PS / 2 | 164 | `8bf38db5495caf35` | `0x1fd77411` | GNM 2D quad / text-atlas pass |
| `dg_2d.vert.sb` | 228 | `7a93aa8f021362e376cd1f69c23a68f162e2526c58df1ce1d2b25f7dd459540d` | VS / 1 | 60 | `0653987e8a64f2ac` | `0xe5383e57` | GNM 2D quad / text-atlas pass |
| `tri_static.frag.sb` | 248 | `a85b5ac8f4fd4089d3a8943e11f22c597705de02da05ea24567d046bdb93200f` | PS / 2 | 76 | `c9073741bde58f9b` | `0x05ed0bb7` | M1 static 3D mesh prototype |
| `tri_static.vert.sb` | 304 | `dbc2c7f4d19c29a23c5361049cd7dac299ed6c40f36dfc0e153ced7a9e13183c` | VS / 1 | 152 | `5cad813525cc96d8` | `0x95bb75e0` | M1 static 3D mesh prototype |

All five hashes match the s08 Linux CI values in `docs/ps4/shaders.md` section
3 byte-for-byte. `validate_sb.py` output:

```text
OK clear.frag.sb: 240 bytes sha256=be391a2b... stage=2 target=1 gcn=68B crc=0xeb175efc
OK dg_2d.frag.sb: 340 bytes sha256=411de9fa... stage=2 target=1 gcn=164B crc=0x1fd77411
OK dg_2d.vert.sb: 228 bytes sha256=7a93aa8f... stage=1 target=1 gcn=60B crc=0xe5383e57
OK tri_static.frag.sb: 248 bytes sha256=a85b5ac8... stage=2 target=1 gcn=76B crc=0x05ed0bb7
OK tri_static.vert.sb: 304 bytes sha256=dbc2c7f4... stage=1 target=1 gcn=152B crc=0x95bb75e0
validate_sb: 5 shader binary(ies) valid for PS4 target=base (GNM target mode 1)
```

**Coverage note (honest scope):** the brief mentions "UI quad, text atlas, 3D
mesh/skinning, flipbook, postprocess as needed". The repo currently contains
GLSL sources only for clear, 2D quad/text (one textured vertex-colour pipeline,
used for both geometry and glyph-atlas quads) and a static 3D mesh prototype.
There are no skinning, flipbook, postprocess or material shader sources yet,
and `ps4_gnm_device_ps4.cpp` loads only `clear.frag.sb`, `dg_2d.vert.sb` and
`dg_2d.frag.sb`; `tri_static.*` is referenced by the M1 prototype. Those
additional shader families belong to p23 (3D models/skeletal animation/
materials/flipbooks/cut-ins) and p22/p26; no shader was invented for this task.

## 3. Build script and CI changes

| File | Change |
| --- | --- |
| `scripts/ps4/ci/gnm_prepare.sh` (new) | Shared helper sourced by the runtime and full-package scripts: locate glslang, build `opengnm-psbc` (`build_psbc.py`), run `compile_shaders.py --require-psbc --ps4-target base`, run `validate_sb.py --target base` writing `shader-manifest.json`, copy `.sb` to `$OUT_DIR/app0/assets/shaders/`, build `libopengnm.a`, export `GNM_CMAKE_ARGS` (`DG_OPENGNM_INCLUDE_DIR`, `DG_OPENORBIS_INCLUDE_DIR`, `DG_OPENGNM_LIBRARY`, `DG_PS4_SHADER_DIR=/app0/assets/shaders`), copy PSBC/OpenGNM build-info and logs to `$OUT_DIR`. |
| `scripts/ps4/ci/build-ps4-runtime.sh` | `PS4_RENDER_PS4_GNM` defaults `ON` (validated `ON|OFF`); runs `prepare_gnm_toolchain`, passes `-DDG_RENDER_PS4_GNM=$RENDER_GNM` + GNM CMake args, asserts `clear.frag.sb`/`dg_2d.vert.sb`/`dg_2d.frag.sb` strings and the `sceGnmSubmitAndFlipCommandBuffers` import in the ELF, stages `assets/shaders/*.sb` into the package, writes GNM/PSBC/libopengnm/shader manifest/ELF/OELF/eboot/PKG hashes to `build-info.txt` + `SHA256SUMS.txt`. `--GNM OFF` still builds the nullptr hook stub. |
| `scripts/ps4/ci/build-ps4-full-package.sh` | `PS4_RENDER_PS4_GNM` defaults `ON`; optional `PS4_SHADER_DIR` for prebuilt shaders; when building the app with GNM ON calls `prepare_gnm_toolchain`, passes GNM CMake args, forwards `--shader-dir` to `package_full.py`, records GNM metadata in `build-info.txt`, extends `SHA256SUMS.txt` to staged subdirectories (`find -type f`). |
| `scripts/ps4/package_full.py` | New optional `--shader-dir DIR`: stages `assets/shaders/<name>` with `kind: "gnm-shader"`, size, sha256, source; rejects missing/empty `.sb` directories in both real and `--dry-run` modes. |
| `scripts/ps4/ci/build-ps4-gnm.sh` | Honors `PS4_PSBC_WORK`/`PS4_PSBC_DIST` caches; Windows glslang lookup uses `glslang${EXE}` and `-f` instead of `-x`. |
| `scripts/ps4/opengnm/build_psbc.py` | MinGW `-Wl,--no-insert-timestamp` for reproducible PE output. |
| `.github/workflows/build-ps4.yml` | `ps4-runtime` timeout 30→45 min, `ps4-full-package` 45→60 min; both install `python3-yaml python3-mako` (PSBC Mesa codegen), verify imports, and run `scripts/ps4/ci/install-glslang-ci.sh`. |
| `scripts/ps4/ci/validate-workflow.py` | Static checks for `gnm_prepare.sh`, GNM-ON defaults/wiring, `--shader-dir`/`gnm-shader`, and glslang + PyYAML/Mako installation in both jobs. |

`scripts/ps4/ci/build-ps4-cross-compile.sh` intentionally stays at
`DG_RENDER_PS4_GNM=OFF` (separate cross-compile matrix; `validate-workflow.py`
asserts that behavior).

## 4. Local reproduction (Windows Git Bash)

Prerequisites: extracted OpenOrbis v0.5.4 toolchain, glslang 16.7.0 CLI,
host LLVM clang/lld 20.1.8, CMake/Ninja, Python with PyYAML + Mako, MinGW
gcc/g++ for PSBC.

```bash
export OO_PS4_TOOLCHAIN="C:/Users/RDP/AppData/Local/Temp/opencode/p21/openorbis-extract/OpenOrbis/PS4Toolchain"
export GLSLANG_VALIDATOR="C:/Users/RDP/AppData/Local/Temp/opencode/p21/glslang/bin/glslang.exe"
export PS4_PSBC_WORK="C:/Users/RDP/AppData/Local/Temp/opencode/p21/psbc-work"
export PS4_PSBC_DIST="C:/Users/RDP/AppData/Local/Temp/opencode/p21/out/psbc-dist"
export PS4_JOBS=8

# Standalone GNM CI path (PSBC + .sb + libopengnm + 3 test apps):
PS4_BUILD_ROOT="C:/Users/RDP/AppData/Local/Temp/opencode/p21/final/gnm-build" \
PS4_OUT_DIR="C:/Users/RDP/AppData/Local/Temp/opencode/p21/final/gnm" \
  bash scripts/ps4/ci/build-ps4-gnm.sh

# Runtime build, GNM ON by default (drunken_goddess ELF/OELF/eboot + fake PKG):
PS4_BUILD_ROOT="C:/Users/RDP/AppData/Local/Temp/opencode/p21/final/runtime-build" \
PS4_OUT_DIR="C:/Users/RDP/AppData/Local/Temp/opencode/p21/final/runtime" \
  bash scripts/ps4/ci/build-ps4-runtime.sh

# Full-package fixture mode, GNM ON by default (app + synthetic bundle -> PKG):
PS4_PACKAGE_MODE=fixture \
PS4_BUILD_ROOT="C:/Users/RDP/AppData/Local/Temp/opencode/p21/final/full-build" \
PS4_OUT_DIR="C:/Users/RDP/AppData/Local/Temp/opencode/p21/final/full" \
  bash scripts/ps4/ci/build-ps4-full-package.sh
```

On Linux CI, the wrapper installs glslang and calls the same scripts with
`clang-18`/`clang++-18`/`ld.lld-18` defaults after
`install-openorbis-ci.sh`, `install-glslang-ci.sh`, and apt
`python3-yaml python3-mako`.

Run outputs are written under the caller's `PS4_OUT_DIR` (never committed):
`psbc-build-info.txt`, `shader-manifest.json`, `shader-compile.log`,
`shader-validate.log`, `app0/assets/shaders/*.sb`, the ELF/OELF/eboot/PKG,
`build-info.txt` and `SHA256SUMS.txt`.

### 4.1 Direct PSBC + shader commands

```bash
python scripts/ps4/opengnm/build_psbc.py \
  --work-dir "C:/.../psbc-work" --out-dir "C:/.../psbc-dist" --jobs 8
python src/render/ps4/scripts/compile_shaders.py \
  --require-psbc --ps4-target base \
  --glslang "C:/.../glslang/bin/glslang.exe" \
  --psbc "C:/.../psbc-dist/opengnm-psbc.exe" \
  --spirv-out "C:/.../shaders/spv" --sb-out "C:/.../shaders/sb"
python scripts/ps4/opengnm/validate_sb.py \
  --sb-dir "C:/.../shaders/sb" --target base \
  --manifest "C:/.../shader-manifest.json"
```

## 5. Recorded local evidence (2026-12-30, Windows Git Bash)

All runs used the pinned toolchains above and `PS4_JOBS=8`. The local
OpenOrbis extraction has no `.dgps4-openorbis-ci` marker, so `build-info.txt`
reports `openorbis_version=unknown` / `openorbis_sha256=unknown`; the archive
hash is recorded in section 1.

### 5.1 Standalone GNM build (`build-ps4-gnm.sh`, exit 0)

3 ELFs, 3 OELFs, 3 eboots, 3 fake PKGs; 84 `pkg_validate` `[OK]` checks total
(28 per package, 0 `[FAIL]`); 5 `.sb` under `app0/assets/shaders`.

| Artifact | Bytes | SHA-256 |
| --- | ---: | --- |
| `dg_ps4_firstlight.elf` | 2,005,240 | `fffcbc028c69b8cdbec68c979bae8128e9bc811caa6483a477f8e8ceaf1a69c7` |
| `dg_ps4_firstlight.oelf` | 2,085,288 | `a605665bcd4f6ee13a22ea0a41ac3c51daf19be2a1ea1452c11bf3d4a0d7ce61` |
| `dg_ps4_firstlight.eboot.bin` | 1,429,120 | `ba879a6e0c3970f2727ac7e4a9a553c7e932b4664568faaeb2a83bc570275b93` |
| `IV0000-DGOD00002_00-DRUNKENGODDESS00.pkg` | 6,619,136 | `8d6cc192a14d5f4178ba332e2615bdd4bdfc18aacacf4d1908979bc7e9ea0be7` |
| `dg_ps4_ui2d.elf` | 2,139,784 | `3777c1510ac4a7536126a14a52952ece24f66c30ada6ab67d8d54b8a855f6c1e` |
| `dg_ps4_ui2d.oelf` | 2,220,808 | `a5ff424257324373a018a0b721f0f621c3add455d7640a262a086eb6f91c7339` |
| `dg_ps4_ui2d.eboot.bin` | 1,545,008 | `d872895c4a704d2aed9d0421f5236e12f1bfaeb251bdd21d4fb1355bf5cc5aca` |
| `IV0000-DGOD00003_00-DRUNKENGODDESS00.pkg` | 6,619,136 | `e4cb3fec8ff98620540d46121c42fd731a95de98489b086d28f82968a5fa7f31` |
| `dg_ps4_video_smoke.elf` | 2,049,624 | `3794cd7f8c4e504314c3fbb6389c2dbcaca0d59eeb3a6ca43cd043ecd724677c` |
| `dg_ps4_video_smoke.oelf` | 2,131,368 | `995d151c0e37c99907d9e98441cb767b1bb7e084b1456fcbe1e5fa91d48dfd03` |
| `dg_ps4_video_smoke.eboot.bin` | 1,463,648 | `e42c9272396f3c3e4f15503a38c1bf221ec47d629a9fc5ade3277e1bba97fd07` |
| `IV0000-DGOD00004_00-DRUNKENGODDESS00.pkg` | 6,619,136 | `1aa1d2b1db6ce16b735b53a5c622f0185cf519b80b6673b22a1a0a1ef03abc28` |

Each ELF: 81 named undefined imports, 35 `sce*` (shader names and `RESULT
PASS` markers verified by the script). Package hashes are timestamp-dependent
(see section 6).

### 5.2 Runtime build, default GNM ON (`build-ps4-runtime.sh`, exit 0)

`build-info.txt`: `render_ps4_gnm=ON`, `gnm_backend=opengnm`,
`shader_sb_count=5`, `shaders_console_path=/app0/assets/shaders`,
`pkg_validate_ok_checks=28`, `packaging=ok`.

| Artifact | Bytes | SHA-256 |
| --- | ---: | --- |
| `drunken_goddess.elf` | 4,212,768 | `796913c1cd43c978765925d1bd8e4a6f176817a3401493d58fce56aed5aca92c` |
| `drunken_goddess.oelf` | 4,330,960 | `9c62a36cdd7054cbf1b260a29904a15974e3761c2c9ccd2e0a6028ec352aef38` |
| `drunken_goddess.eboot.bin` | 3,142,032 | `b2272b1c0f27e2a4c8983e176fc12d5933e87c9dc83d5f1234801d9c5d78a46d` |
| `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` | 6,619,136 | `b43aafb6cbbd3f8e3712d3c200021d22c82b9272c34e8ad920ce513642823f19` |

ELF verification: ELF64 x86-64 PIE `DYN`, 6 `DT_NEEDED` (`libkernel.so`,
`libScePad.so`, `libSceAudioOut.so`, `libSceUserService.so`,
`libSceVideoOut.so`, `libSceGnmDriver.so`), 141 named undefined dynamic symbols
of which 77 are `sce*`, including 14 `sceGnm*` symbols
(`sceGnmSubmitAndFlipCommandBuffers`, `sceGnmSubmitDone`,
`sceGnmSetEmbeddedVsShader`, `sceGnmSetEmbeddedPsShader`, `sceGnmFlushGarlic`,
`sceGnmDrawIndirect*`, `sceGnmDrawIndex*`,
`sceGnmDrawInitDefaultHardwareState350`, `sceGnmInsertWaitFlipDone`) and 11
`sceVideoOut*`. Shader-name markers `clear.frag.sb`, `dg_2d.vert.sb`,
`dg_2d.frag.sb` are embedded in the ELF. The fake PKG contains
`assets/shaders/*.sb`; a manual `pkg_extract` round-trip extracted all five
under `uroot/assets/shaders/` with the exact section 2 hashes.

Regression: `PS4_RENDER_PS4_GNM=OFF` on the same script exited 0 and produced
`render_ps4_gnm=OFF`, `gnm_backend=nullptr-hook`, an ELF of 4,051,960 bytes
sha256 `71471b857c6079d3b1ba3669a68dfb1943b8d10cd369888d716468bd12470826`
with 118 named undefined imports (54 `sce*`, no `sceGnm*` draws), and a
28-check valid PKG. GNM ON adds 20 named imports (23 `sce*`).

### 5.3 Full-package fixture build, default GNM ON (`build-ps4-full-package.sh`, exit 0)

`build-info.txt`: `render_ps4_gnm=ON`, `gnm_backend=opengnm`,
`shader_sb_count=5`, `package_mode=fixture`, `package_dry_run=0`,
`packaging=ok`, `report_status=ok`, `pkg_validate_ok_checks=28`,
`pkg_validate_fail_checks=0`, `pkg_listentries_entries=14`,
`pkg_extract_checked_files=20`, `pkg_extract_matched_files=20`,
`pkg_extract_mismatches=0`.

| Artifact | Bytes | SHA-256 |
| --- | ---: | --- |
| `drunken_goddess.elf` | 4,212,768 | `796913c1cd43c978765925d1bd8e4a6f176817a3401493d58fce56aed5aca92c` |
| `drunken_goddess.oelf` | 4,330,960 | `2dc6fd8f7011f1203b9a545d1468e48803e01738fa7120bd4ee93cd4755137e5` |
| `drunken_goddess.eboot.bin` | 3,142,032 | `29f2f223ac390f630fc67a2f437c2d7312a16ee4cac1fa1293c9cc674684a1df` |
| `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` | 6,619,136 | `89b34c682342d52dffeb4a9cf62ae266ca5f4049eeb5a23ca1a8504201de9948` |

`package-report.json` (`status=ok`): staging 22 files / 3,416,863 bytes —
kinds `pack` 9, `gnm-shader` 5, `toolchain-sample` 3, `app` 1, `icon` 1,
`manifest` 1, `loose` 1, `generated-sfo` 1. Fixture bundle: 9 packs, 18
entries (17 packed + 1 loose), 17,997 bytes, manifest sha256
`0d811c69aea707ebce8568f771b600eef8ad0fc1ae6f1b67500663cbec3725ca`.
`pkg_validate`: 28 `[OK]` (25 Hash, 1 Limit, 2 Signature), 0 `[FAIL]`.
`pkg_listentries`: 14 entries including `PARAM_SFO` and `ICON0_PNG`.
`pkg_extract`: 20/20 inner-PFS staged files matched by size + SHA-256, and all
five shaders are listed at `uroot/assets/shaders/*.sb`. `SHA256SUMS.txt`
recursively covers staged files (e.g. `app0/assets/shaders/*.sb`).

Note the ELF is identical to the runtime build (same sources/options) while
eboot/OELF/PKG hashes differ from section 5.2 because `create-fself` and
`create-gp4`/PkgTool embed input/output paths and timestamps.

Additional full-package paths tested:

* Prebuilt ELF + `PS4_SHADER_DIR=<runtime app0/assets/shaders>` + fixture mode:
  exit 0, `render_ps4_gnm=ON`, `shader_sb_count=5`, `packaging=ok`, 28 `[OK]`,
  20/20 extract matched. The `gnm_backend`/`psbc_*` metadata block is omitted
  when no local GNM build ran (expected; `GNM_LOCAL_BUILD=0`), so the script no
  longer dereferences unset PSBC/libopengnm variables.
* Negative test: `package_full.py --mode fixture --dry-run --shader-dir
  <empty dir>` exits 1 with `error: --shader-dir contains no .sb shader
  binaries`.
* Empty/omitted `--shader-dir` remains supported for non-GNM packaging.

## 6. Limitations and open items

* **No PS4 console execution.** None of the ELF/eboot/PKG artifacts has been
  installed or launched. Expected console output and failure triage remain in
  `docs/ps4/shaders.md` section 6; p31 hardware validation is still pending.
* **Hosted CI not re-run from this agent.** The GitHub Actions `ps4-runtime`,
  `ps4-gnm` and `ps4-full-package` jobs were updated and statically checked with
  `validate-workflow.py` (0 errors), but this task ran on a Windows RDP agent
  without pushing to `main`; the Linux CI jobs have not been observed after
  these changes. Linux-specific differences to watch: clang-18/clang++-18 for
  PSBC, apt `python3-yaml`/`python3-mako`, and glslang CLI installed by
  `install-glslang-ci.sh`.
* **Cross-host hashes differ.** Windows MinGW/clang-20.1.8 produces different
  PSBC/`libopengnm.a`/ELF hashes than Linux clang-18 CI; the five `.sb` hashes
  are identical across hosts. Record hashes with the host toolchain.
* **Non-reproducible PKG/eboot bytes.** PKG/eboot/OELF hashes vary with
  timestamps and input paths (see `docs/ps4/packaging.md` section 8.6); hashes
  above are tied to the 2026-12-30 run.
* **Full-mode payloads absent.** Real ~2.5 GiB x12 bundle payloads are not on
  this agent; full mode was exercised only in fixture mode. Command for the
  real bundle remains `PS4_PACKAGE_MODE=full PS4_BUNDLE_DIR=<x12-bundle>
  bash scripts/ps4/ci/build-ps4-full-package.sh` (now GNM ON by default).
* **Gap register snapshot is stale.** `docs/RELEASE_GAPS.md` /
  `analysis/release_gaps.json` (q08 snapshot) still list `REND-02`/`PKG-05`
  ("PSBC .sb absent, DG_RENDER_PS4_GNM defaults OFF"). q08 artifacts were
  intentionally left untouched; the q08 successor/register refresh task should
  update those rows and re-evaluate `BLK-REND-03` (console frame still pending).
* **Shader coverage is partial** (section 2): skinning/flipbook/postprocess/
  material GNM shaders are not part of this task's deliverable.

## 7. Handoff / next steps

1. Push the branch and let GitHub Actions run `ps4-runtime`, `ps4-gnm` and
   `ps4-full-package`; verify the new glslang/PyYAML/Mako steps pass on Linux
   with clang-18 and record the artifact IDs/hashes from the CI run.
2. On a GoldHEN PS4 (p31), install `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`
   and run the `dg_ps4_firstlight`/`dg_ps4_ui2d` packages; verify
   `/app0/assets/shaders/*.sb` loads and capture the expected frame output from
   `docs/ps4/shaders.md` section 6.
3. Refresh the q08 gap register (`REND-02`, `PKG-05`, `BLK-REND-03`) once CI and
   hardware evidence exists.
4. p22/p23/p25/p26 add the remaining shader families (texture/material,
   skinning/animation, video/flipbook, postprocess) to `src/render/ps4/shaders/`
   and the GNM list in `compile_shaders.py`, then extend `gnm_prepare.sh`'s
   `GNM_SHADER_SET` and `validate_sb.py` expectations accordingly.
