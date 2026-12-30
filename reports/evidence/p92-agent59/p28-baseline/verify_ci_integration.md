# p92 CI integration verification (p28-5b7ab1b)

- generated_utc: `2026-12-30T18:01:57Z`
- tool: `tools/ps4/p92/verify_ci_integration.py`
- repo_root: `C:\dgps4-a59\wt\p28-base`
- artifacts: `{'drunken_goddess.oelf': {'bytes': 4538664, 'sha256': '48e3bed94d61da5e8d9ee960036fe32451189c67a64f1968cee2e4d7fe6b52c0'}, 'drunken_goddess.eboot.bin': {'bytes': 3324992, 'sha256': 'c7669eea0080eafda6ce6cbfbc6f082ce07885ff0ab7fc8559dcdd305c308d8e'}, 'IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg': {'bytes': 6619136, 'sha256': '111ebb4e6bfd1df02eb7e9f41191e8c1564c21bc7eb9aa52a9f909ef109beffa'}}`
- **Checks: 14/14 PASS, 0 FAIL, 0 SKIP**

## ELF

- `drunken_goddess.elf`: 4418088 bytes, sha256 `f4434e7dff057eb991201f9cb1c282405f3cbf2af86477b0720083492b7c6164`
- `drunken_goddess.oelf`: 4538664 bytes, sha256 `48e3bed94d61da5e8d9ee960036fe32451189c67a64f1968cee2e4d7fe6b52c0`
- `drunken_goddess.eboot.bin`: 3324992 bytes, sha256 `c7669eea0080eafda6ce6cbfbc6f082ce07885ff0ab7fc8559dcdd305c308d8e`
- `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`: 6619136 bytes, sha256 `111ebb4e6bfd1df02eb7e9f41191e8c1564c21bc7eb9aa52a9f909ef109beffa`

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
| PASS | `artifact_core_files_present` | missing=none; staged_sb=7 |
| PASS | `sha256sums_integrity` | entries=21 errors=none |
| PASS | `elf_header_ps4_dyn_x86_64` | bytes=4418088 sha256=f4434e7dff057eb991201f9cb1c282405f3cbf2af86477b0720083492b7c6164 e_type=3 e_machine=62 errors=none |
| PASS | `build_info_gnm_on` | render=ON backend=opengnm shaders=7 pkg_ok=28 errors=none |
| PASS | `gnm_imports_and_markers` | errors=none |
| PASS | `shader_manifest_staged_match` | manifest_sb=7 staged_sb=7 required_present=['clear.frag.sb', 'dg_2d.frag.sb', 'dg_2d.vert.sb', 'dg_scene3d.frag.sb', 'dg_scene3d.vert.sb', 'tri_static.frag.sb', 'tri_static.vert.sb'] errors=none |
| PASS | `pkg_validate_clean` | ok_lines=28 fail_lines=0 reported=28 errors=none |
| PASS | `gnm_build_log_complete` | bytes=968248 errors=none |

## GNM build log

- file: `C:\dgps4-a59\p92-work\logs\p28-gnm.log`
- bytes: 968248, sha256 `27c4adc280b3e232d74b2e827a63fb14a1e6e886121c827b25eae47a214bb957`
- completion: `runtime ELF/OELF/eboot + fake PKG complete (28 pkg_validate checks OK)`

