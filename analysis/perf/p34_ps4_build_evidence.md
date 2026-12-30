# p34 PS4 build-path evidence (optimized software rasterizer)

> **Build-path evidence only.** The optimized renderer and p81 perf sample cross-compile/link as real PS4 ELFs with OpenOrbis; they were NOT executed on PS4 hardware. Console frame/memory numbers remain `PENDING-HARDWARE`.

- schema: `dg.perf.p34_ps4_build_evidence/1`
- ok: **True** (checks 12/12)
- console execution: `PENDING-HARDWARE`
- source: `src/render/software_backend.cpp` sha256 `80db1c7bc15528ef19d9bf92589a203bfac5efa41ade6d5348c01f057fb839cc` (33475 B)
- toolchain: OpenOrbis PS4Toolchain v0.5.4 (`toolchain-llvm-18.tar.gz` sha256 `3c7cd5bb593ca74fa1c13fd59f3938dc0fc07985167f7275063019e63abe4526`), OFF (DG_RENDER_PS4_GNM=OFF: OpenGNM library not present in toolchain tree; nullptr GCM stub)

## Render build configuration

- CMake build type: `Release`
- C++ compiler: `C:/Program Files/LLVM/bin/clang++.exe`
- PS4 toolchain: `C:/dgps4-a5/work-p34/openorbis/OpenOrbis/PS4Toolchain`
- `DG_RENDER_PS4_GNM`: `OFF`

## Render artifacts

| Artifact | Kind | Type / detail | Bytes | SHA-256 |
|---|---|---|---:|---|
| `src/render/CMakeFiles/dg_render.dir/software_backend.cpp.obj` | elf | ELF64 REL X86-64 | 67536 | `b90e5f0a13444f544a34a1b2e7326bab78f127105806fe025382c23c9d0aef64` |
| `lib/libdg_render.a` | ar_archive | contains `software_backend.cpp.obj` = True | 282824 | `b2b14ec62234eeab419fcf0f3965575461d71592624292d9e8d2007363845b5d` |

## Checks

| Check | Result | Detail |
|---|---|---|
| `render_compile_target_freebsd12_elf` | PASS | flag check: target_freebsd12_elf=True |
| `render_compile_defines_orbis` | PASS | flag check: defines_orbis=True |
| `render_compile_defines_ps4` | PASS | flag check: defines_ps4=True |
| `render_compile_opt_o3` | PASS | flag check: opt_o3=True |
| `render_compile_defines_ndebug` | PASS | flag check: defines_ndebug=True |
| `render_compile_ps4_clang_driver` | PASS | flag check: ps4_clang_driver=True |
| `render_object_is_elf64_rel_x86_64` | PASS | type=REL machine=X86-64 |
| `render_archive_present` | PASS | 282824 B sha256=b2b14ec62234eeab419fcf0f3965575461d71592624292d9e8d2007363845b5d |
| `render_archive_contains_software_backend_object` | PASS | archive bytes contain member name software_backend.cpp.obj |
| `render_source_sha256_recorded` | PASS | src/render/software_backend.cpp sha256=80db1c7bc15528ef19d9bf92589a203bfac5efa41ade6d5348c01f057fb839cc |
| `p81_sample_build_evidence_ok` | PASS | p81 schema=dg.perf.ps4_build/1 checks=7/7 |
| `sample_build_artifacts_match_committed_p81` | PASS | 4/4 artifacts match |

## p81 perf sample PS4 build evidence (matched in build dir)

| Artifact | Kind | Bytes | SHA-256 | Matches committed |
|---|---|---:|---|---|
| `dg_perf_archive` |  | 161474 | `8e29e255ebb8846252778712ed26fbe2a6c47f1ae64d76813b196631dc419cc8` | yes |
| `dg_perf_object` |  | 155320 | `aa32e747cceabdb3f308eecd36680c22a433561fe370b69bcdab702ea9bcb14a` | yes |
| `ps4_sample_elf` |  | 2063024 | `1eef87e1abc803a4e4c60e57ef478cc490ddf61b1d4ce9e47de01a0ae35604c6` | yes |
| `ps4_sample_object` |  | 13192 | `383233e82247cbe272aa3c7af35e80036ddfd4c0938e43be084442dab9d04e1e` | yes |

The p81 sample was built from `src/perf` with the same pinned toolchain; its committed `analysis/perf/ps4_build_path.json` records 7/7 checks (configure/build/link + ELF/archive structure + `__ORBIS__` compile target). The p34 addition above proves the optimized render source itself compiles to a relocatable ELF64 x86-64 PS4 object and archives cleanly with `DG_RENDER_PS4_GNM=OFF`.

Next hardware probe: build with the real GNM/Vulkan renderer backend on a console-enabled toolchain, run `dg_perf_ps4_sample`, run the 720p/1080p 120-tick software-equivalent scene through the PS4 entry, and pass the console `PERF_*` telemetry to `tools/ps4/perf/perf_report.py`.
