# p92 agent-36 host/build/audit evidence — owner-078516f5

- Generated: 2026-12-30T18:17:36Z
- Repo: `C:\dgps4-a36\work\wt-p92-owner` @ `078516f5b2bb18b582b5f602115b110b82889f88` (dirty files: 0)
- Overall pass: **True**

## Tool versions

- host_os: Windows-2022Server-10.0.20348-SP0
- python: 3.12.10
- msvc_cl: 19.44.35230
- cmake: cmake version 3.31.6
- ninja: 1.13.2
- git: git version 2.56.1.windows.2
- llvm_clang: clang version 20.1.8

## Host build + CTest

- Configure: rc=0 duration=3.256s
- Build: rc=0 steps=563/564 failed_markers=0 duration=498.927s
- CTest: rc=0 100% passed, 0 failed out of 165 (total 54.4s)

## Harness unit tests

- verify_p28_tests: PASS tests=17 duration=0.02s
- entry_audit_tests: PASS tests=14 duration=0.118s
- verify_p91_tests: PASS tests=32 duration=0.77s

## Source audits

- verify_p28: PASS 13/13 rc=0
- entry_audit: PASS 10/10 rc=0

## ELF audits

- verify_p28: PASS 34/34 rc=0
- entry_audit: PASS 7/7 rc=0

## Telemetry state audits

- verify_p28: PASS 4/4 rc=0
- entry_audit: PASS 5/5 rc=0

## p91 verifier

- PASS 41/41 rc=0

## Artifacts

- elf: 7950664 bytes sha256 `d6942f9ad43896a168a41db8db8bab3c1f82e20825b71f91506e9ffea7538f35` (C:\dgps4-a36\work\ps4-p92owner-out\drunken_goddess.elf)
- build_info: None bytes sha256 `29011e99aec2137b55fdfd24af4c5b48356b5419e25aec5c79ef61fb5518c34b` (C:\dgps4-a36\work\ps4-p92owner-out\build-info.txt)
- build-info match: sha256=True bytes=True
- telemetry_log: 1755 bytes sha256 `c9e87099ac598acc86fd8728d91027c2e7b40b4664a2d6f6f6ba5d844095540c` (C:\dgps4-a36\work\wt-p92-owner\reports\evidence\p92\host_telemetry_state.log)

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
- PASS `source:entry_audit`
- PASS `elf:verify_p28`
- PASS `elf:entry_audit`
- PASS `state:verify_p28`
- PASS `state:entry_audit`
- PASS `p91_verifier`
- PASS `elf_build_info_match`
