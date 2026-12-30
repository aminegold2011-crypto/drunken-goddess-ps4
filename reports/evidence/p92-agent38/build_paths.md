# p92 build-path verification (agent-38)

- Result: **14/14 checks passed**
- GNM-ON ELF: 8,422,760 bytes `277b75e170ae039b78419cc4c40b9b083cd8cd45b801aef1e16086085fcaf478`
- GNM-OFF ELF: 8,129,304 bytes `528508481f4240156409b1ada23ffdef4a14c61e07f67162533731c35acd76c6`

| Check | Result | Detail |
|---|---|---|
| `static_bash_syntax` | PASS | bash -n 3 CI scripts rc=0 stderr= |
| `static_validate_workflow` | PASS | rc=0 validate-workflow: OK |
| `static_gnm_shader_set_7` | PASS | GNM_SHADER_SET count=7 missing=[] |
| `static_compile_shaders_7` | PASS | compile_shaders entries=7/7 glsl_sources=7/7 |
| `static_gnm_switch` | PASS | build-ps4-runtime.sh PS4_RENDER_PS4_GNM default ON, OFF branch -> nullptr GCM hook stub, -DDG_RENDER_PS4_GNM=$RENDER_GNM |
| `gnm_on_build_info` | PASS | render_ps4_gnm=ON gnm_backend=opengnm shader_sb_count=7 elf_bytes=8422760 elf_sha256=277b75e170ae039b... |
| `gnm_on_shader_manifest` | PASS | entries=7 staged=7 target=base manifest_sha256=8cfd506e4228032e... matching_sha=True |
| `gnm_on_sha256sums` | PASS | entries=23 bad=[] missing_required=[] |
| `gnm_on_pkg_validate` | PASS | pkg_validate [OK]=28 [FAIL]=0 in gnm-build.log |
| `gnm_on_elf_imports_header` | PASS | NEEDED missing=[] sceGnm_imports=14 e_type=DYN machine=x86-64 |
| `gnm_off_build_info` | PASS | render_ps4_gnm=OFF gnm_backend=nullptr-hook elf_bytes=8129304 elf_sha256=528508481f424015... |
| `gnm_off_no_gnm_backend_symbols` | PASS | opengnm/Ps4GnmBackend/Ps4GnmDevice symbols in OFF ELF=0 |
| `gnm_off_no_shader_staging` | PASS | app0_dir_exists=False OFF sceGnm_imports=1 |
| `gnm_off_pkg_validate` | PASS | pkg_validate [OK]=28 [FAIL]=0 in gnm-off-build.log |

## Observations

- GNM-ON toolchain: compiler=clang version 20.1.8, linker=LLD 20.1.8 (compatible with GNU linkers), cmake=cmake version 3.31.6, openorbis_version=unknown, openorbis_sha256=unknown
- psbc_sha256=c5716cecbf1ad60d77c2450fa97ad797ddeb00994fe21704b7bc60d1e4f57775 libopengnm_sha256=fd82adff011490d6e279b05736dfbb92153c6a0fec82696b27ff31716f5f749f shader_manifest_sha256=8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2
- OELF/eboot/PKG hashes are non-deterministic across hosts; ELF hash is deterministic.
- opengnm-psbc pinned 28697f00..., opengnm pinned 4b295ca5..., SPIRV-Headers ce4f29cd..., Vulkan-Headers b32b336a...
- Toolchain copy lacks .dgps4-openorbis-ci marker: build-info reports openorbis_version=unknown/openorbis_sha256=unknown (same as a54); PS4Toolchain binaries are the copied v0.5.4 tree.
