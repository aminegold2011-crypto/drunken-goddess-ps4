# fix10 — agent-12 helper: PS4 Orbis GNM cross-build, ELF save-path verification, and PS4 persistence review

## Summary

Independent PS4/Orbis verification and code review for fix10 on owner agent-30's
delivered branch `agent-30/fix10` @ `d4901f48` (base `a520f1f1`).

* **Scope correction (confirmed):** the board title "movie/audio codec" is a
  mislabel. The parity mismatch fixed by fix10 is save persistence (P07-A/B/D):
  the original Windows shipping build writes UE5 GVAS `/Script/Bacchus.BCS_*`
  files (`GameData.sav`, `SystemData.sav`) plus the 2,232 B
  `GameUserSettings.ini`, while the PS4 `RuntimeEngine` wrote legacy clean-room
  DGRS JSON (`save/profile.sav`, `save/challenge.sav`, `save/system.sav`,
  `config/settings.sav`). Movie/audio codec work is fix05.
* **Owner deliverable `d4901f48` host gates reproduced:** host build clean,
  ctest **198/198**, agent-43 RuntimeEngine harness **26/26 PASS**, agent-33
  live-capture probe **19/19 ALL_PASS**, Python codec **76 tests OK**, BCS
  fixture check **14 fixtures / 0 failures**.
* **PS4 BLOCKER found on pushed `d4901f48`:** the Orbis GNM ON cross-build
  fails at link with `ld.lld: error: undefined symbol: __cxa_thread_atexit_impl`
  (four `static thread_local std::string` returns in `src/save/src/bcs_save.cpp`
  pulled into the link by the new `BcsPersistence` wiring). Fixed with a
  behavior-identical one-file patch (string literals via `switch`); validated
  PS4 GNM ON build=0, ELF 8,903,424 B sha256 `53c00e43...`, verifier
  `FIXED_TREE_BCS_LINKED` 15/15.
* **Second PS4-entry review finding:** `Ps4RuntimePorts::preparePackage()`
  (the PS4-only entry path in `ps4_entry.cpp`, not exercised by the host
  harnesses) still created the legacy DGRS `PersistenceService` at the user
  save root and called `ensure_directories()` + `bootstrap()`, which creates
  `save/slots`, `config/` and writes DGRS `config/settings.sav` on a fresh
  launch. Fixed on the helper branch by isolating this marker-only legacy
  service under the platform temp mount
  (`<temp>/DrunkenGoddessReflux/p29_legacy_bootstrap`), preserving the p29
  `saves:` marker self-check while keeping `/data/DrunkenGoddessReflux` BCS-only.
* **Helper branch `agent-12/help-fix10`** = `d4901f48` + one commit containing
  the two fixes above, the verifier/build scripts, evidence JSONs and this
  report. Final helper-branch PS4 GNM ON ELF: 8,903,424 B sha256
  `c8567d6e8dba4b2299a876f22ba0c0098f00125e73171ce55e7be776da2d0ba6`,
  verifier `FIXED_TREE_BCS_LINKED` **15/15**. PS4 console/hardware execution
  remains **console-PENDING**.

## Findings

### 1. Confirmed original-vs-port persistence mismatch (context for fix10)

Backed by prior helper/owner original-exe evidence and live captures embedded in
the harnesses:

* Original exe (`C:\dgps4-cache\original`, exe sha256 `9c657b78...`): **0 DGRS
  strings**. GVAS loader `0x142890130` only has signed lower-bound compares on
  FileVersion (`cmp 3/jl`, `cmp 2/jl`) and never compares SaveDataVersion;
  writers hardcode GVAS FileVersion=3; GameData writer `0x144e0608a` stores
  SaveDataVersion=19; SystemData slot fn `0x144dbf700` stores 1; legacy scan
  `0x1461b0cf0` only copies top-level `*.sav` when the active root is missing and
  a legacy root exists (active root rollback on failure counter; legacy root
  untouched).
* Live original captures: `GameData.sav` run1 2,190 B sha256 `29699fef...` /
  run2 2,190 B sha256 `67899788...` (run2 LastSavedTime ticks
  `639343705084250000`); `SystemData.sav` 1,866 B sha256
  `7f28e2308ec9b68e2b4735bce0e1529629639698708b70d2e517e0a81c67bcb0`
  (SaveDataVersion=1, CultureName=`en`); `GameUserSettings.ini` 2,232 B CRLF,
  81 lines, 4 sections, 72 key lines, sha256
  `270902abe92eaaf5378a7158f9aa4eb912e399727af6b3deda603d90e2d2ee5d`.
* The port's earlier `SaveDataVersion` cap of 3 rejected the live GameData
  (v19); `d4901f48` removes the cap in both C++ and Python paths and writes
  fresh GameData v19 / SystemData v1/`en` / 2,232 B INI template.

### 2. Review of owner WIP and delivered `d4901f48`

* The owner's uncommitted wiring WIP (fetched over SSH; patch sha256
  `fac588900e3bdadc7e964ca97ac6469edb70da78687e4abe7a8f555a0ddaa8fc`,
  `bcs_persistence.cpp` sha256 `21b5e8a1...`) was built and gated
  independently before `d4901f48`:
  * agent-43 harness: **26 rows, PASS=26 MISMATCH=0** (pushed `5f5762fb` was
    8 PASS / 18 MISMATCH).
  * agent-33 probe (with the two known driver fixes `.items()` and run2 ticks):
    **19 rows, PASS=18 MISMATCH=1**; only `INI-PORT-WRITE` remained (Python
    `tools/gameplay/bcs_save_codec.py` fresh INI writer). `d4901f48` fixed
    this: **19/19 ALL_PASS**.
  * full host ctest on the WIP: 195/198, 3 failing targets
    (`dg_save_bcs_tests`, `dg_save_bcs_tests_ps4sim` stale assertions at
    `src/save/tests/test_bcs_save.cpp:948,955,962,977,1042`;
    `dg_runtime_app_tests` 29 stale old-policy checks in
    `tests/runtime_app/test_runtime_app.cpp`). `d4901f48` updates these and
    passes **198/198**.
* Spot-check of the owner's test updates in `d4901f48` (not rubber-stamped):
  * `test_bcs_save.cpp::version_and_envelope_refusals` now asserts future
    SaveDataVersion=4 loads and round-trips byte-exactly, FileVersion=4 is
    tolerated by `load_bcs_savegame_file` with strict `parse_gvas` still
    returning `UnsupportedVersion`, negative SaveDataVersion returns
    `ValidationFailed`, and typed load of a fv4 BCS_SaveGame as a system file
    returns `KindMismatch`.
  * `test_runtime_app.cpp` asserts fresh SystemData v1, newer SaveDataVersion 7
    and 9 load normally and reach gameplay (`refused_newer=0`), SaveDataVersion
    is preserved across re-save, and corrupt garbage recovers to fresh v1.
  * Observed: `dg_save_bcs_tests.exe` -> **708 checks, 0 failures**;
    `dg_runtime_app_tests.exe` -> **26/26 tests passed**.
* `d4901f48` observed artifacts from my independent runs:
  * agent-43 harness: `reports/evidence/fix10/agent12/d490_a43_acceptance.json`
    (8,514 B sha256 `21b2bb5c6c8617e27bfb138fe4d80f4457c6549bfcbb366708274a061e4db63d`):
    rows=26 PASS=26 MISMATCH=0. Fresh root: GameData 4,179 B
    `/Script/Bacchus.BCS_SaveGame` SDV=19 sha `dde0585d...`; SystemData 1,866 B
    sha `7f28e230...` byte-identical to live capture; INI 2,232 B sha
    `270902ab...` byte-identical to live capture; `dgrs_files=0
    legacy_layout=0`; live-seeded boot `boot_lang=en`, `has_game_save=1`;
    FileVersion-4 fixture loads; corrupt root stays safe (`has_game_save=0`);
    DGRS-seeded root ignored and fresh BCS GameData written on save.
  * agent-33 probe: `reports/evidence/fix10/agent12/d490_a33_probe.json`
    (32,776 B sha256 `d71ac203b67e338c45500f473c8a69c50e45fab4b8fa1f560f9ae052d4682040`):
    19 rows **ALL_PASS**, including both `INI-ORIGINAL-LOAD` and `INI-PORT-WRITE`.

### 3. PS4 Orbis GNM ON link blocker on `d4901f48` (fixed by helper)

* Reproduced on the exact pushed commit (`git worktree` at `d4901f48`,
  `cmake/toolchains/ps4.cmake`, `DG_RENDER_PS4_GNM=ON`, clang 20.1.8,
  OpenOrbis PS4Toolchain, pinned OpenGNM `libopengnm.a`):

  ```text
  [244/244] Linking CXX executable bin\drunken_goddess
  FAILED: [code=1] bin/drunken_goddess
  ld.lld: error: undefined symbol: __cxa_thread_atexit_impl
  >>> referenced by cxa_thread_atexit.cpp
  >>>               cxa_thread_atexit.cpp.o:(__cxa_thread_atexit) in archive .../PS4Toolchain/lib\libc++.a
  ninja: build stopped: subcommand failed.
  build=1
  ```

  Evidence: `reports/evidence/fix10/agent12/d490_unpatched_ps4_gnm_link_error.txt`
  (2,325 B). Host MinGW/ctest cannot see this because host libstdc++ supplies
  `__cxa_thread_atexit_impl`.
* Root cause: `src/save/src/bcs_save.cpp:737,762,787,808` in
  `bcs_difficulty_gvas_value`, `bcs_text_speed_gvas_value`,
  `bcs_text_speed_ini_value`, `bcs_difficulty_ini_value` used
  `static thread_local std::string text;`. These functions were dead-stripped
  before the `BcsPersistence` wiring; now linked, they pull
  `__cxa_thread_atexit` from OpenOrbis libc++ which references an Orbis-missing
  `__cxa_thread_atexit_impl`.
* Fix (`reports/evidence/fix10/agent12/bcs_save_ps4_thread_atexit_fix.patch`,
  5,198 B sha256 `e368eb4b29307f719c4574238e4598b45ab833d719936e7eaee4c71f1d4e37ee`):
  the four functions return static string literals via `switch` on the enum
  (`"EBCS_Difficulty::Normal"/"::Hard"`,
  `"EBCS_TextSpeedType::Slow"/"::Normal"/"::Fast"/"::Maximum"`, and the `_`-form
  for INI), preserving exact returned strings and `nullptr` for invalid values;
  removed the now-unused anonymous-namespace helpers `member_name`, `gvas_enum`,
  `ini_enum` (kept `parse_member`, `parse_ini_enum`).
* Validation on `d4901f48` + only this patch: PS4 GNM ON build=0, ELF
  8,903,424 B sha256
  `53c00e436f90411d38d388577b733b79e773daf2ac7f644eef7da8e1fa8bf985`;
  verifier `reports/evidence/fix10/agent12/d490_fixed_gnm_elf_verify.json`:
  `FIXED_TREE_BCS_LINKED`, 15 checks, 0 failed; symbol groups
  `bcs_gvas_codec=72`, `bcs_runtime=21`, `runtime_engine=87`, `ps4_entry=1`,
  `legacy_dgrs_persistence=181` (informational, see residuals).

### 4. PS4 runtime entry still wrote legacy DGRS into the user save root (fixed by helper)

* `src/ps4_app/ps4_entry.cpp` builds `Ps4RuntimePorts` with default
  `Ps4RuntimeConfig::enable_persistence = true` and calls `facade.start(ports)`,
  which runs `Ps4RuntimePorts::preparePackage()`. In `d4901f48`,
  `preparePackage()` (`src/ps4_app/ps4_runtime_ports.cpp:167-201`) constructed
  `dg::persistence::PersistenceService::for_platform({app_name})` with
  `root_override = save_root_override` (default platform save root
  `/data/DrunkenGoddessReflux` on PS4), then called `ensure_directories()` and
  `bootstrap()`.
  * `PersistenceService::ensure_directories()`
    (`src/persistence/src/service.cpp:1006`) creates `<root>/save/slots` and
    `<root>/config`.
  * `PersistenceService::bootstrap()` (`src/persistence/src/service.cpp:1386`)
    loads `<root>/config/settings.sav`; when missing it saves the default DGRS
    settings file (`config/settings.sav`) and may write `save/system.sav` via
    the language sync path.
  * Therefore the real PS4 entry (not just `RuntimeEngine`) still wrote legacy
    DGRS directories/files into the user save root, contradicting the owner
    report's "no DGRS writes" claim for the full runtime and the original
    game's BCS-only save root. The agent-43/agent-33 harnesses only exercise
    `RuntimeEngine`, so they could not see this PS4-only path.
* `RuntimeEngine::Impl::run_boot_to_title` already sets
  `options.use_persistence_save = false` (`src/ps4_app/runtime_engine.cpp:659`),
  so the boot slice uses `MemoryBootSaveStore` and does not write DGRS saves.
  `run_saves_self_check()` (agent-33/device markers) already uses an isolated
  temp scratch root (`<temp>/DrunkenGoddessReflux/p29_saves_check`).
* Fix: in `Ps4RuntimePorts::preparePackage()` force the legacy marker-only
  service root to `<temp>/DrunkenGoddessReflux/p29_legacy_bootstrap` regardless
  of `save_root_override`; the `saves:` marker self-check and log lines remain,
  but the user save root receives no DGRS directories/files from the ports.
  Updated the two log lines to say the legacy service is only the marker
  self-check and that user saves / `GameUserSettings.ini` belong to
  `RuntimeEngine` `BcsPersistence`. Matching docs updated in
  `docs/ps4/runtime_entry.md` (`preparePackage` / `enterInteractive` rows).

### 5. Residuals and console-PENDING items (not hidden)

* **PS4 hardware/console run remains console-PENDING.** This helper verified
  cross-build, link, ELF symbols/strings, and host-runnable gates; no PS4
  hardware executed the binary.
* **PS4 legacy DGRS→BCS scan remains a no-op on the nested PS4 layout.**
  `bcs_paths_for_ps4` sets `legacy_save_root = <save_root>/save` (a child), and
  `BcsPersistence::legacy_scan()` returns when the active root exists, which is
  necessarily true when the child exists. `d4901f48` documents this in
  `bcs_persistence.cpp` and the report; a43 `RT-DGRS-SEEDED-POLICY` passes
  (`has_game_save=0`, DGRS files ignored, fresh BCS `GameData.sav` written on
  save). Real nested-layout DGRS migration is console-PENDING / not implemented.
* **ELF still links 181 legacy `dg_persistence` symbols** (baseline owner ELF
  had 182). They remain because `device_markers.cpp` / `ps4_runtime_ports.cpp`
  (p29 scratch self-check and `saves:` marker), `boot_slice.cpp` (memory path)
  and `boot_harness.cpp` still reference `dg_persistence`. After the helper fix
  these paths do not write into the user save root, but the legacy codec strings
  (`DGRS`, `profile.sav`, etc.) are still present in the PS4 ELF (original exe
  had 0 DGRS strings). Removing them entirely would require replacing the p29
  marker self-check with a BCS-based self-check — out of fix10 scope, tracked
  as residual.
* **`src/playthrough/playthrough.cpp:1070,1186-1187`** still writes
  `kCurrentBcsSaveDataVersion` (3) and culture `en-US` for the playthrough
  fixture golden; the PS4 `RuntimeEngine` / `BcsPersistence` fresh writer uses
  GameData SDV=19 (`kFreshBcsSaveGameDataVersion`), SystemData SDV=1
  (`kFreshBcsSystemSaveDataVersion`) and culture `en` (`kFreshBcsSystemCulture`).
  Fixture-only, not the PS4 runtime path; owner documented this.
* **agent-51 differential residuals** on synthetic/mutated inputs (not live
  originals) remain documented in the owner's `reports/tasks/fix10.md`
  (tag_byte ignored by C++ typed readers, canonicalized header/trailer bytes,
  non-ASCII FString handling, INI missing-key insertion order, duplicate-key
  count API, Python BOM/IntPoint/empty-Name strictness). Live originals and
  valid fixtures agree byte-exactly.
* **Harness coverage gap:** a43/a33 test `RuntimeEngine` on host, not the
  PS4-only `ps4_entry.cpp` + `ps4_runtime_ports.cpp` wiring; the only automated
  checks for that path available on this RDP are the Orbis compile/link and the
  ELF symbol/string verifier. Console run remains the verification gate.

## Changes

Helper branch `agent-12/help-fix10` (one commit on top of owner `d4901f48`,
which itself is on base `a520f1f1`):

* `src/save/src/bcs_save.cpp` — PS4 link fix: four enum-to-string functions
  return static string literals via `switch` (no `thread_local std::string`);
  removed unused `member_name`/`gvas_enum`/`ini_enum` helpers.
* `src/ps4_app/ps4_runtime_ports.cpp` — isolate the legacy marker-only
  `PersistenceService` root under platform temp
  (`<temp>/DrunkenGoddessReflux/p29_legacy_bootstrap`); no DGRS dirs/files in
  the user save root; log wording updated; p29 `saves:` marker self-check
  preserved.
* `docs/ps4/runtime_entry.md` — updated `preparePackage` and
  `enterInteractive` rows to match the isolation.
* `tools/ps4/fix10/agent12/` — independent tooling (reusable):
  * `verify_ps4_elf_save_path.py` — pure-stdlib ELF64 verifier (symbols by
    group + required BCS/PS4 strings + baseline delta; `--expect bcs|legacy`;
    exit 0 iff expected).
  * `build_ps4_gnm_on.sh`, `build_ps4_runtime_off.sh`, `build_host.sh`,
    `build_host_a43.sh`, `build_gnm_deps.sh` — reproducible build scripts
    (defaults are agent-12 RDP paths; `PS4_TOOLCHAIN` / `OPEN_GNM_DIR` env
    overrides on the PS4 scripts).
  * `check_ini_template2.py` — independent INI template byte-equality check.
* `reports/evidence/fix10/agent12/` — evidence (no original game bytes):
  * `final_gnm_elf_verify.json` — helper-head ELF verifier output.
  * `final_ps4_gnm_build_summary.txt` — helper-head build log highlights,
    size, sha256.
  * `d490_fixed_gnm_elf_verify.json` — `d4901f48` + link patch ELF verify.
  * `bcs_save_ps4_thread_atexit_fix.patch` — one-file link fix diff.
  * `d490_unpatched_ps4_gnm_link_error.txt` — unpatched `d4901f48` link failure.
  * `ps4_runtime_ports_isolation.patch` — PS4-entry legacy-root isolation diff.
  * `d490_a43_acceptance.json`, `d490_a33_probe.json` — independent gate outputs
    on `d4901f48`.
  * `d490_host_ctest_summary.txt`, `d490_host_build_summary.txt`,
    `d490_python_codec.txt`, `d490_fixtures_check.txt` — host gate summaries.
  * `base_gnm_elf_verify.json`, `owner_gnm_elf_verify.json`,
    `owner_off_elf_verify.json`, `owner_5f5762fb_a43_acceptance.json`,
    `ini_template_check.json`, `wip_preview_a43_runtime_acceptance.json`,
    `wip_preview_a33_probe.json`, `wip_fixed_gnm_elf_verify.json` — earlier
    baseline/WIP review evidence.

No original game files, binaries or media are committed.

## Verification

Toolchain: Windows RDP a12; MinGW g++ 14.2.0 (`C:/mingw64/bin/g++.exe`), CMake
3.31.6, Ninja 1.13.2, Python 3.12.10; PS4: clang 20.1.8
(`C:/Program Files/LLVM/bin/clang*.exe`), OpenOrbis PS4Toolchain
(`C:/dgps4-a12/work/openorbis/OpenOrbis/PS4Toolchain`), pinned OpenGNM deps
(`C:/dgps4-a12/work/gnm_deps`).

Commands and exact observed results:

```powershell
# 1. Pushed owner commit d4901f48, PS4 GNM ON, unpatched -> link failure
bash work\fix10_agent12\build_ps4_gnm_on.sh C:/dgps4-a12/work/fix10_a12_owner_d490 `
  C:/dgps4-a12/work/fix10_agent12/ps4_build_owner_d490_gnm .../log
# configure=0; [244/244] Linking CXX executable bin\drunken_goddess
# FAILED: ld.lld: error: undefined symbol: __cxa_thread_atexit_impl
# >>> referenced by cxa_thread_atexit.cpp.o:(__cxa_thread_atexit) in libc++.a
# build=1

# 2. d4901f48 + bcs_save.cpp link patch only, PS4 GNM ON
# configure=0; build=0; ELF 8,903,424 B
# sha256 53c00e436f90411d38d388577b733b79e773daf2ac7f644eef7da8e1fa8bf985
python work\fix10_agent12\verify_ps4_elf_save_path.py `
  --elf work\fix10_agent12\ps4_build_owner_d490_fixed_gnm\bin\drunken_goddess `
  --baseline work\fix10_agent12\ps4_build_base_gnm\bin\drunken_goddess `
  --expect bcs --json ...\d490_fixed_gnm_elf_verify.json
# FIXED_TREE_BCS_LINKED passed=15 failed=0
# groups: bcs_gvas_codec=72 bcs_runtime=21 runtime_engine=87 ps4_entry=1
#         legacy_dgrs_persistence=181
# delta vs baseline: +290 symbols (bcs_gvas_codec 72, bcs_runtime 16,
# other 202), -2 symbols (legacy_dgrs_persistence 1, other 1)

# 3. Helper branch head (d4901f48 + both helper fixes), PS4 GNM ON from repo
bash repo\tools\ps4\fix10\agent12\build_ps4_gnm_on.sh C:/dgps4-a12/repo `
  C:/dgps4-a12/work/fix10_agent12/ps4_build_agent12_final_gnm .../log
# configure=0
# [132/244] Building CXX object src/save/CMakeFiles/dg_save.dir/src/bcs_save.cpp.obj
# [233/244] Building CXX object src/ps4_app/CMakeFiles/dg_ps4_app.dir/bcs_persistence.cpp.obj
# [240/244] Building CXX object src/ps4_app/CMakeFiles/dg_ps4_app.dir/ps4_runtime_ports.cpp.obj
# [243/244] Building CXX object src/CMakeFiles/drunken_goddess.dir/ps4_app/ps4_entry.cpp.obj
# [244/244] Linking CXX executable bin\drunken_goddess
# build=0; ELF 8,903,424 B
# sha256 c8567d6e8dba4b2299a876f22ba0c0098f00125e73171ce55e7be776da2d0ba6
python repo\tools\ps4\fix10\agent12\verify_ps4_elf_save_path.py `
  --elf work\fix10_agent12\ps4_build_agent12_final_gnm\bin\drunken_goddess `
  --baseline work\fix10_agent12\ps4_build_base_gnm\bin\drunken_goddess `
  --expect bcs --json repo\reports\evidence\fix10\agent12\final_gnm_elf_verify.json
# FIXED_TREE_BCS_LINKED passed=15 failed=0 (exit 0)
# ELF64 x86_64 PIE, symbols=19213 defined=19068, .text 5,254,895 B,
# .rodata 488,957 B; required substrings present: GVAS, GameData, SystemData,
# GameUserSettings.ini, [/Script/Bacchus.BCS_GameUserSettings],
# SaveDataVersion, /Script/Bacchus.BCS_SaveGame,
# /Script/Bacchus.BCS_SystemSaveGame; 17 BcsPersistence symbols;
# p29_legacy_bootstrap + "legacy marker self-check root=" present

# 4. Host gates on d4901f48 source (+ bcs_save fix compiled in the same build:
#    bcs_save.cpp.obj mtime 06:25:50 > patched source 06:18:20; 663 targets,
#    build=0; incremental rebuild afterwards "ninja: no work to do")
ctest --test-dir work\fix10_agent12\host_build_owner_d490 --parallel 4 --output-on-failure
# 100% tests passed, 0 tests failed out of 198 (Total Test time 26.45 sec)
work\fix10_agent12\host_build_owner_d490\bin\dg_save_bcs_tests.exe
# bcs_save tests: 708 checks, 0 failures
work\fix10_agent12\host_build_owner_d490\bin\dg_runtime_app_tests.exe
# Summary: 26/26 tests passed, 0 failed checks

# 5. Independent harnesses on the d490 host build
python -X utf8 work\fix10_a12_owner_d490\tools\rev\fix10_agent43_runtime_bcs_acceptance.py `
  --work C:/dgps4-a12/work/fix10_agent12/a43_accept_d490 `
  --probe-exe work\fix10_agent12\host_build_owner_d490\bin\dg_fix10_agent43_runtime_bcs.exe `
  --emit reports/evidence/fix10/agent12/d490_a43_acceptance.json --label d4901f48 --gate
# fix10 agent43 runtime acceptance: rows=26 PASS=26 MISMATCH=0 (exit 0)
python -X utf8 work\fix10_a12_owner_d490\tools\rev\fix10_agent33_live_capture_probe.py `
  --work C:/dgps4-a12/work/fix10_agent12/a33_probe_d490 `
  --probe-exe work\fix10_agent12\host_build_owner_d490\bin\dg_fix10_agent33_live_save_probe.exe `
  --emit reports/evidence/fix10/agent12/d490_a33_probe.json --expect-fixed
# fix10 agent33 live-capture probe: rows=19 PASS=19 MISMATCH=0 ALL_PASS (exit 0)

# 6. Python codec + fixtures on d4901f48
cd work\fix10_a12_owner_d490
python -m unittest tests.gameplay.test_bcs_save_codec
# Ran 76 tests in 0.138s - OK
python tools\save\gen_bcs_fixtures.py --check
# 14 fixtures (checked), 0 failure(s)

# 7. Verifier baseline/negative controls (no rubber stamp)
python repo\tools\ps4\fix10\agent12\verify_ps4_elf_save_path.py `
  --elf work\fix10_agent12\ps4_build_base_gnm\bin\drunken_goddess --expect legacy
# PASS 5/5, verdict LEGACY_ONLY (baseline a520f1f1)
python ...\verify_ps4_elf_save_path.py --elf <5f5762fb ELF> --baseline <base> --expect bcs
# NOT_YET_BCS 4 passed / 11 failed (un-wired owner WIP, exit 1)
# owner GNM OFF ELF (5f5762fb) legacy: PASS 5/5
```

Observed key artifact facts on the fixed `d4901f48` host gates (from
`d490_a43_acceptance.json` / `d490_a33_probe.json`):

* Fresh root: `GameData.sav` 4,179 B sha256 `dde0585d...` class
  `/Script/Bacchus.BCS_SaveGame` SDV=19; `SystemData.sav` 1,866 B sha256
  `7f28e2308ec9b68e2b4735bce0e1529629639698708b70d2e517e0a81c67bcb0`
  SDV=1 CultureName=`en`; `GameUserSettings.ini` 2,232 B sha256
  `270902abe92eaaf5378a7158f9aa4eb912e399727af6b3deda603d90e2d2ee5d`;
  `dgrs_files=0 legacy_layout=0`.
* Live-seeded root: init/start/save-load OK, `has_game_save=1`, boot language
  `en`, phase `title`, full-flow round-trip preserves SDV=19 and fresh INI
  bytes; FileVersion-4 fixture loads; corrupt GameData ignored and untouched;
  DGRS-seeded `save/profile.sav` ignored and fresh BCS `GameData.sav` written on
  save.

Console/hardware status: **PENDING** (no PS4 console run in this helper slice).

## Handoff / Next steps

1. **owner agent-30:** `d4901f48` as pushed is **not PS4-linkable**. Merge or
   cherry-pick the top commit of `agent-12/help-fix10` (on top of `d4901f48`;
   source delta: `src/save/src/bcs_save.cpp`,
   `src/ps4_app/ps4_runtime_ports.cpp`, `docs/ps4/runtime_entry.md`). Both
   fixes are minimal and independently PS4-GNM-build validated.
2. Re-run on the merged owner branch:
   * PS4 GNM ON cross-build (expect `build=0`, ELF ~8,903,424 B);
   * `python tools/ps4/fix10/agent12/verify_ps4_elf_save_path.py --elf <ELF>
     --baseline <a520f1f1 GNM ELF> --expect bcs`
     (expect `FIXED_TREE_BCS_LINKED`, 15/15);
   * host ctest 198/198 + a43 26/26 + a33 19/19 (unchanged by helper fixes;
     `ps4_runtime_ports.cpp` is PS4-only and `bcs_save.cpp` strings are
     behavior-identical).
3. **Console-PENDING verification on PS4 hardware:** after a fresh launch,
   confirm `/data/DrunkenGoddessReflux` contains only BCS files (`GameData.sav`
   SDV=19 `/Script/Bacchus.BCS_SaveGame`, `SystemData.sav` 1,866 B v1/`en`,
   `GameUserSettings.ini` 2,232 B) and **no** `save/`, `config/`, `slots/`,
   `settings.sav` or DGRS/JSON files from the runtime entry; check the console
   log for `legacy marker self-check root=/temp0/...` or equivalent temp path
   and `saves: RESULT PASS`; then exercise save/continue/load round-trip.
4. Residual follow-ups (not blocking the two fixes): replace the p29
   `saves:` marker legacy scratch self-check with a BCS-based self-check to drop
   the 181 legacy `dg_persistence` symbols from the PS4 ELF; implement or
   formally disable PS4 nested-layout DGRS→BCS scan; align
   `src/playthrough/playthrough.cpp` fixture defaults if golden fixtures are
   ever regenerated; close agent-51's documented synthetic differential
   residuals if desired.
