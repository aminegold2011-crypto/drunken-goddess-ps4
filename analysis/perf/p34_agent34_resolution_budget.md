# p34 helper — 720p/1080p frame pacing and buffer-budget model

- schema: `dg.perf.p34_resolution_budget/1`
- checks: **28/28 passed** (failed=0)
- resolution validation: `measured`
- console numbers: `PENDING-HARDWARE` (no PS4 console attached; host/model evidence only)

## Budget profile (`base_ps4_8gb`)

- console memory 8589934592 B, game pool 5368709120 B; frame budget 16.667 ms, hard cap 33.333 ms
- totals: video active target/cap = 1853882368/2617245696 B; no video = 1753219072/2483027968 B

## Render targets by resolution

| Target | RGBA8 frame | NV12 frame | 3x scanout+UI+depth | + separate scene RT | Headroom to target (base / +scene) |
|---|---:|---:|---:|---:|---:|
| 720p (1280x720) | 3686400 | 1382400 | 18432000 B (17.578125 MiB) | 22118400 B (21.09375 MiB) | 23511040 B / 19824640 B |
| 1080p (1920x1080) | 8294400 | 3110400 | 41472000 B (39.550781 MiB) | 49766400 B (47.460938 MiB) | 471040 B / -7823360 B |

Target 40 MiB / cap 64 MiB. `3x scanout+UI+depth` = 3 RGBA8 scanout + 1 RGBA8 UI/compose + D24S8 depth.

## AudioOut ring and sub-budgets

| Block frames | Block ms | Ring depth | Ring bytes | Latency ms | Jitter tolerance ms |
|---:|---:|---:|---:|---:|---:|
| 256 | 5.333333 | 3 | 3072 | 16.0 | 10.666667 |
| 256 | 5.333333 | 4 | 4096 | 21.333333 | 16.0 |
| 512 | 10.666667 | 3 | 6144 | 32.0 | 21.333333 |
| 512 | 10.666667 | 4 | 8192 | 42.666667 | 32.0 |
| 1024 | 21.333333 | 3 | 12288 | 64.0 | 42.666667 |
| 1024 | 21.333333 | 4 | 16384 | 85.333333 | 64.0 |

- recommended 1024-frame x 4 ring: 16384 B, 85.333333 ms latency, 64.0 ms jitter tolerance (0.032552% of 48 MiB audio target)
- sub-budgets 46137344 B target / 67108864 B cap; + ring leaves 4177920 B of the 48 MiB target
- 16 MiB BGM/voice streaming ring = 87.381333 s PCM-equivalent; at 160 kbps a 64 KiB read covers 3.2768 s (1.220703 reads/s for 4 streams)

## Video decode ring and prepared movies

| Resolution | NV12 frame | 8 slots | 12 slots | 16 slots | Headroom (12 slots) vs 96 MiB | Max slots target/cap |
|---|---:|---:|---:|---:|---:|---:|
| 720p | 1382400 B | 11059200 B | 16588800 B | 22118400 B | 84074496 B | 72/97 |
| 1080p | 3110400 B | 24883200 B | 37324800 B | 49766400 B | 63338496 B | 32/43 |

- prepared movies: 85 files, 376766973 B, 354.183332 s, avg 8.510101 Mbps, peak 17.72474 Mbps, resolutions {'1280x720': 66, '1320x600': 1, '1920x1080': 18}
- peak read 2.215593 MB/s = 11.077963% of 20 MB/s; 2 s buffer 4431185 B, 4 s buffer 8862370 B

## Texture streaming pool

- pool target 805306368 B (768 MiB) / cap 1073741824 B (1024 MiB)
- footprint packed textures 1138178129 B -> 70.753984% fits at target, 94.338645% at cap; forced preload 115.04 MiB (components: {'bundle_textures_resident_preload_raw_bytes': 71345472, 'font_atlas_pages_bytes': 49283072})
- 2048x2048 BC7 payload 4194304 B, +33% mips 5578424 B; slots in 64/128 MiB staging rings: 12/24; using docs conservative 8 MiB per upload: 8/16

## Frame budgets (ms)

| Target | Period | update t/c | render t/c | audio t/c | streaming t/c | main thread cap | margin target |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1280x720@60 | 16.666667 | 4.0/7.0 | 4.0/7.0 | 0.5/1.5 | 1.0/3.0 | 14.0 | 4.0 |
| 1280x720@30 | 33.333333 | 8.0/12.0 | 8.0/12.0 | 0.5/1.5 | 1.0/3.0 | 24.0 | 4.0 |
| 1920x1080@60 | 16.666667 | 4.0/7.0 | 4.0/7.0 | 0.5/1.5 | 1.0/3.0 | 14.0 | 4.0 |
| 1920x1080@30 | 33.333333 | 8.0/12.0 | 8.0/12.0 | 0.5/1.5 | 1.0/3.0 | 24.0 | 4.0 |

## Host stage compliance (MEASURED-HOST, 640x360)

| Target | Workload | Frame mean/max ms | Within period (mean/max) | render_record mean/max vs t/c |
|---|---|---:|---|---|
| 1280x720@60 | audio_mix | 0.257/0.43 | True/True | 0.0/0.0 vs 4.0/7.0 |
| 1280x720@60 | render_2d_batch_null | 0.003/0.004 | True/True | 0.003/0.003 vs 4.0/7.0 |
| 1280x720@60 | render_2d_batch_software | 4.806/5.137 | True/True | 4.806/5.137 vs 4.0/7.0 |
| 1280x720@60 | runtime_session_null | 0.038/0.931 | True/True | 0.03/0.891 vs 4.0/7.0 |
| 1280x720@60 | runtime_session_software | 6.44/7.92 | True/True | 6.432/7.871 vs 4.0/7.0 |
| 1280x720@30 | audio_mix | 0.257/0.43 | True/True | 0.0/0.0 vs 8.0/12.0 |
| 1280x720@30 | render_2d_batch_null | 0.003/0.004 | True/True | 0.003/0.003 vs 8.0/12.0 |
| 1280x720@30 | render_2d_batch_software | 4.806/5.137 | True/True | 4.806/5.137 vs 8.0/12.0 |
| 1280x720@30 | runtime_session_null | 0.038/0.931 | True/True | 0.03/0.891 vs 8.0/12.0 |
| 1280x720@30 | runtime_session_software | 6.44/7.92 | True/True | 6.432/7.871 vs 8.0/12.0 |
| 1920x1080@60 | audio_mix | 0.257/0.43 | True/True | 0.0/0.0 vs 4.0/7.0 |
| 1920x1080@60 | render_2d_batch_null | 0.003/0.004 | True/True | 0.003/0.003 vs 4.0/7.0 |
| 1920x1080@60 | render_2d_batch_software | 4.806/5.137 | True/True | 4.806/5.137 vs 4.0/7.0 |
| 1920x1080@60 | runtime_session_null | 0.038/0.931 | True/True | 0.03/0.891 vs 4.0/7.0 |
| 1920x1080@60 | runtime_session_software | 6.44/7.92 | True/True | 6.432/7.871 vs 4.0/7.0 |
| 1920x1080@30 | audio_mix | 0.257/0.43 | True/True | 0.0/0.0 vs 8.0/12.0 |
| 1920x1080@30 | render_2d_batch_null | 0.003/0.004 | True/True | 0.003/0.003 vs 8.0/12.0 |
| 1920x1080@30 | render_2d_batch_software | 4.806/5.137 | True/True | 4.806/5.137 vs 8.0/12.0 |
| 1920x1080@30 | runtime_session_null | 0.038/0.931 | True/True | 0.03/0.891 vs 8.0/12.0 |
| 1920x1080@30 | runtime_session_software | 6.44/7.92 | True/True | 6.432/7.871 vs 8.0/12.0 |

## Vsync pacing simulation over real host frame series (MODEL over MEASURED-HOST)

| Target | Workload | Measured 640x360: fps / missed vsyncs | Projected: fps / missed vsyncs | Projected render mean/p99/max ms |
|---|---|---:|---:|---:|
| 1280x720@60 | runtime-session_null | 60.0 / 0.0 | 60.0 / 0.0 | 0.033058/0.581/1.382 |
| 1280x720@60 | runtime-session_software | 60.0 / 0.0 | 29.504132 / 124.0 | 23.791267/36.292/67.128 |
| 1280x720@30 | runtime-session_null | 30.0 / 0.0 | 30.0 / 0.0 | 0.033058/0.581/1.382 |
| 1280x720@30 | runtime-session_software | 30.0 / 0.0 | 29.262295 / 3.0 | 23.791267/36.292/67.128 |
| 1920x1080@60 | runtime-session_null | 60.0 / 0.0 | 60.0 / 0.0 | 0.033058/0.581/1.382 |
| 1920x1080@60 | runtime-session_software | 60.0 / 0.0 | 16.264237 / 323.0 | 53.53035/81.657/151.038 |
| 1920x1080@30 | runtime-session_null | 30.0 / 0.0 | 30.0 / 0.0 | 0.033058/0.581/1.382 |
| 1920x1080@30 | runtime-session_software | 30.0 / 0.0 | 14.691358 / 125.0 | 53.53035/81.657/151.038 |

Software rows project render_record linearly by pixel ratio (MODEL); null rows are a x1.0 non-raster control (MODEL). Projection is not a PS4 GNM measurement.

## Host 720p/1080p resolution validation (MEASURED-HOST, p81 baseline software backend)

| Resolution | Runs x frames | Pooled frame mean/p95/p99/max ms | Over 16.667 ms / over 33.333 ms frames | render_targets current bytes | Linear proj vs measured render mean | 60fps sim fps / missed | 30fps sim fps / missed |
|---|---|---:|---:|---:|---:|---:|---:|
| 1080p (1920x1080) | 3 x 120 | 46.892575/49.848/53.523/61.307 | 360/360 / 360/360 | 8294400 (single RGBA8 8294400) | 53.53035 vs 46.874089 ms (+14.200299%) | 19.723757 / 245.0 | 15.0 / 120.0 |
| 720p (1280x720) | 3 x 120 | 20.859072/21.484/25.942/30.331 | 360/360 / 0/360 | 3686400 (single RGBA8 3686400) | 23.791267 vs 20.841936 ms (+14.150945%) | 30.0 / 120.0 | 30.0 / 0.0 |

Baseline p81 software backend (unoptimized), 120 ticks boot_logo on the developer VM; not PS4 GNM hardware. The pure pixel-scaling projection overestimates because fixed per-frame draw overhead is not pixel-proportional. Telemetry render_targets counts one RGBA8 frame only, whereas the PS4 layout model assumes 3 scanout + UI/compose + depth (see table above).

## GPU analytical model (MODEL)

| Workload | Draws mean/max | Submit ms @6.2us mean/max | @2us mean |
|---|---:|---:|---:|
| runtime_session_software | 43.467/51.0 | 0.269495/0.3162 | 0.086934 |
| runtime_session_null | 43.467/51.0 | 0.269495/0.3162 | 0.086934 |
| render_2d_batch_software | 96.0/96.0 | 0.5952/0.5952 | 0.192 |
| render_2d_batch_null | 96.0/96.0 | 0.5952/0.5952 | 0.192 |

| Target | Overdraw 1x %BW | 2x %BW | 4x %BW |
|---|---:|---:|---:|
| 1280x720@60 | 0.251345 | 0.502691 | 1.005382 |
| 1280x720@30 | 0.125673 | 0.251345 | 0.502691 |
| 1920x1080@60 | 0.565527 | 1.131055 | 2.262109 |
| 1920x1080@30 | 0.282764 | 0.565527 | 1.131055 |

## Checks

- `PASS` `budget_profile_matches_constants` — video_active=1853882368/2617245696 no_video=1753219072/2483027968 bytes
- `PASS` `footprint_model_budget_categories_match` — mismatches=none
- `PASS` `resolution_frame_bytes` — 720p rgba8=3686400 nv12=1382400; 1080p rgba8=8294400 nv12=3110400
- `PASS` `render_targets_base_layout_fits_target` — 720p=17.578125 MiB, 1080p=39.550781 MiB vs target 40 MiB
- `PASS` `render_targets_base_layout_fits_cap` — 1080p headroom to cap=25636864 bytes
- `PASS` `render_targets_720p_extra_scene_rt_fits_target` — 720p 3scanout+ui+depth+scene=21.09375 MiB vs target 40 MiB
- `PASS` `render_targets_1080p_extra_scene_rt_over_target_but_under_cap` — 1080p 3scanout+ui+depth+scene=47.460938 MiB (over target by 7823360 B, under cap by 17342464 B)
- `PASS` `audio_recommended_ring_matches_doc` — block=1024 depth=4 ring=16384 B latency=85.333333 ms
- `PASS` `audio_subbudget_caps_leave_zero_room_for_ring` — sub-budget caps sum=67108864 B == audio category cap 67108864 B; adding the 16384 B AudioOut ring exceeds cap by 16384 B (ring must be charged inside a sub-budget or caps trimmed)
- `PASS` `audio_subbudgets_fit_category_target` — subbudget target=46137344 B + ring=16384 B vs category target=50331648 B (headroom 4177920 B)
- `PASS` `audio_manifest_total_exceeds_cap_requires_streaming` — manifest total=990381320 B vs cap=67108864 B
- `PASS` `video_12x1080p_nv12_fits_target` — 12x1080p NV12=35.595703 MiB vs target 96 MiB (headroom 63338496 B)
- `PASS` `video_16x1080p_nv12_fits_target` — 16x1080p NV12 ring within 96 MiB target
- `PASS` `video_max_slots_at_least_12` — 1080p max slots within target=32
- `PASS` `prepared_movies_summary_recomputed` — videos=85 total_bytes=376766973 duration=354.183332 s avg=8.510101 Mbps
- `PASS` `prepared_movies_read_within_hdd_target` — max movie 2.215593 MB/s = 11.077963% of 20 MB/s
- `PASS` `texture_upload_ring_slots` — BC7 2048^2+mips=5578424 B; slots 64MiB=12 128MiB=24
- `PASS` `frame_budget_1280x720@60_consistent` — period=16.666667 main_target=8.0 main_cap=14.0 headroom=4.666667
- `PASS` `frame_budget_1280x720@30_consistent` — period=33.333333 main_target=16.0 main_cap=24.0 headroom=13.333333
- `PASS` `frame_budget_1920x1080@60_consistent` — period=16.666667 main_target=8.0 main_cap=14.0 headroom=4.666667
- `PASS` `frame_budget_1920x1080@30_consistent` — period=33.333333 main_target=16.0 main_cap=24.0 headroom=13.333333
- `PASS` `frame_samples_schema_and_frames` — workloads=runtime-session_null,runtime-session_software
- `PASS` `resolution_samples_schema_and_counts` — 1080p: 1920x1080 runs=3 frames=360; 720p: 1280x720 runs=3 frames=360
- `PASS` `resolution_samples_summary_matches_per_frame_arrays` — max |mean(array) - frame_summary.mean_ms| = 1080p:0.0004 ms, 720p:0.00045 ms
- `PASS` `resolution_samples_linear_projection_conservative` — 1080p: linear mean=53.53035 ms vs measured=46.874089 ms (+14.200299%); 720p: linear mean=23.791267 ms vs measured=20.841936 ms (+14.150945%)
- `PASS` `resolution_samples_render_targets_single_rgba8_frame` — 1080p: render_targets current=8294400 B == single RGBA8 frame 8294400 B; 720p: render_targets current=3686400 B == single RGBA8 frame 3686400 B
- `PASS` `gpu_draw_submission_within_target` — measured draws/frame x 6.2 us/draw <= 4.0 ms render target (RADV public data)
- `PASS` `gpu_fill_traffic_below_5pct_bandwidth` — worst case 1080p60 4x overdraw colour+depth traffic vs 176 GB/s

## Findings

- **render_targets_1080p_scene_rt_headroom** [MODEL/DERIVED]: 1080p 3x scanout + UI compose + depth = 39.550781 MiB, only 471040 B under the 40 MiB target; adding a separate RGBA8 scene RT makes 47.460938 MiB (over target by 7823360 B, still 17342464 B under the 64 MiB cap). 720p has 23511040 B headroom at the base layout and 19824640 B with a scene RT.
- **audio_ring_cap_charge** [DERIVED]: audio sub-budget caps (32+24+8 MiB) sum exactly to the 64 MiB audio category cap, so the 16384 B 4x1024-frame AudioOut ring must be charged inside one of the sub-budgets (or caps trimmed); against the 48 MiB target, sub-budgets + ring leave 4177920 B headroom
- **audio_ring_memory_vs_latency** [DERIVED]: 4x1024-frame S16 stereo ring costs 16384 B (0.032552% of the 48 MiB audio target) and adds 85.333333 ms latency with 64.0 ms audio-thread jitter tolerance; 4x512-frame low-latency alternative = 42.666667 ms latency / 8192 B. Sub-budgets 46137344 B + ring vs 48 MiB target leaves 4177920 B.
- **video_decode_ring_headroom** [DERIVED]: 12x1080p NV12 = 35.595703 MiB (37324800 B) leaving 63338496 B of the 96 MiB video target for decoder work buffers/ring; 16 slots leaves 50896896 B; max pure-frame slots 32 target / 43 cap.
- **prepared_movies_streaming** [DERIVED(manifest)]: 85 prepared movies, 376766973 B, 354.183332 s, avg 8.510101 Mbps; peak video bitrate 17.72474 Mbps -> 2 s buffer 4431185 B / 4 s buffer 8862370 B; peak read 2.215593 MB/s = 11.077963% of the 20 MB/s HDD target. Resolutions: {'1280x720': 66, '1320x600': 1, '1920x1080': 18}.
- **pacing_1280x720@30_runtime-session_null** [MODEL(host-measured series)]: 1280x720@30 runtime-session_null: measured-640x360 median presented_fps=30.0 missed_vsyncs=0.0; projected (x1.0 render scaling, MODEL/control: non-raster backend; measured work held constant across resolutions): median presented_fps=30.0 missed_vsyncs=0.0 projected_render mean/p99/max=0.033058/0.581/1.382 ms
- **pacing_1280x720@30_runtime-session_software** [MODEL(host-measured series)]: 1280x720@30 runtime-session_software: measured-640x360 median presented_fps=30.0 missed_vsyncs=0.0; projected (x4.0 render scaling, MODEL: linear pixel scaling of host software render_record): median presented_fps=29.262295 missed_vsyncs=3.0 projected_render mean/p99/max=23.791267/36.292/67.128 ms
- **pacing_1280x720@60_runtime-session_null** [MODEL(host-measured series)]: 1280x720@60 runtime-session_null: measured-640x360 median presented_fps=60.0 missed_vsyncs=0.0; projected (x1.0 render scaling, MODEL/control: non-raster backend; measured work held constant across resolutions): median presented_fps=60.0 missed_vsyncs=0.0 projected_render mean/p99/max=0.033058/0.581/1.382 ms
- **pacing_1280x720@60_runtime-session_software** [MODEL(host-measured series)]: 1280x720@60 runtime-session_software: measured-640x360 median presented_fps=60.0 missed_vsyncs=0.0; projected (x4.0 render scaling, MODEL: linear pixel scaling of host software render_record): median presented_fps=29.504132 missed_vsyncs=124.0 projected_render mean/p99/max=23.791267/36.292/67.128 ms
- **pacing_1920x1080@30_runtime-session_null** [MODEL(host-measured series)]: 1920x1080@30 runtime-session_null: measured-640x360 median presented_fps=30.0 missed_vsyncs=0.0; projected (x1.0 render scaling, MODEL/control: non-raster backend; measured work held constant across resolutions): median presented_fps=30.0 missed_vsyncs=0.0 projected_render mean/p99/max=0.033058/0.581/1.382 ms
- **pacing_1920x1080@30_runtime-session_software** [MODEL(host-measured series)]: 1920x1080@30 runtime-session_software: measured-640x360 median presented_fps=30.0 missed_vsyncs=0.0; projected (x9.0 render scaling, MODEL: linear pixel scaling of host software render_record): median presented_fps=14.691358 missed_vsyncs=125.0 projected_render mean/p99/max=53.53035/81.657/151.038 ms
- **pacing_1920x1080@60_runtime-session_null** [MODEL(host-measured series)]: 1920x1080@60 runtime-session_null: measured-640x360 median presented_fps=60.0 missed_vsyncs=0.0; projected (x1.0 render scaling, MODEL/control: non-raster backend; measured work held constant across resolutions): median presented_fps=60.0 missed_vsyncs=0.0 projected_render mean/p99/max=0.033058/0.581/1.382 ms
- **pacing_1920x1080@60_runtime-session_software** [MODEL(host-measured series)]: 1920x1080@60 runtime-session_software: measured-640x360 median presented_fps=60.0 missed_vsyncs=0.0; projected (x9.0 render scaling, MODEL: linear pixel scaling of host software render_record): median presented_fps=16.264237 missed_vsyncs=323.0 projected_render mean/p99/max=53.53035/81.657/151.038 ms
- **texture_pool_streaming** [DERIVED(manifest)]: texture pool target=805306368 B / cap=1073741824 B; footprint textures=packed 1138178129 B (70.753984% fits at target, 94.338645% at cap), forced preload=115.04 MiB; BC7 2048^2 payload=4 MiB (+33% mips=5578424 B) -> 12/24 texture slots in 64/128 MiB staging rings; docs conservative 8 MiB figure -> 8/16 slots
- **video_manifest_mismatch** [DERIVED(mismatch)]: bundle manifest video total=118386369 B vs prepared movie outputs=376766973 B (delta=258380604 B); carried from p81 memory_footprint_model warning; needs bundle manifest regeneration or explicit source decision (prepared /app0/movies are the streamed files)
- **host_resolution_validation_1080p** [MEASURED-HOST(baseline p81 software backend)]: 1080p 1920x1080: 3 runs x 120 frames; pooled frame mean/p95/p99/max=46.892575/49.848/53.523/61.307 ms; render mean=46.874089 ms; over-budget(16.667ms)=360/360, over-cap(33.333ms)=360/360; pure linear projection from 640x360 overestimates render mean by 14.200299% (53.53035 vs 46.874089 ms) because fixed per-frame draw overhead is not pixel-proportional; render_targets telemetry=8294400 B (single RGBA8 frame; full 3x scanout+UI+depth model is 39.550781 MiB); vsync sim medians 60fps: fps=19.723757 missed=245.0; 30fps: fps=15.0 missed=120.0
- **host_resolution_validation_720p** [MEASURED-HOST(baseline p81 software backend)]: 720p 1280x720: 3 runs x 120 frames; pooled frame mean/p95/p99/max=20.859072/21.484/25.942/30.331 ms; render mean=20.841936 ms; over-budget(16.667ms)=360/360, over-cap(33.333ms)=0/360; pure linear projection from 640x360 overestimates render mean by 14.150945% (23.791267 vs 20.841936 ms) because fixed per-frame draw overhead is not pixel-proportional; render_targets telemetry=3686400 B (single RGBA8 frame; full 3x scanout+UI+depth model is 17.578125 MiB); vsync sim medians 60fps: fps=30.0 missed=120.0; 30fps: fps=30.0 missed=0.0
- **host_stage_compliance_1280x720@60_audio_mix** [MEASURED-HOST]: 1280x720@60 audio_mix: frame mean/max 0.257/0.43 ms within_period(mean=True,max=True); update mean/max 0.0/0.0 vs 4.0/7.0 (mean<=t True, max<=cap True); render_record mean/max 0.0/0.0 vs 4.0/7.0 (mean<=t True, max<=cap True); audio mean/max 0.255/0.427 vs 0.5/1.5 (mean<=t True, max<=cap True); streaming mean/max 0.0/0.0 vs 1.0/3.0 (mean<=t True, max<=cap True)
- **host_stage_compliance_1280x720@60_render_2d_batch_null** [MEASURED-HOST]: 1280x720@60 render_2d_batch_null: frame mean/max 0.003/0.004 ms within_period(mean=True,max=True); update mean/max 0.0/0.0 vs 4.0/7.0 (mean<=t True, max<=cap True); render_record mean/max 0.003/0.003 vs 4.0/7.0 (mean<=t True, max<=cap True); audio mean/max 0.0/0.0 vs 0.5/1.5 (mean<=t True, max<=cap True); streaming mean/max 0.0/0.0 vs 1.0/3.0 (mean<=t True, max<=cap True)
- **host_stage_compliance_1280x720@60_render_2d_batch_software** [MEASURED-HOST]: 1280x720@60 render_2d_batch_software: frame mean/max 4.806/5.137 ms within_period(mean=True,max=True); update mean/max 0.0/0.0 vs 4.0/7.0 (mean<=t True, max<=cap True); render_record mean/max 4.806/5.137 vs 4.0/7.0 (mean<=t False, max<=cap True); audio mean/max 0.0/0.0 vs 0.5/1.5 (mean<=t True, max<=cap True); streaming mean/max 0.0/0.0 vs 1.0/3.0 (mean<=t True, max<=cap True)
- **host_stage_compliance_1280x720@60_runtime_session_null** [MEASURED-HOST]: 1280x720@60 runtime_session_null: frame mean/max 0.038/0.931 ms within_period(mean=True,max=True); update mean/max 0.0/0.022 vs 4.0/7.0 (mean<=t True, max<=cap True); render_record mean/max 0.03/0.891 vs 4.0/7.0 (mean<=t True, max<=cap True); audio mean/max 0.006/0.028 vs 0.5/1.5 (mean<=t True, max<=cap True); streaming mean/max 0.0/0.0 vs 1.0/3.0 (mean<=t True, max<=cap True)
- **host_stage_compliance_1280x720@60_runtime_session_software** [MEASURED-HOST]: 1280x720@60 runtime_session_software: frame mean/max 6.44/7.92 ms within_period(mean=True,max=True); update mean/max 0.001/0.024 vs 4.0/7.0 (mean<=t True, max<=cap True); render_record mean/max 6.432/7.871 vs 4.0/7.0 (mean<=t False, max<=cap False); audio mean/max 0.007/0.018 vs 0.5/1.5 (mean<=t True, max<=cap True); streaming mean/max 0.0/0.0 vs 1.0/3.0 (mean<=t True, max<=cap True)
- **host_stage_compliance_1280x720@30_audio_mix** [MEASURED-HOST]: 1280x720@30 audio_mix: frame mean/max 0.257/0.43 ms within_period(mean=True,max=True); update mean/max 0.0/0.0 vs 8.0/12.0 (mean<=t True, max<=cap True); render_record mean/max 0.0/0.0 vs 8.0/12.0 (mean<=t True, max<=cap True); audio mean/max 0.255/0.427 vs 0.5/1.5 (mean<=t True, max<=cap True); streaming mean/max 0.0/0.0 vs 1.0/3.0 (mean<=t True, max<=cap True)
- **host_stage_compliance_1280x720@30_render_2d_batch_null** [MEASURED-HOST]: 1280x720@30 render_2d_batch_null: frame mean/max 0.003/0.004 ms within_period(mean=True,max=True); update mean/max 0.0/0.0 vs 8.0/12.0 (mean<=t True, max<=cap True); render_record mean/max 0.003/0.003 vs 8.0/12.0 (mean<=t True, max<=cap True); audio mean/max 0.0/0.0 vs 0.5/1.5 (mean<=t True, max<=cap True); streaming mean/max 0.0/0.0 vs 1.0/3.0 (mean<=t True, max<=cap True)
- **host_stage_compliance_1280x720@30_render_2d_batch_software** [MEASURED-HOST]: 1280x720@30 render_2d_batch_software: frame mean/max 4.806/5.137 ms within_period(mean=True,max=True); update mean/max 0.0/0.0 vs 8.0/12.0 (mean<=t True, max<=cap True); render_record mean/max 4.806/5.137 vs 8.0/12.0 (mean<=t True, max<=cap True); audio mean/max 0.0/0.0 vs 0.5/1.5 (mean<=t True, max<=cap True); streaming mean/max 0.0/0.0 vs 1.0/3.0 (mean<=t True, max<=cap True)
- **host_stage_compliance_1280x720@30_runtime_session_null** [MEASURED-HOST]: 1280x720@30 runtime_session_null: frame mean/max 0.038/0.931 ms within_period(mean=True,max=True); update mean/max 0.0/0.022 vs 8.0/12.0 (mean<=t True, max<=cap True); render_record mean/max 0.03/0.891 vs 8.0/12.0 (mean<=t True, max<=cap True); audio mean/max 0.006/0.028 vs 0.5/1.5 (mean<=t True, max<=cap True); streaming mean/max 0.0/0.0 vs 1.0/3.0 (mean<=t True, max<=cap True)
- **host_stage_compliance_1280x720@30_runtime_session_software** [MEASURED-HOST]: 1280x720@30 runtime_session_software: frame mean/max 6.44/7.92 ms within_period(mean=True,max=True); update mean/max 0.001/0.024 vs 8.0/12.0 (mean<=t True, max<=cap True); render_record mean/max 6.432/7.871 vs 8.0/12.0 (mean<=t True, max<=cap True); audio mean/max 0.007/0.018 vs 0.5/1.5 (mean<=t True, max<=cap True); streaming mean/max 0.0/0.0 vs 1.0/3.0 (mean<=t True, max<=cap True)
- **host_stage_compliance_1920x1080@60_audio_mix** [MEASURED-HOST]: 1920x1080@60 audio_mix: frame mean/max 0.257/0.43 ms within_period(mean=True,max=True); update mean/max 0.0/0.0 vs 4.0/7.0 (mean<=t True, max<=cap True); render_record mean/max 0.0/0.0 vs 4.0/7.0 (mean<=t True, max<=cap True); audio mean/max 0.255/0.427 vs 0.5/1.5 (mean<=t True, max<=cap True); streaming mean/max 0.0/0.0 vs 1.0/3.0 (mean<=t True, max<=cap True)
- **host_stage_compliance_1920x1080@60_render_2d_batch_null** [MEASURED-HOST]: 1920x1080@60 render_2d_batch_null: frame mean/max 0.003/0.004 ms within_period(mean=True,max=True); update mean/max 0.0/0.0 vs 4.0/7.0 (mean<=t True, max<=cap True); render_record mean/max 0.003/0.003 vs 4.0/7.0 (mean<=t True, max<=cap True); audio mean/max 0.0/0.0 vs 0.5/1.5 (mean<=t True, max<=cap True); streaming mean/max 0.0/0.0 vs 1.0/3.0 (mean<=t True, max<=cap True)
- **host_stage_compliance_1920x1080@60_render_2d_batch_software** [MEASURED-HOST]: 1920x1080@60 render_2d_batch_software: frame mean/max 4.806/5.137 ms within_period(mean=True,max=True); update mean/max 0.0/0.0 vs 4.0/7.0 (mean<=t True, max<=cap True); render_record mean/max 4.806/5.137 vs 4.0/7.0 (mean<=t False, max<=cap True); audio mean/max 0.0/0.0 vs 0.5/1.5 (mean<=t True, max<=cap True); streaming mean/max 0.0/0.0 vs 1.0/3.0 (mean<=t True, max<=cap True)
- **host_stage_compliance_1920x1080@60_runtime_session_null** [MEASURED-HOST]: 1920x1080@60 runtime_session_null: frame mean/max 0.038/0.931 ms within_period(mean=True,max=True); update mean/max 0.0/0.022 vs 4.0/7.0 (mean<=t True, max<=cap True); render_record mean/max 0.03/0.891 vs 4.0/7.0 (mean<=t True, max<=cap True); audio mean/max 0.006/0.028 vs 0.5/1.5 (mean<=t True, max<=cap True); streaming mean/max 0.0/0.0 vs 1.0/3.0 (mean<=t True, max<=cap True)
- **host_stage_compliance_1920x1080@60_runtime_session_software** [MEASURED-HOST]: 1920x1080@60 runtime_session_software: frame mean/max 6.44/7.92 ms within_period(mean=True,max=True); update mean/max 0.001/0.024 vs 4.0/7.0 (mean<=t True, max<=cap True); render_record mean/max 6.432/7.871 vs 4.0/7.0 (mean<=t False, max<=cap False); audio mean/max 0.007/0.018 vs 0.5/1.5 (mean<=t True, max<=cap True); streaming mean/max 0.0/0.0 vs 1.0/3.0 (mean<=t True, max<=cap True)
- **host_stage_compliance_1920x1080@30_audio_mix** [MEASURED-HOST]: 1920x1080@30 audio_mix: frame mean/max 0.257/0.43 ms within_period(mean=True,max=True); update mean/max 0.0/0.0 vs 8.0/12.0 (mean<=t True, max<=cap True); render_record mean/max 0.0/0.0 vs 8.0/12.0 (mean<=t True, max<=cap True); audio mean/max 0.255/0.427 vs 0.5/1.5 (mean<=t True, max<=cap True); streaming mean/max 0.0/0.0 vs 1.0/3.0 (mean<=t True, max<=cap True)
- **host_stage_compliance_1920x1080@30_render_2d_batch_null** [MEASURED-HOST]: 1920x1080@30 render_2d_batch_null: frame mean/max 0.003/0.004 ms within_period(mean=True,max=True); update mean/max 0.0/0.0 vs 8.0/12.0 (mean<=t True, max<=cap True); render_record mean/max 0.003/0.003 vs 8.0/12.0 (mean<=t True, max<=cap True); audio mean/max 0.0/0.0 vs 0.5/1.5 (mean<=t True, max<=cap True); streaming mean/max 0.0/0.0 vs 1.0/3.0 (mean<=t True, max<=cap True)
- **host_stage_compliance_1920x1080@30_render_2d_batch_software** [MEASURED-HOST]: 1920x1080@30 render_2d_batch_software: frame mean/max 4.806/5.137 ms within_period(mean=True,max=True); update mean/max 0.0/0.0 vs 8.0/12.0 (mean<=t True, max<=cap True); render_record mean/max 4.806/5.137 vs 8.0/12.0 (mean<=t True, max<=cap True); audio mean/max 0.0/0.0 vs 0.5/1.5 (mean<=t True, max<=cap True); streaming mean/max 0.0/0.0 vs 1.0/3.0 (mean<=t True, max<=cap True)
- **host_stage_compliance_1920x1080@30_runtime_session_null** [MEASURED-HOST]: 1920x1080@30 runtime_session_null: frame mean/max 0.038/0.931 ms within_period(mean=True,max=True); update mean/max 0.0/0.022 vs 8.0/12.0 (mean<=t True, max<=cap True); render_record mean/max 0.03/0.891 vs 8.0/12.0 (mean<=t True, max<=cap True); audio mean/max 0.006/0.028 vs 0.5/1.5 (mean<=t True, max<=cap True); streaming mean/max 0.0/0.0 vs 1.0/3.0 (mean<=t True, max<=cap True)
- **host_stage_compliance_1920x1080@30_runtime_session_software** [MEASURED-HOST]: 1920x1080@30 runtime_session_software: frame mean/max 6.44/7.92 ms within_period(mean=True,max=True); update mean/max 0.001/0.024 vs 8.0/12.0 (mean<=t True, max<=cap True); render_record mean/max 6.432/7.871 vs 8.0/12.0 (mean<=t True, max<=cap True); audio mean/max 0.007/0.018 vs 0.5/1.5 (mean<=t True, max<=cap True); streaming mean/max 0.0/0.0 vs 1.0/3.0 (mean<=t True, max<=cap True)

