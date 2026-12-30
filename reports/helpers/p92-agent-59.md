# p92 — GNM-ON PS4 ELF build/CI integration (helper agent-59)

## Summary

Independent build/CI-integration verification for p92 (owner agent-48). I brought
up a clean copy of the OpenOrbis/glslang/OpenGNM toolchain on agent-59 (separate
from agent-48), verified the p28 GNM-ON baseline end to end, reproduced the
owner's `agent-48/p92` GNM-ON ELF bit-for-bit, and audited the p91 base
`agent-23/p91` before the final p29+p28 integration. I also added a deterministic
verifier + unit tests (`tools/ps4/p92/verify_ci_integration.py`,
`test_verify_ci_integration.py`, 15 tests) that checks the CI workflow/scripts,
p28 GNM/7-shader inputs, p91 entry/doc contract, ELF/PKG/artifact hashes,
manifest/staged `.sb` consistency, GNM markers/imports, pkg_validate, and
optional strict audit logs.

Confirmed results on commits on origin:

- **p28 baseline `5b7ab1b`**: full GNM-ON build via the repo CI script succeeded;
  ELF `f4434e7d...` (4,418,088 B), 7 `.sb` shaders, 28/28 pkg_validate, verifier
  **14/14 PASS**.
- **p92 owner `agent-48/p92 @078516f5`**: independently rebuilt GNM-ON; ELF
  **bit-identical** `d6942f9a...` (7,950,664 B), 7 shaders, 28/28 pkg_validate;
  verifier **22/22 PASS** including strict source 10/10, ELF 7/7, state 5/5.
- **p91 `agent-23/p91 @6d4211a6`**: strict source audit **10/10 PASS** and p91
  entry/doc/ports/host-test checks pass, but the tree still lacks p28 GNM
  CI/shader/scene3d inputs (5/10 static checks fail) and contains a scripted
  auto-advance flow driver (see Handoff blockers).

Hardware/console execution, install, and visual GNM presentation remain
**PENDING/UNVERIFIED**; only host/CI build-path evidence was produced.

## Findings

### Toolchain and environment (confirmed on agent-59)

- Windows Server host, 4 cores / 16 GB; Python 3.12.10; CMake 3.31.6; Ninja
  1.13.2; LLVM/clang/clang++ **20.1.8**; `ld.lld` **20.1.8**; MinGW gcc **14.2.0**.
- OpenOrbis `PS4Toolchain` extracted from `toolchain-llvm-18.tar.gz` (archive
  sha256 `3c7cd5bb593ca74fa1c13fd59f3938dc0fc07985167f7275063019e63abe4526`);
  glslang **16.7.0** from zip sha256
  `33ac52645145fe2f31f4d7bd451d9b5b8843a38d43efb8945aab49cc9fe28ae1`;
  rebuilt OpenGNM `opengnm-psbc.exe` **91,374,197 B** sha256
  `09db6b0bbd45684c3f9d91ea9e3753239a05309a7a848aa870e9acf9ca3af870`;
  `libopengnm.a` 440,932 B sha256
  `fd82adff011490d6e279b05736dfbb92153c6a0fec82696b27ff31716f5f749f`.
- Installed Python packages `pyyaml 6.0.5`, `mako 1.4.3` (needed by PSBC and
  `validate-workflow.py`).
- Local copied toolchain lacks `.dgps4-openorbis-ci`, so local `build-info.txt`
  records `openorbis_version=unknown` / `openorbis_sha256=unknown` even though
  archive pins match; CI-installed toolchain writes the pinned metadata. Do not
  cite the local build as pinned-toolchain metadata evidence.

### p28 GNM-ON baseline (confirmed)

Command:
`bash C:/dgps4-a59/p92-work/build_ps4.sh /c/dgps4-a59/wt/p28-base
/c/dgps4-a59/p92-work/p28-out /c/dgps4-a59/p92-work/p28-build
/c/dgps4-a59/p92-work/logs/p28-gnm.log`

- Build log: 968,248 B sha256
  `27c4adc280b3e232d74b2e827a63fb14a1e6e886121c827b25eae47a214bb957`.
- ELF: 4,418,088 B sha256
  `f4434e7dff057eb991201f9cb1c282405f3cbf2af86477b0720083492b7c6164`.
- OELF: 4,538,664 B sha256
  `48e3bed94d61da5e8d9ee960036fe32451189c67a64f1968cee2e4d7fe6b52c0`.
- eboot: 3,324,992 B sha256
  `c7669eea0080eafda6ce6cbfbc6f082ce07885ff0ab7fc8559dcdd305c308d8e`.
- Fake PKG: 6,619,136 B sha256
  `111ebb4e6bfd1df02eb7e9f41191e8c1564c21bc7eb9aa52a9f909ef109beffa`.
- `build-info.txt`: `render_ps4_gnm=ON`, `gnm_backend=opengnm`,
  `shader_sb_count=7`, `pkg_validate_ok_checks=28`, `packaging=ok`;
  shader manifest sha256
  `8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2`.
- 7 shaders compiled/staged: `clear.frag.sb`, `dg_2d.vert.sb`,
  `dg_2d.frag.sb`, `tri_static.vert.sb`, `tri_static.frag.sb`,
  `dg_scene3d.vert.sb`, `dg_scene3d.frag.sb`; pkg_validate 28 `[OK]` / 0
  `[FAIL]`.
- `verify_ci_integration.py` 14/14 PASS (evidence in
  `reports/evidence/p92-agent59/p28-baseline/`).
- Strict agent-16 source audit on p28 was 7/10 (expected: p91 owns entry hook,
  telemetry bind, runtime_entry_v2.md); ELF audit 6/7 (real_flow_symbols lacked
  p91's boot/gameplay/ui/story_event links). The p28 GNM build path itself is
  sound; p91 wiring is what closes those audits.

### p92 owner branch `agent-48/p92 @078516f5` (independently reproduced)

Command (same local toolchain runner, clean output dirs):
`bash C:/dgps4-a59/p92-work/build_ps4.sh /c/dgps4-a59/wt/p92-0785
/c/dgps4-a59/p92-work/a48-out /c/dgps4-a59/p92-work/a48-build
/c/dgps4-a59/p92-work/logs/a48-0785-gnm.log`

- Build log: 74,063 B sha256
  `878710b3e4eac62a019659323878dff1f0d853f0822a4cc2a3ec04649b81bf14`.
- ELF: 7,950,664 B sha256
  `d6942f9ad43896a168a41db8db8bab3c1f82e20825b71f91506e9ffea7538f35`
  — **bit-identical to owner's committed ELF hash**; ELF header ELF64 LSB DYN
  x86-64; imports include `libkernel.so`, `libSceAudioOut.so`,
  `libScePad.so`, `libSceUserService.so`, `libSceGnmDriver.so`,
  `libSceVideoOut.so`; embedded GNM runtime shader strings + `sceGnm*` imports
  present; 7/7 shader manifest/staging match; 28/28 pkg_validate.
- Owner ELF determinism note: my rebuilt OELF/eboot/PKG hashes differ from
  owner's (`oelf 0e625410...` vs owner `d625fe3b...`; `eboot a513e838...` vs
  `9c01f334...`; `pkg 5e963f4d...` vs `d5df89...`). The ELF itself matches;
  do not claim bit-identical wrapper/PKG across hosts without reproducing those.
- `verify_ci_integration.py --require-p91` with full artifacts, owner-published
  host ctest log (165/165), and strict audits I ran on my rebuilt ELF:
  **22/22 PASS**. Strict audits: source **10/10**, ELF **7/7** (all 10 real-flow
  groups incl. boot/gameplay/ui/story_event), state **5/5** on owner's committed
  state log (`host_telemetry_state.log`: 9 ordered states + 1 summary).
  Evidence in `reports/evidence/p92-agent59/a48-078516f5/`.
- **Important limitation**: `agent-48/p92` is p28-chain based (merge-base with
  p95 `44401792` is `b4cdd43c`), so it lacks p29 `device_markers` hooks and
  newer p86 recovered-result composition. Running agent-49's latest verifier
  with `--p95` on this tree/ELF/log gives **43/49**; failures:
  `p95:device_markers_module`, `p95:device_markers_in_entry_and_ports`,
  `p95:device_markers_tests_registered`, `p95:p29_console_commands_hook`,
  `p95:p29_simulate_fatal_hook`, `p95:p29_memory_telemetry_hooks`. This branch
  is a valid GNM-ON/runtime ELF and audits clean, but per p93 owner guidance it
  is **not** the final p29+p28 tree; final packaging should use a p95-based tree.

### p91 base `agent-23/p91 @6d4211a6` (static/audit check)

- `verify_ci_integration.py --require-p91` static: **5/10 PASS, 5 FAIL**.
  Passing: doc contract, entry wiring, ports no-shell, host flow test, script
  syntax. Failing: `ci_workflow_runtime_gnm`, `ci_runtime_script_gnm_on`,
  `ci_gnm_prepare_contract`, `ci_workflow_validator`, `p28_inputs_present`.
  Concrete gaps on p95 base: no `scripts/ps4/ci/gnm_prepare.sh`; runtime script
  still hardcodes `-DDG_RENDER_PS4_GNM=OFF`; workflow `ps4-runtime` and
  `ps4-full-package` jobs lack `install-glslang-ci.sh` + `python3-yaml` +
  `python3-mako`; `compile_shaders.py` lacks `dg_scene3d.vert/frag`; missing
  `gnm_scene3d*` and `dg_scene3d.{vert,frag}.glsl` inputs.
- Strict agent-16 source audit: **10/10 PASS** (doc 14,105 B, all states,
  telemetry bound/finished, real flow tests registered).
- **Blocking semantic issue confirmed in p91 source**:
  `src/ps4_app/ps4_entry.cpp` defines `RecoveredFlowDriver::advance()` (lines
  184-262) that calls `beginNewGame -> launchGameplay -> openSearch ->
  completeSearch(true) -> pauseGame -> openSettings -> openSaveLoad` once per
  presented frame with no input; `runtime_config.exit_requested` returns
  `flow.complete() || flow.failed()` (lines 456-458), and `frame_observer`
  unconditionally calls `flow.advance()` (lines 459-471). A real run would
  auto-play all states in ~8 frames and exit, ignoring DualShock4/replay input.
  `agent-16` independently called this out; my verifier's token checks cannot
  catch it. The p92 owner `runtime_entry_flow.cpp` module is input-driven
  (`selectEntryFlowCommand` / `dispatchEntryFlowInput`) and does not have this
  defect — merging that input-driven driver (while keeping p95 device-marker
  hooks) is the clean final path.

### CI/merge hazards documented for the final tree

- Do not overwrite p95 packaging/config/workflow wholesale with p28 versions
  (p28 chain lacks p95 `split_release`/`shader_dir`/openh264 inputs and bundle
  v2 config). Bring only the p28 GNM subset: `gnm_prepare.sh`, GNM-ON hunks in
  `build-ps4-runtime.sh` (default `PS4_RENDER_PS4_GNM=ON`, source
  `gnm_prepare.sh`, `prepare_gnm_toolchain`, `-DDG_RENDER_PS4_GNM=$RENDER_GNM`,
  GNM import/marker asserts, shader staging under `/app0/assets/shaders`,
  GNM fields in `build-info.txt`), 7-shader `compile_shaders.py` +
  `dg_scene3d.{vert,frag}.glsl` + `gnm_scene3d*`/`src/render/scene3d/*`, and
  workflow/validator GNM install steps/checks.
- Packaging/runtime payload gap (not solved by ELF build): `RuntimeEngine` with
  `allow_missing_assets=false` needs `/app0` `data/` + `analysis/` manifests,
  real font atlas pages and `.dgpack` texture bundles staged; the fake PKG from
  the ELF build path only stages shaders. p93 packaging must stage/mount these
  or entry must map `repo_root`/`asset_root` to a staged tree. Hardware remains
  PENDING.

## Changes

On branch `agent-59/help-p92`:

- Added `tools/ps4/p92/verify_ci_integration.py` (stdlib; optional PyYAML):
  static CI/workflow/script/syntax checks (PyYAML parses `ps4-runtime`,
  `ps4-gnm`, `ps4-full-package` jobs; runs `validate-workflow.py --root`),
  p28 GNM/7-shader/scene3d input checks, optional `--require-p91` doc/entry/
  ports/host-test checks, artifact checks (core files, SHA256SUMS integrity,
  ELF64 DYN x86-64 header, GNM build-info flags/hashes/counts, imports/markers,
  manifest vs staged 7 `.sb` + build-info count consistency, pkg_validate
  28 OK/0 FAIL, GNM log completeness, optional host ctest log, optional strict
  source/ELF/state audit JSONs, optional `--compare-out` cross-build ELF hash).
  Emits JSON + Markdown (`--out-json`, `--out-md`), exit 0 only if no failures.
- Added `tools/ps4/p92/test_verify_ci_integration.py` (15 unittest cases):
  synthetic GNM-ON/p91 fixture passes; old p95/old script tree fails CI checks;
  missing `dg_scene3d`/7-shader inputs fail; `--require-p91` missing wiring and
  fallback-phrase negative cases; artifact tamper cases (SHA mismatch, missing
  ELF shader marker, manifest count mismatch, pkg_validate FAIL line, cross-build
  mismatch, failed audit JSON, GNM log ERROR, host ctest failure) all fail.
- Added evidence only (text/JSON, no binaries/logs >85 KB):
  `reports/evidence/p92-agent59/toolchain-versions.txt`,
  `p28-baseline/` (build-info, SHA256SUMS, verifier + strict audit JSONs,
  p95/p91-base negative baselines), `a48-078516f5/` (independent verifier
  22/22, build-info, SHA256SUMS, source/ELF/state audits, p91 `--p95` 43/49),
  and `p91-6d4211a/` (static verifier 5/10, strict source 10/10).

## Verification

- `python -m unittest tools/ps4/p92/test_verify_ci_integration.py` → `Ran 15
  tests ... OK` (3.1-3.3 s).
- `verify_ci_integration.py` on p28 baseline + p28 artifacts + p28 build log →
  `PASS (14/14 checks, 0 failed, 0 skipped)`.
- `verify_ci_integration.py` on `wt/p95-444` static → `FAIL (1/6 PASS, 5 FAIL)`;
  on `wt/p91-6d42 --require-p91` → `FAIL (5/10 PASS, 5 FAIL)`; on
  `wt/p92-0785 --require-p91` static → `PASS (10/10)`.
- Independent GNM-ON build of `wt/p92-0785` via `build_ps4.sh` → rc=0, log
  marker `runtime ELF/OELF/eboot + fake PKG complete (28 pkg_validate checks OK)`;
  rebuilt ELF sha256 `d6942f9a...` equals owner `build-info.txt`.
- `verify_ci_integration.py --require-p91` on `wt/p92-0785` + `a48-out` +
  build log + owner host ctest log + my strict source/ELF/state audit JSONs →
  `PASS (22/22 checks, 0 failed, 0 skipped)`.
- Strict `entry_audit.py source` on `wt/p91-6d42` → 10/10; on `wt/p92-0785` →
  10/10; `entry_audit.py elf` on my rebuilt a48 ELF → 7/7; `state` on owner's
  `host_telemetry_state.log` → 5/5.
- Latest agent-49 `verify_p91_entry.py verify --p95` on `wt/p92-0785` + my ELF +
  owner state log + strict audits → `43/49 checks`, six p95 preservation
  failures listed in Findings; rc=2.
- `python tools/ps4/p28/agent16/test_entry_audit.py` (agent-16 tool sanity on
  its branch) → 14 tests OK.

## Handoff / Next steps

- **Final p29+p28 ELF decision (owner/p93)**: use a p95-based tree (p95
  `44401792` lineage including `agent-23/p91` wiring + p28 GNM CI/scene3d port)
  so p95 device_markers/p86 preservation passes; do not ship the p28-chain
  `agent-48/p92 @078516f5` as the final p29+p28 artifact unless p93 explicitly
  accepts losing those checks. `agent-48/p92` remains strong proof that the
  GNM-ON 7-shader build/audit path and runtime ELF are reproducible.
- **Resolve p91 semantic blocker before final packaging**: replace
  `RecoveredFlowDriver` auto-advance/auto-exit on the p91-based tree with the
  input-driven `runtime_entry_flow` approach from `agent-48/p92` (or equivalent
  DualShock4/replay input mapping), preserving p95 `device_markers` hooks,
  `--console-commands-check`, `--simulate-fatal` and memory telemetry hooks.
  Then rebuild the GNM-ON ELF and rerun strict source/ELF/state audits plus
  p95 preservation (`verify_p91_entry.py verify --p95`), host ctest, and
  `verify_ci_integration.py --require-p91` on the new tree/artifacts.
- `verify_ci_integration.py` can be rerun unchanged:
  `python tools/ps4/p92/verify_ci_integration.py --repo-root <tree>
  --artifacts <out> --gnm-log <gnm.log> --host-log <ctest.log>
  --audit-source <source.json> --audit-elf <elf.json>
  --audit-state <state.json> --require-p91 --compare-out <second-build-out>
  --out-json <verify.json> --out-md <verify.md>`; pass `--compare-out` with an
  independent rebuild to assert bit-identical ELF.
- Packaging: stage `/app0` `data/` + `analysis/` runtime manifests, real font
  atlas pages and `.dgpack` bundles (or map `repo_root`/`asset_root`) and verify
  the package content; hardware boot/install/GNM presentation stays
  PENDING/UNVERIFIED until console evidence exists.
