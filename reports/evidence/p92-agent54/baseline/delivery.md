# p92 delivery evidence (baseline-20ad5406)

- generated_utc: `2026-12-30T17:26:40Z`
- tree: `20ad5406c69a530dd7d48cb55086854796d623eb` (`HEAD`, dirty_files=0) wip(p28): integrate wave-5 runtime modules, helper slices, real-flow telemetry + GNM presenter

**Checks: 7/7 (PASS)**

| artifact | bytes | sha256 |
| --- | ---: | --- |
| drunken_goddess.elf | 4418088 | `abc48516240509c0c35aa314f74b06286d8d395c4983f439eceda750075ce17d` |
| drunken_goddess.oelf | 4538696 | `c4965728b2be09e3660197942c7e26d6f42ea699146d25ed1e7e378883e8a82b` |
| drunken_goddess.eboot.bin | 3325024 | `376cbb4e35837e4659d2520a7393335daf39ac77be39b1868d9afb7130e92f87` |
| IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg | 6619136 | `e2434b911a8b8001519b38121feb3884d51599d487ca20aae2085a9b9b2d4c5c` |

## Build info

- compiler: `clang version 20.1.8`
- linker: `LLD 20.1.8 (compatible with GNU linkers)`
- cmake: `cmake version 3.31.6`
- render_ps4_gnm: `ON`
- gnm_backend: `opengnm`
- psbc_bytes: `91384437`
- psbc_sha256: `b962a086bbe9ef466c93918a61ecc1ccf8ac5dbbc6be91b74f8567d1dc572dcf`
- libopengnm_bytes: `440932`
- libopengnm_sha256: `fd82adff011490d6e279b05736dfbb92153c6a0fec82696b27ff31716f5f749f`
- shader_sb_count: `7`
- pkg_validate_ok_checks: `28`
- packaging: `ok`

## Checks

- [x] core_files_present — present=8 missing=none
- [x] sha256sums_integrity — entries=21 mismatches=0 missing=0 unlisted_core=none
- [x] build_info_matches_artifacts — errors=none
- [x] shaders_manifest_verified — manifest_sb=7 staged_sb=7 errors=none
- [x] pkg_validate_clean — ok_lines=28 fail_lines=0 build_info_reported=28
- [x] gnm_build_log_complete — gnm_marker=True complete=True pkg_checks=28
- [x] host_ctest_all_passed — ctest=162 failed=0 build_failed_marker=False

