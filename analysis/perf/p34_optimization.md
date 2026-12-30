# p34 optimization evidence - software rasterizer hot paths

- schema: `dg.perf.p34_optimization/1`
- labels: host = `[MEASURED-HOST]`; trace parity = `[CONFIRMED]`; PS4 build-path = `[CONFIRMED]` (build only); PS4 console runtime = `[PENDING-HARDWARE]`
- scope: bit-identical `src/render/software_backend.cpp` fast paths vs unoptimized p81 baseline, measured on the Windows developer VM with `dg_runtime --perf` and `dg_perf_harness`

## runtime-session (real `dg_runtime --perf`, 120 ticks, software backend)

| Resolution | Before mean / p95 / max ms | After mean / p95 / max ms | Mean speedup | Mean reduction | render_record before -> after mean ms | Budget before -> after (ok/warn/fail) |
|---|---:|---:|---:|---:|---:|---|
| 640x360 | 3.439 / 3.936 / 4.754 | 0.593 / 0.761 / 1.390 | 5.80x | 82.8% | 3.434 -> 0.587 | 1/5/0 -> 1/0/0 |
| 1280x720 | 12.653 / 13.082 / 13.976 | 1.717 / 1.786 / 2.583 | 7.37x | 86.4% | 12.648 -> 1.713 | 0/120/120 -> 1/0/0 |
| 1920x1080 | 28.322 / 29.480 / 30.419 | 3.534 / 3.804 / 5.421 | 8.01x | 87.5% | 28.314 -> 3.530 | 0/240/120 -> 1/5/0 |

All timings in ms per frame. Host VM only; not PS4 console numbers.

## render-2d-batch (`dg_perf_harness`, 240 frames, 96 draws/frame, software)

| Resolution | Before mean / p95 / max ms | After mean / p95 / max ms | Mean speedup | Mean reduction | render_record before -> after mean ms | Budget before -> after (ok/warn/fail) |
|---|---:|---:|---:|---:|---:|---|
| 640x360 | 2.912 / 3.114 / 3.185 | 1.292 / 1.367 / 2.106 | 2.25x | 55.6% | 2.912 -> 1.292 | 1/0/0 -> 1/0/0 |
| 1280x720 | 3.295 / 3.416 / 4.766 | 1.444 / 2.281 / 3.232 | 2.28x | 56.2% | 3.295 -> 1.444 | 1/4/0 -> 1/0/0 |
| 1920x1080 | 4.025 / 4.220 / 5.778 | 1.322 / 1.354 / 1.567 | 3.04x | 67.2% | 4.025 -> 1.322 | 1/84/0 -> 1/0/0 |

All timings in ms per frame. Host VM only; not PS4 console numbers.

## Auxiliary workloads (host, unchanged code paths / controls)

| Workload | Runs | Before frame mean ms (median) | After frame mean ms (median) | Audio stage before -> after mean ms | Load (all) p99 before -> after ms |
|---|---:|---:|---:|---:|---:|
| audio-mix | 3 | 0.144 | 0.142 | 0.143 -> 0.141 | 0.000 -> 0.000 |
| asset-load | 3 | 0.000 | 0.000 | - -> - | 0.918 -> 0.890 |

- `audio-mix` per-run frame mean: base 0.144, 0.165, 0.144 ms; final 0.142, 0.141, 0.150 ms.
- `asset-load` per-run frame mean: base 0.000, 0.000, 0.000 ms; final 0.000, 0.000, 0.000 ms.
- `asset-load` per-run load (all) p99: base 0.918, 0.877, 0.921 ms; final 0.890, 0.894, 0.873 ms.

`audio-mix` mixes 32 active voices x 240 blocks of 1024 frames. `asset-load` reads 65 repo data/manifest files (17,379,624 B) from the host filesystem. p34 does not modify either code path; both remain far inside their stage targets (audio < 0.5 ms, streaming < 1 ms) and deltas are host scheduling noise.

## Null-backend control (`dg_runtime --perf`, final build)

| Resolution | Frame mean / p95 / max ms | render_record mean ms | Budget (ok/warn/fail) |
|---|---:|---:|---|
| 640x360 | 0.020 / 0.013 / 0.629 | 0.017 | 1/0/0 |
| 1280x720 | 0.021 / 0.015 / 0.690 | 0.017 | 1/0/0 |
| 1920x1080 | 0.039 / 0.102 / 1.067 | 0.031 | 1/0/0 |

Null backend skips rasterization; it bounds runtime/UI/audio loop overhead.

## Deterministic trace parity (CONFIRMED)

| Resolution | Base trace SHA-256 | Final trace SHA-256 | Bytes | Identical |
|---|---|---|---:|---|
| 640x360 | `2ad3a98236d7fc70f389a0f54a29a58910216d984b2bd3064f187285f93415b2` | `2ad3a98236d7fc70f389a0f54a29a58910216d984b2bd3064f187285f93415b2` | 25409 | yes |
| 1280x720 | `940cc3c3129aab05742929f1a1313513e906bdb58d6251e007d0839e56410ef6` | `940cc3c3129aab05742929f1a1313513e906bdb58d6251e007d0839e56410ef6` | 25412 | yes |
| 1920x1080 | `94d98bd1d8cffa6848e7cf3eeefcebfbac1f1e056deba266791320662483c8f5` | `94d98bd1d8cffa6848e7cf3eeefcebfbac1f1e056deba266791320662483c8f5` | 25415 | yes |

Same command, seed, ticks and resolution produce byte-identical deterministic runtime trace text before and after optimization.

## Frame pacing and headroom (host software backend, final build)

| Resolution | Frame mean / max ms | 60 fps mean headroom ms | Worst-frame headroom ms | Fits 60 fps budget (mean/all) | render_record mean / max ms | Within 60 fps target (mean) / cap (all) | Within 30 fps target (mean) / cap (all) |
|---|---:|---:|---:|---|---:|---|---|
| 640x360 | 0.593 / 1.390 | 16.074 | 15.277 | yes/yes | 0.587 / 1.357 | yes/yes | yes/yes |
| 1280x720 | 1.717 / 2.583 | 14.950 | 14.084 | yes/yes | 1.713 / 2.541 | yes/yes | yes/yes |
| 1920x1080 | 3.534 / 5.421 | 13.133 | 11.246 | yes/yes | 3.530 / 5.417 | yes/yes | yes/yes |

Targets from `docs/ps4/runtime_constraints.md` section 5.1: 60 fps frame period 16.667 ms (render_record target 4 / cap 7 ms), 30 fps period 33.333 ms (render target 8 / cap 12 ms). Host measurements exclude vsync/present blocking; PS4 GNM timings remain PENDING-HARDWARE.

## PS4 build-path summary (CONFIRMED build only; console runtime PENDING-HARDWARE)

- p81 perf harness PS4 sample (`analysis/perf/ps4_build_path.json`): ok=True, checks=7/7
- `dg_perf_archive`: kind=ar_archive, bytes=161474, sha256=`8e29e255ebb8846252778712ed26fbe2a6c47f1ae64d76813b196631dc419cc8`
- `dg_perf_object`: kind=elf, bytes=155320, sha256=`aa32e747cceabdb3f308eecd36680c22a433561fe370b69bcdab702ea9bcb14a`
- `ps4_sample_elf`: kind=elf, bytes=2063024, sha256=`1eef87e1abc803a4e4c60e57ef478cc490ddf61b1d4ce9e47de01a0ae35604c6`
- `ps4_sample_object`: kind=elf, bytes=13192, sha256=`383233e82247cbe272aa3c7af35e80036ddfd4c0938e43be084442dab9d04e1e`
- p34 optimized `dg_render` PS4 compile evidence is recorded separately in `analysis/perf/p34_ps4_build_evidence.json` (relocatable ELF object + archive; not executed on hardware).
- PS4 console frame/memory numbers: `[PENDING-HARDWARE]`; no PS4 console is attached to the fleet. See `reports/tasks/p34.md` for the exact console probe commands.

## Reproduction commands (templates)

- `dg_runtime.exe --ticks 120 --backend software --width W --height H --perf --telemetry-file <log> --trace <trace>`
- `dg_runtime.exe --ticks 120 --backend null --width W --height H --perf --telemetry-file <log>`
- `dg_perf_harness.exe --workload render-2d-batch --backend software --width W --height H --frames 240 --no-frame-lines --telemetry-file <log>`
- `dg_perf_harness.exe --workload audio-mix --blocks 240 --no-frame-lines --telemetry-file <log>`
- `dg_perf_harness.exe --workload asset-load --repo-root <repo> --no-frame-lines --telemetry-file <log>`

Regenerate this report: `python tools/ps4/perf/p34_compare.py --runs-dir analysis/perf/p34_runs --json-out analysis/perf/p34_optimization.json --md-out analysis/perf/p34_optimization.md`
