# p92 - agent-54 helper: independent GNM-ON PS4 ELF build, build-path tests & strict entry audit verification

## Summary

Independent verification slice for p92 (owner agent-48): reproduce the GNM-ON
PS4 build toolchain on agent-54, add a deterministic delivery-evidence
collector, integrate the p28 GNM port + p91 real-flow entry into a single
candidate tree, build the GNM-ON ELF and close agent-16's strict entry audit.

Status: **DONE on candidate branch `agent-54/help-p92`** (built code commit
`8e3c1545a4062c1fd4ebbf819eaec91cac8b5bfa`; evidence/report commits
`f6e4b55a` and `5b2d1ebf` follow it and change no code; branch head
`5b2d1ebfba62d607349a9dfb366896edcaa98267`).

Final GNM-ON PS4 ELF:

- `drunken_goddess.elf`: **8,424,032 bytes**,
  sha256 `931aa31a926ac65d4461beb297b683c83830df1f5095d34d13603bd21edb12db`
- `drunken_goddess.oelf`: 8,656,640 bytes,
  sha256 `e45738b84533c6bbd9795ede48050720a7a604640e47f158b7b729bf932dbc0a`
- `drunken_goddess.eboot.bin`: 6,786,176 bytes,
  sha256 `c16a428f3f400321878b2f2628f776313645183a78b8d6b274a22b4b9428a1b7`
- fake PKG `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`: 9,371,648 bytes,
  sha256 `4240d15de7014938be46ac960b80ad2d5ec61e6bc87c7e10469c6a2afc96e39b`

Strict audits on this tree/ELF: **source 10/10, ELF 7/7, state 5/5**;
delivery collector **8/8**; host CTest **188/189** (only pre-existing
`#138 gameplay.scoring_ui`), 188/188 excluding it. Hardware/console boot, GNM
presentation and PKG install remain **PENDING** (no hardware PASS claimed).

## Findings

### Candidate tree composition

`agent-54/help-p92` = `origin/main`-reachable p95+a15 baseline `f964d46c`
+ p28 GNM-ON port taken from `origin/agent-13/p28` `20ad5406` (GNM 3D driver,
`dg_scene3d.*`, `gnm_prepare.sh`, `build_opengnm_ps4.py`, GNM shaders, plus
`third_party/stb/{stb_image.h,stb_image_write.h,README.md}` required by the
scene3d GLB/texture loaders)
+ merge of `origin/agent-23/p91` `6d4211a6` (real `RuntimeEngine` entry wiring
in `src/ps4_app/ps4_entry.cpp`, `frame_step` hook in `ps4_runtime_ports.*`,
`docs/ps4/runtime_entry_v2.md` 14,105 B, host test
`tests/ps4_app/test_entry_real_flow.cpp`).

Deliberately **not** taken: p28 `data/config` changes (baseline `f964d46c`
matches bundle_v2) and p28's replacement `build-ps4-full-package.sh` /
packaging scripts (p95 packaging kept; p93/a51 owns packaging).
`origin/agent-1/help-p91` (`931737ee`) was inspected and not merged: it is
tests/docs only with no `ps4_entry.cpp` wiring (a16 source audit 8/10).

Local commits on the branch:

- `b59ed033` GNM-ON port from p28 `20ad5406`
- `b7d7ba57` merge `agent-23/p91` entry wiring
- `1daaf77f` stb headers from p28 `20ad5406`
- `8e3c1545` CI/runtime build-path fix (below)

### CI / build-path fixes (commit `8e3c1545`)

- `.github/workflows/build-ps4.yml` `ps4-runtime` job: install
  `python3-yaml python3-mako` (needed by OpenGNM PSBC Mesa codegen) and run
  `scripts/ps4/ci/install-glslang-ci.sh` (pinned glslang 16.7.0) before
  `build-ps4-runtime.sh`; job timeout 30 -> 45 min.
- `scripts/ps4/ci/gnm_prepare.sh`: `GNM_SHADER_SET` now lists all **7** GNM
  shaders including `dg_scene3d.vert.sb` / `dg_scene3d.frag.sb` (previously 5;
  the scene3d shaders were compiled but not asserted in the set).
- `scripts/ps4/ci/build-ps4-runtime.sh`: header comment updated to the 7-shader
  set. `bash -n` clean on both scripts;
  `python scripts/ps4/ci/validate-workflow.py` -> `checked .github\workflows\build-ps4.yml (52 steps, 4 pinned actions, toolchain v0.5.4, 0 error(s)) OK`.

### Final GNM-ON build (Git Bash, agent-54 RDP)

Run from repo root via runner `toolchain\build_p92_54.sh` (outside repo):

```sh
OO_PS4_TOOLCHAIN=/c/dgps4-a54/toolchain/OpenOrbis/PS4Toolchain \
GLSLANG_VALIDATOR=/c/dgps4-a54/toolchain/glslang/bin/glslang.exe \
PS4_PSBC_WORK=/c/dgps4-a54/toolchain/psbc-work \
PS4_PSBC_DIST=/c/dgps4-a54/toolchain/psbc-dist \
PS4_OUT_DIR=/c/dgps4-a54/p92-work/out-final \
PS4_BUILD_ROOT=/c/dgps4-a54/p92-work/build-final \
PS4_JOBS=8 PS4_CMAKE_GENERATOR=Ninja \
PS4_CLANG="/c/Program Files/LLVM/bin/clang.exe" \
PS4_CXX="/c/Program Files/LLVM/bin/clang++.exe" \
PS4_LD="/c/Program Files/LLVM/bin/ld.lld.exe" \
PS4_AR="/c/Program Files/LLVM/bin/llvm-ar.exe" \
PS4_RANLIB="/c/Program Files/LLVM/bin/llvm-ranlib.exe" \
bash scripts/ps4/ci/build-ps4-runtime.sh
```

Toolchain versions (`reports/evidence/p92-agent54/final/toolchain_versions.txt`):
clang/LLD 20.1.8, CMake 3.31.6, Ninja 1.13.2, Python 3.12.10, MinGW gcc 14.2.0
(for PSBC/psbc-work build), glslang 16.7.0, OpenOrbis v0.5.4 tree
(`toolchain-llvm-18.tar.gz` sha256 `3c7cd5bb...`). The provided local
OpenOrbis copy lacks the `.dgps4-openorbis-ci` marker file, so the built
`build-info.txt` prints `openorbis_version=unknown` /
`openorbis_sha256=unknown`; all other fields are populated (CI's
`fetch-openorbis-ci.sh` writes the marker).

Observed build result (RC=0, `final/gnm-build.log`):

- `psbc`: prebuilt `opengnm-psbc.exe` 91,374,197 B, sha256
  `14cbd7b9e5ab6dc91b558eb6b462084c61c1fd4951d0205dda0dbf2f10a24569`
  (codegen verified with Mako/PyYAML); `libopengnm.a` 440,932 B, sha256
  `fd82adff011490d6e279b05736dfbb92153c6a0fec82696b27ff31716f5f749f`.
- `validate_sb`: **7 shader binary(ies) valid for PS4 target=base (GNM target
  mode 1)**; `GNM prerequisites ready ... shaders=7`. Manifest
  (`final/shader-manifest.json`): `clear.frag.sb` 240 B, `dg_2d.frag.sb` 340 B,
  `dg_2d.vert.sb` 228 B, `dg_scene3d.frag.sb` 384 B, `dg_scene3d.vert.sb`
  308 B, `tri_static.frag.sb` 248 B, `tri_static.vert.sb` 304 B; all
  `gnm_target=1` (base), `pssl_version=0.4`.
- `build-info.txt`: `render_ps4_gnm=ON`, `gnm_backend=opengnm`,
  `shader_sb_count=7`, `pkg_validate_ok_checks=28`, `packaging=ok`,
  `elf_bytes=8424032`, `elf_sha256=931aa31a...`.
- `pkg_validate`: **28 `[OK]`, 0 `[FAIL]`/`[ERROR]`**
  (`drunken_goddess.pkg-build.txt`).
- `SHA256SUMS.txt`: 23 entries, all verify; `app0/assets/shaders/` has 7
  `.sb` matching the manifest.

### Strict entry audit (agent-16 `entry_audit.py`, from `wt-p91`)

- **source 10/10 PASS** (`final/source_audit.json`): `entry_real_engine_hook`
  (`RuntimeEngine`, `RuntimeFlowState`, `attachTelemetry`,
  `finishStateTelemetry`, `overlay_callback`), `engine_driver_present`,
  `flow_states_entered_in_flow_code` 9/9, `all_subsystems_wired` 10/10 groups,
  `telemetry_bound_in_entry`, `overlay_ui_rendered`, `engine_frame_advance`
  (calls=3), `runtime_entry_v2_doc` 14,105 B with all 9 states and
  ps4_entry/gnm/build/tests/hardware_pending keywords, `host_flow_tests`
  (`test_entry_real_flow.cpp`, `test_runtime_engine.cpp`,
  `test_runtime_real_flow.cpp` registered), `no_placeholder_markers` hits=0.
- **ELF 7/7 PASS** (`final/elf_audit.json`): ET_DYN x86-64 entry `0xb9678`,
  `main` defined, DT_NEEDED = libSceAudioOut.so, libSceGnmDriver.so,
  libScePad.so, libSceUserService.so, libSceVideoOut.so, libkernel.so
  (missing=none, foreign=none), `gnm_imports=14` with all required services,
  `gnm_backend_symbols` (`createPs4GcmBackend`, `Ps4GnmBackend`,
  `Ps4GnmDevice`), `p28_presenter_telemetry_symbols` (`Ps4VideoPresenter`,
  `Ps4VideoPresentation`, `RuntimeStateTelemetry`), `real_flow_symbols`
  10/10 groups (was 6/10 on baseline, missing boot/gameplay/ui/story_event).
- **state 5/5 PASS** (`final/state_audit.json`,
  `final/entry_flow_telemetry.log`): log captured from
  `build-host\bin\dg_ps4_entry_real_flow_tests.exe <log>`: 9 STATE records
  boot>title>menu>bar>search>result>pause>settings>save_load, coverage 9/9,
  one consistent `STATE_SUMMARY transitions=9 coverage=9/9 missing=none
  current=save_load frame=8`.
- a49 `verify_p91_entry.py` on this tree: wiring **12/12 PASS**, telemetry
  **5/5 PASS**.

### Host build + tests

Existing `C:\dgps4-a54\build-host` (CMake 3.31.6, Ninja, MinGW g++ 14.2.0,
Release, `DG_RENDER_PS4_GNM=ON`, `DG_BUILD_TESTS=ON`) reconfigured and built
after the stb header fix; all targets including `drunken_goddess`,
`dg_ps4_entry_real_flow_tests` and scene3d/GLB code compiled clean.

- Full CTest: `188/189` passed, only **`#138 gameplay.scoring_ui`** fails
  (`final/host-ctest-full.log`): `test_scoring_ui.cpp` checks at lines 456
  (`res.status_rows >= 6`), 496 (bound hash `0xC63C7FC25AED5837` got
  `14440449046344901007`) and 942 (`!up.plan.play_rate_resolved`). This is
  pre-existing and unrelated to p92: same failure on baseline p95+a15
  (`f964d46c`, a14 187/188) and on `agent-23/p91` (188/189).
- `ctest -E '^gameplay\.scoring_ui$' --output-on-failure`:
  **`100% tests passed, 0 tests failed out of 188`** (`final/host-ctest.log`).
- `dg_ps4_entry_real_flow_tests` PASS (verified in both runs).
- Note: `python -m unittest tests.ps4.test_p34_ps4_build_evidence` has 1
  pre-existing failure (golden source sha for p34 evidence not updated after
  p28/p91 edits); it fails identically on `wt-a23`, not caused by this branch.

### Delivery collector

`python tools\ps4\p92\collect_delivery.py --artifacts C:\dgps4-a54\p92-work\out-final
--repo-root C:\dgps4-a54\repo --gnm-log ...\build-final.log --host-log
...\host-ctest.log --audit-json source_audit.json --audit-json elf_audit.json
--audit-json state_audit.json --label final --out-json delivery.json --out-md
delivery.md` -> **8/8 PASS** (`final/delivery.json`, `final/delivery.md`):
core_files_present, sha256sums_integrity (23 entries), build_info_matches,
shaders_manifest_verified (7/7), pkg_validate_clean (28/0),
gnm_build_log_complete, host_ctest_all_passed (188/0),
strict_audits_passed (10/10, 7/7, 5/5).

## Changes

- Branch `agent-54/help-p92`: candidate tree above (p28 GNM port, stb headers,
  p91 entry merge, CI/build-path shader-set + glslang/PyYAML/Mako fixes).
- `tools/ps4/p92/collect_delivery.py` + `README.md` +
  `test_collect_delivery.py` (5/5 unit tests OK): stdlib-only delivery
  evidence collector.
- Committed final evidence under `reports/evidence/p92-agent54/final/`
  (~156 KB): `delivery.json`, `delivery.md`, `source_audit.json`,
  `elf_audit.json`, `state_audit.json`, `entry_flow_telemetry.log`,
  `host-ctest.log`, `host-ctest-full.log`, `gnm-build.log`,
  `shader-manifest.json`, `toolchain_versions.txt`.
- Baseline evidence from the earlier slice remains under
  `reports/evidence/p92-agent54/baseline/`.

## Verification

All results above were observed on agent-54 on 2026-12-30; commands are listed
inline in Findings. Summary:

| item | result |
| --- | --- |
| GNM-ON PS4 build (`build-ps4-runtime.sh`) | RC=0 |
| ELF | 8,424,032 B, sha256 `931aa31a...5f34d13603bd21edb12db` (full hash above) |
| shaders | 7/7 `.sb` valid target=base, manifest verified |
| pkg_validate | 28 `[OK]`, 0 fail |
| delivery collector | 8/8 PASS |
| strict audit source | 10/10 PASS |
| strict audit ELF | 7/7 PASS (`real_flow_symbols` 10/10) |
| strict audit state | 5/5 PASS (9/9 states) |
| a49 `verify_p91_entry.py` | wiring 12/12, telemetry 5/5 |
| host CTest | 188/189 (only pre-existing #138); 188/188 excluding #138 |
| workflow validator / bash -n | OK / clean |

## Handoff / Next steps

- **Owner agent-48**: adopt `agent-54/help-p92` @ `8e3c1545` (or merge it into
  `agent-48/p92`) as the p92 deliverable; the branch is pushed for review.
- **agent-16**: re-run `entry_audit.py source/elf/state` on the pushed branch
  and ELF (expected 10/10, 7/7, 5/5, already reproduced here).
- **a51 / p93 packaging**: package using ELF sha256
  `931aa31a926ac65d4461beb297b683c83830df1f5095d34d13603bd21edb12db`
  (8,424,032 B), 7 `.sb` shaders in `app0/assets/shaders/` (manifest
  `final/shader-manifest.json`). Known staging gap for a runtime boot package:
  `RuntimeEngine` with `allow_missing_assets=false` and `repo_root=/app0`
  needs under `/app0`: `analysis/fonts/font_atlas_manifest.json` +
  `analysis/fonts/atlas/*`, `data/ui/font_manifest.json`,
  `analysis/ui/runtime/ui_texture_index.json`,
  `analysis/ui/runtime/p18_flow_bindings.json` + layouts,
  `analysis/gameplay/story_bundle.json`, `data/audio/audio_cue_manifest.json`,
  `analysis/video/prepared_movies_manifest.json` (or `--movies-manifest`).
  p95 packaging scripts stage only `assets/` + `movies/` and
  `build-ps4-full-package.sh` still defaults `PS4_RENDER_PS4_GNM=OFF` without
  `gnm_prepare`; p93 packaging tooling should stage these paths and build with
  the GNM-ON runtime. Not changed here because packaging scripts belong to
  p95/p93.
- **Hardware**: console boot, real GNM presentation/rendering and PKG install
  on PS4 hardware remain **PENDING** - only host/CI build and audit evidence is
  claimed.
