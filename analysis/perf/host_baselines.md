# Host performance baselines (p81)

> **HOST-ONLY measurements.** These numbers were produced on the developer
> Windows VM by `dg_perf_harness` and `dg_runtime --perf`. They validate the
> p81 harness and exercise the real host renderer/mixer/file-IO paths against
> the base-PS4 budgets. They are **not** PS4 console FPS or memory numbers;
> console baselines remain PENDING hardware (see `docs/ps4/performance_baselines.md`).

## Host and configuration

- generated (UTC): `2026-12-30T02:02:24Z`
- platform: `Windows-2022Server-10.0.20348-SP0`  machine: `AMD64`
- processor: `AMD64 Family 25 Model 1 Stepping 1, AuthenticAMD`  logical CPUs: `4`
- RAM: 15.99 GiB
- compiler: `g++.exe (x86_64-posix-seh-rev2, Built by MinGW-Builds project) 14.2.0`
- build type: `Release`  python: `3.12.10`
- workload config: render_frames=240, audio_blocks=240, runtime_ticks=120, size=640x360, repeats=3
- overall: **PASS**  runs=18 failed_runs=0 budget_failed_runs=3 deterministic=True
- `budget_failed_runs` counts runs where a measured host value exceeded a
  base-PS4 budget cap; those are reported as findings, not harness failures.

## Summary across workloads (median, min–max across repeats)

| workload | frames | mean ms | p50 ms | p95 ms | p99 ms | max ms | fps | budget ok | warnings | failures |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `render_2d_batch_software` | 240 | 4.806 (4.804–4.834) | 4.799 (4.797–4.809) | 4.915 (4.893–4.918) | 5.080 (4.958–5.484) | 5.142 (5.137–6.027) | 208.06 (206.86–208.14) | 1 | 240 | 0 |
| `render_2d_batch_null` | 240 | 0.003 | 0.003 | 0.003 | 0.003 | 0.004 (0.004–0.005) | 378787.88 (378668.35–379446.64) | 1 | 0 | 0 |
| `audio_mix` | 240 | 0.255 (0.255–0.257) | 0.258 (0.258–0.259) | 0.268 (0.267–0.272) | 0.316 (0.314–0.325) | 0.395 (0.368–0.430) | 3922.40 (3893.78–3925.64) | 1 | 0 | 0 |
| `asset_load` | 0 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.00 | 1 | 0 | 0 |
| `runtime_session_software` | 120 | 6.458 (6.440–6.467) | 6.411 (6.386–6.420) | 6.719 (6.683–6.720) | 7.805 (7.624–7.859) | 7.920 (7.865–8.355) | 154.86 (154.63–155.27) | 0 | 120 | 3 (2–4) |
| `runtime_session_null` | 120 | 0.038 (0.037–0.038) | 0.020 (0.019–0.020) | 0.029 (0.025–0.030) | 0.688 (0.552–0.689) | 1.037 (0.931–1.055) | 26594.57 (26224.35–27177.61) | 1 | 0 | 0 |

## `render_2d_batch_software`

Real dg::render::Renderer software rasterizer: 8 procedural 128x128 RGBA8 textures, 2 pipelines, 96 batched quad draws/frame in 8 texture/pipeline batches.

- command template: `dg_perf_harness --workload render-2d-batch --backend software --width 640 --height 360 --frames 240 --no-frame-lines --telemetry-file <log>`
- repeats: 3  all invariants equal: **True**

### Frame time

| metric | value (median, min–max) |
|---|---:|
| frames | 240 |
| mean ms | 4.806 (4.804–4.834) |
| min ms | 4.676 (4.676–4.677) |
| p50 ms | 4.799 (4.797–4.809) |
| p95 ms | 4.915 (4.893–4.918) |
| p99 ms | 5.080 (4.958–5.484) |
| max ms | 5.142 (5.137–6.027) |
| fps | 208.06 (206.86–208.14) |
| budget ms | 16.667 |
| hard cap ms | 33.333 |
| over budget | 0 |
| over hard cap | 0 |

### Frame stages

| stage | mean ms | p50 ms | p95 ms | p99 ms | max ms | target ms | cap ms | over target | over cap |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| input | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0 | 0 |
| update | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 4.000 | 7.000 | 0 | 0 |
| ui | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0 | 0 |
| render_record | 4.806 (4.804–4.834) | 4.799 (4.797–4.809) | 4.915 (4.892–4.918) | 5.080 (4.958–5.483) | 5.142 (5.137–6.027) | 4.000 | 7.000 | 240 | 0 |
| present | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0 | 0 |
| audio | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.500 | 1.500 | 0 | 0 |
| streaming | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 1.000 | 3.000 | 0 | 0 |

### Draw / command counters

| metric | value |
|---|---:|
| draw calls total | 23040 |
| draw calls mean/frame | 96.000 |
| draw calls max/frame | 96 |
| triangles total | 46080 |
| texture binds total | 1920 |
| texture switches total | 1920 |
| pipeline switches total | 1920 |
| render-target switches total | 240 |
| frames over draw target (400) | 0 |
| frames over draw cap (1000) | 0 |
| frames over tex-switch target (128) | 0 |
| frames over tex-switch cap (256) | 0 |

### Memory accounting (base_ps4_8gb budget profile)

| category | current MiB | peak MiB | target MiB | cap MiB | over target | over cap |
|---|---:|---:|---:|---:|---:|---:|
| executable | 0.00 | 0.00 | 96.00 | 160.00 | 0 | 0 |
| runtime | 0.00 | 0.00 | 48.00 | 96.00 | 0 | 0 |
| gpu_driver | 0.00 | 0.00 | 160.00 | 256.00 | 0 | 0 |
| render_targets | 0.88 | 0.88 | 40.00 | 64.00 | 0 | 0 |
| textures | 0.50 | 0.50 | 768.00 | 1024.00 | 0 | 0 |
| geometry | 0.00 | 0.00 | 192.00 | 256.00 | 0 | 0 |
| audio | 0.00 | 0.00 | 48.00 | 64.00 | 0 | 0 |
| video | 0.00 | 0.00 | 96.00 | 128.00 | 0 | 0 |
| gameplay | 0.00 | 0.00 | 192.00 | 256.00 | 0 | 0 |
| streaming | 0.00 | 0.00 | 96.00 | 128.00 | 0 | 0 |
| file_cache | 0.00 | 0.00 | 32.00 | 64.00 | 0 | 0 |
| **total** | **1.38** | **1.38** | 1672.00 | 2368.00 | 0 | 0 |

- process RSS: peak median 5.62 MiB (available=1); video_active=0

### Resource ledger

| resource | items | MiB | target MiB | cap MiB | over target | over cap |
|---|---:|---:|---:|---:|---:|---:|
| texture | 8 | 0.50 | 768.00 | 1024.00 | 0 | 0 |
| render_target | 1 | 0.88 | 40.00 | 64.00 | 0 | 0 |

### Load / stream summary

| kind | events | bytes | total ms | mean ms | p95 ms | max ms | mean MiB/s | aggregate MiB/s | over target | over cap |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| all | 0 | 0 | 0.000 | 0.000 | 0.000 | 0.000 | 0.00 | 0.00 | 0 | 0 |

Budgeted events: 0 (stream chunk cap 64 KiB); events over target=0, over cap=0.

### Budget verdict counters

| counter | value |
|---|---:|
| ok | 1 |
| warnings | 240 |
| failures | 0 |
| frame_over_budget | 0 |
| frame_over_hard_cap | 0 |
| stage_over_target | 240 |
| stage_over_cap | 0 |
| draw_over_target | 0 |
| draw_over_cap | 0 |
| tex_switch_over_target | 0 |
| tex_switch_over_cap | 0 |
| mem_over_target | 0 |
| mem_over_cap | 0 |
| load_over_target | 0 |
| load_over_cap | 0 |

### Determinism invariants across repeats

| invariant | value | all repeats equal |
|---|---|---|
| `frames` | `240` | True |
| `draw_calls_total` | `23040` | True |
| `draw_calls_max` | `96` | True |
| `tex_switches_total` | `1920` | True |
| `pipe_switches_total` | `1920` | True |
| `over_draw_target` | `0` | True |
| `over_tex_switch_target` | `0` | True |

### Run logs

- repeat 1: `analysis/perf/runs/render_2d_batch_software_run1.log` sha256=`3eb3361c5dd15a5ce609b7f8a8d0dc6f23164d5a2abcb66c38f4c5bb47298bae` frames=240 mean_ms=4.806 status=warn
- repeat 2: `analysis/perf/runs/render_2d_batch_software_run2.log` sha256=`e8beb5f9541f7007880bf98fc22765fd365088bccc2a7cc2717a460713c7805e` frames=240 mean_ms=4.834 status=warn
- repeat 3: `analysis/perf/runs/render_2d_batch_software_run3.log` sha256=`deac55a643ee0941d6346cca73dc26519361a5c4c24d22e4dc8f870750d19791` frames=240 mean_ms=4.804 status=warn

## `render_2d_batch_null`

Real dg::render::Renderer null backend command tracker with the same 96-draw 8-texture/2-pipeline workload (records/validates commands, no rasterization).

- command template: `dg_perf_harness --workload render-2d-batch --backend null --width 640 --height 360 --frames 240 --no-frame-lines --telemetry-file <log>`
- repeats: 3  all invariants equal: **True**

### Frame time

| metric | value (median, min–max) |
|---|---:|
| frames | 240 |
| mean ms | 0.003 |
| min ms | 0.003 |
| p50 ms | 0.003 |
| p95 ms | 0.003 |
| p99 ms | 0.003 |
| max ms | 0.004 (0.004–0.005) |
| fps | 378787.88 (378668.35–379446.64) |
| budget ms | 16.667 |
| hard cap ms | 33.333 |
| over budget | 0 |
| over hard cap | 0 |

### Frame stages

| stage | mean ms | p50 ms | p95 ms | p99 ms | max ms | target ms | cap ms | over target | over cap |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| input | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0 | 0 |
| update | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 4.000 | 7.000 | 0 | 0 |
| ui | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0 | 0 |
| render_record | 0.003 | 0.003 | 0.003 | 0.003 | 0.003 | 4.000 | 7.000 | 0 | 0 |
| present | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0 | 0 |
| audio | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.500 | 1.500 | 0 | 0 |
| streaming | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 1.000 | 3.000 | 0 | 0 |

### Draw / command counters

| metric | value |
|---|---:|
| draw calls total | 23040 |
| draw calls mean/frame | 96.000 |
| draw calls max/frame | 96 |
| triangles total | 46080 |
| texture binds total | 1920 |
| texture switches total | 1920 |
| pipeline switches total | 1920 |
| render-target switches total | 240 |
| frames over draw target (400) | 0 |
| frames over draw cap (1000) | 0 |
| frames over tex-switch target (128) | 0 |
| frames over tex-switch cap (256) | 0 |

### Memory accounting (base_ps4_8gb budget profile)

| category | current MiB | peak MiB | target MiB | cap MiB | over target | over cap |
|---|---:|---:|---:|---:|---:|---:|
| executable | 0.00 | 0.00 | 96.00 | 160.00 | 0 | 0 |
| runtime | 0.00 | 0.00 | 48.00 | 96.00 | 0 | 0 |
| gpu_driver | 0.00 | 0.00 | 160.00 | 256.00 | 0 | 0 |
| render_targets | 0.88 | 0.88 | 40.00 | 64.00 | 0 | 0 |
| textures | 0.50 | 0.50 | 768.00 | 1024.00 | 0 | 0 |
| geometry | 0.00 | 0.00 | 192.00 | 256.00 | 0 | 0 |
| audio | 0.00 | 0.00 | 48.00 | 64.00 | 0 | 0 |
| video | 0.00 | 0.00 | 96.00 | 128.00 | 0 | 0 |
| gameplay | 0.00 | 0.00 | 192.00 | 256.00 | 0 | 0 |
| streaming | 0.00 | 0.00 | 96.00 | 128.00 | 0 | 0 |
| file_cache | 0.00 | 0.00 | 32.00 | 64.00 | 0 | 0 |
| **total** | **1.38** | **1.38** | 1672.00 | 2368.00 | 0 | 0 |

- process RSS: peak median 4.22 MiB (available=1); video_active=0

### Resource ledger

| resource | items | MiB | target MiB | cap MiB | over target | over cap |
|---|---:|---:|---:|---:|---:|---:|
| texture | 8 | 0.50 | 768.00 | 1024.00 | 0 | 0 |
| render_target | 1 | 0.88 | 40.00 | 64.00 | 0 | 0 |

### Load / stream summary

| kind | events | bytes | total ms | mean ms | p95 ms | max ms | mean MiB/s | aggregate MiB/s | over target | over cap |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| all | 0 | 0 | 0.000 | 0.000 | 0.000 | 0.000 | 0.00 | 0.00 | 0 | 0 |

Budgeted events: 0 (stream chunk cap 64 KiB); events over target=0, over cap=0.

### Budget verdict counters

| counter | value |
|---|---:|
| ok | 1 |
| warnings | 0 |
| failures | 0 |
| frame_over_budget | 0 |
| frame_over_hard_cap | 0 |
| stage_over_target | 0 |
| stage_over_cap | 0 |
| draw_over_target | 0 |
| draw_over_cap | 0 |
| tex_switch_over_target | 0 |
| tex_switch_over_cap | 0 |
| mem_over_target | 0 |
| mem_over_cap | 0 |
| load_over_target | 0 |
| load_over_cap | 0 |

### Determinism invariants across repeats

| invariant | value | all repeats equal |
|---|---|---|
| `frames` | `240` | True |
| `draw_calls_total` | `23040` | True |
| `draw_calls_max` | `96` | True |
| `tex_switches_total` | `1920` | True |
| `pipe_switches_total` | `1920` | True |
| `over_draw_target` | `0` | True |

### Run logs

- repeat 1: `analysis/perf/runs/render_2d_batch_null_run1.log` sha256=`aec1d184a35048304214b4a55f30da717b549a90e095619ed367780f257d47ca` frames=240 mean_ms=0.003 status=ok
- repeat 2: `analysis/perf/runs/render_2d_batch_null_run2.log` sha256=`2d80b8d0570ababc96f3228fcb6fd8be13f4f1e729609e763263a2f9dbecd29c` frames=240 mean_ms=0.003 status=ok
- repeat 3: `analysis/perf/runs/render_2d_batch_null_run3.log` sha256=`9ed5e8ed069e51e1017b9844fc5ea05b72aba6937286788418bd887bf31bca34` frames=240 mean_ms=0.003 status=ok

## `audio_mix`

Real dg::audio::Mixer at 48 kHz, 1024-frame stereo blocks, ~32 active voices from synthetic procedural PCM clips (NOT game audio); one block per frame.

- command template: `dg_perf_harness --workload audio-mix --blocks 240 --no-frame-lines --telemetry-file <log>`
- repeats: 3  all invariants equal: **True**

### Frame time

| metric | value (median, min–max) |
|---|---:|
| frames | 240 |
| mean ms | 0.255 (0.255–0.257) |
| min ms | 0.040 |
| p50 ms | 0.258 (0.258–0.259) |
| p95 ms | 0.268 (0.267–0.272) |
| p99 ms | 0.316 (0.314–0.325) |
| max ms | 0.395 (0.368–0.430) |
| fps | 3922.40 (3893.78–3925.64) |
| budget ms | 16.667 |
| hard cap ms | 33.333 |
| over budget | 0 |
| over hard cap | 0 |

### Frame stages

| stage | mean ms | p50 ms | p95 ms | p99 ms | max ms | target ms | cap ms | over target | over cap |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| input | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0 | 0 |
| update | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 4.000 | 7.000 | 0 | 0 |
| ui | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0 | 0 |
| render_record | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 4.000 | 7.000 | 0 | 0 |
| present | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0 | 0 |
| audio | 0.253 (0.252–0.255) | 0.256 (0.256–0.257) | 0.265 (0.265–0.270) | 0.312 (0.300–0.323) | 0.393 (0.339–0.427) | 0.500 | 1.500 | 0 | 0 |
| streaming | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 1.000 | 3.000 | 0 | 0 |

### Draw / command counters

| metric | value |
|---|---:|
| draw calls total | 0 |
| draw calls mean/frame | 0.000 |
| draw calls max/frame | 0 |
| triangles total | 0 |
| texture binds total | 0 |
| texture switches total | 0 |
| pipeline switches total | 0 |
| render-target switches total | 0 |
| frames over draw target (400) | 0 |
| frames over draw cap (1000) | 0 |
| frames over tex-switch target (128) | 0 |
| frames over tex-switch cap (256) | 0 |

### Memory accounting (base_ps4_8gb budget profile)

| category | current MiB | peak MiB | target MiB | cap MiB | over target | over cap |
|---|---:|---:|---:|---:|---:|---:|
| executable | 0.00 | 0.00 | 96.00 | 160.00 | 0 | 0 |
| runtime | 0.00 | 0.00 | 48.00 | 96.00 | 0 | 0 |
| gpu_driver | 0.00 | 0.00 | 160.00 | 256.00 | 0 | 0 |
| render_targets | 0.00 | 0.00 | 40.00 | 64.00 | 0 | 0 |
| textures | 0.00 | 0.00 | 768.00 | 1024.00 | 0 | 0 |
| geometry | 0.00 | 0.00 | 192.00 | 256.00 | 0 | 0 |
| audio | 1.47 | 1.47 | 48.00 | 64.00 | 0 | 0 |
| video | 0.00 | 0.00 | 96.00 | 128.00 | 0 | 0 |
| gameplay | 0.00 | 0.00 | 192.00 | 256.00 | 0 | 0 |
| streaming | 0.00 | 0.00 | 96.00 | 128.00 | 0 | 0 |
| file_cache | 0.00 | 0.00 | 32.00 | 64.00 | 0 | 0 |
| **total** | **1.47** | **1.47** | 1672.00 | 2368.00 | 0 | 0 |

- process RSS: peak median 5.25 MiB (available=1); video_active=0

### Resource ledger

| resource | items | MiB | target MiB | cap MiB | over target | over cap |
|---|---:|---:|---:|---:|---:|---:|
| audio_clip | 8 | 1.46 | 48.00 | 64.00 | 0 | 0 |
| audio_stream | 1 | 0.01 | 48.00 | 64.00 | 0 | 0 |

### Load / stream summary

| kind | events | bytes | total ms | mean ms | p95 ms | max ms | mean MiB/s | aggregate MiB/s | over target | over cap |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| all | 0 | 0 | 0.000 | 0.000 | 0.000 | 0.000 | 0.00 | 0.00 | 0 | 0 |

Budgeted events: 0 (stream chunk cap 64 KiB); events over target=0, over cap=0.

### Budget verdict counters

| counter | value |
|---|---:|
| ok | 1 |
| warnings | 0 |
| failures | 0 |
| frame_over_budget | 0 |
| frame_over_hard_cap | 0 |
| stage_over_target | 0 |
| stage_over_cap | 0 |
| draw_over_target | 0 |
| draw_over_cap | 0 |
| tex_switch_over_target | 0 |
| tex_switch_over_cap | 0 |
| mem_over_target | 0 |
| mem_over_cap | 0 |
| load_over_target | 0 |
| load_over_cap | 0 |

### Determinism invariants across repeats

| invariant | value | all repeats equal |
|---|---|---|
| `frames` | `240` | True |
| `voices_added` | `320` | True |
| `peak_active_voices` | `32` | True |
| `frames_rendered` | `245760` | True |
| `max_abs_sum` | `65799.187` | True |

### Run logs

- repeat 1: `analysis/perf/runs/audio_mix_run1.log` sha256=`bd3ecb504ab2b91dc237593e7a8f05294f851764d020d5665514f349449e2108` frames=240 mean_ms=0.257 status=ok
- repeat 2: `analysis/perf/runs/audio_mix_run2.log` sha256=`047c3fb19c19d3863a927962d0a3520b8975405d75bc5822b46ee4f99c56e8b8` frames=240 mean_ms=0.255 status=ok
- repeat 3: `analysis/perf/runs/audio_mix_run3.log` sha256=`b97f22b3dd2f8338b874d8379e693ef2f23c9c286b96e17474737081a97416b5` frames=240 mean_ms=0.255 status=ok

## `asset_load`

Real file IO: reads every committed file under data/ plus committed analysis manifests, then 64 KiB chunked stream reads of analysis/bundle/manifest.json against the 1.0 ms avg / 3.0 ms spike load budget.

- command template: `dg_perf_harness --workload asset-load --repo-root <repo> --no-frame-lines --telemetry-file <log>`
- repeats: 3  all invariants equal: **True**

### Frame time

| metric | value (median, min–max) |
|---|---:|
| frames | 0 |
| mean ms | 0.000 |
| min ms | 0.000 |
| p50 ms | 0.000 |
| p95 ms | 0.000 |
| p99 ms | 0.000 |
| max ms | 0.000 |
| fps | 0.00 |
| budget ms | 16.667 |
| hard cap ms | 33.333 |
| over budget | 0 |
| over hard cap | 0 |

### Frame stages

| stage | mean ms | p50 ms | p95 ms | p99 ms | max ms | target ms | cap ms | over target | over cap |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| input | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0 | 0 |
| update | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 4.000 | 7.000 | 0 | 0 |
| ui | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0 | 0 |
| render_record | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 4.000 | 7.000 | 0 | 0 |
| present | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0 | 0 |
| audio | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.500 | 1.500 | 0 | 0 |
| streaming | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 1.000 | 3.000 | 0 | 0 |

### Draw / command counters

| metric | value |
|---|---:|
| draw calls total | 0 |
| draw calls mean/frame | 0.000 |
| draw calls max/frame | 0 |
| triangles total | 0 |
| texture binds total | 0 |
| texture switches total | 0 |
| pipeline switches total | 0 |
| render-target switches total | 0 |
| frames over draw target (400) | 0 |
| frames over draw cap (1000) | 0 |
| frames over tex-switch target (128) | 0 |
| frames over tex-switch cap (256) | 0 |

### Memory accounting (base_ps4_8gb budget profile)

| category | current MiB | peak MiB | target MiB | cap MiB | over target | over cap |
|---|---:|---:|---:|---:|---:|---:|
| executable | 0.00 | 0.00 | 96.00 | 160.00 | 0 | 0 |
| runtime | 0.00 | 0.00 | 48.00 | 96.00 | 0 | 0 |
| gpu_driver | 0.00 | 0.00 | 160.00 | 256.00 | 0 | 0 |
| render_targets | 0.00 | 0.00 | 40.00 | 64.00 | 0 | 0 |
| textures | 0.00 | 0.00 | 768.00 | 1024.00 | 0 | 0 |
| geometry | 0.00 | 0.00 | 192.00 | 256.00 | 0 | 0 |
| audio | 0.00 | 0.00 | 48.00 | 64.00 | 0 | 0 |
| video | 0.00 | 0.00 | 96.00 | 128.00 | 0 | 0 |
| gameplay | 7.01 | 7.01 | 192.00 | 256.00 | 0 | 0 |
| streaming | 0.06 | 0.06 | 96.00 | 128.00 | 0 | 0 |
| file_cache | 0.00 | 0.00 | 32.00 | 64.00 | 0 | 0 |
| **total** | **7.07** | **7.07** | 1672.00 | 2368.00 | 0 | 0 |

- process RSS: peak median 7.74 MiB (available=1); video_active=0

### Resource ledger

| resource | items | MiB | target MiB | cap MiB | over target | over cap |
|---|---:|---:|---:|---:|---:|---:|
| data | 42 | 7.01 | 192.00 | 256.00 | 0 | 0 |
| other | 6 | 8.50 | 48.00 | 96.00 | 0 | 0 |

### Load / stream summary

| kind | events | bytes | total ms | mean ms | p95 ms | max ms | mean MiB/s | aggregate MiB/s | over target | over cap |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| all | 65 | 17379624 | 6.416 (6.136–7.577) | 0.099 (0.094–0.117) | 0.418 (0.340–0.486) | 1.184 (1.169–1.263) | 4002.61 (2589.01–4083.06) | 2583.27 (2187.56–2701.28) | 0 | 0 |

Budgeted events: 17 (stream chunk cap 64 KiB); events over target=0, over cap=0.

### Budget verdict counters

| counter | value |
|---|---:|
| ok | 1 |
| warnings | 0 |
| failures | 0 |
| frame_over_budget | 0 |
| frame_over_hard_cap | 0 |
| stage_over_target | 0 |
| stage_over_cap | 0 |
| draw_over_target | 0 |
| draw_over_cap | 0 |
| tex_switch_over_target | 0 |
| tex_switch_over_cap | 0 |
| mem_over_target | 0 |
| mem_over_cap | 0 |
| load_over_target | 0 |
| load_over_cap | 0 |

### Determinism invariants across repeats

| invariant | value | all repeats equal |
|---|---|---|
| `files` | `42` | True |
| `data_bytes` | `7351572` | True |
| `manifests` | `8916427` | True |
| `stream_chunks` | `17` | True |
| `stream_bytes` | `1111625` | True |
| `fnv1a64` | `3b07abef80906918` | True |
| `load_events` | `65` | True |

### Run logs

- repeat 1: `analysis/perf/runs/asset_load_run1.log` sha256=`1a5f438ac33bdb9b9aba6620ff785664f510e57ad12de65349f5890ba003e311` frames=0 mean_ms=0.0 status=ok
- repeat 2: `analysis/perf/runs/asset_load_run2.log` sha256=`3006b728e8a3c5ec4e76f18d4d8eb344223f03a5c33363f943a3e7ce151d0762` frames=0 mean_ms=0.0 status=ok
- repeat 3: `analysis/perf/runs/asset_load_run3.log` sha256=`fa5ee4a33a4923b0ff5c1b78a2b195fd82737979a287ecdfbf948c0bc4b260a4` frames=0 mean_ms=0.0 status=ok

## `runtime_session_software`

Real dg_runtime --perf session (boot_logo state) with the software renderer, 120 ticks at 640x360; stages instrumented around input/update/render/audio.

- command template: `dg_runtime --ticks 120 --backend software --width 640 --height 360 --perf --telemetry-file <log>`
- repeats: 3  all invariants equal: **True**

### Frame time

| metric | value (median, min–max) |
|---|---:|
| frames | 120 |
| mean ms | 6.458 (6.440–6.467) |
| min ms | 6.296 (6.295–6.298) |
| p50 ms | 6.411 (6.386–6.420) |
| p95 ms | 6.719 (6.683–6.720) |
| p99 ms | 7.805 (7.624–7.859) |
| max ms | 7.920 (7.865–8.355) |
| fps | 154.86 (154.63–155.27) |
| budget ms | 16.667 |
| hard cap ms | 33.333 |
| over budget | 0 |
| over hard cap | 0 |

### Frame stages

| stage | mean ms | p50 ms | p95 ms | p99 ms | max ms | target ms | cap ms | over target | over cap |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| input | 0.000 | 0.000 | 0.001 | 0.002 (0.001–0.002) | 0.002 (0.002–0.003) | 0.000 | 0.000 | 0 | 0 |
| update | 0.001 | 0.000 | 0.001 (0.000–0.001) | 0.013 (0.010–0.022) | 0.023 (0.023–0.024) | 4.000 | 7.000 | 0 | 0 |
| ui | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0 | 0 |
| render_record | 6.449 (6.432–6.459) | 6.403 (6.376–6.412) | 6.710 (6.669–6.713) | 7.797 (7.609–7.811) | 7.871 (7.825–8.337) | 4.000 | 7.000 | 120 | 3 (2–4) |
| present | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0 | 0 |
| audio | 0.007 | 0.006 | 0.007 (0.007–0.008) | 0.013 (0.011–0.013) | 0.018 (0.013–0.019) | 0.500 | 1.500 | 0 | 0 |
| streaming | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 1.000 | 3.000 | 0 | 0 |

### Draw / command counters

| metric | value |
|---|---:|
| draw calls total | 5216 |
| draw calls mean/frame | 43.467 |
| draw calls max/frame | 51 |
| triangles total | 10432 |
| texture binds total | 0 |
| texture switches total | 0 |
| pipeline switches total | 0 |
| render-target switches total | 0 |
| frames over draw target (400) | 0 |
| frames over draw cap (1000) | 0 |
| frames over tex-switch target (128) | 0 |
| frames over tex-switch cap (256) | 0 |

### Memory accounting (base_ps4_8gb budget profile)

| category | current MiB | peak MiB | target MiB | cap MiB | over target | over cap |
|---|---:|---:|---:|---:|---:|---:|
| executable | 0.00 | 0.00 | 96.00 | 160.00 | 0 | 0 |
| runtime | 0.00 | 0.00 | 48.00 | 96.00 | 0 | 0 |
| gpu_driver | 0.00 | 0.00 | 160.00 | 256.00 | 0 | 0 |
| render_targets | 0.88 | 0.88 | 40.00 | 64.00 | 0 | 0 |
| textures | 0.00 | 0.00 | 768.00 | 1024.00 | 0 | 0 |
| geometry | 0.00 | 0.00 | 192.00 | 256.00 | 0 | 0 |
| audio | 0.00 | 0.00 | 48.00 | 64.00 | 0 | 0 |
| video | 0.00 | 0.00 | 96.00 | 128.00 | 0 | 0 |
| gameplay | 0.00 | 0.00 | 192.00 | 256.00 | 0 | 0 |
| streaming | 0.00 | 0.00 | 96.00 | 128.00 | 0 | 0 |
| file_cache | 0.00 | 0.00 | 32.00 | 64.00 | 0 | 0 |
| **total** | **0.88** | **0.88** | 1672.00 | 2368.00 | 0 | 0 |

- process RSS: peak median 21.15 MiB (available=1); video_active=0

### Load / stream summary

| kind | events | bytes | total ms | mean ms | p95 ms | max ms | mean MiB/s | aggregate MiB/s | over target | over cap |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| all | 0 | 0 | 0.000 | 0.000 | 0.000 | 0.000 | 0.00 | 0.00 | 0 | 0 |

Budgeted events: 0 (stream chunk cap 64 KiB); events over target=0, over cap=0.

### Budget verdict counters

| counter | value |
|---|---:|
| ok | 0 |
| warnings | 120 |
| failures | 3 (2–4) |
| frame_over_budget | 0 |
| frame_over_hard_cap | 0 |
| stage_over_target | 120 |
| stage_over_cap | 3 (2–4) |
| draw_over_target | 0 |
| draw_over_cap | 0 |
| tex_switch_over_target | 0 |
| tex_switch_over_cap | 0 |
| mem_over_target | 0 |
| mem_over_cap | 0 |
| load_over_target | 0 |
| load_over_cap | 0 |

### Determinism invariants across repeats

| invariant | value | all repeats equal |
|---|---|---|
| `ticks_run` | `120` | True |
| `final_state` | `boot_logo` | True |
| `score` | `0` | True |
| `audio_blocks` | `120` | True |
| `trace_sha256` | `2ad3a98236d7fc70f389a0f54a29a58910216d984b2bd3064f187285f93415b2` | True |
| `framebuffer_sha256` | `84cea6df430ae1b51c1f65554f19107634a4f0b3de1e4d9d180933138b5ac117` | True |
| `boot_trace_hash` | `caec8c5e85396d0a` | True |
| `frames` | `120` | True |
| `draw_calls_total` | `5216` | True |

### Run logs

- repeat 1: `analysis/perf/runs/runtime_session_software_run1.log` sha256=`bca7aa747715946a5bb325294d01c8bf6c951ef8fa925472fc401f11c47daa17` frames=120 mean_ms=6.44 status=fail
- repeat 2: `analysis/perf/runs/runtime_session_software_run2.log` sha256=`f48f6fe57c9f14e2e8d7ac94b271b7a5a92252d3d4ea7b6f6b29d11f8588c52e` frames=120 mean_ms=6.458 status=fail
- repeat 3: `analysis/perf/runs/runtime_session_software_run3.log` sha256=`65c95933d4dbc0f526667ea24d8501b3eccb8f6d8b525dd971a6758942c01e64` frames=120 mean_ms=6.467 status=fail

## `runtime_session_null`

Real dg_runtime --perf session with the null render backend, 120 ticks at 640x360.

- command template: `dg_runtime --ticks 120 --backend null --width 640 --height 360 --perf --telemetry-file <log>`
- repeats: 3  all invariants equal: **True**

### Frame time

| metric | value (median, min–max) |
|---|---:|
| frames | 120 |
| mean ms | 0.038 (0.037–0.038) |
| min ms | 0.019 |
| p50 ms | 0.020 (0.019–0.020) |
| p95 ms | 0.029 (0.025–0.030) |
| p99 ms | 0.688 (0.552–0.689) |
| max ms | 1.037 (0.931–1.055) |
| fps | 26594.57 (26224.35–27177.61) |
| budget ms | 16.667 |
| hard cap ms | 33.333 |
| over budget | 0 |
| over hard cap | 0 |

### Frame stages

| stage | mean ms | p50 ms | p95 ms | p99 ms | max ms | target ms | cap ms | over target | over cap |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| input | 0.000 | 0.000 | 0.000 | 0.001 | 0.002 | 0.000 | 0.000 | 0 | 0 |
| update | 0.000 | 0.000 | 0.000 | 0.008 (0.007–0.008) | 0.022 | 4.000 | 7.000 | 0 | 0 |
| ui | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0 | 0 |
| render_record | 0.030 (0.030–0.031) | 0.013 | 0.021 (0.018–0.022) | 0.671 (0.538–0.671) | 0.996 (0.891–1.017) | 4.000 | 7.000 | 0 | 0 |
| present | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0 | 0 |
| audio | 0.006 | 0.006 | 0.006 (0.006–0.007) | 0.008 (0.006–0.011) | 0.013 (0.009–0.028) | 0.500 | 1.500 | 0 | 0 |
| streaming | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 1.000 | 3.000 | 0 | 0 |

### Draw / command counters

| metric | value |
|---|---:|
| draw calls total | 5216 |
| draw calls mean/frame | 43.467 |
| draw calls max/frame | 51 |
| triangles total | 10432 |
| texture binds total | 0 |
| texture switches total | 0 |
| pipeline switches total | 0 |
| render-target switches total | 0 |
| frames over draw target (400) | 0 |
| frames over draw cap (1000) | 0 |
| frames over tex-switch target (128) | 0 |
| frames over tex-switch cap (256) | 0 |

### Memory accounting (base_ps4_8gb budget profile)

| category | current MiB | peak MiB | target MiB | cap MiB | over target | over cap |
|---|---:|---:|---:|---:|---:|---:|
| executable | 0.00 | 0.00 | 96.00 | 160.00 | 0 | 0 |
| runtime | 0.00 | 0.00 | 48.00 | 96.00 | 0 | 0 |
| gpu_driver | 0.00 | 0.00 | 160.00 | 256.00 | 0 | 0 |
| render_targets | 0.88 | 0.88 | 40.00 | 64.00 | 0 | 0 |
| textures | 0.00 | 0.00 | 768.00 | 1024.00 | 0 | 0 |
| geometry | 0.00 | 0.00 | 192.00 | 256.00 | 0 | 0 |
| audio | 0.00 | 0.00 | 48.00 | 64.00 | 0 | 0 |
| video | 0.00 | 0.00 | 96.00 | 128.00 | 0 | 0 |
| gameplay | 0.00 | 0.00 | 192.00 | 256.00 | 0 | 0 |
| streaming | 0.00 | 0.00 | 96.00 | 128.00 | 0 | 0 |
| file_cache | 0.00 | 0.00 | 32.00 | 64.00 | 0 | 0 |
| **total** | **0.88** | **0.88** | 1672.00 | 2368.00 | 0 | 0 |

- process RSS: peak median 20.96 MiB (available=1); video_active=0

### Load / stream summary

| kind | events | bytes | total ms | mean ms | p95 ms | max ms | mean MiB/s | aggregate MiB/s | over target | over cap |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| all | 0 | 0 | 0.000 | 0.000 | 0.000 | 0.000 | 0.00 | 0.00 | 0 | 0 |

Budgeted events: 0 (stream chunk cap 64 KiB); events over target=0, over cap=0.

### Budget verdict counters

| counter | value |
|---|---:|
| ok | 1 |
| warnings | 0 |
| failures | 0 |
| frame_over_budget | 0 |
| frame_over_hard_cap | 0 |
| stage_over_target | 0 |
| stage_over_cap | 0 |
| draw_over_target | 0 |
| draw_over_cap | 0 |
| tex_switch_over_target | 0 |
| tex_switch_over_cap | 0 |
| mem_over_target | 0 |
| mem_over_cap | 0 |
| load_over_target | 0 |
| load_over_cap | 0 |

### Determinism invariants across repeats

| invariant | value | all repeats equal |
|---|---|---|
| `ticks_run` | `120` | True |
| `final_state` | `boot_logo` | True |
| `score` | `0` | True |
| `audio_blocks` | `120` | True |
| `trace_sha256` | `a83cfdff453832d9bf5007c1b37489e76da87321c11ec394d182a92071f95a74` | True |
| `framebuffer_sha256` | `-` | True |
| `boot_trace_hash` | `caec8c5e85396d0a` | True |
| `frames` | `120` | True |
| `draw_calls_total` | `5216` | True |

### Run logs

- repeat 1: `analysis/perf/runs/runtime_session_null_run1.log` sha256=`af6fcedc6beb5a4525e58ccad70b42b027c8979bcca04b6cd8de5486b8e9412e` frames=120 mean_ms=0.038 status=ok
- repeat 2: `analysis/perf/runs/runtime_session_null_run2.log` sha256=`5dcfc1ce9fd79ef5490d2b73168bfbf78ed5f73bc83383a3e53725832d99448f` frames=120 mean_ms=0.037 status=ok
- repeat 3: `analysis/perf/runs/runtime_session_null_run3.log` sha256=`4ebfc8fd5c760f420b9d8720b8dd07b2a54b7fca494528adf49196011ad14b15` frames=120 mean_ms=0.038 status=ok
