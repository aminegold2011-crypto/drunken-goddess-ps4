# PS4 performance and memory tuning (p34, wave 5)

Scope: performance/memory tuning for the 720p/1080p 30/60 fps target on base
PS4 (8 GiB unified memory, 5 GiB game pool). This page complements
`docs/ps4/performance_baselines.md` (p81) with the p34 rasterizer optimization,
paired before/after host measurements, frame-pacing/memory/video/audio budget
findings, and the PS4 cross-build status. All original assets and recovered
logic stay unchanged; tuning is limited to measured hot paths and
deterministic budget tooling.

Evidence labels:

- `[MEASURED-HOST]` measured on the Windows developer VM with the Release
  host build (`g++ 14.2.0`, Ninja, `CMAKE_BUILD_TYPE=Release`). These are not
  PS4 console numbers.
- `[CONFIRMED]` byte-identical output, hashes, or build artifacts verified
  directly from committed evidence/tools.
- `[DERIVED]` arithmetic recomputed from committed manifests or
  `docs/ps4/runtime_constraints.md` constants.
- `[MODEL]` analytical projection/discrete-event simulation, not a hardware
  measurement.
- `[PENDING-HARDWARE]` requires a PS4 console run; no console is attached to
  the fleet.

## 1. Optimization delivered

`src/render/software_backend.cpp` gained bit-identical scalar/SSE2/LUT fast
paths for the software rasterizer hot paths (texture sampling, blending, span
fill, and related per-pixel operations). No gameplay/UI state, draw order, or
format changes were made.

`tests/render/test_software_backend_parity.cpp` cross-checks the original
reference computation against the optimized paths with randomized inputs
(825 checks, 0 failures on the committed build; also covered by CTest
`software_backend_parity`).

Artifacts:

| Item | Path |
|---|---|
| Optimized rasterizer | `src/render/software_backend.cpp` |
| Randomized parity test | `tests/render/test_software_backend_parity.cpp` |
| Deterministic comparison tool | `tools/ps4/perf/p34_compare.py` |
| Committed raw telemetry + traces | `analysis/perf/p34_runs/` (33 files, 690,737 B) |
| Before/after evidence | `analysis/perf/p34_optimization.{json,md}` |
| PS4 cross-build evidence | `analysis/perf/p34_ps4_build_evidence.{json,md}` |
| Helper budget model (agent-34) | `analysis/perf/p34_agent34_resolution_budget.{json,md}` |

## 2. Host before/after measurements `[MEASURED-HOST]`

Base = unoptimized p81 software backend binary; Final = p34 optimized build.
All commands were run in alternating base/final pairs on the same VM session;
the raw logs are committed under `analysis/perf/p34_runs/` and summarised by
`tools/ps4/perf/p34_compare.py`.

### 2.1 Runtime session (`dg_runtime --ticks 120 --backend software --perf`)

| Resolution | Frame mean before -> after (ms) | Speedup / reduction | Frame max before -> after (ms) | `render_record` mean before -> after (ms) | Budget (ok/warn/fail) before -> after |
|---|---|---|---|---|---|
| 640x360 | 3.439 -> 0.593 | 5.80x / 82.8% | 4.754 -> 1.390 | 3.434 -> 0.587 | 1/5/0 -> 1/0/0 |
| 1280x720 | 12.653 -> 1.717 | 7.37x / 86.4% | 13.976 -> 2.583 | 12.648 -> 1.713 | 0/120/120 -> 1/0/0 |
| 1920x1080 | 28.322 -> 3.534 | 8.01x / 87.5% | 30.419 -> 5.421 | 28.314 -> 3.530 | 0/240/120 -> 1/5/0 |

Interpretation:

- Before optimization, 720p failed the 16.667 ms frame budget on all 120
  frames and 1080p failed on all 120 frames; after optimization, mean frame
  times are 1.717 ms and 3.534 ms, zero frame-budget/hard-cap failures.
- 1080p final reports 5 `stage_over_target` warnings because 5 of 120
  `render_record` samples exceeded the 4.0 ms 60 fps render target (max
  5.421 ms), still under the 7.0 ms cap (0 `stage_over_cap`). The budget verdict
  is `ok=1 failures=0` with warnings only.
- Draw counts are unchanged (`draw_calls_mean=43.467`, `max=51` on runtime;
  96/frame on `render-2d-batch`), well below the 400 target / 1,000 cap.
- Null-backend control (`rt_null_*`, final build): mean 0.020 / 0.021 / 0.039
  ms at 640x360 / 720p / 1080p, bounding runtime/UI/audio loop overhead.

### 2.2 Render batch (`dg_perf_harness --workload render-2d-batch --frames 240`)

| Resolution | Frame mean before -> after (ms) | Speedup / reduction | Frame max before -> after (ms) | Budget (ok/warn/fail) before -> after |
|---|---|---|---|---|
| 640x360 | 2.912 -> 1.292 | 2.25x / 55.6% | 3.185 -> 2.106 | 1/0/0 -> 1/0/0 |
| 1280x720 | 3.295 -> 1.444 | 2.28x / 56.2% | 4.766 -> 3.232 | 1/4/0 -> 1/0/0 |
| 1920x1080 | 4.025 -> 1.322 | 3.04x / 67.2% | 5.778 -> 1.567 | 1/84/0 -> 1/0/0 |

The batch workload uses 240 frames x 96 batched quad draws with 8 procedural
128x128 RGBA8 textures; it isolates command recording/batching plus software
rasterization. All final runs pass with zero warnings.

### 2.3 Trace parity `[CONFIRMED]`

The same seed/ticks/resolution produce byte-identical deterministic runtime
trace files before and after optimization:

| Resolution | Trace bytes | SHA-256 (base = final) |
|---|---:|---|
| 640x360 | 25,409 | `2ad3a98236d7fc70f389a0f54a29a58910216d984b2bd3064f187285f93415b2` |
| 1280x720 | 25,412 | `940cc3c3129aab05742929f1a1313513e906bdb58d6251e007d0839e56410ef6` |
| 1920x1080 | 25,415 | `94d98bd1d8cffa6848e7cf3eeefcebfbac1f1e056deba266791320662483c8f5` |

### 2.4 Unchanged controls (`audio-mix`, `asset-load`)

Three alternating host runs per side (medians):

| Workload | Runs | Base frame mean (ms) | Final frame mean (ms) | Base -> final key metric |
|---|---:|---:|---:|---|
| audio-mix (32 voices x 240 blocks) | 3 | 0.144 | 0.142 | audio stage mean 0.143 -> 0.141 ms |
| asset-load (65 files, 17,379,624 B) | 3 | 0.000 | 0.000 | load-all p99 0.918 -> 0.890 ms; 17/17 budgeted stream events within target/cap |

p34 does not modify the audio mixer or loader; these control workloads remain
inside budget (`audio` target 0.5 ms / cap 1.5 ms, streaming target 1.0 ms /
cap 3.0 ms) and their small deltas are host scheduling noise.

### 2.5 Startup and host memory telemetry `[MEASURED-HOST]`

Host `startup_complete` milestone (`dg_runtime --ticks 120 --perf`) improved
because startup includes an initial rendered frame:

| Resolution | Startup before -> after (ms) | Host process RSS peak after (B) | Telemetry `render_targets` current/peak (B) |
|---|---:|---:|---:|
| 640x360 | 499 -> 150 | 22,077,440 | 921,600 |
| 1280x720 | 1,609 -> 299 | 23,519,232 | 3,686,400 |
| 1920x1080 | 3,502 -> 528 | 28,295,168 | 8,294,400 |

All final host startup times are below the 1,500 ms app-side target in
`docs/ps4/runtime_constraints.md` section 6.4, but host filesystem/CPU speed is
not PS4 hardware (PS4 startup phases remain `[PENDING-HARDWARE]`).

### 2.6 Host 30/60 fps headroom `[MEASURED-HOST]`

Final software runtime sessions against the section 5.1 budgets (frame 60 fps
16.667 ms, 30 fps cap 33.333 ms; `render_record` 60 fps target 4.0 / cap 7.0 ms,
30 fps target 8.0 / cap 12.0 ms):

| Resolution | Mean frame (ms) | Worst frame (ms) | 60 fps mean headroom (ms) | Worst-frame 60 fps headroom (ms) | `render_record` mean / max (ms) | 60 fps render target/cap | 30 fps render target/cap |
|---|---:|---:|---:|---:|---:|---|---|
| 640x360 | 0.593 | 1.390 | 16.074 | 15.277 | 0.587 / 1.357 | pass / pass | pass / pass |
| 1280x720 | 1.717 | 2.583 | 14.950 | 14.084 | 1.713 / 2.541 | pass / pass | pass / pass |
| 1920x1080 | 3.534 | 5.421 | 13.133 | 11.246 | 3.530 / 5.417 | pass / pass | pass / pass |

Host runs exclude vsync/present blocking. They establish that the CPU-side
software path no longer consumes the 30/60 fps frame budgets on the developer
VM; actual PS4 GNM/Vulkan presentation, GPU fill, and hardware frame pacing
remain `[PENDING-HARDWARE]`.

Host timing varies across VM sessions/CPU frequency states: an earlier paired
p34 session on the same VM measured base -> final 640x360 runtime mean
5.48 -> 0.74 ms and 1080p 46.81 -> 5.07 ms, and the helper baseline measured
720p 20.859 ms / 1080p 46.893 ms unoptimized. The committed `p34_runs` matrix
is the authoritative reproducible dataset; ratios vary with host noise while
the ordering and budget conclusions are stable.

## 3. Frame pacing, memory, audio and video budgets `[DERIVED]` / `[MODEL]`

The helper tool `tools/ps4/perf/p34_resolution_budget.py` (28/28 checks pass,
`analysis/perf/p34_agent34_resolution_budget.{json,md}`) models the base PS4
profile (5 GiB game pool) and validates 720p/1080p targets beyond the rasterizer:

### 3.1 Render targets

| Resolution | Base layout (3x RGBA8 scanout + RGBA8 UI/compose + D24S8) | With separate RGBA8 scene RT | 40 MiB target / 64 MiB cap |
|---|---:|---:|---|
| 1280x720 | 18,432,000 B (17.578 MiB) | 22,118,400 B (21.094 MiB) | both fit target |
| 1920x1080 | 41,472,000 B (39.551 MiB) | 49,766,400 B (47.461 MiB) | base fits target by 471,040 B; +scene over target by 7,823,360 B, under cap by 17,342,464 B |

Decision: keep the base 5-surface layout at 1080p (no extra full-resolution
scene RT) unless the render owner signs off on raising the 40 MiB target.

### 3.2 AudioOut ring and audio budgets

- Recommended 1024-frame x 4 S16LE ring = 16,384 B (85.333 ms latency,
  64.0 ms jitter tolerance), 0.033% of the 48 MiB audio target.
- Sub-budget caps 32 + 24 + 8 = 64 MiB already equal the 64 MiB category cap;
  adding the AudioOut ring exceeds the cap by 16,384 B unless the ring is
  charged inside a sub-budget or caps are trimmed. **Open doc/footprint
  decision.**
- Audio manifests total ~990 MB vs the 64 MiB cap; streaming is mandatory.
  p81 footprint lists 988,820,236 B total, 369,301,386 B on-demand,
  619,518,850 B streamed. A 16 MiB BGM/voice ring at 160 kbps gives 3.2768 s
  per 64 KiB read and 1.22 reads/s for 4 concurrent streams.

### 3.3 Video decode ring and prepared movies

- NV12 frame: 720p 1,382,400 B; 1080p 3,110,400 B (1.5 B/px).
- 12x 1080p NV12 ring = 37,324,800 B (35.596 MiB) of the 96 MiB video target
  (63,338,496 B headroom); max pure-frame slots within target/cap are 32/43 at
  1080p and 72/97 at 720p.
- Prepared movies manifest (wave-5 uniform720 pin `370f53cf...`, 292,017 B): 85
  files at 1280x720 High@L4.0, 118,386,369 B (112.90 MiB), 354.183 s, average
  2.674 Mbps; largest output 20,693,764 B (`T_PRERENDER_OP_JP.mp4`). Max
  movie read 1.283 MB/s = 6.42% of the 20 MB/s HDD target; 2 s look-ahead
  buffer 2,566,466 B (4 s: 5,132,931 B). `p34_agent34_resolution_budget`
  checks report `videos=85 total_bytes=118386369 duration=354.183332 s
  avg=2.674013 Mbps` (fix11 pin refresh; the historical 165,744 B
  `1df0c144...` action manifest measured 376,766,973 B / 8.510 Mbps and is
  superseded).
- **Manifest mismatch resolved:** bundle-manifest video total is 118,386,369 B
  and uniform720 prepared outputs total 118,386,369 B (delta 0 B);
  `memory_footprint_model` warning `video_bundle_matches_prepared_movies` is
  now `ok=true` and the model reports 0 warnings.

### 3.4 Texture pool and staging

- Packed textures total 1,138,178,129 B = 70.75% of the 768 MiB target /
  94.34% of the 1,024 MiB cap; forced preload 120,628,544 B (115.04 MiB:
  71,345,472 B bundle preload + 49,283,072 B font atlas pages); streaming is
  required at the target.
- A 2048x2048 BC7 texture (4 MiB, ~5.58 MiB with mips) yields 12/24 slots in
  64/128 MiB staging rings; using the docs' conservative 8 MiB/upload figure
  yields 8/16 slots.

### 3.5 GPU analytical sanity model `[MODEL]`

At the measured 43.467 mean / 51 max runtime draws and 96 batch draws per
frame, and the public RADV/ps4-kit ~6.2 us per draw reference (2 us for
`vkCmdDrawIndexed` alone), CPU-side draw submission is modeled at 0.269 ms
mean / 0.316 ms max (runtime) and 0.595 ms (batch), within the 4.0 ms render
target. Assumed 8 B/px (colour+depth) and 4x overdraw at 1080p60 is ~2.26% of
an assumed 176 GB/s. This is only a sanity bound; GNM compression, caches,
and console GPU clocks are `[PENDING-HARDWARE]`.

## 4. PS4 build path `[CONFIRMED build only]`

- OpenOrbis PS4Toolchain v0.5.4 (`toolchain-llvm-18.tar.gz`, sha256
  `3c7cd5bb...ab4526`, pinned by p81) compiles the optimized
  `src/render/software_backend.cpp` for
  `--target=x86_64-pc-freebsd12-elf -D__ORBIS__ -D__PS4__ -O3 -DNDEBUG
  -std=c++20`.
- Resulting object (rebuilt 2027-01-01 from current
  `src/render/software_backend.cpp` 33,526 B sha256
  `7179a4b9bd1e7d489be555674b4c7bc6b2637055c674e2eb241871bbc5c929e8`, fixing the
  stale pre-p18 pins): `src/render/CMakeFiles/dg_render.dir/software_backend.cpp.obj`,
  ELF64 REL X86-64, 69,368 B, sha256
  `a0806819063aac1063cd8c42b46b48485150ad3dd48132ab785995cd38a6abba`.
- `lib/libdg_render.a`: 332,436 B, sha256
  `52a726a248d57a51f16d3421dadebd58bd6aa1c1a95dec7bc96edffe4ebc11c0`,
  contains the object.
- `analysis/perf/p34_ps4_build_evidence.{json,md}` records 12/12 checks,
  including the p81 sample (`dg_perf_ps4_sample` ELF 2,063,024 B sha256
  `1eef87e1...604c6`, `libdg_perf.a` 161,474 B) re-verified against the local
  build dir, p81 sample evidence 7/7 checks.
- `DG_RENDER_PS4_GNM=OFF` in this toolchain because the OpenGNM library is not
  present; the PS4 renderer is compiled with the stub path. **Console runtime
  execution, GNM rendering, and all hardware frame/memory numbers remain
  `[PENDING-HARDWARE]`.**

## 5. Open items and next probes

1. **Console measurements (`[PENDING-HARDWARE]`):** run the PS4 720p/1080p
   30/60 fps scene matrix on hardware, capture `PERF_*` telemetry, and feed
   logs to `tools/ps4/perf/perf_report.py`. Replace host-only headroom claims
   with console numbers. No PS4 console is attached to this fleet VM.
2. **Built GNM path:** build with the real OpenGNM backend when available and
   compare GPU fill/present pacing against the analytical model.
3. **Audio cap decision:** charge the 16,384 B AudioOut ring inside a
   sub-budget or trim the 32+24+8 MiB cap sums in
   `docs/ps4/runtime_constraints.md` / footprint model.
4. **1080p scene RT decision:** keep the 39.55 MiB base layout; only add a
   separate scene RT with documented sign-off on the 40 MiB render-target
   target overage.
5. **Manifest mismatch (resolved 2027-01-01, fix11):** bundle video total
   (118,386,369 B) and uniform720 prepared movie outputs (118,386,369 B) now
   agree (delta 0); the footprint model and p34 evidence are refreshed to the
   `370f53cf...` manifest and report zero warnings.
6. **Re-verify on another host build:** host timings vary with CPU state; use
   paired base/final runs and `p34_compare.py` to regenerate
   `p34_optimization.{json,md}` byte-identically.
