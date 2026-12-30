# p92 CI integration verification (p95-444-negative)

- generated_utc: `2026-12-30T18:01:57Z`
- tool: `tools/ps4/p92/verify_ci_integration.py`
- repo_root: `C:\dgps4-a59\wt\p95-444`
- **Checks: 1/6 PASS, 5 FAIL, 0 SKIP**

## Checks

| status | check | detail |
| --- | --- | --- |
| FAIL | `ci_workflow_runtime_gnm` | ps4-runtime parsed with PyYAML; ps4-gnm parsed with PyYAML; ps4-full-package parsed with PyYAML; errors=ps4-runtime job missing install-glslang-ci.sh; ps4-runtime job missing python3-yaml; ps4-runtime job missing python3-mako; ps4-full-package job missing install-glslang-ci.sh; ps4-full-package job missing python3-yaml; ps4-full-package job missing python3-mako |
| FAIL | `ci_runtime_script_gnm_on` | errors=missing PS4_RENDER_PS4_GNM:-ON; missing gnm_prepare.sh; missing prepare_gnm_toolchain; missing -DDG_RENDER_PS4_GNM=$RENDER_GNM; missing sceGnmSubmitAndFlipCommandBuffers; missing /app0/assets/shaders; missing render_ps4_gnm=; missing gnm_backend=; missing shader_sb_count=; hardcoded -DDG_RENDER_PS4_GNM=OFF found |
| FAIL | `ci_gnm_prepare_contract` | errors=missing scripts/ps4/ci/gnm_prepare.sh |
| FAIL | `ci_workflow_validator` | validator=validate-workflow: checked .github\workflows\build-ps4.yml (51 steps, 4 pinned actions, toolchain v0.5.4, 0 error(s)) \| validate-workflow: OK; errors=validator missing GNM_PREPARE_REL; validator missing PS4_RENDER_PS4_GNM:-ON; validator missing python3-yaml; validator missing python3-mako |
| PASS | `ci_scripts_syntax` | py_checked=23, sh_checked=14; errors=none |
| FAIL | `p28_inputs_present` | errors=missing src/ps4_app/runtime_engine.h; missing src/ps4_app/runtime_engine.cpp; missing src/ps4_app/runtime_state_telemetry.h; missing src/ps4_app/runtime_state_telemetry.cpp; missing src/ps4_app/replay_runtime_input.hpp; missing src/ps4_app/replay_runtime_input.cpp; missing tests/ps4_app/test_runtime_engine.cpp; missing tests/ps4_app/test_runtime_real_flow.cpp; missing src/render/ps4/gnm_scene3d.h; missing src/render/ps4/gnm_scene3d.cpp; missing src/render/ps4/gnm_scene3d_ps4.h; missing src/render/ps4/gnm_scene3d_ps4.cpp; missing src/render/ps4/shaders/dg_scene3d.vert.glsl; missing src/render/ps4/shaders/dg_scene3d.frag.glsl; missing src/ps4_app/runtime_engine.h; missing src/ps4_app/runtime_engine.cpp; missing src/ps4_app/runtime_state_telemetry.h; missing src/ps4_app/replay_runtime_input.hpp; src/render/ps4/scripts/compile_shaders.py lacks token dg_scene3d.vert; src/render/ps4/scripts/compile_shaders.py lacks token dg_scene3d.frag; src/ps4_app/CMakeLists.txt missing runtime_engine.cpp; src/ps4_app/CMakeLists.txt missing runtime_state_telemetry.cpp; src/ps4_app/CMakeLists.txt missing replay_runtime_input.cpp; tests/ps4_app/CMakeLists.txt missing test_runtime_engine.cpp; tests/ps4_app/CMakeLists.txt missing test_runtime_real_flow.cpp |

