# PS4 build-path evidence for the p81 performance harness

> **Build-path evidence only.** The harness compiles and links as a real
> PS4 ELF with the pinned OpenOrbis toolchain; it was NOT executed on PS4
> hardware. Console frame/memory baselines remain PENDING hardware.

- generated (UTC): `2026-12-30T02:09:17Z`
- status: **PASS**
- toolchain: OpenOrbis PS4Toolchain `v0.5.4`
- toolchain root: `C:\Users\RDP\AppData\Local\Temp\opencode\p81\openorbis\OpenOrbis\PS4Toolchain`
- pinned archive: `toolchain-llvm-18.tar.gz` sha256 `3c7cd5bb593ca74fa1c13fd59f3938dc0fc07985167f7275063019e63abe4526` (matches scripts/ps4/ci/install-openorbis-ci.sh)

## Tools

| tool | version | path |
|---|---|---|
| clang | clang version 20.1.8 | `C:\Program Files\LLVM\bin\clang.exe` |
| clang++ | clang version 20.1.8 | `C:\Program Files\LLVM\bin\clang++.exe` |
| ld.lld | LLD 20.1.8 (compatible with GNU linkers) | `C:\Program Files\LLVM\bin\ld.lld.exe` |
| llvm-ar | LLVM (http://llvm.org/): | `C:\Program Files\LLVM\bin\llvm-ar.exe` |
| llvm-objdump | LLVM (http://llvm.org/): | `C:\Program Files\LLVM\bin\llvm-objdump.exe` |
| cmake | cmake version 3.31.6 | `C:\Program Files\CMake\bin\cmake.exe` |
| ninja | 1.13.2 | `C:\ProgramData\Chocolatey\bin\ninja.exe` |

## Configure

- returncode: 0
- command: `C:\Program Files\CMake\bin\cmake.exe -S C:\dgps4-a60\repo -B C:\dgps4-a60\build-p81-ps4 -G Ninja -DCMAKE_TOOLCHAIN_FILE=C:\dgps4-a60\repo\cmake\toolchains\ps4.cmake -DPS4_TOOLCHAIN=C:\Users\RDP\AppData\Local\Temp\opencode\p81\openorbis\OpenOrbis\PS4Toolchain -DPS4_CLANG=C:\Program Files\LLVM\bin\clang.exe -DPS4_CLANGXX=C:\Program Files\LLVM\bin\clang++.exe -DPS4_LD=C:\Program Files\LLVM\bin\ld.lld.exe -DPS4_AR=C:\Program Files\LLVM\bin\llvm-ar.exe -DCMAKE_BUILD_TYPE=Release -DDG_RENDER_PS4_GNM=OFF -DCMAKE_EXPORT_COMPILE_COMMANDS=ON`

## Build

- returncode: 0
- command: `C:\Program Files\CMake\bin\cmake.exe --build C:\dgps4-a60\build-p81-ps4 --target dg_perf dg_perf_ps4_sample -j 4`

```
[1/4] Building CXX object src/perf/CMakeFiles/dg_perf_ps4_sample.dir/ps4_perf_link_sample.cpp.obj
[2/4] Building CXX object src/perf/CMakeFiles/dg_perf.dir/perf_harness.cpp.obj
[3/4] Linking CXX static library lib\libdg_perf.a
[4/4] Linking CXX executable bin\dg_perf_ps4_sample
```

## Artifacts

| artifact | kind | bytes | sha256 |
|---|---|---:|---|
| `C:/dgps4-a60/build-p81-ps4/bin/dg_perf_ps4_sample` | elf | 2063024 | `1eef87e1abc803a4e4c60e57ef478cc490ddf61b1d4ce9e47de01a0ae35604c6` |
| `C:/dgps4-a60/build-p81-ps4/lib/libdg_perf.a` | ar_archive | 161474 | `8e29e255ebb8846252778712ed26fbe2a6c47f1ae64d76813b196631dc419cc8` |
| `C:/dgps4-a60/build-p81-ps4/src/perf/CMakeFiles/dg_perf.dir/perf_harness.cpp.obj` | elf | 155320 | `aa32e747cceabdb3f308eecd36680c22a433561fe370b69bcdab702ea9bcb14a` |
| `C:/dgps4-a60/build-p81-ps4/src/perf/CMakeFiles/dg_perf_ps4_sample.dir/ps4_perf_link_sample.cpp.obj` | elf | 13192 | `383233e82247cbe272aa3c7af35e80036ddfd4c0938e43be084442dab9d04e1e` |

### ps4_sample_elf ELF header

- class=ELF64 data=little-endian osabi=System V type=DYN machine=X86-64 entry=0x50b30 phnum=9 shnum=54
- PT_LOAD segments: 4, filesz total 1350480 B, memsz total 1368048 B

| section | size (B) | flags |
|---|---:|---|
| `.text` | 914198 | 0x6 |
| `.plt` | 1152 | 0x6 |
| `.dynsym` | 1824 | 0x2 |
| `.dynstr` | 1185 | 0x2 |
| `.rela.dyn` | 76776 | 0x2 |
| `.rela.plt` | 1704 | 0x42 |
| `.rodata` | 63701 | 0x32 |
| `.eh_frame` | 172284 | 0x2 |
| `.init_array` | 8 | 0x3 |
| `.dynamic` | 352 | 0x3 |
| `.got` | 1512 | 0x3 |
| `.data` | 73 | 0x3 |
| `.bss` | 17560 | 0x3 |
| `.comment` | 106 | 0x30 |

### dg_perf_object ELF header

- class=ELF64 data=little-endian osabi=FreeBSD type=REL machine=X86-64 entry=0x0 phnum=0 shnum=109

| section | size (B) | flags |
|---|---:|---|
| `.text` | 58669 | 0x6 |
| `.bss` | 456 | 0x3 |
| `.rodata` | 448 | 0x2 |
| `.comment` | 22 | 0x30 |
| `.eh_frame` | 4344 | 0x2 |

### ps4_sample_object ELF header

- class=ELF64 data=little-endian osabi=FreeBSD type=REL machine=X86-64 entry=0x0 phnum=0 shnum=39

| section | size (B) | flags |
|---|---:|---|
| `.text` | 1948 | 0x6 |
| `.comment` | 22 | 0x30 |
| `.eh_frame` | 440 | 0x2 |

## Compile commands (from compile_commands.json)

- `src/perf/perf_harness.cpp`

```
C:\PROGRA~1\LLVM\bin\CLANG_~1.EXE --target=x86_64-pc-freebsd12-elf -DDG_PLATFORM_LINUX=0 -DDG_PLATFORM_PS4=1 -DDG_PLATFORM_WINDOWS=0 -DDG_TARGET_PS4=1 -DDG_VERSION_MAJOR=0 -DDG_VERSION_MINOR=1 -DDG_VERSION_PATCH=0 -DDG_VERSION_STRING=\"0.1.0\" -IC:/dgps4-a60/repo/src/perf/include -IC:/dgps4-a60/repo/src -IC:/dgps4-a60/repo/src/platform/.. -fPIC -funwind-tables -D_GNU_SOURCE -D__PS4__ -D__ORBIS__ -D__OPENORBIS__ -isysroot "C:/Users/RDP/AppData/Local/Temp/opencode/p81/openorbis/OpenOrbis/PS4Toolchain" -isystem "C:/Users/RDP/AppData/Local/Temp/opencode/p81/openorbis/OpenOrbis/PS4Toolchain/include/c++/v1" -isystem "C:/Users/RDP/AppData/Local/Temp/opencode/p81/openorbis/OpenOrbis/PS4Toolchain/include" -O3 -DNDEBUG -std=c++20 -Wall -Wextra -Wpedantic -o src\perf\CMakeFiles\dg_perf.dir\perf_harness.cpp.obj -c C:\dgps4-a60\repo\src\perf\perf_harness.cpp
```

- `src/perf/ps4_perf_link_sample.cpp`

```
C:\PROGRA~1\LLVM\bin\CLANG_~1.EXE --target=x86_64-pc-freebsd12-elf -DDG_PLATFORM_LINUX=0 -DDG_PLATFORM_PS4=1 -DDG_PLATFORM_WINDOWS=0 -DDG_TARGET_PS4=1 -DDG_VERSION_MAJOR=0 -DDG_VERSION_MINOR=1 -DDG_VERSION_PATCH=0 -DDG_VERSION_STRING=\"0.1.0\" -IC:/dgps4-a60/repo/src/perf/include -IC:/dgps4-a60/repo/src -IC:/dgps4-a60/repo/src/platform/.. -fPIC -funwind-tables -D_GNU_SOURCE -D__PS4__ -D__ORBIS__ -D__OPENORBIS__ -isysroot "C:/Users/RDP/AppData/Local/Temp/opencode/p81/openorbis/OpenOrbis/PS4Toolchain" -isystem "C:/Users/RDP/AppData/Local/Temp/opencode/p81/openorbis/OpenOrbis/PS4Toolchain/include/c++/v1" -isystem "C:/Users/RDP/AppData/Local/Temp/opencode/p81/openorbis/OpenOrbis/PS4Toolchain/include" -O3 -DNDEBUG -std=c++20 -fPIE -Wall -Wextra -Wpedantic -o src\perf\CMakeFiles\dg_perf_ps4_sample.dir\ps4_perf_link_sample.cpp.obj -c C:\dgps4-a60\repo\src\perf\ps4_perf_link_sample.cpp
```

## Checks

| check | ok | detail |
|---|---|---|
| `configure_ok` | True | returncode=0 |
| `build_ok` | True | returncode=0 |
| `dg_perf_ps4_sample_is_elf64_x86_64` | True | osabi=System V type=DYN machine=X86-64 entry=0x50b30 |
| `dg_perf_ps4_sample_is_executable_or_pie` | True | ELF type=DYN |
| `dg_perf_object_is_relocatable_elf` | True | type=REL machine=X86-64 machine=62 size=155320 B |
| `dg_perf_archive_present` | True | 161474 B sha256=8e29e255ebb8846252778712ed26fbe2a6c47f1ae64d76813b196631dc419cc8 |
| `compile_commands_record_ps4_target` | True | compile_commands.json contains --target=x86_64-pc-freebsd12-elf -D__ORBIS__ for src/perf sources |
