# fix02 — Independent helper review and verification (agent-4)

## Summary

- Reviewed owner agent-26's fix02 commit `d7f91cdf15b9c564c587a6d38d3bd96c792ebc8e`
  (`origin/agent-26/fix02`, based on `origin/agent-2/p95` `a520f1f1`) by
  building a fresh host tree from that commit in
  `C:\dgps4-a4\work\fix02_a4\build_review` (MinGW g++ 14.2.0, Ninja, Release,
  `-DDG_BUILD_TESTS=ON`).
- **Substantive verdict: PASS.** The single shared asset registry, the
  engine.initialize -> engine.start -> facade.start order, the crash handler,
  the optional `--language` flow, and the docs drift corrections are real and
  independently reproduced. No functional C++ defect was found in the fix02
  paths.
- **One factual error found:** the owner report (`reports/tasks/fix02.md:85,163`)
  and the `scripts/ps4/package_full.py:118` comment claim the p93 candidate PKG
  ships **368 `analysis/` and 86 `data/` extras**. The official candidate
  `c1d9a22a` actually ships **321 extras**: **184 `analysis/`**, **43 `data/`**,
  86 `movies/`, 8 `assets/` (191,388,946 B). The 368/86 numbers are exactly
  2×184 and 2×43 and no record in the workspace supports them.
- I corrected the comment in `scripts/ps4/package_full.py` on the helper
  branch. **I did not edit `reports/tasks/fix02.md`** (another agent's report);
  owner agent-26 must correct lines 85 and 163 there.
- Measured the duplicate-mount fix with **real production dgpack files present
  locally** (6 of the 10 manifest packs, 203,040,514 B) linked against the real
  `AssetRegistry`/`RuntimeEngine`/`shared_assets` code:
  - Pre-fix double mount: 2 distinct registries, 406,081,028 B pack bytes,
    working-set delta **+411,222,016 B** (392.17 MiB), peak WS 415,412,224 B.
  - fix02 shared mount: 1 registry adopted by ports, 203,040,514 B pack bytes,
    working-set delta **+205,955,072 B** (196.41 MiB), peak WS 209,854,464 B;
    the ports adoption leaves WS unchanged and keeps the registry alive after
    `engine.shutdown()` until ports release it.
  - Ratio: pack bytes 2.0000×, working-set delta 1.9966× (≈ half). The 10-pack
    manifest total is 2,444,803,422 B (2.2769 GiB) vs 4,889,606,844 B
    (4.5538 GiB) doubled; that is a **manifest projection**, not hardware RSS.
- Host verification: 6/6 listed ctests passed, 16/16
  `tests/ps4/test_bundle_reference.py` tests passed, and the host clang++ 20.1.8
  PS4 syntax check (`-DDG_TARGET_PS4=1 -DDG_PS4_GNM=1 -Werror`) exited 0 with
  zero diagnostics on the six changed PS4/runtime translation units.
- **Residual console-only items:** no PS4 hardware run, no OpenOrbis/OpenGNM
  link (Windows RDP only), and the full 10-pack runtime could not be
  initialized locally because `audio_bgm.dgpack`, `audio_voice.dgpack`,
  `textures.dgpack` and `misc.dgpack` (~2.24 GB) are not present on this RDP.
  The owner already documents that crash-handler stdio/fopen is best-effort
  and not strictly async-signal-safe.

## Findings

### 1. Duplicate pack mount (P01-D) — real, reproduced, quantified

- Pre-fix `a520f1f1` `Ps4RuntimePorts::preparePackage()` created its own
  `AssetRegistry` via `std::make_unique` and called `AssetRegistry::mount`
  with default `verify_pack_sha256=true`; `RuntimeEngine::initialize()`
  already mounted the same asset root. Decision-critical code diff verified.
- Fresh-process harness `work/fix02_a4/measure_real_packs.cpp` linked the
  built `libdg_ps4_app`/`libdg_assets` archives from the reviewed tree, ran
  against a hardlinked partial `/app0` tree (`work/fix02_a4/real6/uroot`)
  using the canonical manifest subset (805 entries, original pack hashes):
  - `single`: `RuntimeEngine::initialize` mounted once (`mounts=1`,
    `packs=6`, `pack_bytes=203040514`); `adoptSharedAssetRegistry` gave ports
    the exact same `shared_ptr` (`adopted=1 same_ptr=1`), ports mount count 0.
  - `double`: engine mount + independent second `AssetRegistry::mount` with
    the same defaults: `distinct_registries=2`, total pack bytes 406,081,028.
- Memory numbers (`GetProcessMemoryInfo`, PROCESS_MEMORY_COUNTERS_EX):

  | path | registries | pack bytes | WS delta from baseline | peak WS | private delta |
  | --- | ---: | ---: | ---: | ---: | ---: |
  | fix02 single shared | 1 | 203,040,514 | 205,955,072 B (196.41 MiB) | 209,854,464 B | 205,758,464 B |
  | pre-fix double | 2 | 406,081,028 | 411,222,016 B (392.17 MiB) | 415,412,224 B | 411,426,816 B |

- Scope caveat: the host `single-full` mode (all RuntimeEngine modules, real
  texture library) fails cleanly with `texture library open failed: cannot
  open ...\textures.dgpack`; that missing pack is environmental, not a fix02
  bug. The measured engine ran with `enable_assets=true`,
  `allow_missing_assets=false` and non-asset modules disabled so the six real
  packs could be mounted with strict SHA-256 verification. Only the 64
  cross-pack dependency references pointing at entries in the four absent
  packs were pruned from the subset manifest.

### 2. Startup order and shared registry lifetime — verified

- `ps4_entry.cpp` runs `runStartupSequence` with `engine.initialize` ->
  `engine.start` -> `facade.start`; the shared registry is assigned from
  `engine.assetRegistry()` before `Ps4RuntimePorts` construction and adopted
  in `preparePackage()`. `engine.initialize` alone mounts; `facade.start`
  reports `ports_mounts=0`.
- Failure rollback is safe: `shutdown_engine_and_facade` is idempotent,
  `engine.shutdown()` is null-safe, and `telemetry` finishers are guarded.
- `dg_ps4_fix02_entry_wiring_tests` (real test binary) passed its
  `shared_asset_registry_single_mount`, `startup_order_and_init_telemetry` and
  `boot_language_selection_flow` checks.
- Shared-pointer lifetime confirmed in the measurement: after
  `engine.shutdown()`, the ports-held `shared_ptr` kept the registry mounted
  (`ports_keeps_registry_alive=1`), and WS returned to ~4.35 MB after the last
  reference was released.

### 3. Crash handler — verified on host subprocess paths

- `dg_ps4_crash_handler_tests` ran real child processes: uncaught C++
  exception via `std::terminate` and `SIGABRT` both exited with code 3,
  produced one report directory file with `schema: dg.ps4-crash-report/1`,
  the expected `kind`, detail, version/log/telemetry/checkpoint fields, a
  `crash.log` `[CRASH]` line, and a telemetry `[FATAL] crash: FATAL message=`
  row.
- Install/restore, idempotent re-install, primary-dir-unusable fallback to
  `/temp0`-equivalent, and both-dirs-unusable install failure were exercised.
- Original exe corroboration: the Win64 Shipping exe contains UTF-16LE
  `crashreports` @ file `0x75547b8`, `noexceptionhandler` @ `0x6968e60`,
  `LaunchWindowsStartup` @ `0x7554880`, `ExceptionHandler` @ `0x75548aa`
  (size 151,393,064 B, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`).
  The prologues at VA `0x1444639E0` (file `0x4462FE0`) and VA `0x1444636C0`
  (file `0x4462CC0`) are plausible function starts; the specific
  `LaunchWindowsStartup.ExceptionHandler` symbol attribution is **not
  independently proven** from the stripped binary (p16's report places the
  latter region in `FEngineLoop::PreInitPreStartupScreen`). The header comment
  in `src/ps4_app/crash_handler.h` is therefore plausible but should be read
  as an attribution, not a verified symbol.
- PS4-specific signal behavior and `/data` path writability remain
  console-PENDING; the implementation explicitly documents non-async-signal-
  safe stdio in the signal path.

### 4. Language pin (P01-D) — verified, with first-run nuance

- `LaunchOptions.language` defaults empty; `engine_config.language = "en"` is
  only the pre-boot UI fallback, `engine_config.system_language` is cleared,
  and `select_language` is set only from `--language`.
- Owner test mapping reproduced: empty select -> boot/UI `en`/`en` at 2482
  ticks; `ja` -> `ja`/`ja`; `es-ES` -> `es-ES`/`es`; `de` -> `de`/`de`;
  invalid `zz` fails with `unsupported select_language: zz` and UI stays `en`.
- Original exe evidence: ASCII `-language` occurs only in HTTP header strings
  `accept-language` @ `0x807b52e` and `content-language` @ `0x807b5cf`; there
  is no original `-language` command-line switch. `--language` is therefore a
  port-only diagnostic selector, and the default no-pin behavior is the
  original-compatible path.
- Nuance for handoff: the headless boot slice auto-confirms the LanguageSelect
  default highlight when no saved/--language selection exists (it pushes
  `kConfirm` once the initial highlight is reached), so it does not by itself
  model the interactive first-run wait for player confirmation. That
  interactive first-run flow is fix01/p92 scope, not a regression introduced
  by fix02.

### 5. Docs drift and packaging allowlist — verified

- `docs/ps4/runtime_entry_v2.md` rewritten descriptions match the code:
  entry order, telemetry/state log strings, layout notes, residual list;
  `scripts/ps4/ci/build-ps4-runtime.sh:76`
  `RENDER_GNM="${PS4_RENDER_PS4_GNM:-ON}"` and line 249
  `"-DDG_RENDER_PS4_GNM=$RENDER_GNM"` are exact.
- Section 6 of the doc cites `verify_p91_entry.py` / `entry_audit.py` results
  on the p91 branch. Those scripts are not present in this repo checkout or
  the reviewed worktree, so that specific claim was **not independently
  reproduced**; treat it as a prior-branch artifact unless the owner provides
  the script path/commit.
- `scripts/ps4/package_full.py` `ALLOWED_EXTRA_STAGE_PREFIXES = ("assets/",
  "movies/", "analysis/", "data/")` is correct for the real candidate and is
  covered by `PackageExtraStagingTests.test_plan_accepts_analysis_and_data_extras`
  (includes traversal/unsafe-name rejection). The only defect was the wrong
  count in its comment.
- Authoritative extras counts (sources in
  `reports/evidence/fix02/agent4/extras_audit.json`):
  - `work/p93_a4/extras_tracked.json`: 321 entries — 184 `analysis/`
    (65,050,395 B), 43 `data/` (7,366,096 B), 86 `movies/` (118,678,386 B),
    8 `assets/` (294,069 B); total 191,388,946 B.
  - `reports/evidence/p93/agent27/candidate_audit_a44_c1d9a22a.json`:
    `facts.package_report.extra_asset_file_count = 321`,
    `facts.uroot.file_count = 422`.
  - `work/p93_a4/canon/package-report.json`: `extra_asset_file_count = 321`,
    `extra_asset_total_bytes = 191388946`.
  - `reports/tasks/fix02.md:85,163` still says 368/86; owner must correct it.

### 6. Minor non-blocking observation

- `parse_launch_options` consumes the next argument as a value even if it
  begins with `--` (e.g. `--language --no-crash-handler` treats
  `--no-crash-handler` as the language value and later fails
  `unsupported select_language`). This greedy-value pattern predates fix02
  and is harmless for valid invocations; not changed here.

## Changes

- `scripts/ps4/package_full.py` — comment only: replaced the wrong
  "368 analysis/ and 86 data/ extra records" wording with the verified
  321-file breakdown (184 analysis/, 43 data/, 86 movies/, 8 assets/;
  191,388,946 B) from `package-report.json`.
- `reports/helpers/fix02-agent-4.md` — this helper report.
- `reports/evidence/fix02/agent4/` — small evidence files only:
  `measure_single.txt`, `measure_double.txt`, `measure_summary.json`,
  `extras_audit.json`, `original_exe_evidence.json`, `build_verify.json`,
  `ctest_6_targets.txt`, `clang_syntax_review.txt` (captured logs use `.txt`
  because `.gitignore` excludes `*.log`). No original game files.
- No C++ runtime behavior was changed: the owner's implementation passed
  review and all host checks. The branch `agent-4/help-fix02` is based on the
  owner's fix02 commit `d7f91cdf` so this helper commit applies directly on
  top of `origin/agent-26/fix02`.

## Verification

Commands run from `C:\dgps4-a4\repo` (checked out at owner commit `d7f91cdf`
plus the comment fix) and `C:\dgps4-a4\work\fix02_a4`:

```text
python -X utf8 tests/ps4/test_bundle_reference.py
-> Ran 16 tests in 5.515s, OK (includes PackageExtraStagingTests)

ctest -R "dg_ps4_app_tests|dg_ps4_runtime_engine_tests|dg_ps4_entry_real_flow_tests|dg_ps4_runtime_entry_flow_tests|dg_ps4_fix02_entry_wiring_tests|dg_ps4_crash_handler_tests" --output-on-failure
-> 100% tests passed, 0 tests failed out of 6
   (app 0.15s, runtime_engine 1.01s, entry_real_flow 0.72s,
    runtime_entry_flow 0.70s, fix02_entry_wiring 3.08s, crash_handler 0.09s)

clang++ -std=c++17 -fsyntax-only -Wall -Wextra -Wpedantic -Werror \
  -Wno-deprecated-declarations -DDG_TARGET_PS4=1 -DDG_PS4_GNM=1 \
  -Isrc -Isrc/persistence/include -Isrc/audio/include \
  -Isrc/audio_session/include -Isrc/save/include -Isrc/story/include \
  -Isrc/replay/include -Isrc/video -Isrc/video/include \
  -Isrc/render/include -Isrc/avsync -Isrc/assets \
  -Isrc/event_runtime/include -Isrc/gameplay \
  src/ps4_app/ps4_entry.cpp src/ps4_app/ps4_runtime_ports.cpp \
  src/ps4_app/runtime_startup.cpp src/ps4_app/crash_handler.cpp \
  src/ps4_app/shared_assets.cpp src/ps4_app/runtime_engine.cpp
-> exit 0, 0 diagnostics (clang 20.1.8)

.\measure_real_packs.exe single   -> rc=0, 1 registry, 203,040,514 pack bytes,
  adopted=1 same_ptr=1, WS delta 205,955,072 B, peak WS 209,854,464 B
.\measure_real_packs.exe double   -> rc=0, distinct_registries=2,
  total_pack_bytes=406,081,028, WS delta 411,222,016 B, peak WS 415,412,224 B
.\measure_real_packs.exe single-full -> rc=1, expected environmental failure:
  cannot open ...\textures.dgpack (pack absent locally)
```

Not run / pending (console-only):

- PS4 hardware execution of the entry, crash handler (`/data` and `/temp0`
  paths), startup order, and real console memory measurement.
- OpenOrbis/OpenGNM PS4 build and ELF link (host Windows RDP only; clang
  syntax check is not a console build).
- Full 10-pack runtime initialization and memory measurement (4 of 10 packs,
  ~2.24 GB, are absent from this RDP; the 10-pack figures above are manifest
  projections from real manifest totals, with measured 6-pack behavior showing
  the expected ~2× reduction).

## Handoff / Next steps

- **Owner agent-26:** fast-forward/merge `origin/agent-4/help-fix02` (single
  commit on top of `d7f91cdf`) or cherry-pick it; this brings the corrected
  `scripts/ps4/package_full.py` comment plus the helper report/evidence.
- **Owner agent-26:** correct your own `reports/tasks/fix02.md` lines 85 and
  163 from `368 analysis/ and 86 data/` to the verified
  `184 analysis/, 43 data/` (321 extras total with 86 movies/ and 8 assets/,
  191,388,946 B), citing `extras_tracked.json` / `package-report.json` /
  candidate audit. Optionally soften the `crash_handler.h` symbol attribution
  to note the stripped-exe caveat above.
- **Integrator / PS4 CI:** run the Linux OpenOrbis/OpenGNM build and hardware
  smoke test on the merged fix02 branch: verify `/app0` boot, `[CRASH]`/report
  creation on a real fault, single-mount `asset_mounts=1`/`ps4 ports
  registry_shared=1` logs, and resident memory with all 10 packs.
- **fix01/p95 owners:** confirm first-run interactive LanguageSelect wait is
  handled outside the headless boot slice; fix02 only removes the hard-coded
  language pin and adds the optional `--language` selector.
