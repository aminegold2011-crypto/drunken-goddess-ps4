# p92 delivery evidence (final-agent38)

- generated_utc: `2026-12-30T19:03:18Z`
- tree: `437e20217cbc02ca6a968ecc1625a5df49638309` (`agent-38/help-p92`, dirty_files=0) p92 helper agent-38: input-driven runtime_entry_flow on p95+a15+a23+p28 GNM base; ELF wiring + build-path verifiers

**Checks: 8/8 (PASS)**

| artifact | bytes | sha256 |
| --- | ---: | --- |
| drunken_goddess.elf | 8422760 | `277b75e170ae039b78419cc4c40b9b083cd8cd45b801aef1e16086085fcaf478` |
| drunken_goddess.oelf | 8654968 | `4b5e48b1ccbd1f249ed3ed00a76b96578d490884a664702c96263025d89d5c90` |
| drunken_goddess.eboot.bin | 6785776 | `f11008613997e73836cec84ca30a2d2d53cd5dd114c42bc75d80fed85d108932` |
| IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg | 9371648 | `ad9125056c1be0d0700f65e9d3e9eb8489836d5052d2bc28a25117a6bea448e3` |

## Build info

- compiler: `clang version 20.1.8`
- linker: `LLD 20.1.8 (compatible with GNU linkers)`
- cmake: `cmake version 3.31.6`
- render_ps4_gnm: `ON`
- gnm_backend: `opengnm`
- psbc_bytes: `91374197`
- psbc_sha256: `c5716cecbf1ad60d77c2450fa97ad797ddeb00994fe21704b7bc60d1e4f57775`
- libopengnm_bytes: `440932`
- libopengnm_sha256: `fd82adff011490d6e279b05736dfbb92153c6a0fec82696b27ff31716f5f749f`
- shader_sb_count: `7`
- pkg_validate_ok_checks: `28`
- packaging: `ok`

## Checks

- [x] core_files_present — present=8 missing=none
- [x] sha256sums_integrity — entries=23 mismatches=0 missing=0 unlisted_core=none
- [x] build_info_matches_artifacts — errors=none
- [x] shaders_manifest_verified — manifest_sb=7 staged_sb=7 errors=none
- [x] pkg_validate_clean — ok_lines=28 fail_lines=0 build_info_reported=28
- [x] gnm_build_log_complete — gnm_marker=True complete=True pkg_checks=28
- [x] host_ctest_all_passed — ctest=189 failed=0 build_failed_marker=False
- [x] strict_audits_passed — source=10/10; elf=7/7; state=5/5

