# p92 CI integration verification (p91-6d4211a6)

- generated_utc: `2026-12-30T18:14:14Z`
- tool: `tools/ps4/p92/verify_ci_integration.py`
- repo_root: `C:\dgps4-a59\wt\p91-6d42`
- **Checks: 5/10 PASS, 5 FAIL, 0 SKIP**

## Checks

| status | check | detail |
| --- | --- | --- |
| FAIL | `ci_workflow_runtime_gnm` | ps4-runtime parsed with PyYAML; ps4-gnm parsed with PyYAML; ps4-full-package parsed with PyYAML; errors=ps4-runtime job missing install-glslang-ci.sh; ps4-runtime job missing python3-yaml; ps4-runtime job missing python3-mako; ps4-full-package job missing install-glslang-ci.sh; ps4-full-package job missing python3-yaml; ps4-full-package job missing python3-mako |
| FAIL | `ci_runtime_script_gnm_on` | errors=missing PS4_RENDER_PS4_GNM:-ON; missing gnm_prepare.sh; missing prepare_gnm_toolchain; missing -DDG_RENDER_PS4_GNM=$RENDER_GNM; missing sceGnmSubmitAndFlipCommandBuffers; missing /app0/assets/shaders; missing render_ps4_gnm=; missing gnm_backend=; missing shader_sb_count=; hardcoded -DDG_RENDER_PS4_GNM=OFF found |
| FAIL | `ci_gnm_prepare_contract` | errors=missing scripts/ps4/ci/gnm_prepare.sh |
| FAIL | `ci_workflow_validator` | validator=validate-workflow: checked .github\workflows\build-ps4.yml (51 steps, 4 pinned actions, toolchain v0.5.4, 0 error(s)) \| validate-workflow: OK; errors=validator missing GNM_PREPARE_REL; validator missing PS4_RENDER_PS4_GNM:-ON; validator missing python3-yaml; validator missing python3-mako |
| PASS | `ci_scripts_syntax` | py_checked=23, sh_checked=14; errors=none |
| FAIL | `p28_inputs_present` | errors=missing src/render/ps4/gnm_scene3d.h; missing src/render/ps4/gnm_scene3d.cpp; missing src/render/ps4/gnm_scene3d_ps4.h; missing src/render/ps4/gnm_scene3d_ps4.cpp; missing src/render/ps4/shaders/dg_scene3d.vert.glsl; missing src/render/ps4/shaders/dg_scene3d.frag.glsl; src/render/ps4/scripts/compile_shaders.py lacks token dg_scene3d.vert; src/render/ps4/scripts/compile_shaders.py lacks token dg_scene3d.frag |
| PASS | `p91_doc_contract` | errors=none |
| PASS | `p91_entry_wiring` | errors=none |
| PASS | `p91_ports_no_shell` | errors=none |
| PASS | `p91_host_flow_test` | test=tests/ps4_app/test_runtime_engine.cpp; registered=True; errors=none |

