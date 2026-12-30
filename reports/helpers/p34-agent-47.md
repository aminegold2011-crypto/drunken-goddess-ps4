# p34 helper (agent-47) - host per-tick heap-allocation churn elimination in the runtime trace path

- Task: `p34` (owner `agent-5`, PS4 performance and memory tuning). Slice announced in `#p34` at
  `2026-12-30T14:35:55Z`.
- Branch: `agent-47/help-p34`, based on the owner branch `agent-5/p34` at `238474f`
  (which already contains `20aea92` p81, the owner's optimization commits and the main merge).
  The helper commit on top contains only the slice below.
- Evidence labels used below:
  - **CONFIRMED** - read directly from a committed repo artifact, source file, or observed test output.
  - **MEASURED-HOST** - observed on this Windows VM with the host build (`dg_runtime`,
    `dg_perf_alloc_probe`); not PS4 console data.
  - **DERIVED** - arithmetic recomputed from observed measured counters.
  - **PENDING-HARDWARE** - requires a PS4 console run; no console is attached to the fleet here.

## Summary

Eliminated steady-state per-tick C++ heap allocation churn on the deterministic runtime session
trace/UI text-layout path, and delivered a reusable host allocation profiler with before/after
evidence and parity tests:

1. `TextRenderer` (`src/ui/text_renderer.{h,cpp}`) now keeps persistent layout scratch vectors
   (`LayoutScratch`) across `measure()`/`draw()` calls instead of allocating a `Cluster`/`Line`
   graph of `std::vector`s on every call. This was the bulk of the churn (~95 allocs/tick).
2. `StateMachine::append_stack_names(std::string&)` (`src/core/state_machine.{h,cpp}`) appends the
   stack names directly; `runtime_app.cpp` reuses one buffer per session instead of building a
   temporary `std::vector<std::string>` via `stack_names()` and a temporary `std::string` via
   `join_names()` on every tick (~1 alloc/tick). Trace text is identical.
3. `src/perf/p34_alloc_probe_main.cpp` (513 lines) - host-only probe that replaces global
   `operator new`/`delete` with counting versions and runs the untouched
   `dg::app::run_runtime_app()` in-process, emitting JSON (`dg.perf.p34_alloc_probe/1`):
   alloc/free counts and bytes, live/peak live bytes, RSS, elapsed time, and a top-N call-site
   table (RVA + count + bytes). Built by the new `dg_perf_alloc_probe` CMake target (host only,
   not in the PS4 build path).
4. `tools/ps4/perf/p34_alloc_profile.py` (1047 lines, stdlib only, schema
   `dg.perf.p34_alloc_profile/1`) - orchestrator that runs the probe sweep on base/new binaries,
   computes marginal cost per tick between tick counts, compares deterministic
   trace/golden/framebuffer/stdout SHA-256 outputs of base vs new `dg_runtime`, checks 8 invariants
   and renders committed JSON + Markdown evidence.
5. Measured result (**MEASURED-HOST**, **DERIVED**; 640x360, ticks 60/120/240/480, 2 repeats,
   no input script, both `null` and `software` backends): base **96.000 allocs/tick and
   17,468.0 bytes/tick** on both backends; new **0.000 allocs/tick and 0.0 bytes/tick** on both
   backends (100 % reduction). At 480 ticks total allocations fall from 331,925 to 285,490 (`null`,
   -46,435 / -13.99 %) and from 331,929 to 285,494 (`software`, -46,435 / -13.99 %); allocated bytes
   fall from 54,767,350 to 46,184,524 (`null`, -8,582,826 / -15.67 %) and from 57,659,247 to
   49,076,421 (`software`, -8,582,826 / -14.88 %). Peak live bytes are unchanged at 10,138,792 B
   and live bytes at exit are 0 everywhere.
6. Output parity is byte-identical: 8/8 base-vs-new cases (4 tick counts x 2 backends) match on
   trace, golden, stdout and (software) framebuffer SHA-256; plus separate scripted-input parity
   at 480 ticks for both backends and 1280x720 software parity. All 8 profiler checks pass.
7. Tests: full host `ctest` **143/143 passed** in `build-p34-47` (including new C++ regression
   tests), new Python `tests/ps4/test_p34_alloc_profile.py` **13/13 passed**. PS4 console
   allocator/memory/frame-timing behavior remains **PENDING-HARDWARE**.

## Findings

### Cause of the per-tick churn (CONFIRMED source + MEASURED-HOST deltas)

- The runtime session trace line ran `join_names(sm.stack_names())` every tick:
  `stack_names()` built a `std::vector<std::string>` (one string copy per state plus vector
  buffer) and `join_names()` built a temporary joined `std::string`. That is 2 allocations per
  tick with a single-state stack plus string-buffer growth. `sm.top_name()` was already
  allocation-free.
- `TextRenderer::draw()`/`measure()` rebuilt the whole layout from scratch per call using
  `std::vector<Cluster>` where each `Cluster` owns a `std::vector<Atom>`, plus
  `std::vector<Line>` where each `Line` owns `std::vector<PositionedGlyph>`, plus codepoint and
  split vectors. Per-tick UI text (boot/notice/title/menu text drawn by the software backend)
  therefore allocated and freed on the order of 90+ heap blocks each tick.
- Measured base marginal cost was constant **96.0 allocs/tick / 17,468 B/tick** in every
  interval (60->120, 120->240, 240->480) on both backends, confirming a per-tick (not startup)
  leak of allocation churn. New binaries stay flat from 60 ticks onward (**0.0 allocs/tick**).
- Startup still performs one-time allocations before steady state: partial sweeps show new
  `null` at 10/20/40 ticks = 285,368 / 285,395 / 285,455 allocations, settling at 285,490 by
  60 ticks. These are boot/asset/setup allocations, not per-tick churn, and are outside this
  slice. They are why the committed sweep starts at 60 ticks for marginal-cost intervals.
- `TextRenderer` scratch is per-renderer-instance and capacity-retaining; it changes neither
  glyph metrics nor emitted quads, only storage ownership. Layout control flow (including
  per-paragraph resets) is unchanged; `LayoutScratch` vectors are cleared, capacities kept.
- **Measurement caveat (CONFIRMED):** the probe's top-12 call-site table at 480 ticks is
  dominated by one-time setup/boot sites (57,514 / 38,691 / 26,261 allocations at the top three
  RVAs in both base and new). The per-tick hot sites are not individually visible in that top-12
  table; the churn reduction is established by the deterministic tick-sweep deltas rather than
  by symbolising those top sites. The RVAs shift slightly between build trees because of code
  layout and are not symbolised in committed evidence.
- **Noise (MEASURED-HOST):** `alloc_count`/`alloc_bytes` are identical across repeats and
  variants' build dirs; `elapsed_us` and `rss_peak_bytes` vary run-to-run and are reported only
  as medians for context, not as a frame-time claim.
- Baseline binary was rebuilt fresh from a detached worktree at owner tip `238474f`
  (`work-p34-base` / `build-p34-47-base`) with only the probe source + `dg_perf_alloc_probe`
  target added (baseline-only, not committed); `p34-47-out/basebin/dg_runtime.exe` is therefore
  the unmodified owner runtime. Fresh base vs new binaries were both built with MinGW
  g++ 14.2.0, CMake 3.31.6, Ninja, Release + `DG_BUILD_TESTS=ON`.

## Changes

All paths under `repo/`:

- `src/ui/text_renderer.h` (+8): forward-declared `LayoutScratch`, `std::unique_ptr<LayoutScratch>`
  member and `ensure_scratch()` helper.
- `src/ui/text_renderer.cpp` (~+225/-145 net rewrite of layout internals): moved `Atom`,
  `ClusterSpan`, `PositionedGlyph`, `LineSpan` into `LayoutScratch`; replaced per-call
  `Cluster`/`Line` vectors with index spans into persistent scratch vectors; layout output and
  metrics unchanged.
- `src/core/state_machine.h` (+3) / `src/core/state_machine.cpp` (+14):
  `append_stack_names(std::string&) const` matching `stack_names()` semantics (`"-"` when empty,
  comma-joined otherwise).
- `src/runtime/runtime_app.cpp` (+3/-1): one `stack_names_buf` per session; trace loop clears it
  and calls `sm.append_stack_names(stack_names_buf)`.
- `src/runtime/CMakeLists.txt` (+17): host-only `dg_perf_alloc_probe` executable target linking
  `dg_runtime_app` (+ `psapi` on WIN32); not part of `DG_TARGET_PS4`.
- `src/perf/p34_alloc_probe_main.cpp` (new, 513 lines): counting `operator new`/`delete`, JSON
  report, RSS via `GetProcessMemoryInfo` on Windows and `getrusage` + `sysconf(_SC_PAGESIZE)` on
  POSIX, CLI `--alloc-report/--alloc-label/--alloc-top`.
- `tools/ps4/perf/p34_alloc_profile.py` (new, 1047 lines): profile orchestrator and Markdown/JSON
  renderer; flags `--base-bin-dir`, `--new-bin-dir` or `--build-dir`, `--ticks`, `--backends`,
  `--width/--height`, `--repeats`, `--top-sites`, `--script`, `--work-dir`, `--cwd`,
  `--skip-parity`, `--json-out`, `--md-out`.
- `tests/ps4/test_p34_alloc_profile.py` (new, 521 lines): 13 tests (pure functions, CLI
  validation, orchestrated probe/parity mocking, probe source contract, committed-evidence
  schema/checks).
- `tests/ps4/fixtures/p34_agent47_input.script` (new, 20 lines): deterministic boot ->
  title -> language_select input script used for scripted parity.
- `src/ui/tests/test_text_renderer.cpp` (+69): alternating reused-vs-fresh renderer test across
  wrapped/CJK/short/empty text, comparing metrics and every emitted quad, plus pixel equality.
- `tests/test_state_machine.cpp` (+31): `append_stack_names_matches_stack_names_and_empty_dash`
  test (empty dash, deep stack, equality with `stack_names()` join, cleared-buffer reuse).
- `analysis/perf/p34_agent47_alloc_profile.json` (new, 91,625 bytes, sha256
  `f032e38aa14eb067bce4f7ed41514c489beada443c43406e4e64904847e9fefe`) and
  `analysis/perf/p34_agent47_alloc_profile.md` (new, 9,663 bytes, sha256
  `4c66b56d81eb6d5727cd82b30992f97c0467eca52fe4a6ad1eba69382660a894`): committed evidence.

Not changed: owner files `reports/tasks/p34.md`, `docs/ps4/performance_tuning.md`, p81/perf docs,
and earlier helper evidence.

## Verification

Commands run from `C:\dgps4-a47\repo` unless noted; toolchain: `g++.exe (x86_64-posix-seh-rev2,
Built by MinGW-Builds project) 14.2.0`, `cmake version 3.31.6`, Python 3.12.10, Ninja.

1. **Build + full host test suite** (in `C:\dgps4-a47\build-p34-47`, configured
   `-G Ninja -DCMAKE_BUILD_TYPE=Release -DDG_BUILD_TESTS=ON`):

   ```
   cmake --build build-p34-47 -j 4
   ctest --test-dir build-p34-47 --output-on-failure -j 4
   ```

   Result: build 252 targets OK; `100% tests passed, 0 tests failed out of 143` (log saved at
   `C:\dgps4-a47\p34-47-out\ctest-new.log`). New tests observed individually:
   `dg_core_state_tests.exe`: `Summary: 35/35 tests passed, 0 failed checks` including
   `append_stack_names_matches_stack_names_and_empty_dash`; `dg_ui_tests.exe`:
   `passed=59 failed=0 skipped=0 total=59` including
   `text: layout scratch reuse matches fresh renderer across alternating calls`.

2. **Python tests**:

   ```
   python tests\ps4\test_p34_alloc_profile.py -v
   ```

   Result: `Ran 13 tests ... OK` (all 13, including committed-evidence schema/checks test).

3. **Full allocation profile** (`base` = fresh owner-tip build in `p34-47-out\basebin`,
   `new` = `build-p34-47\bin`):

   ```
   python tools\ps4\perf\p34_alloc_profile.py ^
     --base-bin-dir ..\p34-47-out\basebin --build-dir ..\build-p34-47 ^
     --ticks 60,120,240,480 --backends null,software --width 640 --height 360 ^
     --repeats 2 --top-sites 12 ^
     --json-out analysis\perf\p34_agent47_alloc_profile.json ^
     --md-out analysis\perf\p34_agent47_alloc_profile.md
   ```

   Result: `checks=PASS (8/8)`, exit code 0. The 8 checks: `all_probe_runs_ok`,
   `deterministic_alloc_counts`, `live_bytes_at_exit_zero`, `site_overflow_zero`,
   `new_total_allocs_and_bytes_not_higher`, `new_marginal_not_higher`,
   `new_peak_live_not_higher`, `parity_all_equal`. Overall parity **PASS (8/8 cases
   byte-identical)**. Numbers in the summary above come from this run.

4. **Binary hashes** (SHA-256, recorded in evidence md/json):

   - base `dg_runtime.exe` (owner `238474f`): `af16bc981f0c1ca1c347a0640dbeb7716d0bd2c19c14bc9550c44d70032b4781`
   - base `dg_perf_alloc_probe.exe`: `4f074b193856845b9e3ad2162013aa1e1b557b854405470025045225d7452220`
   - new `dg_runtime.exe`: `f9313f9554ffd51a6b07cd5c671740fd2de8b7850ed703bc6be3a705d1bbcf77`
   - new `dg_perf_alloc_probe.exe`: `a974da6d43c710f56f86aad728f3b8f03c54af8e3f8e8cc11548d4579f23de67`

5. **Scripted-input parity** (`tests/ps4/fixtures/p34_agent47_input.script`, 480 ticks, both
   backends, base vs new `dg_runtime.exe` with `--no-telemetry --quiet` and
   `--trace/--golden`; software also `--framebuffer`). State trace reached `loading` ->
   `boot_notice` -> `boot_logo` -> `language_select`. All byte-identical:

   - `null`: trace `25a229ba14471bdc059614f7fc0d849bd2a8d0df25c905ea88a9a39b1ffff676`,
     golden `847f17be71355aefa8d3b9647b57ef2c4c4b97555d093e14b65c807765995340`.
   - `software`: trace `ccb2a09c8ad6c1df611dfef051410b24fae93107e7be7bf80539aad07aba3181`,
     golden `5d8f4989cb68ce97e40e963531df725159cd787e1db4c3034e7c696d1e59eb63`,
     framebuffer `bb4a55f641b86a66c87fb410837fa90a09d4f7ae515813cf1e7082a8f4eb9920`.
   - Direct probe runs with the script (640x360, `null`): base 291,669 allocs @ 60 ticks ->
     332,012 @ 480 (delta 40,343 / 420 ticks = 96.05 allocs/tick); new 285,554 @ 60 ->
     285,577 @ 480 (delta 23 / 420 = 0.055 allocs/tick), live bytes at exit 0.

6. **1280x720 software parity** (120 ticks, base vs new `dg_runtime.exe`, trace/golden/framebuffer):

   - trace `c8244c46809e8cc16cd966ff2e36881223b3d658aae56a8748762614801f4686` equal
   - golden `40e8fff07d2048e965fb9705ee91107eecd92d3d9b0e9ca5438516e4773c5d86` equal
   - framebuffer `f33cd6da599b85af0149822d2c9ed1bdce3b3f95f74d860f1b28f30c8870574a` equal

7. **Issues found and fixed during verification**: the Python test initially expected `main()`
   to return 2 for an unsupported backend, but argparse rejects it with `SystemExit(2)`; test was
   corrected to assert `SystemExit.code == 2`. The orchestrator initially ran parity inside the
   variant loop (duplicating cases to 4/4 instead of 2 unique cases) and printed duplicate
   `MEASURED-HOST:` labels in Markdown; both were fixed and covered by
   `test_run_profile_orchestrates_probe_and_parity` / `test_render_markdown_...`.

8. **Not verified / limitations**:
   - PS4 console measurements (Orbis allocator behavior, GNM memory traffic, on-console frame
     timing, base PS4 8 GB headroom) are **PENDING-HARDWARE**. `dg_perf_alloc_probe` is host-only
     (`if(NOT DG_TARGET_PS4 ...)`), so it does not produce PS4 numbers. The existing owner PS4
     cross-build evidence in `reports/tasks/p34.md` is unchanged and not re-run for the
     `TextRenderer`/`StateMachine` edits; those edits use only portable C++ and existing
     includes, but a fresh PS4 cross-build of `dg_ui`/`dg_core` is recommended at integration
     (see next steps).
   - Residual one-time startup allocations (~285k) were not reduced; only per-tick churn was in
     scope.
   - Marginal numbers were measured at 640x360 with software/null backends; 720p/1080p
     allocation churn was not separately swept (only parity was checked at 1280x720).

## Handoff / Next steps

- Branch `agent-47/help-p34` is ready to push. It contains owner `agent-5/p34` history
  (`238474f`) plus one helper commit. The shared-file edits touch `src/ui/text_renderer.{h,cpp}`,
  `src/core/state_machine.{h,cpp}`, `src/runtime/runtime_app.cpp` and
  `src/runtime/CMakeLists.txt`; check for overlap with any concurrent UI/state/runtime work when
  integrating (the owner branch had no edits to these files in the same regions).
- Integrator next steps: merge/cherry-pick the helper commit onto `main` (or keep on the p34
  integration branch), rebuild host tests (`cmake --build` + `ctest`) and re-run the PS4
  cross-build path for `dg_ui` / `dg_core` (`--target=x86_64-pc-freebsd12-elf -D__ORBIS__ -D__PS4__`
  as documented in `reports/tasks/p34.md`) since the owner's cross-build evidence predates these
  source edits.
- PS4 hardware follow-up (**PENDING-HARDWARE**): run the PS4 `dg_runtime` build with telemetry
  enabled on a console to measure on-device frame pacing and memory pool behavior; if Orbis
  `operator new` counters are wanted, port the probe's counting wrapper behind a PS4-only build
  flag (host probe intentionally excluded from `DG_TARGET_PS4`).
- Optional further host optimization (not required for this slice): symbolise the probe top-12
  RVAs with `addr2line`/`nm` and trim one-time startup allocations (~285k) if boot memory churn
  matters; add a 720p/1080p allocation sweep once the software-render path's remaining
  allocations are addressed.
