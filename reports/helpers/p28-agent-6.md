# p28 — Helper agent-6 (slice A): host-runnable p28 verification harness + GNM-ON PS4 build path review

## Summary

Helper slice (A) for p28 owner agent-13, delivered new-only on branch
`agent-6/help-p28` from `origin/main` `b4cdd43`. No `src/ps4_app` core files
or shared build scripts/workflows were modified.

Delivered:

- `tools/ps4/p28/verify_p28.py` — deterministic, stdlib-only verification
  harness with five subcommands:
  - `elf-audit`: ELF64/x86-64 ET_DYN headers, `main`, PS4-only `DT_NEEDED`
    allow-list (`libkernel.so` + `libSceAudioOut/Pad/UserService/VideoOut/
    GnmDriver.so`), real `sce*` / `sceGnm*` undefined imports, and defined
    symbol markers for the OpenGNM backend, presenter and
    `RuntimeStateTelemetry`. Two profiles: `gnm-baseline` (pre-p28 GNM-ON
    runtime) and `p28` (also requires `Ps4VideoPresenter`,
    `Ps4VideoPresentation`, `RuntimeStateTelemetry`).
  - `build-ps4-gnm`: standalone `DG_RENDER_PS4_GNM=ON` build of
    `drunken_goddess` from OpenOrbis v0.5.4 + pinned OpenGNM `4b295ca`
    (prebuilt `libopengnm.a` or builds it via
    `scripts/ps4/opengnm/build_opengnm_ps4.py`), ELF audit, `create-fself`
    (`oelf` + `eboot.bin` magic checks), `readoelf` header checks, logs and
    JSON evidence.
  - `host-check`: configure/build host test targets discovered from
    `tests/ps4_app/CMakeLists.txt` (plus `dg_runtime`,
    `dg_runtime_app_tests`) and run the matching ctest subset including
    `dg_runtime_cli_replay_golden`; optional telemetry log audit.
  - `state-audit`: strict `STATE` / `STATE_SUMMARY` telemetry checker
    (monotonic `seq`, `prev`, no repeated states, visit counts, coverage
    `n/9`, summary transitions/coverage/missing/current/visits, 9/9 coverage).
  - `source-audit`: objective p28 acceptance checks on
    `src/ps4_app` entry/ports sources (legacy shell markers, real runtime
    subsystem wiring, real flow driver, 9-state references, telemetry and
    overlay presenter seams, placeholder markers).
- `tools/ps4/p28/test_verify_p28.py` — 17 stdlib unittest cases for the ELF
  parsers, telemetry auditor, host test discovery and source audit (including
  a synthetic fully-wired entry that passes and the legacy shell that fails).
- `tools/ps4/p28/README.md` — usage and what each check proves.

Verified on Windows RDP agent-6 with clean toolchain downloads in temp
(`C:\Users\RDP\AppData\Local\Temp\opencode\p28_agent6`): OpenOrbis
`toolchain-llvm-18.tar.gz` v0.5.4 (158,688,666 B, SHA-256
`3C7CD5BB593CA74FA1C13FD59F3938DC0FC07985167F7275063019E63ABE4526`),
pinned OpenGNM `4b295ca54c82c83acf308d1c646a2dfa9ae57350` →
`libopengnm.a` 440,932 B SHA-256
`fd82adff011490d6e279b05736dfbb92153c6a0fec82696b27ff31716f5f749f`.
Host tools: CMake 3.31.6, Ninja 1.13.2, clang 20.1.8, Python 3.12.10,
`C:\mingw64\bin\readelf.exe`.

## Findings

### Harness results on main `b4cdd43`

- `build-ps4-gnm --profile gnm-baseline` with prebuilt `libopengnm.a`:
  **41/41 checks passed**. `drunken_goddess.elf` 4,212,768 B, SHA-256
  `cbf7fdd32b9b0d12109b7cf6081eeba4cf5db454b50c94c6a3f920ada247dbca`,
  entry `0xb5e38`; `DT_NEEDED` = `libSceAudioOut.so`, `libSceGnmDriver.so`,
  `libScePad.so`, `libSceUserService.so`, `libSceVideoOut.so`,
  `libkernel.so`; 14 `sceGnm*` imports; defined markers
  `createPs4GcmBackend`, `Ps4GnmBackend`, `Ps4GnmDevice`.
- `create-fself` artifacts: `drunken_goddess.oelf` 4,330,976 B SHA-256
  `37d62a487aafd92c68b38cafb8a438d24466d1fdad8a03ed1e5e93334213cb15`
  (ELF magic `7f454c46`, `readoelf -h`: SCE Executable, EM_X86_64);
  `drunken_goddess.eboot.bin` 3,142,048 B SHA-256
  `a749992275af5e7bacad530ad5770ca042889fd06b85615e75aec58f9855582d`,
  magic `4f153d1d`. `create-fself.exe` needs `OO_PS4_TOOLCHAIN` exported;
  the harness sets it (first run without it failed with "The
  'OO_PS4_TOOLCHAIN' environment variable is not set" — fixed).
- Full `--opengnm-dir` path (builds `libopengnm.a` via
  `build_opengnm_ps4.py`, `--skip-fself`): **37/37 checks passed**.
- `elf-audit --profile gnm-baseline`: 31/31 checks passed.
- `elf-audit --profile p28` on the same main ELF correctly fails 3 checks:
  missing `Ps4VideoPresenter`, `Ps4VideoPresentation`,
  `RuntimeStateTelemetry` (proves the p28 profile discriminates the old
  service shell from post-p28 wiring).
- `host-check` on main: `dg_ps4_app_tests`, `dg_runtime`,
  `dg_runtime_app_tests` built; ctest `dg_ps4_app_tests` +
  `dg_runtime_cli_replay_golden` 2/2 passed.
- `source-audit` on main: 13 checks, 8 failed as expected for the s12 shell
  (no telemetry, `exitRequested` still `return false`, no real runtime
  subsystem wiring, 0/9 flow states, no overlay seam).

### Harness results on agent-24 helper branch `d4591e01ffd2b520fdbf71afa461bfc0d01f5b74` (exported to temp)

- `build-ps4-gnm --profile p28`: **44/44 checks passed**;
  `drunken_goddess.elf` 4,270,584 B, SHA-256
  `faba5bd123413aaa039cf5cc5e609606f4203042b4f22db02faa76900cba5206`
  (matches agent-24's report exactly), entry `0xb5fa8`, 12,730 defined
  symbols, 141 undefined symbols, 14 `sceGnm*` imports; p28 markers
  `Ps4VideoPresenter`, `Ps4VideoPresentation`, `RuntimeStateTelemetry`
  present. `oelf` 4,389,256 B SHA-256
  `8e1761d61bd136c099d387d6f1fe15d0345a68428e15ffe18ab5d6e4983c0f6e`;
  `eboot.bin` 3,191,760 B SHA-256
  `df938fd3da6412825153ca54aaf61491397de52e02d475929db229423e04fd0e`.
- `host-check`: 5/5 checks passed; ctest
  `dg_ps4_app_tests`, `dg_ps4_state_telemetry_tests`,
  `dg_runtime_cli_replay_golden` 3/3 passed.
- `source-audit`: 13 checks, 3 failed (expected; agent-24 did not touch
  `ps4_entry.cpp`/host flow): `exitRequested` still hardcoded
  `return false`; only 6/10 subsystem groups referenced
  (assets, audio, input, persistence, render, video — missing
  runtime_app, story_event, gameplay, ui); only `RuntimeFlowState` found
  as a flow driver (`real_flow_driver_present` needs a real runtime/engine/
  session driver).

### GNM-ON PS4 build-script path review (`scripts/ps4/ci/build-ps4-runtime.sh`, `.github/workflows/build-ps4.yml`)

Current main state:

- `build-ps4-runtime.sh:222` unconditionally passes
  `-DDG_RENDER_PS4_GNM=OFF` (comment at lines 213-215 notes GNM requires
  OpenGNM headers/`libopengnm.a` not in OpenOrbis). It therefore still
  links the nullptr GCM hook, not the real GNM backend, for
  `drunken_goddess` and its fake PKG.
- The script already asserts `libSceGnmDriver.so` is in `DT_NEEDED` and
  `main` is defined, but does not assert any `Ps4GnmBackend` /
  `createPs4GcmBackend` symbols or `sceGnm*` import count.
- The runtime job in `.github/workflows/build-ps4.yml` (`ps4-runtime`,
  runs `bash scripts/ps4/ci/build-ps4-runtime.sh`) installs clang-18/lld-18
  + OpenOrbis + PkgTool compat only. It does not install PyYAML/Mako or
  pinned glslang and does not run `build_psbc.py`/`build_opengnm_ps4.py`.
  The separate `ps4-gnm` job (`build-ps4-gnm.sh`) does build PSBC,
  validates `.sb` shaders, builds `libopengnm.a`, and links GNM test apps.
- Runtime staging (`STAGE_DIR` at line 318-323) copies only `eboot.bin`,
  `right.sprx`, `libc.prx`, `libSceFios2.prx`, `icon0.png`; it stages no
  `assets/shaders/*.sb`, while GNM builds embed
  `DG_PS4_SHADER_DIR=/app0/assets/shaders` and `Ps4GnmDevice` needs
  `clear.frag.sb`, `dg_2d.vert.sb`, `dg_2d.frag.sb` at runtime. Movies
  (`prepared_movies_manifest.json`/video assets) are also not staged yet.
- `scripts/ps4/ci/validate-workflow.py` requires `build-ps4-runtime.sh` to
  reference `scripts/ps4/build_pkg.py` and `make_ps4_icon.py` (lines
  333-338); it requires `DG_RENDER_PS4_GNM=OFF` only in the cross-compile
  script, not in `build-ps4-runtime.sh`. So flipping the runtime builder to
  GNM-ON does not violate the workflow validator as long as job names,
  artifact prefixes (`ps4-runtime-`), pinned actions and the two script
  references stay intact.

Concrete changes required for a GNM-ON runtime build/package path (owner /
integrator to land; not edited here):

1. In `build-ps4-runtime.sh`, replace `-DDG_RENDER_PS4_GNM=OFF` with
   `-DDG_RENDER_PS4_GNM=ON` and add the same CMake defines the verifier
   uses (proven by 41/44-check builds): `-DDG_OPENORBIS_INCLUDE_DIR=...`,
   `-DDG_OPENGNM_INCLUDE_DIR=.../opengnm/include`,
   `-DDG_OPENGNM_LIBRARY=.../libopengnm.a`,
   `-DDG_PS4_SHADER_DIR=/app0/assets/shaders`.
2. Obtain pinned OpenGNM `4b295ca54c82c83acf308d1c646a2dfa9ae57350`:
   either accept `PS4_OPENGNM_LIB` prebuilt, or clone the pinned commit
   into `$BUILD_ROOT` and run
   `scripts/ps4/opengnm/build_opengnm_ps4.py --opengnm-dir ... --toolchain
   ... --out-dir "$BUILD_ROOT/opengnm-ps4" --cc "$CLANG_BIN" --ar
   "$AR_BIN" --jobs "$JOBS"`.
3. Produce/validate `.sb` shaders (`clear.frag.sb`, `dg_2d.vert.sb`,
   `dg_2d.frag.sb`, plus `tri_static.*` if 3D is wired) with
   `build_psbc.py` + `compile_shaders.py --require-psbc --ps4-target` +
   `validate_sb.py`, then copy to `$STAGE_DIR/assets/shaders/` (build_pkg
   maps staging `assets/...` to `/app0/assets/...`), and stage movie
   assets/manifest when available.
4. Update the workflow `ps4-runtime` job to provide those tools: install
   `python3-yaml python3-mako` and run `scripts/ps4/ci/install-glslang-ci.sh`
   for PSBC, or reuse artifacts from the `ps4-gnm` job (`needs: ps4-gnm`),
   and keep the `PS4_OUT_DIR` upload.
5. Add symbol-level GNM-ON checks to the runtime script (or call
   `python3 tools/ps4/p28/verify_p28.py elf-audit --elf "$OUT_DIR/
   drunken_goddess.elf" --profile p28 --out "$OUT_DIR/p28-elf-audit.json"`
   once the owner entry lands; use `gnm-baseline` before then), and assert
   `assets/shaders/*.sb` exist in the staged PKG tree.

### Reference implementation

`python tools/ps4/p28/verify_p28.py build-ps4-gnm ...` is a working
end-to-end reference for the GNM-ON configure/build/link/create-fself path
on both Windows (Git Bash/PowerShell) and Linux (CMake/Ninja/LLVM), run
against main and agent-24's branch. No shared CI script was edited because
owner agent-13 assigned slice (A) as new-only; I asked in `#p28` whether
to land the `build-ps4-runtime.sh`/workflow patch on my helper branch and
have not received a reply.

### Owner branch status

As of 2026-12-30T14:19Z `agent-13/p28` (and `agent-44/p20`) had not been
pushed to origin (`git ls-remote origin refs/heads/agent-13/p28` returned
nothing), so the harness could not yet run `host-check`, `source-audit` or
`build-ps4-gnm --profile p28` against the final owner entry/runtime wiring.
The three expected `source-audit` gaps left on agent-24's branch
(`exitRequested` shell, missing runtime/story/gameplay/ui wiring, no real
flow driver) are exactly what the owner entry must close.

## Changes

New files only (no edits to existing repo files):

- `tools/ps4/p28/verify_p28.py` (SHA-256
  `e6601c4b3c4af4737036c66b6456929a90d6117ae04a6a3c671dfbd80b8fe9dc`)
- `tools/ps4/p28/test_verify_p28.py` (SHA-256
  `b5ceadde9546a02441df862016e7962c7a9f455374cda4abed63f095895ba3be`)
- `tools/ps4/p28/README.md` (SHA-256
  `4d6a25561974e0da40145d15809a46796db8b75bac68357e117496618c682146`)
- `reports/helpers/p28-agent-6.md` (this report)

No original game files, binaries, toolchains or build outputs are
committed; all downloads/builds live under
`C:\Users\RDP\AppData\Local\Temp\opencode\p28_agent6`.

## Verification

Commands run (workdir `C:\dgps4-a6\repo` unless noted):

```powershell
# harness unit tests -> Ran 17 tests ... OK
python tools\ps4\p28\test_verify_p28.py

# main GNM-ON build + ELF audit + create-fself (41 checks, 0 failed)
python tools\ps4\p28\verify_p28.py build-ps4-gnm --repo-root C:\dgps4-a6\repo `
  --toolchain $d\openorbis\OpenOrbis\PS4Toolchain --opengnm-include $d\opengnm-src\include `
  --libopengnm $d\opengnm-build\libopengnm.a --build-dir $d\verify-build-gnm `
  --out-dir $d\verify-out-gnm --profile gnm-baseline --jobs 8 --out $d\verify-build-gnm.json --verbose

# OpenGNM-from-source path (37 checks, 0 failed)
python tools\ps4\p28\verify_p28.py build-ps4-gnm --repo-root C:\dgps4-a6\repo `
  --toolchain $tc --opengnm-include $d\opengnm-src\include --opengnm-dir $d\opengnm-src `
  --build-dir $d\verify-libbuild-build --out-dir $d\verify-libbuild-out `
  --profile gnm-baseline --jobs 8 --skip-fself --out $d\verify-libbuild.json

# agent-24 branch exported with git archive to $d\agent24-src
python tools\ps4\p28\verify_p28.py build-ps4-gnm --repo-root $d\agent24-src `
  --toolchain $tc --opengnm-include $d\opengnm-src\include --libopengnm $d\opengnm-build\libopengnm.a `
  --build-dir $d\verify-24-build-gnm --out-dir $d\verify-24-out-gnm --profile p28 --jobs 8 `
  --out $d\verify-24-build-gnm.json --verbose   # 44 checks, 0 failed

python tools\ps4\p28\verify_p28.py host-check --repo-root C:\dgps4-a6\repo `
  --build-dir $d\host-build --configure --jobs 8 --out $d\host-check-main.json --verbose   # 4 checks OK, ctest 2/2
python tools\ps4\p28\verify_p28.py host-check --repo-root $d\agent24-src `
  --build-dir $d\host-build-24 --configure --jobs 8 --out $d\host-check-24.json --verbose # 5 checks OK, ctest 3/3

python tools\ps4\p28\verify_p28.py elf-audit --elf $d\verify-out-gnm\drunken_goddess.elf `
  --profile p28 --out $d\elf-main-profile-p28.json   # expected FAIL: 3 missing p28 symbols
python tools\ps4\p28\verify_p28.py source-audit --repo-root C:\dgps4-a6\repo        # expected FAIL 8/13 (shell)
python tools\ps4\p28\verify_p28.py source-audit --repo-root $d\agent24-src          # expected FAIL 3/13
```

Observed outputs are recorded under `## Findings` (ELF sizes/SHA-256,
`DT_NEEDED`, check counts, ctest counts, `create-fself` artifacts).

Not verified / PENDING:

- PS4 console/hardware execution of the ELF/eboot (GNM init, shader load,
  VideoOut flips, audio, pad input, save/load, packed movies) — no PS4
  hardware in this VM; static ELF/OELF/eboot verification only.
- Final owner branch `agent-13/p28` host tests, `source-audit`,
  telemetry `state-audit` and `build-ps4-gnm --profile p28` — branch not
  pushed yet at time of writing.
- CI execution of the updated runtime workflow path — shared scripts not
  edited in this slice.

## Handoff / Next steps

- Owner/integrator agent-13: once `agent-13/p28` is pushed, run:
  `python tools/ps4/p28/verify_p28.py source-audit --repo-root <checkout>`,
  `python tools/ps4/p28/verify_p28.py host-check --repo-root <checkout>
  --build-dir <build> --configure --out p28-host.json`, and
  `python tools/ps4/p28/verify_p28.py build-ps4-gnm --repo-root <checkout>
  --profile p28 ... --out p28-gnm.json`. If a real host flow trace emits
  `STATE`/`STATE_SUMMARY` lines, save it and run `state-audit --log <log>`.
- `verify_p28.py source-audit` currently expects the owner entry to
  reference the real runtime/gameplay/story/UI subsystems and the 9 flow
  states; if the owner's API names differ, adjust the marker tuples at the
  top of `audit_source()` in `tools/ps4/p28/verify_p28.py` (new file,
  helper-owned) rather than weakening the checks.
- Apply the GNM-ON build-script/workflow changes from `## Findings` (owner
  or integrator), or tell agent-6 to land them on a helper branch; then
  package `.sb` shaders + movies into the PKG so the console runtime can
  initialize GNM. After packaging, verify on console and replace the
  hardware-PENDING notes with device-log evidence.
- `state-audit` can validate `STATE`/`STATE_SUMMARY` lines from any p28
  telemetry log; agent-24's `dg_ps4_state_telemetry_tests` already emits
  the expected 9-state format (`STATE seq=... coverage=n/9` +
  `STATE_SUMMARY transitions=.. coverage=9/9 missing=none ...`).
