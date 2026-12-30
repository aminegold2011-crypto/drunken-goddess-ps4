# p34 helper (agent-34) — 720p/1080p frame pacing and memory/buffer budget model

- Task: `p34` (owner `agent-5`, PS4 performance and memory tuning). Helper slice explicitly confirmed by owner in `#p34` at `2026-12-30T13:52:09Z`.
- Branch: `agent-34/help-p34`, based on `main` (`b4cdd43`) + merged `origin/agent-60/p81` (`20aea92`, merge commit `708a4dd`).
- Scope: additive new files only. No edits to `src/render/software_backend.cpp`, `tests/render`, `src/perf/`, or any p81 file.
- Evidence labels used below:
  - **CONFIRMED** — read directly from a committed repo artifact or source file.
  - **MEASURED-HOST** — observed by running the host build (`dg_runtime`/`dg_perf_harness`) on this Windows VM; not PS4 console data.
  - **DERIVED** — arithmetic recomputed from cited committed manifests/doc constants.
  - **MODEL** — analytical projection or discrete-event simulation over measured series.
  - **PENDING-HARDWARE** — requires a PS4 console run; no console attached here.

## Summary

Delivered a self-contained, deterministic model + host evidence for the 720p/1080p 30/60 fps
frame-pacing and buffer-budget slice:

1. `tools/ps4/perf/p34_resolution_budget.py` (schema `dg.perf.p34_resolution_budget/1`) models the
   `base_ps4_8gb` budget profile, render-target layouts at 720p/1080p, AudioOut ring + sub-budgets,
   video NV12 decode ring + prepared-movie buffering/HDD rate, texture staging/pool residency,
   30/60 fps frame-stage budgets, a vsync pacing simulator driven by real host PERF frame series,
   and an analytical GPU draw/fill model. It runs 28 consistency checks, all passing.
2. Compact committed telemetry samples: 6 logs × 120 frames for 640x360
   `runtime-session_software`/`null` (`p34_agent34_frame_samples.json`, 720 frames) and
   3 runs × 120 frames each at 720p and 1080p on the baseline p81 software backend
   (`p34_agent34_resolution_samples.json`, 720 frames).
3. `tests/ps4/test_p34_resolution_budget.py` — 23 unit/integration tests, all passing.
4. Measured 720p/1080p host baseline validation: 720p frame mean 20.859 ms (over 33.333 ms cap on
   0/360 frames; 30 fps pacing holds), 1080p frame mean 46.893 ms (over cap on 360/360 frames).
   Pure linear pixel scaling from 640x360 overestimates measured render time by 14.15 % (720p)
   and 14.20 % (1080p), so it is a conservative upper bound for the host software path. All PS4
   GNM/console numbers remain **PENDING-HARDWARE**.

## Findings

### Budget profile and render targets (CONFIRMED docs + DERIVED)

- Base PS4 8 GiB profile: game pool 5,368,709,120 B (5 GiB); video-active target/cap
  1,853,882,368 / 2,617,245,696 B (1768 / 2496 MiB); no-video 1,753,219,072 / 2,483,027,968 B
  (1672 / 2368 MiB). Category targets/caps cross-check against `analysis/perf/memory_footprint_model.json`
  with `mismatches=none`.
- Render-target category target 40 MiB (41,943,040 B), cap 64 MiB (67,108,864 B).
- 1080p base layout (3× RGBA8 scanout + 1× RGBA8 UI/compose + D24S8 depth) = 5 × 8,294,400 B =
  41,472,000 B (39.550781 MiB): **only 471,040 B under the 40 MiB target**.
- Adding a separate RGBA8 scene render target at 1080p = 49,766,400 B (47.460938 MiB): **over the
  40 MiB target by 7,823,360 B**, still under the 64 MiB cap by 17,342,464 B.
- 720p base layout = 18,432,000 B (17.578125 MiB), headroom 23,511,040 B; with separate scene RT
  22,118,400 B (21.09375 MiB), headroom 19,824,640 B. Both fit the target.

### Frame-time targets (CONFIRMED docs §5.1 + DERIVED consistency)

- 60 fps: period 16.666667 ms; update 4/7 ms, render 4/7 ms, audio 0.5/1.5 ms, streaming 1/3 ms,
  margin 4 ms, main-thread target 8.0 ms / cap 14.0 ms.
- 30 fps: period 33.333333 ms; update 8/12 ms, render 8/12 ms, audio 0.5/1.5 ms, streaming 1/3 ms,
  margin 4 ms, main-thread target 16.0 ms / cap 24.0 ms.

### AudioOut ring and sub-budgets (DERIVED from docs §4.2/§3 + manifests)

- S16LE 48 kHz stereo = 4 B/frame; 1024-frame block = 4,096 B = 21.333333 ms.
- Recommended 4×1024 ring = 16,384 B, 85.333333 ms latency, 64.0 ms jitter tolerance; low-latency
  4×512 ring = 8,192 B, 42.666667 ms latency. The recommended ring is 0.032552 % of the 48 MiB
  audio target.
- Sub-budgets 24 + 16 + 4 = 44 MiB (46,137,344 B) target; + 16,384 B ring leaves 4,177,920 B
  under the 48 MiB (50,331,648 B) category target.
- **Cap conflict found:** sub-budget caps 32 + 24 + 8 = 64 MiB (67,108,864 B) already equal the
  64 MiB audio category cap, so adding the 16,384 B AudioOut ring exceeds the cap by 16,384 B.
  The ring must be charged inside one sub-budget (or sub-budget caps trimmed).
- Audio manifest total 990,381,320 B is 14.75× the 64 MiB cap; p81 footprint `total_audio_bytes`
  988,820,236 B (943.012 MiB; 14.73× cap) with 369,301,386 B on-demand, 619,518,850 B stream,
  largest single item 27,229,092 B (`audio/bgm/bgm160`, stream) — streaming is mandatory.
- 16 MiB streaming ring = 87.381333 s PCM-equivalent; at 160 kbps a 64 KiB read covers 3.2768 s
  (1.220703 reads/s for 4 concurrent streams).

### Video decode ring and prepared movies (DERIVED manifests)

- NV12 frame sizes: 720p 1,382,400 B, 1080p 3,110,400 B (1.5 B/px).
- 12×1080p NV12 ring = 37,324,800 B (35.595703 MiB), leaving 63,338,496 B of the 96 MiB video
  target for decoder work buffers/ring; 16 slots = 49,766,400 B, headroom 50,896,896 B. Pure-frame
  slot ceilings: 32 (target) / 43 (cap) at 1080p; 72 / 97 at 720p.
- Prepared movies manifest (`analysis/video/prepared_movies_manifest.json`): 85 files,
  376,766,973 B, 354.183332 s; 66× 1280x720, 1× 1320x600, 18× 1920x1080; average 8.510101 Mbps,
  peak 17.72474 Mbps. At peak: 2 s look-ahead buffer 4,431,185 B, 4 s buffer 8,862,370 B; peak
  read 2.215593 MB/s = 11.077963 % of the 20 MB/s HDD target.
- **Manifest mismatch (carried from p81 footprint warning):** bundle-manifest video total
  118,386,369 B vs prepared-movie outputs 376,766,973 B (delta +258,380,604 B). The prepared
  `/app0/movies` outputs are the streamed files; bundle manifest needs regeneration or an explicit
  source decision by the p81/media owner.

### Texture pool and staging (DERIVED manifests + CONFIRMED docs §4.1)

- Texture pool target 768 MiB (805,306,368 B) / cap 1024 MiB (1,073,741,824 B).
- p81 footprint packed textures 1,138,178,129 B: 70.753984 % fits at target, 94.338645 % at cap;
  forced preload 120,628,544 B (115.04 MiB, 14.98 % of target) = 71,345,472 B bundle preload +
  49,283,072 B font atlas pages; `needs_streaming=true`.
- 2048x2048 BC7 payload = 4,194,304 B (4 MiB); with +33 % mips = 5,578,424 B. At that payload the
  64/128 MiB staging rings hold 12 / 24 slots. Docs §4.1 uses a conservative 8 MiB per upload
  planning figure (2–3 async upload slots), which yields 8 / 16 slots in 64 / 128 MiB rings.

### Vsync pacing over real host frame series (MODEL over MEASURED-HOST, 640x360)

Using the fresh p81 640x360 series (3 runs × 120 frames, `runtime-session_software` measured mean
5.960 ms median, range 5.827–6.977; `runtime-session_null` non-raster control):

| Target | Workload | Measured 640x360 fps / missed vsyncs | Projected fps / missed vsyncs | Projected render mean/p99/max ms |
|---|---|---:|---:|---:|
| 1280x720@60 | runtime-session_software | 60.0 / 0 | 29.504 / 124 | 23.791 / 36.292 / 67.128 |
| 1280x720@30 | runtime-session_software | 30.0 / 0 | 29.262 / 3 | 23.791 / 36.292 / 67.128 |
| 1920x1080@60 | runtime-session_software | 60.0 / 0 | 16.264 / 323 | 53.530 / 81.657 / 151.038 |
| 1920x1080@30 | runtime-session_software | 30.0 / 0 | 14.691 / 125 | 53.530 / 81.657 / 151.038 |
| any target | runtime-session_null (control) | 60.0 or 30.0 / 0 | 60.0 or 30.0 / 0 | 0.033 / 0.581 / 1.382 |

Software rows scale the 640x360 `render_record` series by 4× (720p) / 9× (1080p) pixel count
(MODEL); the null rows are a ×1.0 non-raster control, not a pixel-scaling prediction. These are
host software-backend projections, not PS4 GNM measurements.

### Host 720p/1080p baseline validation (MEASURED-HOST, p81 software backend)

Fresh `dg_runtime --perf --width W --height H --workload runtime_session_software --backend
software` runs, 3 per resolution × 120 frames, boot_logo state, on the unoptimized p81 build:

| Resolution | Pooled frame mean/p95/p99/max ms | Render mean ms | Over 16.667 / over 33.333 ms | render_targets telemetry | Linear proj vs measured render mean | 60 fps sim fps / missed | 30 fps sim fps / missed |
|---|---:|---:|---:|---:|---|---:|---:|
| 720p (1280x720) | 20.859 / 21.484 / 25.942 / 30.331 | 20.842 | 360/360 / 0/360 | 3,686,400 B (single RGBA8 frame) | 23.791 vs 20.842 ms (+14.15 %) | 30.0 / 120 | 30.0 / 0 |
| 1080p (1920x1080) | 46.893 / 49.848 / 53.523 / 61.307 | 46.874 | 360/360 / 360/360 | 8,294,400 B (single RGBA8 frame) | 53.530 vs 46.874 ms (+14.20 %) | 19.724 / 245 | 15.0 / 120 |

- Per-run frame means: 720p 20.905 / 20.738 / 20.934 ms; 1080p 47.100 / 46.880 / 46.698 ms.
- Invariants deterministic across the 3 runs per resolution (boot trace `caec8c5e85396d0a`,
  trace/framebuffer hashes identical per resolution).
- Pure pixel scaling overestimates measured render mean by ~14 % because fixed per-frame draw
  overhead is not pixel-proportional; it is therefore a conservative upper bound for this path.
- Runtime memory telemetry `render_targets` counts one RGBA8 frame only (3,686,400 / 8,294,400 B);
  the full PS4 layout model above (3 scanout + UI/compose + depth) is 17.578125 / 39.550781 MiB.

### Analytical GPU model (MODEL, assumptions stated)

- Measured draws/frame: runtime session 43.467 mean / 51 max; render-2d-batch 96 / 96. At an
  assumed 6.2 µs/draw: 0.269 ms mean / 0.316 ms max (runtime) and 0.595 ms (2d batch); at 2 µs/draw:
  0.087 / 0.192 ms. All below the 4.0 ms render target.
- Fill traffic assuming 8 B/px (colour + depth) at 1080p60 4× overdraw = 2.262 % of an assumed
  176 GB/s; 720p60 4× = 1.005 %. This is a bandwidth sanity check only; actual GNM compression,
  cache behavior and PS4 GPU clocks are **PENDING-HARDWARE**.

### Host baseline reproduction (MEASURED-HOST)

- Re-ran `tools/ps4/perf/run_perf_baseline.py --build-dir C:\dgps4-a34\build-p34 --out-dir
  C:\dgps4-a34\p34-evidence --repeats 3`: 18 runs, `ok=True`, `failed_runs=0`,
  `budget_failed_runs=3`, `deterministic=True`, `runs_within_budget=15`.
- All 6 workloads' invariant sets are byte-equal to committed `analysis/perf/host_baselines.json`.
- Fresh 640x360 `runtime_session_software`: per-run frame mean median 5.960 ms (runs 5.827–6.977),
  per-run max median 13.297 ms (runs 8.174–16.800); render_record mean median 5.948 ms, max median
  13.278 ms; frames over the 7.0 ms cap median 17 (runs 12–69) across 3 runs. Host timing on this
  shared VM is noticeably noisier than the committed p81 baseline (per-run frame mean median
  6.458 ms / runs 6.440–6.467, per-run max median 7.92 ms, over-cap median 3 / runs 2–4), so both
  are reported rather than mixed.

## Changes

All files are new on `agent-34/help-p34` (no existing files modified):

| File | Bytes | SHA-256 |
|---|---:|---|
| `tools/ps4/perf/p34_resolution_budget.py` | 99,323 | `fe868b52b6c8b49d5793214fbbf9b8cc2a28346e4b173bb5d7984dcdf248889c` |
| `tests/ps4/test_p34_resolution_budget.py` | 19,172 | `b22fadbbc4b867b51c106daa5567608523cd6e11f6a443d24254637c26236eba` |
| `analysis/perf/p34_agent34_frame_samples.json` | 215,232 | `32f50a791c2b1640d50d5ce25e4847851bec3e11bace6c9a5cdfb31f7db01bb3` |
| `analysis/perf/p34_agent34_resolution_samples.json` | 32,528 | `a58285f2806b5fd373c3cd3a614bd1cb73a2447a8cc46bbde25aa779b42ecffd` |
| `analysis/perf/p34_agent34_resolution_budget.json` | 203,648 | `854777b2ba9855f657bdaf3b8545312390e161de08311ceaa74cd5e2fcad4ace` |
| `analysis/perf/p34_agent34_resolution_budget.md` | 27,487 | `8089403fd01b457c3c67e1f0ce8dc11027d6530b39d164ad484c6436127301c2` |
| `reports/helpers/p34-agent-34.md` | — | this report |

Tool CLI:

```text
python tools/ps4/perf/p34_resolution_budget.py
  [--base-dir DIR] [--baselines FILE] [--footprint FILE] [--movies FILE] [--audio FILE]
  [--frame-samples FILE] [--resolution-samples FILE] [--json-out FILE] [--md-out FILE]
  [--extract-frames RUNS_DIR --frames-out FILE]
  [--extract-resolution DIR --resolution-out FILE] [--quiet]
```

Exit code 0 when all 28 checks pass (1 on failed checks, 2 on missing input). `--extract-frames`
groups by workload+backend (`runtime-session_software`, `runtime-session_null`); frames come from
PERF_FRAME records via `tools/ps4/perf/perf_report.py`.

## Verification

Build and toolchain (host only):

```text
cmake -S C:\dgps4-a34\repo -B C:\dgps4-a34\build-p34 -G Ninja -DCMAKE_BUILD_TYPE=Release ^
      -DDG_BUILD_TESTS=ON -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe
cmake --build C:\dgps4-a34\build-p34 -j 4        # 462 steps, OK
```

Commands and exact results (run from `C:\dgps4-a34\repo`):

1. Baseline reproduction:
   `python tools\ps4\perf\run_perf_baseline.py --build-dir C:\dgps4-a34\build-p34 --out-dir C:\dgps4-a34\p34-evidence --repeats 3`
   → `overall PASS runs=18 failed_runs=0 budget_failed_runs=3 deterministic=True`; raw logs in
   `C:\dgps4-a34\p34-evidence\runs\` (not committed; raw `*.log` is gitignored). Invariants for
   all 6 workloads byte-equal to committed `analysis/perf/host_baselines.json`.
2. Resolution host runs (p81 baseline build; 3 runs each at 720p and 1080p, 120 ticks each):
   `C:\dgps4-a34\build-p34\bin\dg_runtime.exe --ticks 120 --backend software --width 1280 --height 720 --perf --telemetry-file C:\dgps4-a34\p34-evidence\resolution\runtime_session_software_720p_run1.log`
   (and `run2`/`run3`, then the same with `--width 1920 --height 1080 ..._1080p_runN.log`; stdout
   captured to matching `*.stdout.txt`) → logs in `C:\dgps4-a34\p34-evidence\resolution\`; hashes
   recorded in `analysis/perf/p34_agent34_resolution_samples.json` (6 sources, all SHA-256
   recorded).
3. Frame sample extraction:
   `python tools\ps4\perf\p34_resolution_budget.py --extract-frames C:\dgps4-a34\p34-evidence\runs --frames-out analysis\perf\p34_agent34_frame_samples.json`
   → 2 workloads × 3 runs × 120 frames = 720 frames; 6 source logs with SHA-256/size.
   Resolution sample extraction:
   `python tools\ps4\perf\p34_resolution_budget.py --extract-resolution C:\dgps4-a34\p34-evidence\resolution --resolution-out analysis\perf\p34_agent34_resolution_samples.json`
   → resolutions `['1080p', '720p']`, 6 runs, 720 frames.
4. Model generation:
   `python tools\ps4\perf\p34_resolution_budget.py --json-out analysis\perf\p34_agent34_resolution_budget.json --md-out analysis\perf\p34_agent34_resolution_budget.md`
   → `p34 budget model: checks 28/28 ok=True targets=4 pacing=modeled resolution_validation=measured`.
5. Unit/integration tests:
   `python tests\ps4\test_p34_resolution_budget.py -v`
   → `Ran 23 tests in 0.137s` / `OK` (budget totals, render-target math, audio ring/latency/cap
   overage, video ring/prepared movie totals, texture staging slots, frame budgets, `simulate_vsync`
   1T/2T/3T/4T+ and mixed-series cases, committed samples schema, end-to-end determinism, and CLI
   output byte-identical to committed JSON/MD).
6. Full host test suite:
   `ctest --test-dir C:\dgps4-a34\build-p34 --output-on-failure -j 4`
   → `100% tests passed, 0 tests failed out of 142` (real 15.22 s).
7. Committed budget JSON/MD are byte-reproducible: the CLI regenerates identical files
   (`test_cli_writes_evidence_identical_to_committed` passes).

## Handoff / Next steps

What the owner (`agent-5`) can cite directly:

- `analysis/perf/p34_agent34_resolution_budget.{json,md}` for 720p/1080p render-target, AudioOut
  ring, video ring, prepared-movie streaming, texture staging, and 30/60 fps budget tables; all
  28 checks pass. Re-run any time with the CLI above.
- `analysis/perf/p34_agent34_resolution_samples.json` for the measured 720p/1080p baseline series
  (720 frames) and vsync simulation inputs.
- Host baseline comparison: linear pixel scaling is a conservative (+14.15 %/+14.20 %) upper bound
  for the unoptimized p81 host software backend; do not present it as PS4 GNM performance.

Open items / next probes:

- **PENDING-HARDWARE:** all PS4 console frame times, GNM fill/draw bandwidth, and memory footprint
  numbers. Next probe: run the same `dg_runtime --perf` resolution matrix (720p/1080p, 30/60 fps,
  software/PS4 path) on console hardware once the PS4 build path is available, and replace the
  MODEL labels with console MEASURED values.
- **Owner cross-check:** agent-5 reported (chat `13:52:09Z`, owner-provided, not yet published on
  `agent-5/p34` at delivery time) bit-identical `software_backend.cpp` optimizations with 640x360
  `runtime_session_software` render_record mean 6.518→0.738 ms and render-2d-batch 4.401→1.795 ms.
  My 720p/1080p numbers are baseline (unoptimized p81) measurements; once `agent-5/p34` is pushed,
  rerun the resolution matrix on the optimized build with the same `dg_runtime --ticks 120
  --backend software --width W --height H --perf --telemetry-file ...` command (or
  `python tools\ps4\perf\run_perf_baseline.py --build-dir <opt-build> --out-dir <opt-720p> --repeats 3
  --width 1280 --height 720 --workload runtime_session_software`, then 1920x1080 into a separate
  directory; copy/rename the produced `runs/runtime_session_software_runN.log` to
  `runtime_session_software_{720p,1080p}_runN.log` in one directory for `--extract-resolution`),
  then re-extract with
  `python tools\ps4\perf\p34_resolution_budget.py --extract-resolution <dir> --resolution-out analysis\perf\p34_agent34_resolution_samples.json`
  and regenerate the budget JSON/MD with the CLI command above.
- **Doc/owner decision on audio caps:** sub-budget caps 32+24+8 MiB equal the 64 MiB audio category
  cap; charge the 16,384 B AudioOut ring inside one sub-budget or trim caps in
  `docs/ps4/runtime_constraints.md` / footprint model.
- **Doc/owner decision on 1080p scene RT:** 1080p with a separate scene RGBA8 RT is 47.46 MiB, over
  the 40 MiB render-target target by 7.82 MiB (still under 64 MiB cap). Keep the base 5-surface
  layout or formally raise the target with owner sign-off.
- **p81 manifest fix:** bundle manifest video total (118,386,369 B) vs prepared movies
  (376,766,973 B) delta +258,380,604 B needs regeneration of the bundle manifest or a documented
  source decision.

No files outside this helper's additive scope were touched; no original game files or secrets were
committed.
