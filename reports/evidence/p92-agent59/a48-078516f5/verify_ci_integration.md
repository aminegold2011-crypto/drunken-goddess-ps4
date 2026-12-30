# p92 CI integration verification (p92-a48-078516f5-independent)

- generated_utc: `2026-12-30T18:22:45Z`
- tool: `tools/ps4/p92/verify_ci_integration.py`
- repo_root: `C:\dgps4-a59\wt\p92-0785`
- artifacts: `{'drunken_goddess.oelf': {'bytes': 8180424, 'sha256': '0e625410c08b7cb56e64bc8885af260d478a6b06bb119b2d5147a74daa652261'}, 'drunken_goddess.eboot.bin': {'bytes': 6372928, 'sha256': 'a513e838693f7d2e4613ba206b30e810476ed09a700dd34f3bdaa1fcc92dc869'}, 'IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg': {'bytes': 8978432, 'sha256': '5e963f4d111f5d11ae79bde0c986f4c33db5dd2e42287570c6c2bb47656a6660'}}`
- **Checks: 22/22 PASS, 0 FAIL, 0 SKIP**

## ELF

- `drunken_goddess.elf`: 7950664 bytes, sha256 `d6942f9ad43896a168a41db8db8bab3c1f82e20825b71f91506e9ffea7538f35`
- `drunken_goddess.oelf`: 8180424 bytes, sha256 `0e625410c08b7cb56e64bc8885af260d478a6b06bb119b2d5147a74daa652261`
- `drunken_goddess.eboot.bin`: 6372928 bytes, sha256 `a513e838693f7d2e4613ba206b30e810476ed09a700dd34f3bdaa1fcc92dc869`
- `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`: 8978432 bytes, sha256 `5e963f4d111f5d11ae79bde0c986f4c33db5dd2e42287570c6c2bb47656a6660`

## Build info

- compiler: `clang version 20.1.8`
- linker: `LLD 20.1.8 (compatible with GNU linkers)`
- cmake: `cmake version 3.31.6`
- render_ps4_gnm: `ON`
- gnm_backend: `opengnm`
- psbc_bytes: `91374197`
- psbc_sha256: `09db6b0bbd45684c3f9d91ea9e3753239a05309a7a848aa870e9acf9ca3af870`
- libopengnm_bytes: `440932`
- libopengnm_sha256: `fd82adff011490d6e279b05736dfbb92153c6a0fec82696b27ff31716f5f749f`
- shader_sb_count: `7`
- pkg_validate_ok_checks: `28`
- packaging: `ok`

## Checks

| status | check | detail |
| --- | --- | --- |
| PASS | `ci_workflow_runtime_gnm` | ps4-runtime parsed with PyYAML; ps4-gnm parsed with PyYAML; ps4-full-package parsed with PyYAML; errors=none |
| PASS | `ci_runtime_script_gnm_on` | errors=none |
| PASS | `ci_gnm_prepare_contract` | errors=none |
| PASS | `ci_workflow_validator` | validator=validate-workflow: checked .github\workflows\build-ps4.yml (54 steps, 4 pinned actions, toolchain v0.5.4, 0 error(s)) \| validate-workflow: OK; errors=none |
| PASS | `ci_scripts_syntax` | py_checked=21, sh_checked=17; errors=none |
| PASS | `p28_inputs_present` | errors=none |
| PASS | `p91_doc_contract` | errors=none |
| PASS | `p91_entry_wiring` | errors=none |
| PASS | `p91_ports_no_shell` | errors=none |
| PASS | `p91_host_flow_test` | test=tests/ps4_app/test_runtime_engine.cpp; registered=True; errors=none |
| PASS | `artifact_core_files_present` | missing=none; staged_sb=7 |
| PASS | `sha256sums_integrity` | entries=21 errors=none |
| PASS | `elf_header_ps4_dyn_x86_64` | bytes=7950664 sha256=d6942f9ad43896a168a41db8db8bab3c1f82e20825b71f91506e9ffea7538f35 e_type=3 e_machine=62 errors=none |
| PASS | `build_info_gnm_on` | render=ON backend=opengnm shaders=7 pkg_ok=28 errors=none |
| PASS | `gnm_imports_and_markers` | errors=none |
| PASS | `shader_manifest_staged_match` | manifest_sb=7 staged_sb=7 required_present=['clear.frag.sb', 'dg_2d.frag.sb', 'dg_2d.vert.sb', 'dg_scene3d.frag.sb', 'dg_scene3d.vert.sb', 'tri_static.frag.sb', 'tri_static.vert.sb'] errors=none |
| PASS | `pkg_validate_clean` | ok_lines=28 fail_lines=0 reported=28 errors=none |
| PASS | `gnm_build_log_complete` | bytes=74063 errors=none |
| PASS | `host_ctest_all_passed` | ctest_total=165 errors=none |
| PASS | `audit_source` | command=source passed=10/10 expected=source:10/10 failed=none |
| PASS | `audit_elf` | command=elf passed=7/7 expected=elf:7/7 failed=none |
| PASS | `audit_state` | command=state passed=5/5 expected=state:5/5 failed=none |

## GNM build log

- file: `C:\dgps4-a59\p92-work\logs\a48-0785-gnm.log`
- bytes: 74063, sha256 `878710b3e4eac62a019659323878dff1f0d853f0822a4cc2a3ec04649b81bf14`
- completion: `runtime ELF/OELF/eboot + fake PKG complete (28 pkg_validate checks OK)`

## Host CTest log

- file: `C:\dgps4-a59\wt\p92-0785\reports\evidence\p92\host_ctest.log`
- total tests: 165
- summary: `100% tests passed, 0 tests failed out of 165`

