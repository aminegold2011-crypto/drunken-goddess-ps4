# PS4 runtime constraints and port architecture baselines (task c05)

> **Historical wave 1-4 baseline (superseded in scope).** Written for the clean-room
> prototype; wave 5 is the faithful real-port definition of done. The original build is
> **Unreal Engine 5.8** (`++UE5+Release-5.8-CL-58902052`), not 5.5.x (the earlier
> assumption was stale and was intentionally left for its owner until this reconciliation).
> Current status: [project_status.md](../project_status.md); wave-5 plan:
> [real_port_plan.md](real_port_plan.md).

Target: Faithful reverse-engineered wave-5 PS4 port baseline for **Drunken Goddess Reflux**
(original Windows **UE 5.8** shipping build, `PUKEY_GODDESS_SHOT_TRICK`). This document records
the platform constraints that shape the runtime, the media/memory/CPU/IO budgets we design
against, and the rules the wave-5 C++ runtime must follow. It does not choose the final
renderer backend by itself; task `c06` owns the triangle/clear prototype and final selection
between the options compared here.

## Evidence labels

Every non-trivial claim below carries one of these labels:

| Label | Meaning |
|---|---|
| `[VERIFIED-PUBLIC]` | Read directly from public documentation/repositories listed in References (accessed 2026-12-29) or the cited Wikipedia technical-specification extract. |
| `[VERIFIED-LOCAL]` | Measured/observed on the extracted original Windows release with `tools/ps4/collect_runtime_inputs.py` (output: `analysis/ps4/original_runtime_inputs.json`). These are derived facts only; no original binaries are committed. |
| `[ASSUMED]` | Engineering assumption or budget target chosen for this port. Must be validated on real PS4 hardware by `c12` (telemetry) and `c06`/`c09`/`c10` prototypes. |
| `[UNKNOWN]` | Not yet established; listed in Open questions with the owning task. |

Nothing in this document is copied from the iOS port; all inputs are the original PC release and
public tooling.

---

## 1. Target hardware baseline

Primary target is the **base PS4** (CUH-10xx/11xx/12xx) and PS4 Slim; PS4 Pro is an optional
enhanced target. Numbers below are `[VERIFIED-PUBLIC]` from the Wikipedia technical-specification
extract unless marked otherwise.

| Component | Base PS4 / Slim | PS4 Pro | Port implication |
|---|---|---|---|
| CPU | 2 x AMD Jaguar quad-core modules = 8 x86-64 cores @ 1.6 GHz; 32 KiB L1I + 32 KiB L1D per core; shared 2 MiB L2 per 4-core module; ~102.4 SP GFLOPS peak | 8 cores @ 2.13 GHz, same architecture | Low single-thread IPC and clock: keep the main loop light, avoid heavy per-frame parsing/allocations, avoid cross-module cache sharing. |
| GPU | AMD GCN 1.1 ("Liverpool", Bonaire-based): 18 CUs, 1152 shaders, 72 TMUs, 32 ROPs, 800 MHz, 1.843 TFLOPS; 8 async compute units (64 queues) | 36 CUs @ 911 MHz, 4.19 TFLOPS | 2D/UI/simple 3D target is realistic at 1080p; UE5-class Nanite/Lumen features are not. Shader/pipeline count must stay small. |
| Memory | 8 GiB GDDR5 unified (CPU+GPU), 176 GB/s, 2.75 GHz max | 8 GiB GDDR5 @ 217.6 GB/s + 1 GiB DDR3 for OS swap; 5.5 GiB GDDR5 for games vs 5.0 GiB on base | Unified pool: "VRAM" and "RAM" budgets share one 5.0 GiB game budget on base. Budget peak resident memory <= 3.5 GiB, hard cap 4.0 GiB (see section 3). |
| Storage | 2.5" SATA HDD, SATA 3 Gbit/s (~375 MB/s interface; real HDD sequential and random throughput much lower) | SATA 6 Gbit/s | Keep package small, stream sequentially in >= 64 KiB blocks, avoid random seeking across large archives. |
| Optical | Blu-ray 6x CAV, max 27 MB/s; hardware zlib decompression on BD path | same | Digital/homebrew install only; do not design around BD latency. |
| Auxiliary | Secondary ARM processor with 256 MiB RAM; 256 MB DDR3 + 32 MB flash on board | same | OS/background services consume memory outside the 5.0/5.5 GiB game budget; do not assume full 8 GiB is available. |
| Network | 802.11 b/g/n Wi-Fi, Gigabit Ethernet, Bluetooth 2.1, 2x USB 3.0 | 802.11ac, BT 4.0, 3x USB 3.1 | Offline game: no network dependency in the runtime. |

Additional runtime/OS facts from public homebrew tooling:

- `[VERIFIED-PUBLIC]` PS4 virtual memory uses 16 KiB and 2 MiB page sizes (ps4-kit
  `docs/merge-notes/io-toolchain.md`, `ps4_bsd.c` note).
- `[VERIFIED-PUBLIC]` The PS4 refuses new files at about **250 open files at once**; loaders
  that open many archive parts at startup must use an LRU open-file cache (ps4-kit
  `io-toolchain.md`, "The ~250 open files limit").
- `[VERIFIED-PUBLIC]` `/data` is **case-sensitive** and the PS4 filesystems have **no
  symlinks/hardlinks**; the kernel refuses relative names even after `chdir`, and libc's
  `getcwd`/`fchdir` are ENOSYS stubs on OpenOrbis unless wrapped by the runtime (ps4-kit
  `io-toolchain.md`).
- `[VERIFIED-PUBLIC]` System libraries must have their system modules loaded before calling
  into them; calling into a system library whose module is not loaded "ends the app without a
  word". ps4-kit loads `SystemService`, `UserService`, `VideoOut`, `AudioOut`, `Pad` before
  `main` (ps4-kit README/`ps4_kit_io.h`/`ps4_modules.cpp` notes).
- `[VERIFIED-PUBLIC]` OpenOrbis `Libkernel.md` defines
  `ORBIS_KERNEL_MAIN_DMEM_SIZE 0x180000000` (6 GiB address-space constant) and direct-memory
  mapping attributes. This is an API/address-space constant, **not** a guarantee of 6 GiB
  usable game memory; usable memory remains bounded by the 5.0/5.5 GiB game budget above.
- `[VERIFIED-PUBLIC]` ps4-kit builds with clang 21 + libc++ 21 on top of OpenOrbis musl and
  targets `-march=btver2` (Jaguar). Its runtime notes: musl stdio is not thread-safe by default
  on PS4 threads unless wrapped; heap has per-thread arenas; thread priorities can be set by
  name; direct memory and GPU buffers come from one pool.
- `[ASSUMED]` Homebrew loader/payload overhead (e.g. GoldHEN/hooks) consumes an additional
  ~0.2-0.5 GiB of the 8 GiB pool and may vary by firmware/loader. The memory budget keeps at
  least 1.0 GiB of headroom under the 5.0 GiB base game allowance so this variation does not
  break the port.

---

## 2. GPU / shader API options

### 2.1 Terminology correction: GCM vs GNM

`[VERIFIED-PUBLIC]` **GCM is the PS3-era low-level graphics API, not a PS4 API.** On PS4 the
native low-level graphics library is **GNM** (with the higher-level GNMX wrapper in Sony's
official SDK). The brief's "GCM vs Vulkan translation" should therefore be read as
**"native GNM vs Vulkan translation"** for PS4. GNM/GNMX are not publicly documented by Sony;
the clean-room options are OpenOrbis/OpenGNM and the ps4-kit RADV (Vulkan) path.

### 2.2 Option comparison

| Option | What it is | Evidence | Pros | Cons / risks |
|---|---|---|---|---|
| Native GNM via OpenGNM + OpenOrbis | Clean-room `sceGnm*` / `sceGpa*` drop-in API compatibility with Sony's PS4 SDK; 207 functions; `orbis` backend delegates to firmware `libSceGnmDriver`/`libSceVideoOut`; `generic` pure-software PM4 backend for host tests; GCN assembler, PM4 encoding, surface/gpuaddr computation; `opengnm-psbc` shader compiler validated on PS4 FW 9.00 | `[VERIFIED-PUBLIC]` OpenGNM README (commit `4b295ca5...`), OpenOrbis `include/orbis/GnmDriver.h` and samples | Lowest CPU overhead in principle; direct control of PS4 GPU; host-testable generic backend; no Mesa dependency | Shader toolchain is PSSL/PSBC rather than GLSL/SPIR-V; API is reverse-engineered/drop-in compatibility, not official docs; renderer code must be written against GNM-style command buffers; hardware validation still needed by `c06`/`c12` |
| Vulkan via ps4-kit (Mesa RADV) | Mesa 26.0.8 RADV on PS4 GCN 1.1 Liverpool with 37 PS4 patches + Vulkan swapchain on VideoOut; built on OpenOrbis + clang 21/libc++ 21; Linux/WSL2 build host | `[VERIFIED-PUBLIC]` ps4-kit README (commit `a5913049...`), `docs/gpu-thread-performance.md` | Standard Vulkan 1.x + GLSL/SPIR-V; fastest bring-up for a UE5-like renderer; real ports ship on it; host-testable core; supports offscreen/2D/3D | Extra GPU driver memory/code footprint; CPU overhead on Jaguar measured at ~6.2 us per draw on the render thread in a 4,600-draw/frame workload (~2 us for `vkCmdDrawIndexed` alone); RADV and app direct memory share one pool (ps4-kit patch 0037 reclaim hook) |
| vkd3d D3D12 on ps4-kit | D3D12 translated through vkd3d with DXGI swapchain on VideoOut and D3DCompile via Microsoft compiler bytecode; experimental D3D9 subset | `[VERIFIED-PUBLIC]` ps4-kit README | Could reuse D3D12-oriented code; HLSL via D3DCompile | Unnecessary for a clean-room C++ runtime; more translation layers on a slow CPU; adds Windows/HLSL coupling; not recommended for this port |
| OpenOrbis Piglet (GLES2/EGL) | System library implementing OpenGL ES 2.0 and EGL 1.4; OpenOrbis `samples/piglet` | `[VERIFIED-PUBLIC]` OpenOrbis `samples/piglet/README.md` | Simple 2D/ES2 path; exists in OpenOrbis samples | ES2 feature level only (no compute, limited shaders/textures); sample links `Pigletv2VSH` and `PrecompiledShaders` (Sony WebKit shader cache), so shader/packaging assumptions need checking; not suited to UE5-scale content |
| OpenOrbis CPU framebuffer | `samples/graphics` writes pixels directly to VideoOut framebuffer | `[VERIFIED-PUBLIC]` OpenOrbis `samples/graphics/README.md` | Zero GPU dependency; useful as last-resort fallback/boot diagnostic | CPU-only blitting/fractal; cannot render the game at target quality |
| OpenOrbis SDL2 sample | Asteroids clone using SDL 2.0, TTF, TGA assets, `video.mp4` in assets | `[VERIFIED-PUBLIC]` OpenOrbis `samples/SDL2/README.md` | Reference for SDL2/VideoOut/input bring-up | Sample only; SDL2 is not a renderer strategy for the full game |

### 2.3 Rendering implications and baseline decision rules

- `[VERIFIED-PUBLIC]` ps4-kit's measured draw-heavy data point: on base PS4, a RADV render thread
  handling ~4,600 draws/frame (~93k draws/s) spent ~6.2 us per draw and was 99-100% busy at
  ~20.7 FPS; `vkCmdDrawIndexed` alone is ~2 us. Offloading Vulkan calls to a driver thread only
  helps when the render thread is the sole bottleneck, because a Jaguar core given to the
  driver thread is taken from other busy threads.
- `[ASSUMED]` For our 60 FPS target (16.67 ms frame), keep render-thread draw submissions
  <= **400 draws/frame** (target) and <= **1,000 draws/frame** (hard cap; at 6.2 us/draw that is
  ~6.2 ms of render-thread CPU before other work). At 30 FPS (33.3 ms), hard cap
  <= 2,000 draws/frame. A 2D-first batcher should normally stay under ~100 draws/frame.
- `[ASSUMED]` Avoid per-draw descriptor/pipeline rebinding and per-draw dynamic uniform buffers
  in the Vulkan path; ps4-kit profiling shows descriptor-set binds with dynamic offsets rebuild
  and upload descriptors on every draw when uniforms change. Prefer a small number of large
  batched buffers and push constants/UBO slabs.
- `[ASSUMED]` Precompile all shaders offline; never compile shaders at runtime on the console.
  Keep pipeline state objects and shader permutations small (dozens, not hundreds) to bound
  driver memory and startup time.
- `[ASSUMED]` Renderer architecture: an abstract `IRenderDevice` + frame command list in the
  clean-room core (task `d04`), with:
  - host software/null backend for Windows/Linux CI and tests;
  - PS4 backend chosen by `c06`: **Vulkan/RADV via ps4-kit is the default candidate** for
    fastest bring-up and standard shader tooling; **OpenGNM native GNM is the performance
    fallback** if RADV overhead proves too high on hardware.
- `[VERIFIED-LOCAL]` Original content is 2D/UI-heavy with simple 3D presentation (the Steam
  Input manifest only defines 2D-style directional/confirm/camera actions, and package paths
  include UI widgets/characters/animations). `[ASSUMED]` A 2D-first batched renderer with
  optional simple 3D mesh/skeletal path is sufficient for the port; exact material/shader needs
  are owned by `e09`.

---

## 3. Memory budget (base PS4 target)

All values are **targets (`[ASSUMED]`)** to be validated by `c12` telemetry; GPU buffers and CPU
heap share the same 5.0 GiB base-PS4 game pool (`[VERIFIED-PUBLIC]`).

| Category | Steady-state target | Hard cap | Notes |
|---|---:|---:|---|
| Executable, code, static data | 96 MiB | 160 MiB | Clean-room C++ binary; the original Windows shipping exe is 144.38 MiB `[VERIFIED-LOCAL]` but is not shipped in the port. |
| Runtime, allocator, stacks, libc++ | 48 MiB | 96 MiB | 8 threads x 1-2 MiB stacks = 8-16 MiB; heap metadata; lazy stacks in ps4-kit. |
| GPU driver + command buffers + pipeline/shader cache | 160 MiB | 256 MiB | RADV/Mesa footprint `[ASSUMED]`; native GNM path should be smaller. Measure with c06/c12. |
| Render targets (1080p) | 40 MiB | 64 MiB | 3 x RGBA8 1920x1080 = 23.7 MiB + depth ~8 MiB + UI/compose ~8 MiB. No MSAA by default. |
| Texture pool (streaming, LRU) | 768 MiB | 1024 MiB | Includes UI/font atlases; see section 4.1. |
| Geometry / skeletal animation / flipbooks | 192 MiB | 256 MiB | CPU + GPU vertex/index/animation buffers. |
| Audio mixer + decoded buffers + stream rings | 48 MiB | 64 MiB | See section 4.2. |
| Video decode surfaces + ring (only while playing) | 96 MiB | 128 MiB | See section 4.3; released when video ends. |
| Gameplay state, UI, scripts, localization | 192 MiB | 256 MiB | Data tables/strings loaded from `.dgpack`; no Blueprint VM. |
| Streaming scratch / decompression / staging | 96 MiB | 128 MiB | 2 x 32 MiB staging + 32 MiB decompression/scratch. |
| File cache / manifests / indexes | 32 MiB | 64 MiB | Block cache + archive index. |
| **Total (video active)** | **1,768 MiB (~1.73 GiB)** | **2,496 MiB (~2.44 GiB)** | Leaves >= 2.5 GiB under the 5.0 GiB base game allowance; headroom covers fragmentation, loader, and peak spikes. |
| **Total (no video)** | **1,672 MiB (~1.63 GiB)** | **2,368 MiB (~2.31 GiB)** | Normal gameplay steady state. |

Design rules:

- `[ASSUMED]` Enforce category caps in a central budget registry; allocations over target emit
  telemetry warnings, over hard cap fail soft (evict texture/stream cache) instead of crashing.
- `[ASSUMED]` PS4 Pro optional profile may raise texture pool to 1,536 MiB and render targets to
  128 MiB (4K output) while staying under the 5.5 GiB Pro game allowance; base profile remains
  the default and CI gate.
- `[ASSUMED]` No unbounded per-frame heap allocation in main/render/audio loops; use frame
  arenas reset at frame boundaries and fixed pools for assets/entities.
- `[VERIFIED-PUBLIC]` RADV and app direct memory share one pool; if using ps4-kit, define the
  `ac_ps4_reclaim_memory(size)` hook to release cached textures/stream buffers before RADV
  buffer allocation fails (ps4-kit README, Mesa patch 0037).

---

## 4. Media budget tables (textures / audio / video)

### 4.1 Textures

`[VERIFIED-LOCAL]` Spot scan of the original containers finds **429 PNG signatures** and **430
`.png` extension mentions in the `.pak`**, plus **32 `.ufont`**, **15 `.ttf`**, and **102
`.locres`** mentions in the `.pak` (byte-pattern spot check only; authoritative package/texture
census is owned by `a02`-`a04`/`e01`/`e02`). The original Windows build is 1.14 GB of loose
files total `[VERIFIED-LOCAL]`, so the converted asset set is modest by modern AAA standards.

| Item | Target budget `[ASSUMED]` | Hard cap | Rules |
|---|---:|---:|---|
| GPU texture pool (resident) | 768 MiB | 1024 MiB | LRU streaming; budget applies to base PS4 1080p profile. |
| UI / font atlas subset | 128 MiB | 192 MiB | Glyph atlases (Latin + Japanese coverage; original VDF localizes English + Japanese) `[VERIFIED-LOCAL]`; prefer A8/R8/BC4 glyph atlases over RGBA8. |
| Streaming staging ring | 64 MiB | 128 MiB | 2-3 slots for async upload; one 2048x2048 BC7 upload = 8 MiB. |
| Max single texture | 2048x2048 BC1/BC3/BC7 (8 MiB at BC3/BC7, 4 MiB at BC1, +33% mips) | 4096x4096 only for pre-baked UI atlas with BC7/BC3 (32 MiB + mips = ~42.7 MiB) | No uncompressed 4096x4096 RGBA8 (64 MiB + mips) anywhere. Uncompressed RGBA8 only for small UI/glyph textures <= 1024x1024. |
| Compression formats | BC1 (opaque albedo/UI), BC3 (alpha), BC7 (high-quality UI/art with alpha), R8/A8 for masks/fonts | Same | Host packer (`e01`) outputs mipmapped BCn; PS4 GCN supports BCn natively. |
| Per-frame texture switches | <= 128 | <= 256 | Sort/batch by texture/page; atlas small sprites. |
| Mip policy | Full mip chain for world/UI backgrounds; mip 0 only for 1:1 UI | - | Mips cost +33% memory, already included above; keep streaming mip bias for memory pressure. |

### 4.2 Audio

`[VERIFIED-PUBLIC]` OpenOrbis exposes `sceAudioOut` (`sceAudioOutInit`, `sceAudioOutOpen`,
`sceAudioOutOutput`, `sceAudioOutClose`, `sceAudioOutSetVolume`) and the `audio-wav` sample
decodes/plays 16-bit signed stereo PCM with `libSceAudioOut` + `libSceUserService`. OpenOrbis
also declares `sceAjm`, `sceAudiodec`/`sceAudiodecCpu`, `sceAudio3d`, `sceVoice` headers, but
most non-core prototypes are unreversed (`void` placeholders / empty comments), so the baseline
does not depend on them. `[VERIFIED-LOCAL]` The original package paths referenced in
`docs/PROJECT_CONTEXT.md` include audio categories `SC_BGM`, `SC_SE`, `SC_Voice`, `SC_Master`.

| Item | Target budget `[ASSUMED]` | Hard cap | Rules |
|---|---:|---:|---|
| Output format | 48 kHz, 16-bit signed stereo (S16LE), 2 channels | 48 kHz stereo | Passed straight to `sceAudioOutOpen`/`sceAudioOutOutput`; resample assets offline to 48 kHz to avoid runtime resampling cost. |
| Mix block / latency | 1024 frames (21.33 ms) per block, 3-4 block ring | 512 frames min (10.67 ms) if latency demands | Dedicated audio thread; blocking `sceAudioOutOutput` per block; no dynamic allocation or contended locks in the audio callback. |
| Mixer voices | 32 concurrent voices (24 SE + 2 BGM streams + 2 voice + 4 reserve) | 64 voices | Software mixer in core (`d06`); float or fixed-point internal mix, soft limiter/clip at output. |
| Buses | BGM, SE, Voice, Master | Same | Per-bus gain + master gain; matches original category naming. |
| SFX preload pool | 24 MiB | 32 MiB | Decoded PCM/ADPCM clips; LRU if exceeded. |
| BGM/voice streaming rings | 16 MiB | 24 MiB | Decode compressed OGG Vorbis (~128-160 kbps stereo) or ADPCM on a worker thread; 64-128 KiB compressed reads. |
| Mixer working buffers | 4 MiB | 8 MiB | Double/triple output buffers are tiny (1024 frames x 4 bytes = 4 KiB per block). |
| **Audio total** | **48 MiB** | **64 MiB** | Matches section 3. |
| Streaming I/O | <= 4 concurrent compressed streams, 64-128 KiB reads | 8 streams | ~16-20 KB/s per OGG stream at 128-160 kbps; negligible disk load. |

`[UNKNOWN]` Original audio codec/asset sizes inside the IoStore are owned by `a10`/`b12`/`e03`.
`[ASSUMED]` Convert all original audio offline into `.dgpack` OGG Vorbis/ADPCM/PCM; do not rely
on firmware `sceAjm`/`sceAudiodec` in v1.

### 4.3 Video

`[VERIFIED-PUBLIC]` OpenOrbis declares `sceAvPlayer` (high-level player: init/start/stop/pause/
resume/jump/get video data), `sceVideodec`/`sceVideodec2` (raw decoder create/decode/flush) and
`sceVdecCore` headers, but the header prototypes are mostly unreversed `void` placeholders and
homebrew usability is not proven by the toolchain docs. OpenOrbis's `SDL2` sample ships a
`video.mp4` asset and `piglet` sample has a `videos` directory, which only proves sample assets
exist, not that hardware decode works from homebrew. `[VERIFIED-LOCAL]` The `.pak` contains
**86 `ftyp` signatures** and **89 `.mp4` mentions**; `.ucas` contains 85 `.mp4` mentions
(byte-pattern spot check; authoritative movie inventory is owned by `a11`/`e04`).

| Item | Target budget `[ASSUMED]` | Hard cap | Rules |
|---|---:|---:|---|
| Max video format | 1920x1080 @ 30 fps H.264 High profile, Level 4.0/4.1, yuv420p | 1080p30 H.264 | Pre-transcode original movies offline if needed; no 4K, no 60 fps, no HEVC requirement on base PS4. |
| Default in-game movie format | 1280x720 @ 30 fps H.264, <= 4 Mbps | 1080p30 <= 8 Mbps | 1080p reserved for title/intro/credits where decode is the main workload; 720p for in-engine backgrounds. |
| Audio in video | AAC-LC 48 kHz stereo inside MP4, or separate OGG routed through mixer | Same | If using separate audio, sync via presentation timestamps and route through Voice/BGM bus. |
| Decode surfaces | 96 MiB (8-12 NV12 1080p frames: 1920x1080x1.5 = 3.04 MiB each, + decoder work buffers/ring) | 128 MiB | Released when video stops; counts only while video is active (section 3). |
| Software decode fallback | 720p30 max, <= 2 worker threads, frame-drop to audio clock | 4 threads | Only if hardware decode (`sceAvPlayer`/`sceVideodec`) is unusable from homebrew; Jaguar cannot sustain 1080p software H.264 alongside gameplay. |
| Disk bandwidth | 1080p 8 Mbps = 1 MB/s; 720p 4 Mbps = 0.5 MB/s | - | Trivial vs HDD; buffer 2-4 s ahead (a few MiB) on streaming thread. |
| Original movie footprint | `[ASSUMED]` <= 150 MiB after transcode | 250 MiB | To be confirmed by `a11`/`e04` census. |

`[UNKNOWN]` Whether `sceAvPlayer`/`sceVideodec` work in unprivileged homebrew on current
firmware is the main open question for `c09`; the clean-room `VideoPlayback` interface (`d11`)
must hide either backend.

---

## 5. CPU frame-time budget and threading

### 5.1 Frame-time targets

`[ASSUMED]` Base PS4 target: **60 FPS for 2D/UI-heavy gameplay and menus** (16.67 ms frame),
**30 FPS minimum for heavier scenes** (33.3 ms frame). Frame-time split at 60 FPS:

| Stage | Target | Hard cap | Notes |
|---|---:|---:|---|
| Main/simulation/UI update | 4.0 ms | 7.0 ms | Fixed 60 Hz tick; avoid per-frame allocations/string formatting. |
| Render command recording (CPU) | 4.0 ms | 7.0 ms | <= 400 draws/frame target; batched 2D. |
| GPU submission/present + driver overhead | included above | - | VSync flip via VideoOut; avoid busy-wait spin loops. |
| Audio mixing (own thread) | 0.5 ms per block | 1.5 ms | 1024 frames every 21.33 ms; priority thread. |
| Streaming/IO worker | 1.0 ms average | 3.0 ms spike | Async reads/decompression; never blocks render/audio. |
| Margin | >= 4.0 ms | - | Absorbs OS/driver jitter, GC-free runtime still needs cache misses. |

At 30 FPS, scale main/render caps proportionally (e.g. <= 12 ms each) but keep streaming/audio
budgets unchanged.

### 5.2 Threading model

`[VERIFIED-PUBLIC]` 8 Jaguar cores in two 4-core modules, each with a shared 2 MiB L2; ps4-kit
notes warn that cross-module data sharing is costly and that thread priorities can be assigned
by name. `[VERIFIED-PUBLIC]` PS4 threads come from libkernel (`scePthread`) and musl stdio locks
are not enabled for them unless wrapped (ps4-kit `stdio` note).

| Thread | Count | Priority `[ASSUMED]` | Owns | Rules |
|---|---:|---|---|---|
| Main / game logic | 1 | normal (0x2BC default in OpenOrbis UserService doc) | State stack, input polling, simulation, UI | Fixed timestep; posts render commands; no file I/O or blocking waits on GPU. |
| Render / present | 1 | normal-high | Command buffer recording, submit, VideoOut flip | No heap alloc after warm-up; no shader compilation; waits on flip fence with timeout. |
| Audio mixer | 1 | high | Mix blocks, `sceAudioOutOutput` | No dynamic allocation, no blocking mutex; reads from lock-free SPSC ring; decodes on worker. |
| Streaming / IO worker | 1-2 | low | `.dgpack` reads, decompression, upload staging, audio decode | LRU open-file cache (<= 64 open files); sequential >= 64 KiB reads. |
| Video decode (only during movies) | 0-1 | normal | `sceAvPlayer`/decoder pump | Optional; may reuse streaming thread if hardware decode is asynchronous. |

Total busy application threads <= 6 (leaving 2 cores for OS/system services/driver). `[ASSUMED]`
Prefer keeping producer/consumer pairs on the same Jaguar module if affinity control is
available/measurable; otherwise keep worker count small (<= 4) and avoid cross-thread
ping-pong on the critical path.

`[ASSUMED]` Runtime synchronization rules:
- Use lock-free SPSC rings for main->render, streaming->main, streaming->audio; never hold a
  mutex while calling into GPU/audio system APIs.
- Logging through one logger mutex or ps4-kit's wrapped stdio; never concurrent raw `printf`
  from multiple threads (ps4-kit notes stack corruption without stdio locks).
- Avoid C++ exceptions across thread/API boundaries in the runtime core; compile with
  exceptions/RTTI only where the toolchain needs it (libc++ supports them; treat as
  implementation detail). Prefer error codes/`Result` types.
- Thread priorities: audio highest, render next, streaming lowest; verify actual scheduler
  behavior with `c12` thread dumps/profiler.

---

## 6. Filesystem, packaging, save data, startup time

### 6.1 Package layout and read-only content

`[VERIFIED-PUBLIC]` OpenOrbis `docs/MD/Building Homebrew.md`:

- Required package root: `sce_sys/icon0.png` (512x512 24-bit PNG, **no alpha**),
  `sce_sys/param.sfo`, `eboot.bin`.
- Content ID format `IV0000-BREWXXXXX_00-YYYYYYYYYY000000` for homebrew; package type "Game
  Package"; built with LibOrbisPkg/PkgEditor (`c04` owns the concrete packaging path).
- All third-party files read at runtime must be inside the package; `/App0/` refers to the root
  directory of the package in the app sandbox `[VERIFIED-PUBLIC]` (OpenOrbis `Building
  Homebrew.md`); treat the package root as **read-only**.
- `[ASSUMED]` Install our converted `.dgpack` archive(s) and manifest under `/App0/data/`
  (e.g. `/App0/data/game.dgpack`, `/App0/data/manifest.bin`), with `/App0/eboot.bin` and
  `/App0/sce_sys/...` at package root.

### 6.2 Writable paths and saves

| Purpose | Mechanism | Evidence | Rules |
|---|---|---|---|
| Official save slots | `sceSaveDataInitialize3`, `sceSaveDataMount`, `sceSaveDataUmount`, `sceSaveDataSetParam`, `sceSaveDataDelete` (OpenOrbis `SaveData.h`) | `[VERIFIED-PUBLIC]` OpenOrbis header; mount-point/struct details still partially unreversed | Use for user-visible saves on PS4 when available; mount only around save/load operations, unmount immediately; keep save <= 1 MiB target (8 MiB cap). |
| Homebrew writable data | `/data/<AppName>/` directory | `[VERIFIED-PUBLIC]` ps4-kit diagnostics docs use `/data/<App>` (e.g. `/data/Crema`, `/data/HENkaku`); `[VERIFIED-PUBLIC]` `/data` is case-sensitive | Use as fallback when `sceSaveData` is unavailable in a loader/test environment (e.g. `/data/DrunkenGoddessReflux/`); create directory at boot; never assume case-insensitive names. |
| Temporary data | `sceAppContentTemporaryDataMount2` / `sceAppContentTemporaryDataUnmount` (OpenOrbis `AppContent.h`) | `[VERIFIED-PUBLIC]` header exists; semantics unreversed | Optional; keep temp cache <= 32 MiB; clean on boot if stale. |
| Network dev shares | ps4-kit `/net/<name>` SMB/NFS read-only mounts | `[VERIFIED-PUBLIC]` ps4-kit `ps4_kit_io.h` | Development/telemetry only; never required by the game runtime. |

`[ASSUMED]` Save format: versioned header + CRC32, little-endian, atomic replace (write
`save.tmp` in the same mounted directory, flush/close, then `rename` to `save.bin`; PS4
filesystems have no links, so rename is the atomic primitive). Host build uses a normal
directory (`%LOCALAPPDATA%` / `$XDG_DATA_HOME`) behind the same `ISaveStore` interface (`d09`).

### 6.3 I/O rules

- `[VERIFIED-PUBLIC]` ~250 open-file platform limit; keep our LRU open-file cache <= 64 handles.
- `[VERIFIED-PUBLIC]` Case-sensitive `/data`; no symlinks/hardlinks; kernel refuses relative
  paths. Always build absolute, tidy paths (`/App0/...`, `/data/...`); use lowercase canonical
  asset names inside `.dgpack`.
- `[ASSUMED]` `.dgpack` layout: 64-byte aligned blocks, 64-256 KiB read chunks, zlib or LZ4
  compression (OpenOrbis has `Zlib.h`; LZ4 is tiny and faster to decode on Jaguar), per-chunk
  CRC32, manifest with offset/size/type/flags. Sequential prefetch for next scene; never random
  seek per sprite.
- `[ASSUMED]` Storage throughput target: sustained >= 20 MB/s sequential from base HDD
  (typical 2.5" SATA II HDD is far above this for large reads, but random 4K seeks are slow);
  startup reads <= 64 MiB to reach title screen; gameplay streaming <= 2 MB/s average.
- `[VERIFIED-LOCAL]` Original release loose footprint: **107 files, 1,195,382,651 bytes**
  (~1.11 GiB) excluding the cache marker; `.pak` 592,471,391 bytes, `.ucas` 390,163,568 bytes,
  `.utoc` 849,459 bytes, `global.ucas` 3,485,872 bytes, `global.utoc` 842 bytes, shipping exe
  151,393,064 bytes, launcher exe 736,048 bytes, `steam_api64.dll` 22,777,768 bytes.
  `[ASSUMED]` Converted `.dgpack` package target <= 1.2 GiB base profile (<= 2.0 GiB optional
  high-res texture pack), so the installed game stays in the same footprint class as the
  original.

### 6.4 Startup time budget

`[VERIFIED-PUBLIC]` No official PS4 launch-to-eboot timing is documented; `[ASSUMED]` system
launch/XMB overhead is ~2-4 s and not under our control. App-side budget (measured from first
instruction of `main` to interactive title/first frame, instrumented via `c12` timestamps):

| Phase | Target | Hard cap | Notes |
|---|---:|---:|---|
| System modules + UserService + VideoOut + AudioOut + Pad init | 150 ms | 400 ms | Load the 5 core system modules before/at startup `[VERIFIED-PUBLIC]` requirement. |
| Mount package + open `.dgpack` + verify manifest | 100 ms | 250 ms | No full archive scan at boot; manifest precomputed. |
| Load boot UI/fonts/small assets + title screen first present | 800 ms | 1,500 ms | <= 16 MiB boot read target; show a simple splash/logo first if needed. |
| First interactive frame after title ready | 300 ms | 700 ms | Input polling active, audio started. |
| **Total app-side to title** | **<= 1.5 s** | **<= 3.0 s** | Plus system launch overhead (assumed 2-4 s) => target cold launch-to-title <= 5 s. |
| First gameplay scene after confirm | <= 2.0 s | <= 4.0 s | Stream during title/transition; background streaming keeps frame hitches < 50 ms. |

---

## 7. Controller / input constraints

`[VERIFIED-PUBLIC]` OpenOrbis `Pad.h`/`Pad.md`: `scePadInit`, `scePadOpen`/`scePadOpenExt`,
`scePadRead`/`scePadReadState`, `scePadClose`, `scePadSetLightBar`, `scePadSetVibration`,
`scePadGetControllerInformation`. Button bitmask constants include L3/R3/Options/Up/Right/Down/
Left/L2/R2/L1/R1/Triangle/Circle/Cross/Square; `OrbisPadData` carries buttons, left/right stick
bytes, analog L2/R2, gyro orientation/velocity/acceleration, touchpad data, connected flag and
timestamp. Share/PS buttons are system-owned and not in the normal state mask. User ID comes
from `sceUserServiceGetInitialUser`/`sceUserServiceGetForegroundUser`.

`[VERIFIED-LOCAL]` Original Steam Input manifest (`Config/SteamInput/game_actions_4150720.vdf`
and `ps4_controller.vdf`, 10 VDF files, 2 action sets `GameControls` and `SearchControls`,
11 distinct `#Action_*` names: Up, Down, Left, Right, Interact, Back, Menu, TabLeft, TabRight,
Move, Camera). DS4 default mapping observed in `ps4_controller.vdf`:

| DS4 input | `GameControls` action | `SearchControls` action |
|---|---|---|
| Cross (`button_a`) | Interact (Confirm) | Search_Interact |
| Circle (`button_b`) | Back | Search_Back |
| D-pad | Up/Down/Left/Right | Search_Up/Down/Left/Right |
| Options (`button_escape`) | Menu | Search_Menu |
| L1 (`left_bumper`) | TabLeft | Search_TabLeft |
| R1 (`right_bumper`) | TabRight | Search_TabRight |
| Left stick (`joystick_move`) | (not bound in GameControls) | Move |
| Right stick (`joystick_move`) | Camera | Search_Camera |

The DS4 profile uses only `four_buttons`, `dpad`, `joystick_move`, and `switches` group modes;
it has **no touchpad/gyro binding** `[VERIFIED-LOCAL]`. `[ASSUMED]` Input layer (`d07`) exposes
semantic actions (not raw buttons), polls `scePadReadState` once per frame on the main thread,
supports controller hot-plug/disconnect (treat disconnected as neutral + pause prompt), and
optionally drives lightbar/vibration. Task `c07` owns the detailed mapping implementation.

---

## 8. Architecture implications and design rules for the clean-room C++ runtime

These rules bind tasks `d01`-`d12` and the PS4 platform work:

1. **Platform isolation (`d02`).** Only `src/platform/ps4/` may include OpenOrbis/ps4-kit/PS4
   headers. Core code includes our own `platform.h` interfaces (time, threads, file, memory,
   system info, video/audio/pad backends). Host builds (Windows/Linux) must compile the full
   core without any PS4 SDK.
2. **Host-testable by default.** Every subsystem has a deterministic host backend (null/software
   renderer, WAV audio sink, file-backed input replay, directory save store, raw/software video
   sequencer). CI runs unit tests on Windows/Linux; PS4 ELF build is the second gate.
3. **Renderer abstraction (`d04`, `c06`).** Core records a frame command list (draw sprites/
   quads/meshes, set texture/pipeline, push constants, render targets, clear, present). Backends:
   host software/null; PS4 Vulkan/RADV via ps4-kit (default candidate) or native GNM via
   OpenGNM. No direct Vulkan/GNM calls in gameplay/UI code. Shaders are precompiled assets.
4. **2D-first batching.** UI/sprites/backgrounds are batched into few draw calls (target
   < 100/frame, cap 400/frame at 60 FPS). Texture pages/atlases are grouped to keep switches
   <= 128/frame. Simple 3D/skeletal path optional behind same command list.
5. **Memory budgets are code-enforced.** Central allocator/budget registry implements section 3
   caps; frame arenas, asset pools, texture LRU; no unbounded `std::vector` growth in hot loops;
   log/telemetry peak per category. Define `ac_ps4_reclaim_memory` when using ps4-kit RADV.
6. **Asset format `.dgpack` (`d12`).** Single/few archive(s) with manifest (ids, types,
   offsets, sizes, compression, hashes), 64-256 KiB chunks, zlib/LZ4 decompression, 64-byte
   alignment. Offline converters (`e01`-`e08`) produce BCn textures, 48 kHz audio, H.264 video,
   TTF/OTF + glyph data, portable JSON/DataTable equivalents, localization strings. Runtime
   never parses UE5 `.pak`/`.ucas`/`.utoc`/Oodle/Zen.
7. **I/O layer (`d03`).** Reads only from `/App0/data/` (read-only) at runtime; async worker
   with LRU open-file cache <= 64; absolute tidy paths; case-sensitive canonical names; chunked
   sequential reads with read-ahead; CRC verification; graceful missing/corrupt asset fallback.
8. **Audio (`d06`, `c10`).** Software mixer core (48 kHz S16 stereo, 1024-frame blocks, 32
   voices target/64 cap, buses BGM/SE/Voice/Master). PS4 backend uses only `sceAudioOut` in v1;
   dedicated high-priority audio thread with lock-free SPSC command/stream rings and no
   allocation in callback. Host backend writes WAV for tests.
9. **Video (`d11`, `c09`).** `IVideoPlayer` interface; PS4 backend probes `sceAvPlayer` /
   `sceVideodec` at runtime, falls back to software decode (720p30 cap, <= 2 threads) or
   transcode-only policy; never blocks render/audio threads; routes audio via mixer. Original
   movies pre-transcoded offline to H.264 MP4 720p/1080p30.
10. **Input (`d07`, `c07`).** Semantic action map matching `GameControls`/`SearchControls` with
    DS4 mapping from section 7; main-thread polling; deadzone/trigger thresholds; hot-plug and
    disconnect handling; optional lightbar/vibration.
11. **Save/settings (`d09`, `b08`).** Versioned, CRC32-checked, atomic temp+rename; PS4 backend
    uses `sceSaveData` mount/unmount around operations with `/data/<App>` fallback; host uses
    directory; corrupt/old saves migrate or fall back to defaults; settings separate small file.
12. **State stack & event loop (`d08`).** Fixed 60 Hz simulation tick, render interpolation for
    smooth motion, frame-time clamp (avoid spiral of death), state stack for boot/title/game/
    search/pause/result; no hidden blocking operations on the main thread.
13. **Threading.** Exactly the roles in section 5.2; total busy threads <= 6; audio > render >
    main > streaming priorities; lock-free queues; single logger; no concurrent raw stdio; no
    exceptions across threads.
14. **Startup.** Follow the phase budget in section 6.4; load the 5 system modules first; open
    package + manifest; show title with <= 16 MiB boot read; defer heavy scene assets; emit
    timestamp telemetry to file/log for `c12`.
15. **Fonts/localization (`d05`, `d10`, `e02`, `e07`).** Convert original fonts/text to
    TTF/OTF + prebuilt glyph atlases + compact string tables (English + Japanese observed in
    Steam Input localization; full language list owned by `b13`/`e07`). UI text uses atlas
    quads, not runtime glyph rasterization on hot paths.
16. **Telemetry (`c12`).** Runtime exposes counters for per-category memory, frame stage times,
    draw calls, texture binds, streaming bytes/hitches, startup timestamps, open handles. Host
    tests assert deterministic budget/limits; hardware runs validate the `[ASSUMED]` numbers and
    update this document.
17. **Clean-room hygiene.** No iOS-port code/assets/reports; no Sony proprietary SDK headers or
    binaries; only original PC data converted offline + public open-source toolchains
    (OpenOrbis, OpenGNM, ps4-kit/Mesa/vkd3d, clang/LLVM). No original binaries/media committed.

---

## 9. Open questions and blockers to verify

| Item | Status | Owner / next step |
|---|---|---|
| Final renderer backend (Vulkan/RADV vs native GNM) | `[UNKNOWN]` | `c06`: build triangle/clear prototype on both paths if feasible; measure draw overhead and driver memory on hardware; feed results back here. |
| Real usable memory under homebrew loader on base PS4/Pro | `[ASSUMED]` | `c12`: read available memory/heap stats on console, record peak per category; adjust section 3 caps. |
| `sceAvPlayer`/`sceVideodec` availability and behavior in homebrew | `[UNKNOWN]` | `c09`: probe on hardware; if unusable, adopt software/transcode fallback; confirm original movie list via `a11`/`e04`. |
| `sceAudioOut` latency/port/sample-rate behavior and suspend/resume | `[ASSUMED]` | `c10`: implement and measure 1024-frame blocks, test suspend/resume, update audio budget. |
| `sceSaveData` mount/struct details on OpenOrbis | `[UNKNOWN]` | `c04`/`d09`: test save mount/unmount on hardware; if struct layout incomplete, ship `/data/<App>` fallback first and document. |
| Actual original texture/audio/video asset sizes and codecs | `[UNKNOWN]` | `a02`-`a04`, `a10`, `a11`, `e01`-`e04`: census outputs replace spot-scan numbers in section 4; keep budgets if within caps. |
| HDD real sequential/random throughput on test console | `[ASSUMED]` | `c12`: micro-benchmark reads of 64 KiB/1 MiB blocks from `/data` or `/app0`; update I/O rules. |
| Startup time from XMB launch to first frame | `[ASSUMED]` | `c12`: timestamp boot trace; target <= 5 s cold launch-to-title. |
| OpenOrbis/Piglet `PrecompiledShaders` dependency and licensing for distribution | `[UNKNOWN]` | `c01`/`c02`/`c06`: only matters if Piglet path is considered; default Vulkan/GNM paths avoid it. |
| Firmware version support for `opengnm-psbc` / GNM firmware init | `[VERIFIED-PUBLIC]` validated on FW 9.00 by upstream; other firmware versions `[UNKNOWN]` | `c02`/`c06`: verify on target console firmware. |

---

## 10. References (accessed 2026-12-29)

- Wikipedia, "PlayStation 4 technical specifications" (REST API extract):
  https://en.wikipedia.org/wiki/PlayStation_4_technical_specifications
- OpenOrbis PS4 Toolchain (`master` commit `0a1aaf9dd4a92695538bdeb09fb056d06dd11725`):
  - https://github.com/OpenOrbis/OpenOrbis-PS4-Toolchain (README, `include/orbis/*.h`)
  - `docs/MD/Building Homebrew.md`, `docs/MD/PS4 Libraries/{Libkernel,VideoOut,Pad,UserService}.md`
  - `samples/{audio-wav,graphics,piglet,SDL2,input,system,threading}/README.md`
  - `include/orbis/{AudioOut,AvPlayer,Videodec,VideoOut,Pad,UserService,SaveData,AppContent,GnmDriver}.h`
- iHaiDeeZ/ps4-kit (`main` commit `a59130492a134443ba7ce747e56968127fe11142`):
  - https://github.com/iHaiDeeZ/ps4-kit (README.md)
  - `docs/gpu-thread-performance.md`
  - `docs/merge-notes/io-toolchain.md`
  - `runtime/ps4_kit_io.h`
- PS4-OpenGNM/opengnm (`main` commit `4b295ca54c82c83acf308d1c646a2dfa9ae57350`):
  - https://github.com/PS4-OpenGNM/opengnm (README.md)
- Local derived manifest: `analysis/ps4/original_runtime_inputs.json` (generated by
  `python tools/ps4/collect_runtime_inputs.py --original C:\dgps4-cache\original --out analysis\ps4\original_runtime_inputs.json`).
- Project context: `docs/PROJECT_CONTEXT.md`.
