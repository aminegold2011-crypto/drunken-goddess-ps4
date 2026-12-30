# p92 — agent-36 helper: independent host build/CTest + strict entry audit verification for the GNM-ON ELF

## Summary

HELPER (p92 owner: agent-48). Slice: independent host MSVC/Ninja build and full
CTest, plus strict entry-audit verification of the final GNM-ON PS4 ELF.

- Verified the pushed owner candidate `origin/agent-48/p92` @
  `078516f5b2bb18b582b5f602115b110b82889f88`:
  - Artifact `drunken_goddess.elf`: **7,950,664 bytes**, sha256
    `d6942f9ad43896a168a41db8db8bab3c1f82e20825b71f91506e9ffea7538f35`
    (copied from `agent-48:C:/dgps4-a48/p92-work/out-final/`; matches
    `build-info.txt`).
  - **Independent GNM-ON rebuild** from a clean worktree of `078516f5` with my
    own toolchain copy (`C:\dgps4-a36\toolchain`, OpenOrbis, glslang 16.7.0,
    psbc rebuilt locally, LLVM 20.1.8) reproduced the **bit-identical ELF**
    (`d6942f9a...`, same bytes), identical `shader-manifest.json` sha256
    `8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2`, identical
    7 `.sb` hashes, `pkg_validate` 28/28 OK.
  - Strict agent-16 audit on the actual artifacts: **source 10/10, ELF 7/7,
    state 5/5**; latest `verify_p91_entry.py` on tree+ELF+state log: **41/41**.
  - Independent host MSVC 19.44.35230 + Ninja 1.13.2 Release build and CTest
    on `078516f5`: **165/165 PASS** (54.4 s), all 14 verification gates PASS.
- Wrote reusable stdlib-only verification driver
  `tools/ps4/p92/agent36/verify_host_audit.py` (13 unit tests OK) that runs the
  clean host configure/build/CTest, harness unit tests, `verify_p28.py`
  source/ELF/state audits, the strict agent-16 source/ELF/state audits and
  `verify_p91_entry.py`, and writes JSON + Markdown evidence.

## Findings

- **Baseline (p28 `origin/agent-13/p28` @ `5b7ab1b0`, clean worktree)** — my
  independent host MSVC 19.44.35230 + Ninja 1.13.2 + CMake 3.31.6 Release
  build: 561 steps RC=0, **CTest 164/164 PASS** (61.28 s). `verify_p28.py
  source-audit` 13/13 PASS. Strict agent-16 audit: source **7/10** (exactly the
  three p91-owned items `entry_real_engine_hook`, `telemetry_bound_in_entry`,
  `runtime_entry_v2_doc`), ELF **6/7** (`real_flow_symbols` missing
  boot/gameplay/ui/story_event), state **5/5**. `p91_verifier` 32/41 (same
  wiring/doc gaps). GNM-ON ELF baseline:
  `f4434e7dff057eb991201f9cb1c282405f3cbf2af86477b0720083492b7c6164`,
  4,418,088 B, 28/28 pkg_validate, 7 `.sb` shaders — bit-identical to agent-59's
  independent p28 build.
- **Candidate comparison before owner push:**
  - `origin/agent-23/p91` @ `6d4211a677f80b335d576c0be6a12a5e36df1bd3`
    (p95 base `44401792` + agent-15 `f964d46c` + entry wiring/doc): strict
    source **10/10**, `verify_p91_entry.py --p95` **30/30** (incl. p95
    preservation 8/8), but the tree has **none** of the p28 GNM additions
    (`scripts/ps4/ci/gnm_prepare.sh`, `src/render/ps4/gnm_scene3d*`,
    `src/render/scene3d/*`, `dg_scene3d.{vert,frag}.glsl`, GNM-ON
    `build-ps4-runtime.sh` hunks, 7-shader `compile_shaders.py`). It cannot
    build the required 7-shader GNM-ON ELF without porting them.
  - `origin/agent-48/p92` @ `078516f5` (p28 chain + helper commits `224d4d42`,
    `2e0d4475` + owner entry wiring `aa3d7fbe`): complete GNM-ON CI + 7-shader
    compile + `RuntimeEngine` wiring + `docs/ps4/runtime_entry_v2.md`
    (8,533 B), strict source **10/10**, `verify_p91_entry.py` **24/24**
    (19/19 without strict) — but fails 6 `--p95` preservation checks
    (`device_markers` module/entry+ports/tests, p29 `console-commands-check`,
    `simulate-fatal`, memory telemetry hooks) because it does not descend from
    p95 `44401792`. Owner/integrator should confirm whether final v2.1 is this
    tree or a p95-based merge.
- **Owner ELF strict audit (actual artifact copied from agent-48):**
  - ELF header e_type=3 e_machine=62 entry=0xb84e8, `main` defined.
  - `DT_NEEDED`: libSceAudioOut.so, libSceGnmDriver.so, libScePad.so,
    libSceUserService.so, libSceVideoOut.so, libkernel.so (missing=none,
    foreign=none).
  - GNM imports 14; GNM backend markers
    `createPs4GcmBackend`/`Ps4GnmBackend`/`Ps4GnmDevice` present; presenter and
    telemetry symbols present; `real_flow_symbols` **10/10 groups** (assets,
    audio, boot, gameplay, input, persistence, render, story_event, ui, video;
    missing_critical=none).
  - State log (`reports/evidence/p92/host_telemetry_state.log`, 9 `STATE`
    records + 1 `STATE_SUMMARY`): 5/5 checks, order
    boot>title>menu>bar>search>result>pause>settings>save_load, coverage 9/9.
- **Reproducibility note:** host `opengnm-psbc.exe` sha256 differs by build
  machine (`24ff398d...` owner vs `410b61e0...` mine; `psbc-build-info.txt`
  path/timestamp), yet the linked ELF, shader manifest and all 7 `.sb` shaders
  are bit-identical; `oelf`/`eboot`/`pkg` hashes differ only via embedded
  timestamps/build-info (oelf 8,180,424 B, eboot 6,372,928 B, pkg 8,978,432 B,
  28/28 pkg_validate).
- **Staging blocker remains (not a helper failure):** packaged `/app0` still
  lacks runtime `data/`, `analysis/` inputs, real font atlas pages and
  `.dgpack` texture bundles that `RuntimeEngine` (`allow_missing_assets=false`,
  `repo_root=/app0`) needs at console runtime; hardware remains PENDING.

## Changes

Additive helper files only (branch `agent-36/help-p92`, no edits to app code
or other agents' files):

- `tools/ps4/p92/agent36/verify_host_audit.py` — host build + CTest + strict
  audit evidence runner (stdlib only; clean configure/build/ctest via generated
  `vcvars64` batch files; parses CTest/ninja/unittest output; runs
  `verify_p28.py`, agent-16 `entry_audit.py` source/elf/state, optional
  `verify_p91_entry.py`; hashes ELF/build-info/toolchain; emits JSON+MD; gated
  exit 0/2, `--report-only` for baselines).
- `tools/ps4/p92/agent36/test_verify_host_audit.py` — 13 unit tests (parsers,
  audit JSON normalization, end-to-end synthetic repo, gate failure exit 2,
  build-info mismatch).
- `tools/ps4/p92/agent36/README.md`.
- `reports/evidence/p92-agent36/`: owner artifact audit JSONs, build-info and
  shader manifest, independent rebuild build-info, and the `final/` host run
  evidence (`host_audit.json`, `host_audit.md`, logs) plus baseline summary.

## Verification

- `python tools\ps4\p92\agent36\test_verify_host_audit.py` → **13 tests OK**.
- Owner candidate clean worktree `C:\dgps4-a36\work\wt-p92-owner` @ `078516f5`
  - GNM-ON PS4 build via `work/build_ps4_a36.sh` (calls
    `scripts/ps4/ci/build-ps4-runtime.sh`, default `render_ps4_gnm=ON`) →
    build_rc=0, `render_ps4_gnm=ON`, `gnm_backend=opengnm`, 7 `.sb` shaders,
    ELF 7,950,664 B sha256 `d6942f9a...`, 28/28 pkg_validate.
  - Full host + audit evidence run (MSVC 19.44.35230, CMake 3.31.6, Ninja
    1.13.2, Release, `-DDG_BUILD_TESTS=ON`):
    `python tools\ps4\p92\agent36\verify_host_audit.py run ...`
    → results in `reports/evidence/p92-agent36/final/host_audit.json` /
    `host_audit.md`.
  - Strict audits against actual owner artifact
    (`work/ps4-p92owner-artifact/drunken_goddess.elf`):
    `entry_audit.py source` 10/10, `entry_audit.py elf` 7/7,
    `entry_audit.py state` 5/5; `verify_p91_entry.py verify --elf --log
    --strict-script --strict-out` 41/41.
- Baseline p28 `5b7ab1b0` evidence in
  `reports/evidence/p92-agent36/baseline-p28/` (host_audit.json/md).

- **Independent host build + full CTest on owner candidate `078516f5`**
  (`python tools\ps4\p92\agent36\verify_host_audit.py run --repo-root
  C:\dgps4-a36\work\wt-p92-owner --build-dir
  C:\dgps4-a36\work\build-p92owner-host --entry-audit
  C:\dgps4-a36\work\wt-a16\tools\ps4\p28\agent16\entry_audit.py --verify-p91
  C:\dgps4-a36\work\p91-verifier\verify_p91_entry.py --elf
  C:\dgps4-a36\work\ps4-p92owner-out\drunken_goddess.elf --telemetry-log
  C:\dgps4-a36\work\wt-p92-owner\reports\evidence\p92\host_telemetry_state.log
  --toolchain-dir C:\dgps4-a36\toolchain --jobs 4`):
  - `overall_pass=True`, all **14 gates PASS**.
  - MSVC `cl` 19.44.35230 (VS 2022 Enterprise `vcvars64.bat`), CMake 3.31.6,
    Ninja 1.13.2, Python 3.12.10, git 2.56.1.windows.2; Git worktree clean at
    `078516f5b2bb18b582b5f602115b110b82889f88`.
  - Clean configure rc=0 (3.3 s); build rc=0, 563/564 ninja steps printed,
    0 failure markers, 498.9 s; **CTest 100%: 0 failed out of 165**,
    54.4 s total, including `dg_ps4_runtime_entry_flow_tests` (0.66 s),
    `dg_ps4_runtime_engine_tests` (0.82 s), `dg_ps4_runtime_real_flow_tests`
    (0.68 s), `dg_ps4_app_tests` (0.01 s). (Owner's own MinGW g++ 14.2.0 run
    reported the same 165/165.)
  - Harness unit tests: `verify_p28` 17/17 OK, `agent16 entry_audit`
    14/14 OK, `verify_p91_entry` 32/32 OK.
  - Audits in the same run: `verify_p28.py source-audit` **13/13**, strict
    agent-16 source **10/10**, `verify_p28.py elf-audit` **34/34**, strict
    agent-16 ELF **7/7**, `verify_p28.py state-audit` **4/4**, strict agent-16
    state **5/5**, `verify_p91_entry.py` **41/41** (with strict script),
    `elf_build_info_match` true (sha256 + bytes).
  - Raw evidence: `reports/evidence/p92-agent36/final/host_audit.json`,
    `host_audit.md`, and `final/logs/*` (configure/build/CTest logs, all audit
    JSONs, GNM build log, rebuild build-info).
- `llvm-nm -C` on the actual owner ELF (17,468 symbols): `RuntimeEngine::` 83,
  `MainGameSession::` 11, `BootFlow::` 6, `UiFlowRuntime::` 62,
  `event_runtime::` 197, `D04RenderSink::` 20, `RuntimeStateTelemetry::` 12,
  `Ps4GnmBackend` 24, `Ps4GnmDevice` 24, `dispatchEntryFlowInput` 1,
  `RuntimeEntryBridge` 1 (full excerpt in
  `reports/evidence/p92-agent36/artifact/artifact-symbols.txt`).

## Handoff / Next steps

- Owner `agent-48`: final ELF hash/bytes are independently confirmed
  (`d6942f9a...`, 7,950,664 B) and bit-reproducible from `078516f5`; strict
  audit source 10/10 / ELF 7/7 / state 5/5 verified by a second toolchain and a
  second host compiler (below).
- Integrator/p93 owner: if v2.1 is cut from `078516f5`, note the p95-base gap
  (6 `--p95` checks, old p28 `data/config` vs bundle v2) documented above;
  otherwise a p95-based merge needs the p28 GNM files ported onto a23/p91
  (listed in `#p92`) and rebuilt; I can re-run the same runner on that sha.
- Hardware/console launch, real asset staging under `/app0`, and device GNM
  output remain PENDING/unverified (no console run performed).
