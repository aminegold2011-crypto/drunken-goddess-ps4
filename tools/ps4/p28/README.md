# p28 verification harness (helper slice A)

Deterministic, host-runnable verification for wave-5 task **p28** ("Wire the
real runtime into the PS4 entry (replace service shell)"). New-only tooling:
it does not modify `src/ps4_app` or the shared CI scripts.

Files:

| File | Purpose |
| --- | --- |
| `verify_p28.py` | CLI harness: `elf-audit`, `build-ps4-gnm`, `host-check`, `state-audit`, `source-audit` |
| `test_verify_p28.py` | Host unit tests for the parsers/auditors (`python tools/ps4/p28/test_verify_p28.py`) |

Exit codes: `0` all checks passed, `2` at least one check failed, `1`
usage/IO/tool error. JSON evidence is written with `--out <file>`.

## Commands

```powershell
# Host unit tests of the harness itself (14 tests, stdlib only)
python tools\ps4\p28\test_verify_p28.py

# Audit an existing PS4 runtime ELF (profile p28 requires GNM backend,
# presenter and RuntimeStateTelemetry symbols; use gnm-baseline for an ELF
# without the p28 presenter/telemetry wiring)
python tools\ps4\p28\verify_p28.py elf-audit --elf out\drunken_goddess.elf --profile p28 --out evidence.json

# Build drunken_goddess with DG_RENDER_PS4_GNM=ON (OpenOrbis + OpenGNM),
# audit the ELF, run create-fself and write ELF/OELF/eboot + logs
python tools\ps4\p28\verify_p28.py build-ps4-gnm ^
  --toolchain C:\path\to\OpenOrbis\PS4Toolchain ^
  --opengnm-dir C:\path\to\opengnm ^
  --build-dir build\ps4-gnm-on --out-dir artifacts\p28-gnm ^
  --profile p28 --jobs 8 --out evidence-build.json

# Or reuse a prebuilt libopengnm.a + include directory
python tools\ps4\p28\verify_p28.py build-ps4-gnm ^
  --toolchain ...\PS4Toolchain --opengnm-include ...\opengnm\include ^
  --libopengnm ...\libopengnm.a --build-dir ... --out-dir ...

# Configure/build host tests and run the p28 ctest subset.  The default target
# and ctest lists are discovered from tests/ps4_app/CMakeLists.txt (so new p28
# tests are picked up automatically) plus dg_runtime and the runtime replay
# golden.
python tools\ps4\p28\verify_p28.py host-check --build-dir build\host --configure ^
  --out evidence-host.json

# Strictly validate STATE / STATE_SUMMARY telemetry lines (9-state coverage)
python tools\ps4\p28\verify_p28.py state-audit --log telemetry.log --out evidence-state.json

# Objective p28 source acceptance checks (entry/ports only read, never written)
python tools\ps4\p28\verify_p28.py source-audit --repo-root . --out evidence-source.json
```

## What `elf-audit` verifies

* ELF magic, ELF64, x86-64, `ET_DYN`, non-zero entry point, `GLOBAL main`.
* `DT_NEEDED` contains `libkernel.so`, `libSceAudioOut.so`, `libScePad.so`,
  `libSceUserService.so`, `libSceVideoOut.so`, and `libSceGnmDriver.so`; every
  needed library is a PS4 `libkernel*`/`libSce*` stub (no host libc/libstdc++).
* Undefined imports prove real PS4 services are called: `sceAudioOut*`,
  `scePad*`, `sceUserService*`, `sceVideoOutOpen`, and at least four `sceGnm*`
  imports including `sceGnmSubmitAndFlipCommandBuffers`, `sceGnmSubmitDone`,
  `sceGnmFlushGarlic`, `sceGnmDrawInitDefaultHardwareState350`.
* `--profile gnm-baseline`: defined symbols contain `createPs4GcmBackend`,
  `Ps4GnmBackend`, `Ps4GnmDevice` (real OpenGNM backend, not the host nullptr
  hook).
* `--profile p28`: additionally requires `Ps4VideoPresenter`,
  `Ps4VideoPresentation` and `RuntimeStateTelemetry` symbols.

## What `build-ps4-gnm` verifies

* Toolchain layout (OpenOrbis `link.x`, `crt1.o`, `libc.a`, `libc++.a`,
  headers, `bin/<host>/create-fself`).
* `libopengnm.a` existence (or builds it with
  `scripts/ps4/opengnm/build_opengnm_ps4.py` from a pinned OpenGNM checkout).
* CMake configure with `-DDG_RENDER_PS4_GNM=ON`,
  `DG_OPENGNM_INCLUDE_DIR`, `DG_OPENORBIS_INCLUDE_DIR`,
  `DG_OPENGNM_LIBRARY`, `DG_PS4_SHADER_DIR=/app0/assets/shaders` and the host
  clang/clang++/ld.lld/llvm-ar/llvm-ranlib paths.
* Build target `drunken_goddess`, copy to `<out-dir>/drunken_goddess.elf`,
  run `elf-audit`, then `create-fself` (`-paid 0x3800000000000011`) producing
  `drunken_goddess.oelf` (ELF magic) and `drunken_goddess.eboot.bin`
  (fSELF magic `4f153d1d`). Logs go to `<out-dir>/logs/`.

Console execution is always PENDING: the harness verifies static ELF linkage
only; it does not claim PS4 hardware results.
