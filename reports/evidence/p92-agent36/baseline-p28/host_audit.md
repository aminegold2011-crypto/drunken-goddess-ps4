# p92 agent-36 host/build/audit evidence — p28-baseline-5b7ab1b0

- Generated: 2026-12-30T18:06:09Z
- Repo: `C:\dgps4-a36\work\wt-p28` @ `5b7ab1b07b5f04fcf86195ee2310b7a5bc1a377f` (dirty files: 0)
- Overall pass: **False**
- Failed gates: source:entry_audit, elf:entry_audit, p91_verifier

## Tool versions

- host_os: Windows-2022Server-10.0.20348-SP0
- python: 3.12.10
- msvc_cl: 19.44.35230
- cmake: cmake version 3.31.6
- ninja: 1.13.2
- git: git version 2.56.1.windows.2
- llvm_clang: clang version 20.1.8

## Host build + CTest

- Configure: rc=0 duration=3.631s
- Build: rc=0 steps=560/561 failed_markers=0 duration=507.262s
- CTest: rc=0 100% passed, 0 failed out of 164 (total 59.82s)

## Harness unit tests

- verify_p28_tests: PASS tests=17 duration=0.018s
- entry_audit_tests: PASS tests=14 duration=0.066s
- verify_p91_tests: PASS tests=32 duration=0.363s

## Source audits

- verify_p28: PASS 13/13 rc=0
- entry_audit: FAIL 7/10 rc=2
  - FAIL `entry_real_engine_hook`: hooks=none (legacy RuntimeFacade shell)
  - FAIL `telemetry_bound_in_entry`: app_telemetry=True bind=False finish=False state_symbol=False
  - FAIL `runtime_entry_v2_doc`: exists=False bytes=0 missing_states=Boot,Title,Menu,Bar,Search,Result,Pause,Settings,SaveLoad keywords={'ps4_entry': False, 'gnm': False, 'build': False, 'tests': False, 'hardware_pending': False}

## ELF audits

- verify_p28: PASS 34/34 rc=0
- entry_audit: FAIL 6/7 rc=2
  - FAIL `real_flow_symbols`: 6/10 groups: assets,audio,input,persistence,render,video missing_critical=boot,gameplay,ui,story_event missing=boot,gameplay,ui,story_event

## Telemetry state audits

- verify_p28: PASS 4/4 rc=0
- entry_audit: PASS 5/5 rc=0

## p91 verifier

- FAIL 32/41 rc=2
  - FAIL `wiring:entry_wires_runtime_engine`: hooks=none includes_engine=False constructs_engine=False
  - FAIL `wiring:telemetry_bound_and_finished_in_entry`: app_telemetry=True state_bind=False finish=False state_symbol=False
  - FAIL `wiring:fallback_paths_removed`: hits=3 first=ps4_runtime_ports.cpp:190:continuing without
  - FAIL `wiring:runtime_entry_v2_doc`: exists=False bytes=0 missing_states=Boot,Title,Menu,Bar,Search,Result,Pause,Settings,SaveLoad keywords={'ps4_entry': False, 'gnm': False, 'build': False, 'tests': False, 'hardware_pending': False}
  - FAIL `elf:elf_real_flow_symbols`: 6/10 groups: assets,audio,input,persistence,render,video missing_critical=boot,gameplay,ui,story_event missing=boot,gameplay,ui,story_event
  - FAIL `agent16:source:entry_real_engine_hook`: hooks=none (legacy RuntimeFacade shell)
  - FAIL `agent16:source:telemetry_bound_in_entry`: app_telemetry=True bind=False finish=False state_symbol=False
  - FAIL `agent16:source:runtime_entry_v2_doc`: exists=False bytes=0 missing_states=Boot,Title,Menu,Bar,Search,Result,Pause,Settings,SaveLoad keywords={'ps4_entry': False, 'gnm': False, 'build': False, 'tests': False, 'hardware_pending': False}
  - FAIL `agent16:elf:real_flow_symbols`: 6/10 groups: assets,audio,input,persistence,render,video missing_critical=boot,gameplay,ui,story_event missing=boot,gameplay,ui,story_event

## Artifacts

- elf: 4418088 bytes sha256 `f4434e7dff057eb991201f9cb1c282405f3cbf2af86477b0720083492b7c6164` (C:\dgps4-a36\work\ps4-p28-out\drunken_goddess.elf)
- build_info: None bytes sha256 `41daa8138bf3bee4a91ccc5523152d692670b22dccdee7733f93e2af1447f09a` (C:\dgps4-a36\work\ps4-p28-out\build-info.txt)
- build-info match: sha256=True bytes=True
- telemetry_log: 1722 bytes sha256 `8f401b2110cc33e103b29cbc7a251369ad758c09c98c2b31eb9c9218c1dfc7d3` (C:\dgps4-a36\work\logs\p28-telemetry.log)

## Toolchain hashes

- opengnm_psbc: 91374197 bytes sha256 `410b61e09240f15f4aa490c89dd5b70f08e37f447f93fa3eca25a23d1678db75`
- glslang: 5184512 bytes sha256 `df70126aa068f81fcd6e09103465e558d440756d9aeddf7195c57ad077685d66`
- ps4_link_x: 1736 bytes sha256 `e52b4bf39ecf6db66c861d130fe89a67aec6e34c5af394faf60331a1655769c1`
- ps4_crt1: 3624 bytes sha256 `4173c4401c0b5d0a72c2641f712982bb38a78e346515278a32fa99d4bbf9dd86`
- psbc_openorbis_compat: 26380 bytes sha256 `c73e416aff0c7f6547cafc8be79f0b9f6f860c45b33fb5eee018f6fa3b2daa58`

## Gates

- PASS `host_configure`
- PASS `host_build`
- PASS `host_ctest`
- PASS `unit:verify_p28_tests`
- PASS `unit:entry_audit_tests`
- PASS `unit:verify_p91_tests`
- PASS `source:verify_p28`
- FAIL `source:entry_audit`
- PASS `elf:verify_p28`
- FAIL `elf:entry_audit`
- PASS `state:verify_p28`
- PASS `state:entry_audit`
- FAIL `p91_verifier`
- PASS `elf_build_info_match`
