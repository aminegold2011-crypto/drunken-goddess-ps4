# Performance and memory baselines for host and PS4 build paths (p81)

Scope: performance/memory telemetry harness, host baseline measurements against
the base-PS4 budget profile, manifest-derived memory footprint model, and PS4
build-path evidence for the real port. Produced by agent-60 for board task
**p81**.

Evidence labels used in this document:

- `[MEASURED-HOST]` observed on this developer Windows VM by the committed
  scripts; these are **not** PS4 console numbers.
- `[CONFIRMED]` observed from compiled code, build artifacts, or committed
  manifests with reproducible commands/hashes.
- `[DERIVED]` arithmetic from committed manifests or budget tables in
  `docs/ps4/runtime_constraints.md`; not a runtime allocation measurement.
- `[PENDING-HARDWARE]` requires execution on a real PS4 console; no console
  baseline is claimed here.

## 1. Deliverables and layout

| Component | Path | Purpose |
|---|---|---|
| Perf library (`dg_perf`) | `src/perf/`, `src/perf/include/dg/perf/perf_harness.hpp` | Budget profile, frame-stage profiler, memory accountant, resource ledger, load/stream profiler, `PERF_*` record emission. Depends only on `dg_core` + `dg_platform`, so it builds on host and PS4. |
| Host workload driver | `src/perf/perf_harness_main.cpp` (`dg_perf_harness`) | Real host workloads: `render-2d-batch` (software/null), `audio-mix`, `asset-load`, `all`. |
| PS4 link sample | `src/perf/ps4_perf_link_sample.cpp` (`dg_perf_ps4_sample`) | PS4-only ELF that links `dg_perf` and emits `PERF_SESSION` + zero-frame summary via `dg::core::Telemetry`. Proves the PS4 build path; no console workload is run. |
| Runtime integration | `src/runtime/runtime_app.cpp`, `app_options.{h,cpp}` | `dg_runtime --perf` emits runtime-session `PERF_*` records through the existing telemetry log; default off; trace-preserving. |
| Unit tests | `tests/perf/test_perf_harness.cpp` (`dg_perf_tests`) | 9 deterministic tests (injected clocks): budget profile, timing stats, frame/stage/draw budgets, record formats, memory accounting, resource ledger, load profiler, log-file emission, process RSS sampling. |
| Analyzer/validator | `tools/ps4/perf/perf_report.py` | Parses `PERF_*` lines from one or more logs (multi-session), validates structure and budget gates, emits deterministic JSON (`dg.perf.report/1`) + Markdown. |
| Baseline runner | `tools/ps4/perf/run_perf_baseline.py` | Runs all host workloads repeatedly, validates each log, checks deterministic invariants, writes logs + `analysis/perf/host_baselines.{json,md}`. |
| Memory footprint model | `tools/ps4/perf/memory_footprint_model.py` | Derives forced/on-demand asset footprint vs budget from committed manifests; writes `analysis/perf/memory_footprint_model.{json,md}`. |
| PS4 build-path evidence | `tools/ps4/perf/ps4_build_path.py` | Configures/builds `dg_perf` + `dg_perf_ps4_sample` with the pinned OpenOrbis toolchain, records commands, tool versions, ELF headers/sections, artifact hashes in `analysis/perf/ps4_build_path.{json,md}`. |
| Evidence | `analysis/perf/` | Raw telemetry logs (`runs/*.log`), `host_baselines.{json,md}`, `memory_footprint_model.{json,md}`, `ps4_build_path.{json,md}`. |

## 2. Budget profile `base_ps4_8gb`

Defined in `dg::perf::base_ps4_budget_profile()` (`src/perf/perf_harness.cpp`)
from `docs/ps4/runtime_constraints.md` sections 3, 4.1-4.3, 5.1 (and startup
context section 6.4). The profile mirrors:

- Base PS4: 8 GiB unified memory (`8,589,934,592` B), game pool 5.0 GiB
  (`5,368,709,120` B).
- Frame budget 16.667 ms (60 FPS target), hard cap 33.333 ms (30 FPS minimum).
- Stage budgets (ms target / hard cap): `update` 4.0 / 7.0,
  `render_record` 4.0 / 7.0, `audio` 0.5 / 1.5 (per 1024-frame block),
  `streaming` 1.0 / 3.0; `input`, `ui`, `present` are reported without a
  separate budget line.
- Draw counters: 400 draw calls / frame target, 1,000 hard cap; 128 texture
  switches / frame target, 256 hard cap.
- Streaming read budget: 1.0 ms average, 3.0 ms spike (64 KiB stream chunks in
  `asset-load`).

| Memory category | Target (MiB) | Hard cap (MiB) |
|---|---:|---:|
| executable | 96 | 160 |
| runtime | 48 | 96 |
| gpu_driver | 160 | 256 |
| render_targets | 40 | 64 |
| textures | 768 | 1024 |
| geometry | 192 | 256 |
| audio | 48 | 64 |
| video | 96 | 128 |
| gameplay | 192 | 256 |
| streaming | 96 | 128 |
| file_cache | 32 | 64 |
| **Total, video active** | **1768** | **2496** |
| **Total, no video** | **1672** | **2368** |

`memory_footprint_model.py --budget-log <log>` cross-checks all 11
target/cap pairs and the total against the compiled harness (`PERF_MEMORY` /
`PERF_MEMORY_TOTAL` records): 11 categories, 0 mismatches `[CONFIRMED]`.

## 3. `PERF_*` telemetry grammar

Records are emitted through `dg::core::Telemetry::log(level, "perf", message)`
(category `perf`), one record per line, space-separated `key=value` fields,
fixed 3-decimal millisecond values. Schema: `dg.perf.session/1`. The
authoritative field list is the header comment in
`src/perf/include/dg/perf/perf_harness.hpp`; summary:

| Record | Key content |
|---|---|
| `PERF_SESSION` | `schema`, `workload`, `target`, `backend`, `width`, `height`, `profile`, `console_memory_total_bytes`, `game_pool_bytes`, `frame_budget_ms`, `frame_hard_cap_ms` |
| `PERF_FRAME` | 1-based `frame`, `total_ms`, 7 stage ms (`input`, `update`, `ui`, `render`, `present`, `audio`, `stream`), `draws`, `tris`, `verts`, `tex_binds`, `tex_switches`, `pipe_switches`, `rt_switches`, `over_target`, `over_cap` |
| `PERF_FRAME_SUMMARY` | `frames`, mean/min/p50/p95/p99/max ms, `fps`, budget/hard-cap ms, `over_budget`, `over_hard_cap` |
| `PERF_STAGE` (x7) | `stage`, `samples`, mean/min/p50/p95/p99/max ms, `total_ms`, target/cap ms, `over_target`, `over_cap` |
| `PERF_DRAW_SUMMARY` | draw calls/tris/verts/tex binds/tex switches/pipeline switches/render-target switches totals+means+max, draw and tex-switch targets/caps, over-target/cap frame counts |
| `PERF_MEMORY` (x11) | `category`, `current_bytes`, `peak_bytes`, `target_bytes`, `cap_bytes`, `over_target`, `over_cap` |
| `PERF_MEMORY_TOTAL` | profile total current/peak/target/cap bytes, `video_active`, `over_target`, `over_cap`, host `process_rss_bytes`, `process_rss_peak_bytes`, `process_rss_available` |
| `PERF_RESOURCE` | resource ledger rows: `kind`, `items`, `bytes`, mapped category target/cap, over flags |
| `PERF_LOAD` | per-event `name`, `kind`, `bytes`, `ms`, `mib_per_s`, `target_ms`, `cap_ms`, over flags |
| `PERF_LOAD_SUMMARY` | per-kind + `all`: `events`, `bytes`, `total_ms`, mean/p50/p95/p99/max ms, mean and aggregate MiB/s, `budgeted_events`, over-target/cap counts |
| `PERF_BUDGET` | `frames`, `ok`, `warnings`, `failures`, per-gate over counters (frame, stage, draw, tex-switch, memory, load), RSS fields |

`PERF_SESSION` carries both `console_memory_total_bytes` (8,589,934,592 on the
base profile) and `game_pool_bytes` (5,368,709,120).

`perf_report.py` validates schema, required records, unique stage/memory
categories, frame-count consistency (when `PERF_FRAME` lines are present),
budget verdict consistency and record types. Exit codes: `0` = structurally
valid and within budget, `1` = structural error or budget failures, `2` = bad
input/no records. `--strict-warnings` promotes warning-only sessions (e.g.
stage over target, under cap) to failure. The baseline runner separates
structural errors (harness/runs failed) from budget failures (measurement
findings), so an over-budget host run is still valid evidence.

## 4. Host baseline methodology

Environment `[MEASURED-HOST]` (from `analysis/perf/host_baselines.json`):

- Host: `Windows-2022Server-10.0.20348-SP0`, AMD64, AMD Family 25 Model 1, 4
  logical CPUs, 15.99 GiB RAM.
- Compiler/build: MinGW-w64 `g++ 14.2.0` (`C:/mingw64/bin/g++.exe`), Release,
  Ninja; Python 3.12.10.
- Generated: `2026-12-30T02:02:24Z`.
- Repeats: 3 per workload; 6 workloads, 18 runs. Render size 640x360;
  `render-2d-batch` 240 frames; `audio-mix` 240 blocks; runtime 120 ticks.
- `render_2d_batch_*`, `audio_mix`, and `asset_load` use `--no-frame-lines`
  (summary records still emitted; smaller logs). Runtime logs contain all 120
  `PERF_FRAME` records.

Workload definitions:

1. `render_2d_batch_software` / `render_2d_batch_null`: real
   `dg::render::Renderer` with 8 procedural 128x128 RGBA8 textures, 2
   pipelines, 96 batched quad draws/frame across 8 texture/pipeline batches.
   `software` runs the host software rasterizer; `null` records/validates
   commands without rasterizing. Draw/switch counters exercise the real
   renderer stats path.
2. `audio_mix`: real `dg::audio::Mixer` (48 kHz, 64 voice slots, 1024-frame
   stereo blocks, ~32 active voices) fed **synthetic procedural PCM** (decaying
   stereo sine tones; explicitly not game audio). Mixing only is timed; voice
   replenishment is outside the stage.
3. `asset_load`: real file IO reading every committed file under `data/`
   (42 files, 7,351,572 B) plus 6 committed analysis manifests (8,916,427 B),
   then 17 x 64 KiB chunked stream reads of `analysis/bundle/manifest.json`
   (1,111,625 B) budgeted at 1.0 ms avg / 3.0 ms spike per stream read.
4. `runtime_session_software` / `runtime_session_null`: `dg_runtime --ticks 120
   --width 640 --height 360 --backend software|null --perf` (deterministic
   runtime boot_logo state; stages instrumented around input, update, audio,
   render record; render targets category set to 640x360x4 = 0.88 MiB). Runs
   produce `PERF_*` plus normal telemetry (2 milestone lines per log).

Determinism invariants checked across the 3 repeats (timing values excluded):
frame counts, draw totals/max, triangle and switch totals, load event counts,
file/manifest/stream byte counts, FNV-1a 64 content hash, runtime ticks, final
state, score, audio block count, boot trace hash, trace sha256, framebuffer
sha256. All 6 workloads report `all_invariants_equal=true`;
`failed_runs=0` (18/18 structurally valid).

## 5. Host baseline results `[MEASURED-HOST]`

All numbers are host Windows VM medians with (min-max) across 3 repeats unless
noted. They validate the harness and exercise real host paths against the
base-PS4 budgets; they are **not** PS4 FPS/memory numbers.

| Workload | Frames | Mean ms | p50 ms | p95 ms | p99 ms | Max ms | FPS | Budget verdict |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| `render_2d_batch_software` | 240 | 4.806 (4.804-4.834) | 4.799 | 4.915 | 5.080 | 5.142 (5.137-6.027) | 208.06 | ok=1, warnings=240, failures=0 |
| `render_2d_batch_null` | 240 | 0.003 | 0.003 | 0.003 | 0.003 | 0.004 (0.004-0.005) | 378,788 | ok=1, warnings=0, failures=0 |
| `audio_mix` (1024-frame blocks) | 240 | 0.255 (0.255-0.257) | 0.258 | 0.268 | 0.316 | 0.395 (0.368-0.430) | 3,922 | ok=1, warnings=0, failures=0 |
| `asset_load` (no frame loop) | 0 | - | - | - | - | - | - | ok=1, warnings=0, failures=0 |
| `runtime_session_software` | 120 | 6.458 (6.440-6.467) | 6.411 | 6.719 | 7.805 | 7.920 (7.865-8.355) | 154.86 | ok=0, warnings=120, failures=3 (runs: 3, 2, 4) |
| `runtime_session_null` | 120 | 0.038 (0.037-0.038) | 0.020 | 0.029 | 0.688 | 1.037 (0.931-1.055) | 26,595 | ok=1, warnings=0, failures=0 |

Budget note: `budget_failed_runs=3` counts runtime-software runs where a
measured host value exceeded a base-PS4 budget hard cap (the
`render_record` stage cap of 7.0 ms). `runs_within_budget=15` of 18.

### 5.1 Render 2D batch

- `render_2d_batch_software`: 96 draws/frame, 46,080 triangles total, 1,920
  texture binds, 1,920 texture switches (8/frame), 1,920 pipeline switches
  (8/frame), 240 render-target switches (1/frame). Draw target (400) and
  texture-switch target (128) are never exceeded (`over_draw_target=0`,
  `over_tex_switch_target=0`).
- Stage `render_record` mean 4.806 ms is above the 4.0 ms stage target on all
  240 frames (`warnings=240`) but below the 7.0 ms hard cap (max 5.142 ms,
  one run max 6.027 ms). Frame total stays far below 16.667 ms.
- `render_2d_batch_null`: same 96 draws/frame and switch counts, 0.003 ms/frame
  (command recording/validation only), `rejected_commands=0`.
- Declared memory: render_targets 0.88 MiB, textures 0.50 MiB (8 x 128x128
  RGBA8 = 524,288 B); process RSS peak 5.62 MiB (software), 4.22 MiB (null).

### 5.2 Audio mix (synthetic PCM)

- 240 blocks x 1024 frames = 245,760 frames rendered (~5.12 s at 48 kHz),
  320 voices added, peak 32 active voices, 240/240 nonzero blocks,
  `max_abs_sum=65799.187` (deterministic across repeats).
- Stage `audio`: mean 0.253 ms, p95 0.265 ms, max 0.393 ms vs 0.5 ms target /
  1.5 ms cap: 0 over-target, 0 over-cap.
- Declared audio memory 1.47 MiB (8 clips x 24,000 frames x 2 ch x 4 B =
  1,536,000 B + 8,192 B mix buffer); process RSS peak 5.25 MiB.
- Host timing sensitivity: runs on this 4-vCPU VM occasionally show scheduler
  jitter (single-frame stage outliers); medians over 3 repeats are reported.
  Audio here is synthetic, not decoded game audio.

### 5.3 Asset load / stream

- 65 load events, 17,379,624 B total; median mean 0.099 ms/event, p95 0.418 ms,
  max 1.184 ms (per-run max 1.169-1.263 ms); mean throughput 4,002.61 MiB/s
  (median of per-run means; range 2,589.01-4,083.06), aggregate 2,583.27 MiB/s.
  Budgeted stream reads (17 x 64 KiB): mean 0.009 ms, max 0.018 ms, 0 over
  target/cap; corpus reads 42 files + 6 manifests, 0 over target/cap.
- `fnv1a64=3b07abef80906918` identical across all 3 repeats;
  `files=42 data_bytes=7351572 manifests=8916427 stream_chunks=17
  stream_bytes=1111625` identical across repeats.
- Declared memory: gameplay 7.01 MiB, streaming 0.06 MiB (total 7.07 MiB);
  process RSS peak 7.74 MiB. Cold/warm OS page cache affects throughput (first
  run slower: 2,187.56 MiB/s aggregate vs 2,583-2,701 MiB/s on later runs).

### 5.4 Runtime session (`dg_runtime --perf`)

- Both backends run the deterministic `boot_logo` state for 120 ticks:
  `boot_trace_hash=caec8c5e85396d0a`, `score=0`, `audio_blocks=120`,
  `audio_nonzero_blocks=0`; 5,216 draw calls total (mean 43.467/frame, max 51;
  10,432 triangles; 0 texture binds/switches).
- Software backend: `render_record` stage mean 6.432 / 6.449 / 6.459 ms across
  runs 1-3 (median 6.449); over the 4.0 ms target on 120/120 frames and over
  the 7.0 ms hard cap on 3, 2, 4 frames respectively (stage max 7.871 / 7.825
  / 8.337 ms). Frame mean 6.458 ms and frame max 7.920 / 7.865 / 8.355 ms stay
  below the 16.667 ms frame budget, so frame counters are 0; the stage-cap
  failures make the session budget `ok=0` (failures per run 3, 2, 4). This is
  a genuine host software-rasterizer finding against the PS4 CPU stage cap,
  not a telemetry error.
- Null backend: 0.038 ms mean frame, 1.037 ms max (single-tick host jitter),
  all budgets OK.
- Runtime `trace_sha256` with `--perf` (`2ad3a98236d7fc70f389a0f54a29a58910216d984b2bd3064f187285f93415b2`)
  and `framebuffer_sha256` (`84cea6df430ae1b51c1f65554f19107634a4f0b3de1e4d9d180933138b5ac117`)
  match a plain run without `--perf` (verified: 0 `PERF_*` records in the
  no-perf log, identical hashes), so `--perf` does not alter deterministic
  traces. In the null baseline, `framebuffer_sha256=-`.
- Process RSS peak: 21.15 MiB (software), 20.96 MiB (null). Declared counter
  memory is only render_targets 0.88 MiB because the runtime only instruments
  render targets for now; `PERF_MEMORY_TOTAL` reports declared counters and
  host RSS separately.

### 5.5 Budget summary

- Within budget: all render/audio/asset/runtime-null runs (15/18 runs).
- Warnings only (over target, under cap): 2D batch software `render_record`
  (4.806 ms vs 4.0 ms target); runtime software `render_record` (6.449 ms vs
  4.0 ms target, 120/120 frames).
- Failures (over cap): runtime software `render_record` on 2-4 of 120 frames
  per run (7.865-8.355 ms vs 7.0 ms hard cap).
- Draw/switch/memory/load gates: 0 over-target, 0 over-cap in all host runs.

## 6. Manifest-derived memory footprint model `[DERIVED]`

Generated by `tools/ps4/perf/memory_footprint_model.py` from committed
manifests only (no original game files, no runtime measurement):

| Source | Bytes | SHA-256 |
|---|---:|---|
| `analysis/bundle/manifest.json` | 1,111,625 | `2e4720f653ec92861d2d9f07afed606812882a5b48cb08c47b95482b79afd4c8` |
| `analysis/fonts/font_atlas_manifest.json` | 4,096,679 | `85f200d7a74f738e80521fa01b5c737e90313b645600d1e8cbf8f94a0a818a7f` |
| `analysis/video/prepared_movies_manifest.json` | 292,017 | `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f` |
| `analysis/models/model_inventory.json` | 2,180,785 | `4a3829c93b5d3ab3f539ffd1b59225562aa5824f76b9dea24747ba86c124adb4` |
| `analysis/flipbooks/flipbook_manifest.json` | 449,221 | `1de77a3d2be7b824ca9566c40a08dc41fc94ce1c4f2af926c177ad84c298e243` |

Bundle manifest inventory (2,633 entries):

| Type | Entries | Packed MiB | Raw MiB | Residency split (entries / raw MiB) |
|---|---:|---:|---:|---|
| audio | 890 | 943.01 | 943.01 | ondemand 817 / 352.19, stream 73 / 590.82 |
| data | 374 | 2.49 | 15.11 | ondemand 338 / 1.68, preload 32 / 13.13, resident 4 / 0.31 |
| font (TTF files) | 17 | 40.42 | 75.83 | ondemand 11 / 72.64, preload 4 / 2.63, resident 2 / 0.57 |
| raw (converted GLB static meshes) | 89 | 239.52 | 239.52 | ondemand 89 / 239.52 |
| texture | 1,178 | 1,085.45 | 2,437.40 | ondemand 1,060 / 2,369.36, preload 118 / 68.04 |
| video | 85 | 112.90 | 112.90 | ondemand 85 / 112.90 |

Derived sets:

- **Font atlas**: 47 pages, 1024x1024 R8, 49,283,072 B = 47.00 MiB (not listed
  in the bundle manifest; pages sum equals manifest total).
- **Prepared movies**: 85 videos, input 484,012,981 B, output 118,386,369 B =
  112.90 MiB (uniform720 policy: 85 transcode at 1280x720 High@L4.0; bundle
  manifest video total 118,386,369 B, delta 0 B - consistent).
- **Models / flipbooks**: 89 static meshes, 251,159,712 B = 239.52 MiB (LOD0
  560,503 triangles / 644,584 vertices; matches `model_inventory`
  `totalOutputBytes`); 74 flipbooks, 138,630,354 B = 132.21 MiB, 77 atlas
  pages (derived sprite set not classified in bundle manifest).
- **Video decode surfaces (arithmetic from section 4.3)**: 1080p NV12 frame
  3,110,400 B; 12-frame ring 37,324,800 B = 35.60 MiB; 720p ring 16,588,800 B
  = 15.82 MiB.

Category pressure vs budget:

| Category | Target / cap MiB | Forced preload (resident+preload) MiB | All-resident asset total | Finding |
|---|---|---:|---|---|
| textures | 768 / 1024 | 115.04 (68.04 preload raw + 47.00 font atlas) | 2,437.40 raw / 1,085.45 packed | Forced set within target; all textures exceed cap -> LRU streaming mandatory. |
| geometry | 192 / 256 | 0 | 239.53 MiB (89 ondemand meshes) | All-resident is over 192 target but under 256 cap; per-scene streaming needed. |
| audio | 48 / 64 | 0 | 943.01 MiB | 14.7x the cap; BGM/voice streaming rings mandatory (largest single asset 25.97 MiB `audio/bgm/bgm160`). |
| gameplay | 192 / 256 | 16.63 (data 13.43 + TTF resident/preload 3.20) | 90.95 MiB (data + font raw) | Within target even all-resident. |
| video | 96 / 128 | 0 | 112.90 MiB prepared output (streamed from disk); 35.60 MiB 1080p decode ring | Decode ring within target; movie files streamed; bundle manifest video total matches prepared output (delta 0). |
| executable, runtime, gpu_driver, render_targets, streaming, file_cache | per section 2 | runtime-owned | not derivable from manifests | Measure with harness/console; model leaves them as runtime-owned. |

Summary: manifest-derived forced preload = **138,063,163 B = 131.667 MiB** =
7.875% of the 1,672 MiB no-video target and 2.572% of the 5.0 GiB game pool.
Headroom under the 5.0 GiB pool: 3,448 MiB at no-video target, 2,752 MiB at
no-video cap.

Model checks (JSON `checks`): `budget_profile_matches_compiled_harness` PASS
(11 categories, 0 mismatches), `font_atlas_pages_match_total` PASS,
`model_inventory_matches_manifest_raw_type` PASS,
`video_bundle_matches_prepared_movies` PASS (warning severity, 0 warnings):

> Bundle manifest video total = 118,386,369 B (112.90 MiB) vs prepared movie
> outputs = 118,386,369 B (112.90 MiB), delta 0 B. The regenerated model
> (`generated_utc` `2027-01-01T04:56:20Z`, JSON 18,067 B SHA-256
> `98088c85128897d8e66d51887ef9716eabf187c6f736b05ffe4178f61a62459a`)
> records the uniform720 prepared manifest `370f53cf...` and reports zero
> warnings/errors; no video manifest mismatch remains.

## 7. PS4 build-path evidence `[CONFIRMED]` / `[PENDING-HARDWARE]`

Toolchain: OpenOrbis `PS4Toolchain` (pinned by
`scripts/ps4/ci/install-openorbis-ci.sh` to release `v0.5.4`,
`toolchain-llvm-18.tar.gz`, SHA-256
`3c7cd5bb593ca74fa1c13fd59f3938dc0fc07985167f7275063019e63abe4526`). The local
extracted tree's `CHANGELOG.md` top entry is v0.5.2 (upstream changelog not
updated for release); the pin is taken from the CI script. Tools used: clang /
clang++ 20.1.8, ld.lld 20.1.8, llvm-ar 20.1.8, CMake 3.31.6, Ninja 1.13.2.

Build configuration:

```powershell
python tools\ps4\perf\ps4_build_path.py `
  --toolchain <OpenOrbis PS4Toolchain root> `
  --clang-dir "C:\Program Files\LLVM\bin" `
  --out-dir C:\dgps4-a60\repo\analysis\perf
```

This configures `cmake/toolchains/ps4.cmake` with
`-DCMAKE_BUILD_TYPE=Release -DDG_RENDER_PS4_GNM=OFF
-DCMAKE_EXPORT_COMPILE_COMMANDS=ON` and builds targets `dg_perf` and
`dg_perf_ps4_sample`. `DG_RENDER_PS4_GNM=OFF` is required in this environment
because the OpenGNM include/library is not present in the toolchain tree; the
PS4 render target then keeps the nullptr GCM stub. `dg_perf` itself does not
depend on GNM or the render module.

Compile flags recorded in `compile_commands.json` confirm the PS4 target:
`--target=x86_64-pc-freebsd12-elf -DDG_PLATFORM_LINUX=0 -DDG_PLATFORM_PS4=1
-DDG_PLATFORM_WINDOWS=0 -DDG_TARGET_PS4=1 ... -D__PS4__ -D__ORBIS__`.

Artifacts (in the untracked sibling build dir `C:\dgps4-a60\build-p81-ps4`,
recorded with hashes in `analysis/perf/ps4_build_path.json`):

| Artifact | Bytes | SHA-256 | Format |
|---|---:|---|---|
| `lib/libdg_perf.a` | 161,474 | `8e29e255ebb8846252778712ed26fbe2a6c47f1ae64d76813b196631dc419cc8` | ar archive (`!<arch>`) |
| `src/perf/CMakeFiles/dg_perf.dir/perf_harness.cpp.obj` | 155,320 | `aa32e747cceabdb3f308eecd36680c22a433561fe370b69bcdab702ea9bcb14a` | ELF64 FreeBSD REL x86-64 (`.text` 58,669 B) |
| `bin/dg_perf_ps4_sample` | 2,063,024 | `1eef87e1abc803a4e4c60e57ef478cc490ddf61b1d4ce9e47de01a0ae35604c6` | ELF64 System V DYN x86-64, entry `0x50b30` |
| `src/perf/CMakeFiles/dg_perf_ps4_sample.dir/ps4_perf_link_sample.cpp.obj` | 13,192 | `383233e82247cbe272aa3c7af35e80036ddfd4c0938e43be084442dab9d04e1e` | ELF64 FreeBSD REL x86-64 |

`dg_perf_ps4_sample` ELF details: ELF64, little-endian, OSABI System V, type
DYN, machine X86-64; 9 program headers, 54 section headers; 4 `PT_LOAD`
segments with filesz total 1,350,480 B and memsz total 1,368,048 B; sections
`.text` 914,198 B, `.rodata` 63,701 B, `.data` 73 B, `.bss` 17,560 B,
`.dynsym` 1,824 B, `.rela.dyn` 76,776 B, `.plt` 1,152 B, `.eh_frame`
172,284 B.

All 7 build-path checks pass (`analysis/perf/ps4_build_path.json`): configure
rc=0, build rc=0, sample is ELF64 x86-64 DYN, object is ELF64 x86-64 REL,
archive present, compile commands show the PS4 target.

What it does on console (not executed here): `dg_perf_ps4_sample` constructs a
`dg::core::Telemetry` (optional `--telemetry-file`) and a `PerfHarness` with
`workload=ps4-link-sample`, `target=ps4-build-path`,
`backend=ps4-elf-link-only`, 1280x720, `emit_frames=false`, emits
`PERF_SESSION` + zero-frame summary/`PERF_BUDGET`, and prints the ring buffer
to stdout. `[PENDING-HARDWARE]` console execution, real PS4 frame times,
memory counters and GPU backend parity. This is a build-path/link proof, not
a console performance baseline.

Also relevant for the PS4 path:

- `dg_runtime_app`/`dg_runtime` are host-only; CMake skips the runtime app
  shell on PS4 because it requires the full root module set. Wiring the p81
  harness into the real PS4 runtime entry (p28/p24) is follow-up work; the
  API and link path are ready.
- `query_process_memory()` uses Windows `GetProcessMemoryInfo` or Linux
  `/proc/self/status`; on PS4 it returns `available=false` and zero RSS
  (no host API). A PS4 system-memory hook can be added there later; declared
  memory categories still work via `MemoryAccountant`.

## 8. Hooks for p34 / p28 / p29

**In-process API** (`#include "dg/perf/perf_harness.hpp"`, link `dg_perf`):

```cpp
dg::perf::PerfHarnessConfig cfg;
cfg.workload = "gameplay";
cfg.target = "ps4";
cfg.backend = "gnm";
cfg.width = 1280; cfg.height = 720;
dg::perf::PerfHarness perf(*telemetry, cfg);   // Telemetry& already exists
perf.emit_begin();                              // PERF_SESSION

perf.frames().begin_frame();
{
  auto s = perf.frames().time_stage(dg::perf::FrameStage::Update);
  // ... real update work ...
}
{
  auto s = perf.frames().time_stage(dg::perf::FrameStage::RenderRecord);
  // ... record commands, then:
  dg::perf::DrawCounters d;                     // from renderer stats
  perf.frames().set_current_draws(d);
}
perf.memory().set(dg::core::MemoryCategory::Textures, texture_bytes);
perf.memory().set_video_active(true);           // toggles total video budget
perf.resources().set(dg::perf::ResourceKind::Mesh, "sm_name", bytes);
{ auto l = perf.loads().time("manifest", "stream", bytes, 1.0, 3.0); /* read */ }
perf.frames().end_frame();                      // emits PERF_FRAME (opt) + summary stats
perf.emit_summary();                            // PERF_* summaries + PERF_BUDGET
```

**Runtime CLI**: `dg_runtime ... --perf --telemetry-file <log>` (requires
telemetry enabled; `--no-telemetry` yields no `PERF_*` records). `--perf` is
off by default and leaves deterministic trace/framebuffer hashes unchanged.

**Analyzer / device pipeline** (`p29`/`p34`): `perf_report.py` accepts any
telemetry log containing `PERF_*` records (normal `dg_telemetry` lines are
ignored/counted), including device `logs/telemetry.log` once the runtime app
shell emits `--perf` records on console:

```powershell
python tools\ps4\perf\perf_report.py analysis\perf\runs\*.log `
  --json-out build\perf_report.json --md-out build\perf_report.md `
  --title "PS4 performance report"
```

For one log with multiple sessions it emits one entry per `PERF_SESSION`;
structural vs budget failures are separated in JSON (`structural_errors`,
`budget_failed`). Console hardware runs should be treated as canonical PS4
baselines; host numbers in this document remain host-only.

**Budget comparison** (`p34`): use `dg::perf::base_ps4_budget_profile()` or the
same constants in `analysis/perf/memory_footprint_model.json`
(`budget_profile.categories` and `totals`); the model cross-check ensures
both agree. Load/stream timings use `LoadProfiler` budgets (1.0/3.0 ms) and
can be compared against startup budgets in `docs/ps4/runtime_constraints.md`
section 6.4.

**Known gaps / next probes**:

- Run on PS4 hardware: `dg_perf_ps4_sample` (build-path smoke), then link
  `dg_perf` into the real PS4 runtime entry and run representative gameplay /
  UI / video scenes with GNM enabled (`-DDG_RENDER_PS4_GNM=ON` + OpenOrbis GNM
  libraries installed) to capture real frame/stage/memory/load baselines.
- `p29`: schedule `PERF_MEMORY_TOTAL`/`PERF_MEMORY` records on console with the
  runtime session; current `MEMORY_TOTAL` telemetry markers exist separately
  from `PERF_*` memory snapshots.
- `p34`: regenerate `analysis/bundle/manifest.json` video entries from
  prepared movies (or record the source decision) to clear the 258.4 MB delta;
  then re-run `memory_footprint_model.py`.
- Host workloads do not decode original game assets or run the full game
  loop; the memory model covers total asset sizes, while runtime working-set
  peak measurement requires the wired runtime and console/host full-scene runs.
- OpenGNM is absent in this environment; the PS4 build path used the nullptr
  GCM stub for the render module (not used by `dg_perf`).

## 9. Reproduce

```powershell
# Host build (MinGW g++ 14.2, Ninja, Release, tests on) - sibling build dir
cmake -S C:\dgps4-a60\repo -B C:\dgps4-a60\build-p81 -G Ninja `
  -DCMAKE_BUILD_TYPE=Release -DDG_BUILD_TESTS=ON `
  -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe
cmake --build C:\dgps4-a60\build-p81 -j 4
ctest --test-dir C:\dgps4-a60\build-p81 -R "dg_perf_tests|dg_runtime_app_tests|dg_runtime_cli" --output-on-failure

# Host baselines (3 repeats; writes analysis/perf/host_baselines.* and runs/*.log)
python tools\ps4\perf\run_perf_baseline.py `
  --build-dir C:\dgps4-a60\build-p81 --out-dir C:\dgps4-a60\repo\analysis\perf

# Memory footprint model (cross-checked against a compiled PERF_MEMORY log)
python tools\ps4\perf\memory_footprint_model.py `
  --out-dir C:\dgps4-a60\repo\analysis\perf `
  --budget-log C:\dgps4-a60\repo\analysis\perf\runs\render_2d_batch_software_run1.log

# PS4 build-path evidence (OpenOrbis toolchain; no console execution)
python tools\ps4\perf\ps4_build_path.py `
  --toolchain <OpenOrbis PS4Toolchain root> `
  --clang-dir "C:\Program Files\LLVM\bin" `
  --build-dir C:\dgps4-a60\build-p81-ps4 `
  --out-dir C:\dgps4-a60\repo\analysis\perf

# Single-log analyzer
python tools\ps4\perf\perf_report.py analysis\perf\runs\runtime_session_software_run1.log
```

Committed evidence (LF-normalized; scripts write `newline="\n"` so hashes are
stable across checkouts): `analysis/perf/host_baselines.json` (560,529 B,
SHA-256 `84b9054c30e42476e9ce2e9607bfdb70ce8cd0633fbf11152cafd441dca89476`),
`analysis/perf/host_baselines.md` (30,766 B, SHA-256
`2ebc9c19cbf76cce6a341ae81c2cdf1c62cb0e35717fbafd8f85a209dcb81106`),
`analysis/perf/memory_footprint_model.json` (19,057 B, SHA-256
`d410011a99ac0b61b3de143b6b3d803510c360d634c63f7b58681c94733d68d6`),
`analysis/perf/memory_footprint_model.md` (7,730 B, SHA-256
`d1f433fcfd6017cb84d54ada90302d7205a8bef5bdd1f8e813f27789825a1394`),
`analysis/perf/ps4_build_path.json` (25,032 B, SHA-256
`ad5319e5cce06cbbb8aefeb2b4cc43794df6e7705b424cae1a700ca58d905bb6`),
`analysis/perf/ps4_build_path.md` (6,737 B, SHA-256
`e726411de7bdb60fecd4f36e1bc9281d8194ccb9a3fc36a3ecb2ea60e234030d`).
The 18 raw run logs live in `analysis/perf/runs/` (generated output, matched by
the repository's `*.log` ignore rule, so regenerated rather than committed);
`host_baselines.json` records each run's `log_sha256` and command. Three
runtime software runs are budget-failed findings, all structurally valid.
