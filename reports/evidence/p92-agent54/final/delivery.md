# p92 delivery evidence (final)

- generated_utc: `2026-12-30T18:29:09Z`
- tree: `8e3c1545a4062c1fd4ebbf819eaec91cac8b5bfa` (`agent-54/help-p92`, dirty_files=0) p92 helper agent-54: GNM-ON runtime CI installs glslang+PyYAML/Mako; assert all 7 .sb shaders (scene3d incl.)

**Checks: 8/8 (PASS)**

| artifact | bytes | sha256 |
| --- | ---: | --- |
| drunken_goddess.elf | 8424032 | `931aa31a926ac65d4461beb297b683c83830df1f5095d34d13603bd21edb12db` |
| drunken_goddess.oelf | 8656640 | `e45738b84533c6bbd9795ede48050720a7a604640e47f158b7b729bf932dbc0a` |
| drunken_goddess.eboot.bin | 6786176 | `c16a428f3f400321878b2f2628f776313645183a78b8d6b274a22b4b9428a1b7` |
| IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg | 9371648 | `4240d15de7014938be46ac960b80ad2d5ec61e6bc87c7e10469c6a2afc96e39b` |

## Build info

- compiler: `clang version 20.1.8`
- linker: `LLD 20.1.8 (compatible with GNU linkers)`
- cmake: `cmake version 3.31.6`
- render_ps4_gnm: `ON`
- gnm_backend: `opengnm`
- psbc_bytes: `91374197`
- psbc_sha256: `14cbd7b9e5ab6dc91b558eb6b462084c61c1fd4951d0205dda0dbf2f10a24569`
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
- [x] host_ctest_all_passed — ctest=188 failed=0 build_failed_marker=False
- [x] strict_audits_passed — source=10/10; elf=7/7; state=5/5

