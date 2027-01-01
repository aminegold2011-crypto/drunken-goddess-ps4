# PS4 asset pipeline and streaming strategy

Task: `c08` — PS4 asset streaming and asset format strategy (owner: agent-26).
Status: design baseline with validated manifest schema and executable validator. No claim in this
document was measured on PS4 hardware; every hardware-dependent number is labelled as a planning
assumption or a test item for `c06`/`c12`.

Companion files delivered with this document:

| File | Purpose |
| --- | --- |
| `docs/ps4/asset_manifest.schema.json` | Machine-readable JSON Schema (Draft 2020-12) for the runtime asset manifest `dg.asset-manifest/1`. |
| `docs/ps4/examples/asset_manifest.example.json` | Synthetic 3-pack / 11-entry example covering textures, audio (PCM + streamed Vorbis), video (loose MP4), font, data (raw + zlib), shader. |
| `tools/ps4/validate_asset_manifest.py` | Stdlib-only semantic validator (+ optional `jsonschema` cross-check); checks alignment, bounds, overlap, block tables, dependency cycles and FAT32/exFAT path rules; can hash packs and verify payloads with `--root` / `--verify-payloads`. |
| `tools/ps4/selftest_validate_asset_manifest.py` | Synthetic positive/negative test suite (20 checks) for the validator. |

Related tasks whose output this design consumes or constrains: `d12`/`d03` (`.dgpack` pack format and
C++ reader), `c04` (PKG packaging), `c05` (runtime constraints/budget), `c09` (video), `c10` (audio),
`c01`/`c02`/`c06` (GPU API choice: GNM vs ps4-kit Vulkan), `e01`–`e08` + `a10`/`a11`/`a12` (asset
conversion pipelines), `c12` (hardware telemetry).

Evidence labels used below:

- **[LOCAL]** — verified in this workspace against the original cache or a pinned public repository.
- **[PUBLIC]** — public PS4 platform fact or documented toolchain behaviour; still worth confirming
  with `c04`/`c05`/`c12` for the exact test firmware.
- **[DESIGN]** — decision made by this task.
- **[TEST]** — hypothesis that requires hardware or converter measurement before it is treated as fact.

---

## 1. Source footprint (ground truth)

Measured from `C:\dgps4-cache\original` after `python bin\ps4-fetch.py ensure`
(`original-ue5-core.zip`, SHA-256 `221beba263d4e536aeb30370ffc223acfed48029625b41662aa327bf555700f7`):

| Item | Bytes | MiB | SHA-256 (first 16 hex) |
| --- | ---: | ---: | --- |
| `Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.pak` | 592,471,391 | 565.02 | `5ce71aed856d5d41` |
| `Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.ucas` | 390,163,568 | 372.09 | `03a5b87ed0fb7629` |
| `Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.utoc` | 849,459 | 0.81 | `6a4290fe24af158d` |
| `Content/Paks/global.ucas` | 3,485,872 | 3.32 | `40c9c3bb050cf4ea` |
| `Content/Paks/global.utoc` | 842 | 0.00 | `df13f8e852adcf1d` |
| **All five pak files** | **986,971,132** | **941.25** | — |
| `Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` | 151,393,064 | 144.38 | `9c657b7870bdf0cb` |
| All extracted files (107, excluding cache marker) | 1,195,382,651 | 1,140.01 | — |

Container notes ([LOCAL], byte-level headers):

- IoStore TOCs start with magic `-==--==--==--==-` and version byte `08`.
- Main `.pak` footer magic is `0x5A6F12E1` (version 12 per `docs/PROJECT_CONTEXT.md`).
- The original containers are compressed UE5 packages (Oodle codec family is the UE5 default;
  codec confirmation is owned by `a06`/`a07`). **Oodle must not be shipped as the runtime decoder**
  for a clean-room homebrew port: all conversion/decompression happens offline on the build host, and
  the PS4 package contains only clean-room converted payloads described by this pipeline.
- The converted payload census (textures/audio/video/data/fonts, counts and raw sizes) will come from
  `e01`–`e08` plus `a10`/`a11`/`a12`. Until those land, the size budgets in §9 are planning targets
  based on the 941 MiB compressed source above, not a measured converted total.

---

## 2. What the OpenOrbis toolchain actually exposes (evidence)

Pinned clone: `OpenOrbis/OpenOrbis-PS4-Toolchain` commit `0a1aaf9dd4a92695538bdeb09fb056d06dd11725`
(2026-02-27), cloned outside the repo to `C:\dgps4-cache\third_party\OpenOrbis-PS4-Toolchain`.

| Fact | Evidence | Consequence for this design |
| --- | --- | --- |
| Raw file syscalls are declared with real prototypes: `sceKernelOpen` (L339), `sceKernelClose` (L81), `sceKernelRead` (L363), `sceKernelPread` (L349), `sceKernelPreadv` (L351), `sceKernelLseek` (L295), `sceKernelFstat` (L141), `sceKernelStat` (L415). | `include/orbis/libkernel.h` (707 lines, SHA-256 `D15C4934…D98EA`) | Primary IO path uses `sceKernelOpen` + `sceKernelPread` + `sceKernelFstat` + `sceKernelClose`. |
| Async readiness primitives: `sceKernelCreateEqueue` (L91), `sceKernelAddReadEvent` (L39), `sceKernelWaitEqueue` (L445). | same header | Optional event-driven readiness; v1 uses blocking `pread` on a small worker pool because it is simpler and does not depend on equeue semantics. |
| Memory primitives: `sceKernelAllocateDirectMemory` (L49), `sceKernelAllocateMainDirectMemory` (L51), `sceKernelMapDirectMemory` (L305), `sceKernelMapFlexibleMemory` (L309), `sceKernelMmap` (L323), `sceKernelMprotect` (L325), `sceKernelMsync` (L327), `sceKernelReserveVirtualRange` (L379), `sceKernelGetDirectMemorySize` (L167), `sceKernelAvailableDirectMemorySize` (L53). | same header | GPU-visible pools use `sceKernelAllocateDirectMemory` + `sceKernelMapDirectMemory`. File-backed `sceKernelMmap` is available in the ABI but is **not** on the critical path (see §5). |
| `libSceFios2` is declared as 167 `void sceFios*();` stubs with **zero parameters** (349-line header, SHA-256 `643D0631…E1FF0`). | `include/orbis/Fios2.h` | FIOS2 (Sony's async file layer) cannot be called safely from OpenOrbis headers as shipped. Not used in v1; re-evaluate only if `c04`/`c05` finds verified prototypes. |
| No `sceKernelAio*`, `aio_read` or `aio_suspend` declaration exists in any `include/orbis/*.h` header (grep count: 0). | `include/orbis/*.h` | libkernel AIO is not exposed by this toolchain revision. Do not depend on it; use worker threads + `sceKernelPread`. |
| GNM exports are command-buffer oriented: 115 `sceGnm*` declarations in `GnmDriver.h` (SHA-256 `F7C99324…3DC36`), and the only GNM type header (`_types/gnm.h`, 252 bytes) defines `OrbisGnmDrawFlags` only. No texture/garlic/tiling structs or alignment constants are exposed. | `include/orbis/GnmDriver.h`, `include/orbis/_types/gnm.h` | Texture tiling/alignment values cannot be verified from OpenOrbis alone; they are tracked as [TEST] and owned by `c06` (and `c02` if OpenGNM is chosen). |
| Official sample layout installs an `assets/` tree into the PKG (`ASSETS := $(wildcard assets/**/*)` → `create-gp4` → `PkgTool.Core pkg_build`) and the sample reads `/app0/assets/audio/<file>.wav` at runtime. | `samples/audio-wav/Makefile`, `samples/audio-wav/audio-wav/main.cpp` | `/app0/assets/` is the canonical installed asset root. Loose-file path `/app0/assets/...` works with `drwav`/libc in a PKG build. |

Additional [PUBLIC] platform facts used for the design (to be re-confirmed on target firmware by
`c05`/`c12`):

- PS4 uses 8 GiB unified GDDR5 shared by CPU and GPU; the OS reserves a system partition, leaving
  roughly 4.5–5 GiB for a game on base PS4 (PS4 Pro shares the 8 GiB total and adds GPU resources).
  This design budgets against **4.5 GiB (4,608 MiB)** usable.
- PS4 OS is FreeBSD-derived; `/app0` is a read-only PFS image mounted from the installed PKG.
  PFS is case-sensitive.
- `app0:/` is read-only at runtime; writable data belongs in save data (`/savedata0` or similar,
  `d09` scope), never next to assets.

---

## 3. Target directory layout

### 3.1 Installed PKG (`/app0`)

```text
/app0/
  eboot.bin                       # self/ELF built by OpenOrbis (c04)
  sce_sys/                        # param.sfo, icon0.png, about/right.sprx (c04)
  assets/
    manifest.json                 # exactly one dg.asset-manifest/1 manifest (§7)
    packs/
      core.dgpack                # boot-critical resident: fonts, UI atlas, shaders, boot data
      ui_*.dgpack                 # UI screens/atlases (preload on screen transition)
      textures_*.dgpack           # gameplay textures (split before 2 GiB; see §3.2)
      audio_se.dgpack             # short SFX, raw PCM or chosen codec
      audio_bgm_*.dgpack          # streamed music (stream entries, 4 KiB aligned + chunked)
      audio_voice_*.dgpack        # streamed voice
      data.dgpack                 # DataTables/localization JSON blobs
    video/
      opening.mp4                 # loose files for the system media player (c09)
      *.mp4
```

- **Single root, single manifest, no directory enumeration at runtime.** `[DESIGN]`
- All logical and physical paths are **lowercase ASCII** matching
  `^[a-z0-9][a-z0-9._-]*(/[a-z0-9][a-z0-9._-]*)*$`, total length ≤ 120, segment ≤ 64, no trailing
  dot, no reserved DOS names (`con`, `prn`, `aux`, `nul`, `com1`–`com9`, `lpt1`–`lpt9`). The validator
  enforces these rules for both pack paths and entry paths.
- File extensions are optional for packed logical paths (`textures/chara/fam_albedo`), but loose
  files keep their real extension (`video/opening.mp4`) so the media player can consume the path.
- **Why packs instead of loose files for most assets** `[DESIGN]`: PFS/FAT32 directory traversal and
  per-file `open`/`stat` are expensive relative to sequential pack reads; packs reduce PKG file count,
  make loads sequential/read-ahead friendly, and let us enforce alignment at pack time. Loose files
  are reserved for payloads that must be handed to OS/system APIs as paths (movies) and for a small
  optional dev-override tree.

### 3.2 Pack sizing and split rules `[DESIGN]`

| Rule | Value | Reason |
| --- | --- | --- |
| Max pack file size | **2 GiB** (`2,147,483,648` bytes, schema maximum) | Safe inside 32-bit offsets, FAT32's 4 GiB − 1 limit, and PKG part limits; validator rejects larger packs. |
| Target pack size | 256 MiB – 1.5 GiB | Amortises open/read overhead while keeping loading-screen latencies bounded. |
| Boot pack (`core.dgpack`) | ≤ 64 MiB | Loaded fully and synchronously during startup (§10). |
| Splitting | Split by `kind` first (`texture`, `audio`, `ui`, `data`), then into numbered chunks (`textures_0.dgpack`, `textures_1.dgpack`) when a group exceeds ~1.5 GiB. | Keeps priority ordering predictable and allows partial installs/patches later. |
| Loose video files | Each < 4 GiB (FAT32 staging safe); total installed target ≤ 2.5 GiB aside from `eboot.bin` | Single-part PKG tooling guard until `c04` confirms multi-part support. |
| Layout inside a pack | Entries sorted by `(priority, residency rank: resident → preload → ondemand → stream, type)` then aligned; all offsets padded to the entry `align`, minimum 16 bytes, streaming entries 4 KiB. | Boot-critical bytes are contiguous at the front of `core.dgpack`; read-ahead and same-screen preloads are physically adjacent. |
| Pack count | ≤ 64 (schema cap) | Fits comfortably in the open-fd table hint (`max_open_fds`, default 32). |

### 3.3 Host/development layout

```text
<repo-or-build>/assets/            # same structure as /app0/assets, generated locally
  manifest.json
  packs/*.dgpack
  video/*.mp4
```

- Host runtime resolves `asset_root` (`/app0/assets` in the manifest) to `./assets` or the
  `DG_ASSET_ROOT` environment variable. On PS4 the root is `/app0/assets` (compile-time default).
- Build artifacts under `assets/` are never committed (`repo/.gitignore` already excludes media and
  archives). Only synthetic fixtures and tooling are committed.

---

## 4. Loading strategy: mmap vs streaming vs direct reads

### 4.1 Decision `[DESIGN]`

1. **No persistent file-backed `mmap` on PS4 in v1.** `sceKernelMmap` is exposed by OpenOrbis
   ([LOCAL] `libkernel.h:323`), but whether file-backed mappings of `/app0` PFS files are supported
   reliably on retail/homebrew firmware, and how they interact with PFS decompression/caching, is
   unverified [TEST — `c12` microbenchmark]. The runtime therefore uses explicit `pread` calls into
   caller-owned buffers. Host builds may use `mmap`/`MapViewOfFile` as an optional optimization for
   read-only structures, because both paths produce identical bytes from the same pack layout.
2. **Every packed entry has exactly two access modes:**
   - **Whole-entry load** (`residency` = `resident` | `preload` | `ondemand`): read `size` bytes at
     `offset` from the pack fd, decompress if `codec = zlib` (whole entry or `blocks`), verify size,
     hand ownership to the subsystem. Used for textures, audio clips, fonts, data tables, shaders.
   - **Streaming** (`residency = stream`): runtime keeps a ring of `chunk_size` buffers (default
     2–4 chunks), issues `pread` at `offset + n * chunk_size`, and feeds the consumer (audio mixer,
     future texture streamer). Stream entries are always `codec = none`, 4 KiB-aligned and
     self-delimiting (Ogg Vorbis pages, raw PCM frames, etc.).
3. **GPU textures go to direct memory** (`gpu_direct: true`): on PS4's unified GDDR5, direct memory
   allocated with `sceKernelAllocateDirectMemory` and mapped with `sceKernelMapDirectMemory` is
   accessible by both CPU and GPU. The loader `pread`s (or decompresses) **directly into the mapped
   GPU pool range** at a sub-allocation whose absolute address/offset respects the entry `align`,
   eliminating a second copy on the CPU heap. Alignment constants for tiled layouts remain [TEST]
   until `c06` confirms them; the manifest carries `align` per entry so the packer, not the runtime,
   decides the requirement.
4. **Video is loose, not packed.** `storage: "loose"` with `residency: "ondemand"`; the manifest
   tracks path/size/metadata, while playback is delegated to the platform player (`c09`) which needs
   a filesystem path. No runtime read loop in the asset layer.
5. **Single-fd-per-pack cache:** all pack fds are opened once at startup (after manifest parse) in
   priority order and kept open; `sceKernelPread` is positional and thread-safe, so multiple worker
   threads share fds without locks around the file offset. If a pack fails to open, entries in it
   remain resolvable but return a load error (no crash).

### 4.2 Why not mmap everything?

- `pread` gives deterministic error handling (short reads, EIO), bounded memory, and a single code
  path on host and PS4.
- GPU-bound data must land in direct memory anyway, which a file mapping cannot provide.
- Streaming entries need bounded ring buffers, not a mapping of a whole 1 GiB pack.
- File-backed `mmap` would only save one copy for read-only CPU data (JSON tables, fonts), which is a
  small fraction of the footprint (§9.2). If `c12` proves `/app0` mmap works and zero-copy matters,
  a v2 optimization can add it behind the same reader interface without changing the manifest.

---

## 5. Async IO and worker model

### 5.1 Options evaluated

| Option | Availability | Verdict |
| --- | --- | --- |
| `sceKernelPread` + worker thread pool | [LOCAL] `libkernel.h:349`; positional reads, no shared seek state | **Chosen for v1.** 2 worker threads by default (`io_hints.worker_threads`), request queue with priority (0–255) and cancellation for screen changes. |
| `sceKernelCreateEqueue` / `sceKernelAddReadEvent` / `sceKernelWaitEqueue` | [LOCAL] `libkernel.h:39,91,445` | Optional v2: useful for readiness-based streaming; v1 keeps blocking worker reads to avoid unverified event-struct semantics. Keep the scheduler interface ready for it. |
| `sceKernelPreadv` / `sceKernelReadv` | [LOCAL] `libkernel.h:351,367` | Optional: gather-read of a zlib block header + payload in one syscall; not required initially. |
| libSceFios2 (`sceFiosFHOpen`, `sceFiosFHPread`, `sceFiosCachePrefetchFHRange`, `sceFiosArchiveMount`, …) | [LOCAL] `include/orbis/Fios2.h` lists 167 names but only as `void f();` with no parameters/signatures | **Not usable as shipped.** Calling convention must be reverse-engineered and validated before it could be considered. Out of scope. |
| `sceKernelAio*` (libkernel AIO) | [LOCAL] 0 declarations in `include/orbis/*.h` | Not exposed by OpenOrbis revision `0a1aaf9`. Not used; would need external ABI verification. |
| `sceKernelMmap` | [LOCAL] `libkernel.h:323` | Not on the critical path; [TEST] in `c12` for optional zero-copy CPU tables. |
| GNM DMA / async compute | GNM only exposes command submission (`GnmDriver.h`); no file-to-GPU DMA | File → memory is always CPU `pread`; GPU copies/tiling happen after data arrives (or data is converted offline to GPU-native layout so no copy is needed). |

### 5.2 Scheduler behaviour `[DESIGN]`

- **Request**: `{entry_id, priority, completion_callback / completion token, target_buffer}`.
- **Priority preemption**: lower `priority` number first; `resident`/`preload` requests run ahead of
  `ondemand`; screen-transition cancellation drops queued `ondemand` requests for the old screen.
- **Chunking**: whole-entry reads larger than 4 MiB are issued as sequential 4 MiB `pread`s so a
  high-priority request can be interleaved; streaming entries issue one `chunk_size` `pread` per
  refill (audio default 64 KiB–256 KiB; texture stream hint 256 KiB–1 MiB).
- **Double buffering**: each streaming consumer holds at least 2 chunks so IO can fill chunk N+1 while
  chunk N is consumed. Audio refill deadline at 48 kHz stereo s16 with 64 KiB chunks:
  65,536 B / 192,000 B/s = **341 ms** per chunk — very tolerant of IO jitter [test target for `c12`].
- **Integrity**: `size` field checks are always enforced; per-entry `sha256` is optional and verified
  by the validator/packer and by debug builds, not on every retail load (would double IO CPU cost).
- **Failure policy**: read error or short read marks the entry failed, logs once with path/pack/offset,
  and returns a typed error to the subsystem (caller shows fallback/placeholder asset generated by
  code, never a base-game file).

---

## 6. Compression strategy

### 6.1 Payload policy `[DESIGN]`

| Asset type | On-disk payload | Runtime codec | Rationale |
| --- | --- | --- | --- |
| Textures | GPU block-compressed, GPU-native layout: BC7 (albedo/UI with alpha), BC5 (normals), BC4 (masks), BC1 (small/opaque UI where size matters), RGBA8 only for tiny UI/LUTs | `none` | BCn is already compressed; zlib yields little and adds CPU + a copy. Offline conversion is owned by `e01`/`d05`; exact BCn/tiling support depends on chosen GPU API (`c01`/`c02`/`c06`). |
| Audio — SFX/short clips | Raw PCM `s16le` (or chosen coded format once `c10` decides) | `none` (zlib optional if a PCM clip shrinks ≥ 15%) | Zero decode latency for frequent SFX; zlib only when it measurably shrinks. |
| Audio — BGM/voice | Self-delimiting stream: Ogg Vorbis (software decode, BSD-licensed) **or** AT9/MP3 via PS4 audio decode **if** `c10` verifies an encoder + decoder path; otherwise streamed PCM | `none` | Streamed entries are raw ranges; codec chosen per track is described in `format`/`meta.sample_format`. |
| Video | Loose MP4 (H.264/HEVC + AAC) produced offline | `none` | Played by system player (`c09`); manifest only records metadata. |
| Data tables / localization | UTF-8 JSON (or binary if size demands) | `zlib` whole-entry or `blocks` when it shrinks; else `none` | Text compresses 3–8×; boot-critical data stays `none` (schema forbids zlib for `resident`). |
| Fonts | TTF/OTF bytes and/or pre-baked glyph atlas (binary) | `none` for resident UI font; `zlib` allowed for `preload`/`ondemand` atlases | Resident font must load instantly; TTF/OTF are small (hundreds of KiB). |
| Shaders | Pre-compiled GNM/Vulkan binaries for PS4 target | `none` | Already binary and tiny; loaded at boot. |

### 6.2 Rules enforced by schema + validator

- `codec = zlib` entries are only allowed with `residency` `preload` or `ondemand` (never `resident`,
  never `stream`, never loose).
- A whole-entry zlib payload must **shrink**: `size < raw_size` (validator rejects non-shrinking
  zlib; packer must fall back to `none`).
- Seekable zlib uses `blocks[]`: each block is an independent zlib stream, 16-byte aligned,
  contiguous, `blocks[0].offset == offset`, `sum(block.size) == size`,
  `sum(block.raw_size) == raw_size`, and every block must shrink (`block.size < block.raw_size`).
  A block table enables random access and parallel inflate without inflating megabytes of JSON at
  once; the runtime may start with whole-entry zlib and add block support later (schema already
  accommodates both).
- Runtime decompressor: bundle a small clean-room/BSD zlib-compatible implementation (e.g. miniz or
  zlib compiled into the binary) and use the **same source on host and PS4** so unit tests exercise
  the exact inflate path.
- Offline compression: packer tests `zlib -6` on eligible payloads and stores compressed only if it
  saves at least 10% (`size <= 0.9 * raw_size`), a stricter rule than the validator's `<`.

### 6.3 Why not Oodle / LZ4 / custom LZ?

- Oodle runtime decoding is not shippable in a clean-room port; source assets are decompressed
  offline once. `[PUBLIC]`
- LZ4 would need a new decoder dependency and is weaker than zlib on text; its speed advantage is
  irrelevant for the small compressed budget here (data/fonts < 5% of payload).
- zlib is universally testable, deterministic, and already expected by `d03`/`d12` (“optional
  zlib”), keeping packer and C++ reader aligned without extra format work.

---

## 7. Manifest / index format

### 7.1 Format choice `[DESIGN]`

`assets/manifest.json` is UTF-8 JSON validated by `docs/ps4/asset_manifest.schema.json`
(`schema: "dg.asset-manifest/1"`, JSON Schema Draft 2020-12).

- JSON is diffable, trivially produced by Python converters and consumed by C++ (`d03`) with a small
  parser; it is generated deterministically (sorted keys/entries) so CI can diff manifests.
- **Size budget**: ≤ 2 MiB. Compact formatting (no indentation) keeps an entry around 250–350 bytes;
  ~3,000 entries ≈ 0.8–1.0 MiB. If the real converted manifest exceeds 2 MiB, add per-pack sidecar
  indexes in a v2 schema rather than parsing a multi-MiB JSON blob at boot; this is a measured
  decision for `d03`/`e01`–`e08`, not needed yet.
- **Host size/time check [LOCAL]**: cloning the example texture entry into a synthetic 3,000-entry
  manifest gives **944.2 KiB compact** (1,492.3 KiB pretty), i.e. 322 bytes/entry; host Python 3.12
  `json.loads` parsed it in **14.8 ms** and semantic validation took **14.5 ms**. (Python `jsonschema`
  / the built-in validator are CI/pack-time tools only; the runtime parser is C++ in `d03`.)
- A binary index (`manifest.dgidx`) is not required for v1; JSON parse timing on host and PS4 will be
  measured (host test included in implementation steps; PS4 timing via `c12`).
- The manifest is the single source of truth for both host tests and PS4 runtime. Packs are
  self-contained byte ranges; the manifest never depends on host paths.

### 7.2 Top-level schema summary

| Field | Required | Meaning |
| --- | --- | --- |
| `schema` | yes | Const `dg.asset-manifest/1`. |
| `manifest_version` | yes | Integer ≥ 1; bump on content regeneration. |
| `game_id` | yes | Const `drunken-goddess-reflux`. |
| `build_id` | yes | `[A-Za-z0-9][A-Za-z0-9._-]*`, opaque build identifier. |
| `generated_utc` | yes | RFC 3339 UTC timestamp. |
| `generator` | no | Tool name/version. |
| `asset_root` | yes | Const `/app0/assets`; host substitutes its own root. |
| `byte_order` | yes | Const `little`. |
| `alignment_policy` | yes | `{min_entry_alignment: 16|64|256|4096, page_alignment: 4096, direct_memory_alignment: 4096..2097152}`. |
| `io_hints` | no | `{default_chunk_bytes 4 KiB..16 MiB, worker_threads 0..16, max_open_fds 1..1024}`. |
| `packs[]` | yes (≥1) | `{id, path, kind, bytes (≤ 2 GiB), sha256, priority 0..255}`. `path` convention: `packs/<id>.dgpack`. |
| `entries[]` | yes | Asset records, see below. Max 200,000. |

### 7.3 Entry schema summary

Required on every entry: `path`, `type`, `format`, `storage`, `size`, `raw_size`, `codec`, `align`,
`residency`, `priority`, `meta`.

| Field | Values / constraints | Notes |
| --- | --- | --- |
| `path` | lowercase safe relative path, ≤ 120 chars, unique | Logical asset id; for `loose` entries it is also the physical path under `asset_root`. |
| `type` | `texture`, `audio`, `video`, `data`, `font`, `shader`, `raw` | Drives `meta` schema and loader subsystem. |
| `format` | `[a-z0-9][a-z0-9_+-]*` | Examples: `bc7`, `bc5`, `json`, `ttf`, `pcm_s16le`, `ogg_vorbis`, `mp4`, `gnm_fetch_bin`. |
| `storage` | `pack` or `loose` | `pack` requires `pack` + `offset`; `loose` forbids `pack`/`offset`/`blocks` and requires `codec=none`. |
| `pack` | id of a declared pack | Only for `storage=pack`. |
| `offset` | ≥ 0, multiple of `align` | Absolute byte offset in the pack; for `stream` must also be 4 KiB-aligned with `align ≥ 4096`. |
| `size` | ≥ 1 | Stored bytes (compressed size for zlib; file size for loose). |
| `raw_size` | ≥ 1 | Bytes after decompression; equals `size` when `codec=none`. |
| `codec` | `none`, `zlib` | `zlib` only for `preload`/`ondemand` of `data`/`font`/`shader`/`raw`/`texture`; `stream` and `loose` require `none`. |
| `align` | power of two 16..65536 | 16 for CPU data, 256 for `gpu_direct` linear textures [TEST: confirm GNM 256B], 4096/65536 for page/tiled data; stream entries require ≥ 4096. |
| `residency` | `resident`, `preload`, `ondemand`, `stream` | Load policy (§4.1). `resident` is loaded fully at boot from `core`/priority packs. |
| `priority` | 0..255 | Lower = earlier/more urgent. Boot critical 0–31, menu/UI 32–127, gameplay/optional 128–255. |
| `gpu_direct` | bool (optional) | Only for `type=texture`, requires `align ≥ 256`; load into direct-memory pool. |
| `chunk_size` | 4 KiB..16 MiB (optional) | Required for `stream`; read-ahead hint otherwise. |
| `blocks` | array of `{offset, size, raw_size}` | Seekable zlib chunk table; rules in §6.2. |
| `sha256` | 64 lowercase hex (optional) | Hash of raw (post-decompression) payload. |
| `deps` | array of entry paths (≤ 64, unique) | Must exist and be acyclic (validator DFS check); loader loads deps first. |
| `meta` | type-specific object | Strict per type: `texture` (`width,height,pixel_format,srgb,mip_count[,pitch_bytes]`), `audio` (`sample_rate,channels,sample_format,duration_ms[,loop,bitrate_kbps]`), `video` (`container,video_codec,width,height,duration_ms[,fps,has_audio,audio_codec]`), `font` (`family,style,glyph_count,kind`), `data` (`dataset,encoding[,schema]`), `shader` (`stage,dialect`), `raw` (`category`). |

Minimal entry examples:

```json
{
  "path": "textures/chara/fam_albedo",
  "type": "texture",
  "format": "bc7",
  "storage": "pack",
  "pack": "textures",
  "offset": 0,
  "size": 524288,
  "raw_size": 524288,
  "codec": "none",
  "align": 256,
  "residency": "ondemand",
  "priority": 150,
  "gpu_direct": true,
  "deps": ["shaders/gnm_fullscreen"],
  "meta": {"width": 2048, "height": 2048, "pixel_format": "bc7", "srgb": true, "mip_count": 12}
}
```

```json
{
  "path": "audio/bgm/title_theme",
  "type": "audio",
  "format": "ogg_vorbis",
  "storage": "pack",
  "pack": "audio",
  "offset": 16384,
  "size": 1048576,
  "raw_size": 1048576,
  "codec": "none",
  "align": 4096,
  "residency": "stream",
  "priority": 80,
  "chunk_size": 131072,
  "meta": {"sample_rate": 48000, "channels": 2, "sample_format": "vorbis", "duration_ms": 95000, "loop": true}
}
```

Loose video reference (system player path):

```json
{
  "path": "video/opening.mp4",
  "type": "video",
  "format": "mp4",
  "storage": "loose",
  "size": 10485760,
  "raw_size": 10485760,
  "codec": "none",
  "align": 4096,
  "residency": "ondemand",
  "priority": 30,
  "meta": {"container": "mp4", "video_codec": "h264", "width": 1920, "height": 1080, "duration_ms": 62000}
}
```

### 7.4 Validator usage

```powershell
# Offline structural + semantic check (no files needed; stdlib only)
python tools/ps4/validate_asset_manifest.py docs/ps4/examples/asset_manifest.example.json --no-jsonschema

# Full check against an asset root: pack size/SHA-256, loose file size, bounds, zlib inflate, entry SHA-256
python tools/ps4/validate_asset_manifest.py path/to/assets/manifest.json --root path/to/assets --verify-payloads

# Self-test (builds its own synthetic fixture; 20 positive/negative checks)
python tools/ps4/selftest_validate_asset_manifest.py
```

The validator is also the enforcement point for cross-field invariants JSON Schema cannot express:
unique entry paths, unique pack ids/paths, pack reference existence, `offset + size ≤ pack.bytes`,
alignment, non-overlap of entry ranges inside a pack, block-table contiguity/sums, dependency
existence and cycles, loose-file rules, streaming rules, and pack SHA-256 verification.

---

## 8. Memory alignment rules

| Data | Required alignment | Status |
| --- | --- | --- |
| All pack entries (default floor) | 16 bytes | [DESIGN]; schema `alignment_policy.min_entry_alignment` default 16. |
| zlib blocks (each independent stream) | 16 bytes, contiguous | [DESIGN]; validator enforced. |
| Streaming entries in packs (chunk boundaries) | 4096 bytes (`offset % 4096 == 0`, `align ≥ 4096`) | [DESIGN]; matches page-sized IO. |
| IO staging buffers / double buffers | 4096 bytes (allocate 4096-aligned, sizes multiple of 4096) | [DESIGN]; page aligned for `pread`. |
| Linear GPU textures (`gpu_direct`) | 256 bytes minimum | [TEST] GNM linear texture alignment commonly cited as 256 B; confirm with `c06`/`c02`. |
| Tiled GPU textures / render targets | 4096 or 65536 bytes (pick after `c06`; packer takes max from entry `align`) | [TEST] PS4 tiling granularity is typically 64 KiB-aligned in GNM; confirm. |
| Direct memory pool allocation (`sceKernelAllocateDirectMemory`) | pool base aligned to `direct_memory_alignment` (planned 2 MiB) and size multiple of 64 KiB; sub-allocations aligned to entry `align` | [TEST] confirm accepted alignment/granularity on target firmware via `c12`. |
| Audio PCM buffers | 256 bytes (sub-allocation) / 4096 for stream chunks | [DESIGN]; comfortably exceeds frame alignment. |
| CPU data blobs (JSON/fonts) | 16 bytes | [DESIGN]; SSE/NEON-safe. |

Packer obligations: for each entry compute `align = max(type_min, policy_min)`, round `offset` up to
`align`, and write zeros in padding; never rely on the runtime to copy-unaligned data. Validator
re-checks alignment after generation.

---

## 9. Memory and IO budgets

### 9.1 PS4 memory budget (planning ceiling 4,608 MiB usable) `[DESIGN]`, base [PUBLIC]/[TEST]

| Pool | Budget (MiB) | Notes |
| --- | ---: | --- |
| Runtime/engine code, C++ heap, stacks, third-party libs | 256 | Clean-room runtime, smaller than UE5. |
| GPU render targets, frame buffers, GNM/Vulkan command buffers | 384 | 1080p RGBA8 target = 8.3 MiB; several targets + depth + UI + command rings fit easily; headroom for 4x MSAA or higher resolution on Pro. |
| Texture streaming pool (`gpu_direct` direct memory) | 1,536 | 1024² BC7 with full mips ≈ 1.33 MiB → ~1,150 textures; 2048² BC7 + mips = 5.33 MiB → ~288 textures. |
| Audio resident/stream rings + mixer | 128 | 48 kHz stereo s16 = 187.5 KiB/s; 4 s double-buffer = 1.5 MiB/stream (8 streams = 12 MiB) + ~80 MiB SFX cache + voice rings + scratch. |
| Video decode buffers (system player/hardware) | 256 | Reserved even though playback is delegated to `c09`. |
| Data tables, localization, UI/font caches | 96 | Converted JSON/table + font atlas budget. |
| IO staging + manifest + zlib scratch | 32 | 2 workers × 2 × 4 MiB = 16 MiB + 4 MiB manifest/JSON parse + 8 MiB inflate scratch. |
| Shaders / fetch shaders / small GPU state | 16 | Pre-compiled binaries from `c06`. |
| **Total planned** | **2,704** | **≈ 2.64 GiB; leaves ~1,904 MiB headroom** against the 4,500 MiB ceiling for fragmentation, OS API overhead and future growth. |

If `c05`/`c12` finds less usable memory on the target firmware (e.g. 4.0 GiB), shrink
texture pool first (it is the elastic pool) and keep the rest fixed; if usable memory is ≥ 5 GiB,
grow texture pool up to 1,792 MiB.

### 9.2 Payload budget (converted assets)

| Category | Planning target | Basis |
| --- | --- | --- |
| Installed converted assets total (packs + loose video) | **1.0–2.0 GiB, hard ceiling 2.5 GiB** | Source containers total 941.25 MiB compressed [LOCAL]. Raw conversion can grow, but stripping unused assets, BCn textures and video/audio re-encode should keep the converted tree in this band. `e01`–`e08` will replace this estimate with measured totals. |
| `core.dgpack` | ≤ 64 MiB (aim 24–32 MiB) | Fonts, UI atlas, shaders, boot config, core data. |
| Remaining packs | Each ≤ 2 GiB; split by class/number | §3.2 rules; validator enforces the 2 GiB cap. |
| Manifest | ≤ 2 MiB | §7.1. |

### 9.3 IO budget (planning targets to validate with `c12`)

Assumed sustained sequential read throughput from `/app0` PFS on internal HDD: **80–120 MB/s**
[TEST]; the same converted tree on external FAT32 USB 2.0 would be far slower (~30–40 MB/s [TEST])
and is not a supported primary location.

| Operation | Budget | Working assumption |
| --- | --- | --- |
| Cold boot: manifest read + parse | ≤ 2 MiB, ≤ 100 ms total (target ≤ 50 ms parse for 1 MiB) | [TEST] measure on PS4 CPU (Jaguar) via `c12`; host baseline in §12. |
| Cold boot: `core.dgpack` resident load | ≤ 48 MiB read + inflate-disabled, ≤ 0.6 s at 80 MB/s | Only `codec=none` entries are `resident`; all boot-critical entries contiguous at start of pack. |
| Boot to first presented frame | ≤ 2.5 s from `eboot.bin` entry (target) | Background preload of menu/gameplay continues after first frame; confirmed via `c12` timing markers. |
| Steady-state streaming during gameplay | ≤ 0.5–1.0 MiB/frame average at 60 fps (= 30–60 MB/s), bursts ≤ 4 MiB in a frame, ≤ 8 MiB during loading/fade frames | Queue of 2–4 chunks in flight; priority preemption at chunk boundaries (≤ 4 MiB reads, ~50 ms). |
| Loading screen | 64–128 MiB in ≤ 1.5–2.0 s | Sequential, double-buffered; prefetch next pack's `preload` entries. |
| Syscall sizing | audio chunk 64 KiB, texture/data chunk 256 KiB–4 MiB, min read 4 KiB | 64 KiB at 48 kHz stereo s16 = 341 ms buffer. |
| Worker threads | 2 default (1 on slow storage), 4 max | `io_hints.worker_threads`; main thread never blocks on gameplay `ondemand` loads except loading transitions. |
| Open fds | 1 per pack (≤ 16 typical, ≤ 64 max) + 2–4 for video/saves | `io_hints.max_open_fds: 32`. |
| Memory-mapped ranges | 0 in v1 | §4.1. |

---

## 10. Startup-speed plan

Cold-start sequence `[DESIGN]`:

1. `sceKernelOpen("/app0/assets/manifest.json")` → read ≤ 2 MiB → validate header fields (`schema`,
   `byte_order`, `game_id`) → parse packs and entries into a hash map (`path` → entry index; FNV-1a
   64-bit or equivalent over ASCII path). Build the pack fd table in `packs[].priority` order.
2. Synchronously load `residency=resident` entries (they live in `core` and other low-priority packs)
   in `(pack priority, offset)` order to maximise sequential locality. Open and prefetch the next
   pack in the background at low priority.
3. Start menu/UI `preload` loads on the worker pool while the first frame (logo/title) is constructed.
4. Present first frame; signal boot-complete telemetry markers (for `c12`).
5. During logos/menus, background-load the next gameplay screen's `preload` set; `ondemand` entries
   load when a screen/character is requested, with priority raised if the request is on the critical
   path of the next transition.

Optimizations locked into the format: no per-asset `stat`/`open` (paths resolved from manifest; sizes
known), no directory scan, packed resident block at front of `core.dgpack`, no decompression of
resident entries (schema-enforced), 4 KiB-aligned reads, priority ordering, single shared manifest for
host and device. If measurements show JSON parse is a bottleneck, next step is compact formatting and
then a binary sidecar index (v2 schema), not a new packaging model.

---

## 11. Host test runtime vs PS4 runtime differences

| Concern | Host test runtime (Windows/Linux, `d03` tests) | PS4 runtime |
| --- | --- | --- |
| Asset root | `./assets` or `DG_ASSET_ROOT` env override; manifest `asset_root` mapped virtually | `/app0/assets` (read-only, installed PKG) |
| File primitives | POSIX `open/pread/close` or Win32 `_open/_lseeki64/_read`; unit-test fake behind `IBlobSource` | `sceKernelOpen`, `sceKernelPread`, `sceKernelFstat`, `sceKernelClose`; `sceKernelLseek` only in fallback |
| Async execution | `std::thread` pool + completion queue (deterministic single-thread mode in tests) | 2 worker threads (`scePthread*` or `std::thread` via OpenOrbis libc++), same scheduler code; optional equeue later |
| Read-only mapping | Optional `mmap`/`MapViewOfFile` fast path for debug/tests | Disabled in v1; explicit `pread` only |
| GPU/CPU memory | `malloc`/`aligned_alloc`; software/null renderer reads packed bytes | `gpu_direct` textures: `sceKernelAllocateDirectMemory` (pool aligned to `direct_memory_alignment`) + `sceKernelMapDirectMemory`; read directly into mapped direct memory; sub-allocate at `align` |
| Alignment guarantee | Host allocator may return 16-byte alignment; tests assert our own aligned allocation | Explicit aligned sub-allocation; pack offsets already aligned by packer |
| Decompression | Bundled zlib/miniz, same code as PS4 | Same bundled code; no Oodle, no FIOS2 archive filters |
| Path case sensitivity | Windows dev FS is case-insensitive and hides case bugs | PFS is case-sensitive; lowercase canonical paths + validator prevent mismatch |
| Endianness | x86_64 little-endian (ARM Linux host tests also possible) | x86_64 little-endian; reader still parses explicit little-endian fields |
| Loose video playback | Host stub player / ffmpeg test harness (`d11`) reads bundle `video/*.mp4` staged as `/app0/movies/movie_XX.mp4`; `VideoService` probes `/app0/movies/prepared_movies_manifest.json` first | System/AvPlayer path from `/app0/movies/movie_XX.mp4` (`c09`, canonical single layout from fix09); manifest at `/app0/movies/prepared_movies_manifest.json`; no `/app0/assets/video/` copy and AssetRegistry mounts with `validate_loose_on_mount=false` |
| Audio decode | Software mixer path fed from raw/stream payloads (`d06`/`c10`) | PS4 audio output backend; same ring-buffer/chunk contract |
| Timing | Host timers for parse/hash tests; CI runs validator + self-test | `sceKernelGetProcessTime`/TSC markers for `c12` telemetry |
| Filesystem constraints tested | Validator enforces lowercase/FAT32-safe names, ≤ 2 GiB packs, path length limits even on host | Same manifest; additionally PKG install layout (`c04`) |

The contract between both worlds is: **same manifest bytes, same pack bytes, same validator**. Host
tests can run the full loader against synthetic packs produced by `tools/assets/dgpack.py` (`d12`/`d03`)
and the self-test fixture here, without any game data.

---

## 12. FAT32 / exFAT / PKG install constraints

| Constraint | Fact / status | Design response |
| --- | --- | --- |
| FAT32 max file size | 4 GiB − 1 byte (4,294,967,295) [PUBLIC] | Pack cap 2 GiB (schema) keeps every pack safely below the limit; loose videos must be < 4 GiB. |
| FAT32 names | Case-insensitive and case-preserving; forbidden characters `< > : " / \ | ? *` and control chars; trailing dots/spaces stripped; reserved device names `CON PRN AUX NUL COM1-9 LPT1-9`; max 65,534 directory entries [PUBLIC] | Canonical lowercase `[a-z0-9._-]` paths, no spaces, no trailing dots, reserved-name check in validator; pack count ≤ 64, no large flat loose directories. |
| exFAT | No practical 4 GiB file-size limit; used by PS4 extended storage [PUBLIC]; homebrew access to external mounts is not assumed | Design does not require exFAT; it only removes the 4 GiB concern for optional external test media. All shipping assets live under `/app0/assets`. |
| PKG install payload | OpenOrbis workflow: `assets/**` added via `create-gp4` and `PkgTool.Core pkg_build` into a `.pkg` installed on console; runtime sees `/app0/assets/...` [LOCAL: sample Makefile + `/app0/assets/audio/...` in audio-wav sample] | Keep converted assets + eboot under the single-part PKG budget (≤ 4 GiB target, ideally ≤ 2.5 GiB) until `c04` confirms multi-part/large-PKG behaviour. |
| PKG part size / tools | Public fake-PKG tooling splits/limits parts around the 4 GiB boundary [PUBLIC — confirm exact limit and tool support in `c04`] | Pack cap 2 GiB, total target ≤ 2.5 GiB, so a single-part package fits for the expected asset band; if converted assets exceed 4 GiB, `c04` must choose a multi-part path or re-encodable reductions (audio/video/BCn passes). |
| `/app0` read-only, PFS case-sensitive | [PUBLIC] | Runtime never writes under `asset_root`; saves go through `d09`; lowercase paths enforced. |
| Dev launches (FTP/payload from `/data/...`) | Path sandbox differs from `/app0` [PUBLIC — exact path/behaviour for chosen GoldHEN/firmware flow is `c04`/`c12`] | Runtime has a dev-only `DG_ASSET_ROOT` override; default built path remains `/app0/assets`; manifests do not hard-code host or `/data` paths. |
| Fragmentation | Many small files / fragmented large files degrade HDD streaming [PUBLIC] | Few large sequential packs read in 64 KiB–4 MiB chunks; video is the only large loose file and is OS-buffered. |

---

## 13. Implementation steps (ordered, with owners and acceptance)

1. **Freeze manifest v1 and validator (this task, done).** `docs/ps4/asset_manifest.schema.json`,
   example, validator and self-test; `d03` and `d12` must emit/consume this exact schema
   (`schema: "dg.asset-manifest/1"`). Acceptance: `validate_asset_manifest.py` passes on the example
   with both the built-in validator and Draft 2020-12 `jsonschema`; self-test reports `ALL PASS`.
2. **Pack format alignment (`d12`, `d03`).** `.dgpack` payload bytes are opaque to the manifest:
   manifest guarantees `offset + size` ranges are contiguous, non-overlapping, each entry `align`ed
   and listed in `manifest.json`. `d12` packer should accept optional per-entry alignment from the
   manifest builder (or have the manifest builder lay out offsets before packing) and emit
   `packs[]` + `entries[]` fragments. Acceptance: synthetic pack + manifest passes validator with
   `--root --verify-payloads`; C++ reader (`d03`) reads the same fixture in host tests.
3. **Manifest builder tool (`tools/assets/build_manifest.py`, follow-up to `d12`/`c08`).** Merges
   converter fragments from `e01`–`e08`/`a10`–`a12`, sorts entries, assigns offsets/alignments,
   applies zlib eligibility, enforces FAT32-safe names, 2 GiB pack cap and 2.5 GiB total ceiling,
   computes pack SHA-256, writes compact JSON, runs validator in CI. Acceptance: deterministic output
   (same inputs → identical bytes/hashes) on a synthetic fixture; run on converted tree once
   `e01`–`e08` land.
4. **Converters emit manifest fragments (`e01` textures, `e02` fonts, `e03` audio, `e04` video,
   `e07`/`e08` data/localization, `b12` audio cue table, `a10`/`a11` audits).** Each converter writes
   entries with the exact `meta` blocks from §7.3, choosing:
   - textures: BC7/BC5/BC4/BC1 (+ RGBA8 only for tiny LUT/UI), `gpu_direct: true`, `align: 256`
     (raise to 4096/65536 for tiled layouts after `c06` confirms).
   - audio: PCM `s16le` for short SFX (`ondemand`), streamed Ogg Vorbis (or chosen `c10` format) for
     BGM/voice (`stream`, `chunk_size` 63,488/131,072 B, 4 KiB alignment).
   - video: loose `video/<name>.mp4` (`storage: loose`, `ondemand`), real metadata.
   - fonts/data: resident core entries `codec: none`; larger tables zlib (`blocks[]` optional).
5. **Runtime asset layer (`d03` + future PS4 backend in `src/assets/`).** Implement manifest parse +
   semantic checks (same rules as validator), entry lookup, `IBlobSource` abstraction, host POSIX/Win32
   source, worker-pool scheduler with priorities and cancellation, zlib whole-entry + block inflate,
   aligned allocator, streaming ring buffer, and PS4 backend using `sceKernelOpen/Pread/Fstat/Close`
   + direct-memory mapping (`gpu_direct`). Acceptance: C++ unit tests load the validator self-test
   fixture and the synthetic pack, assert bounds/alignment/decompression/hash, and build for host and
   PS4.
6. **PS4 hardware microbenchmarks and telemetry (`c12`, with `c04`/`c06`/`c05`).** Measure and record
   on target firmware: manifest open/read/parse time (1 MiB synthetic JSON), sequential `pread`
   throughput from `/app0` for 64 KiB / 256 KiB / 1 MiB / 4 MiB chunk sizes, read latency jitter,
   direct-memory allocation alignment/granularity (`sceKernelAllocateDirectMemory`), read directly
   into mapped direct memory vs CPU buffer + copy, whether file-backed `sceKernelMmap` on `/app0`
   works, usable game memory, and cold-boot markers to first frame. Update §8/§9 numbers and the
   `[TEST]` labels with measured values.
7. **Audio/video integration (`c10`, `c09`).** Finalize audio sample formats allowed in `meta`
   (`vorbis` vs `at9`/`mp3` vs `s16le`) and confirm loose MP4 paths/sizes for AvPlayer. If a format
   outside the current `audioMeta.sample_format`/`videoMeta` enums is needed, bump the schema in the
   same PR as the converter change.
8. **PKG packaging (`c04`, fix09).** Add `assets/manifest.json`, `assets/packs/*.dgpack`,
   `movies/movie_XX.mp4` (85 loose movies) and `movies/prepared_movies_manifest.json`
   (staged once) to the PKG project; do not create `/app0/assets/video/`. Verify installed
   `/app0/assets/` and `/app0/movies/` contents on console, file sizes, and install time;
   confirm single-part PKG limits and document the chosen artifact layout in
   `docs/ps4/packaging.md`.
9. **CI gates.** Linux workflow runs `validate_asset_manifest.py` on synthetic fixtures + converter
   fragments/manifests, runs `selftest_validate_asset_manifest.py`, checks 2 GiB pack cap, 2.5 GiB
   total converted payload ceiling (warning or failure per release mode), and verifies no original
   UE5 files are committed.

---

## 14. Open questions / risks

| # | Question / risk | Owner | Unblock step |
| --- | --- | --- | --- |
| 1 | Real `sceKernelPread` throughput/latency on `/app0` PFS for 64 KiB–4 MiB reads (planning 80–120 MB/s is unverified). | `c12` | Microbenchmark on hardware; record numbers in telemetry report and update §9.3. |
| 2 | Does file-backed `sceKernelMmap` work on `/app0` files, and is zero-copy worth it for CPU data? | `c12` | Optional benchmark; not required for v1 (pread path is primary). |
| 3 | Direct-memory alignment/granularity (`2 MiB` assumed) and GNM/Vulkan texture alignment (256 B linear / 64 KiB tiled assumed). | `c06`/`c02`/`c12` | Inspect chosen GPU backend headers/examples and test allocation on hardware; packer/validator read the finalized alignment rules. |
| 4 | Actual usable memory on target firmware (4,608 MiB assumed). | `c05`/`c12` | Query `sceKernelGetDirectMemorySize`/`sceKernelAvailableDirectMemorySize` on device; update §9.1. |
| 5 | Single-part PKG size limit and large-payload install behaviour with current tooling. | `c04` | Build a synthetic ~1 GiB and ~2.5 GiB PKG and install; document outcome. |
| 6 | Audio codec: software Vorbis vs hardware AT9/MP3 decode vs PCM streaming; encoder availability offline. | `c10`/`e03` | Pick format, verify PS4 decoder path and CPU cost; update `audioMeta.sample_format` if needed. |
| 7 | Video container/codec accepted by the PS4 player path and loose-file access from `/app0/movies/` (single canonical layout; 85 uniform720 H.264 High@L4.0 + `prepared_movies_manifest.json`). | `c09`/`e04`/`c12` | Test playback on hardware; record exact `videoMeta` values from `ffprobe` of converted movies. |
| 8 | Converted asset census and real total size (planning 1.0–2.0 GiB, ceiling 2.5 GiB based on 941 MiB compressed source). | `e01`–`e08`, `a10`–`a12` | Run converters, publish inventories, run manifest builder; adjust pack split/targets. |
| 9 | Manifest JSON parse time on PS4 if entries grow beyond ~3,000 (2 MiB budget). | `d03`/`c12` | Benchmark 1 MiB synthetic manifest on hardware; if over budget, compact JSON → binary sidecar index (schema v2). |
| 10 | FIOS2 / libkernel AIO not callable from OpenOrbis headers as shipped; if higher async throughput is ever needed, evidence would be required. | `c05`/`c12` | Only revisit with verified prototypes and ABI tests; no dependency in current design. |

---

## 15. Verification performed for this task

Commands and observed results are recorded in `reports/tasks/c08.md` (exact outputs, hashes and
timings). Summary of what was executed locally:

- Measured original cache footprint and SHA-256 of all five `.pak/.ucas/.utoc` files and the shipping
  executable from `C:\dgps4-cache\original`.
- Inspected pinned OpenOrbis headers (`libkernel.h`, `Fios2.h`, `GnmDriver.h`, `_types/gnm.h`,
  `samples/audio-wav/Makefile`, `samples/audio-wav/audio-wav/main.cpp`) with line numbers and hashes
  cited in §2.
- Validated `docs/ps4/examples/asset_manifest.example.json` with the built-in validator and with
  `jsonschema` 4.26.0 (`Draft202012Validator`).
- Ran `tools/ps4/selftest_validate_asset_manifest.py`: 20/20 checks pass (fixture round-trip with
  raw + multi-block zlib + loose video, 15 rejection cases, pack SHA-256 mismatch, tampered payload,
  example manifest with and without synthetic zero-filled root).
- Ran `validate_asset_manifest.py` on the example manifest with `--root` against a generated synthetic
  root (zero-filled packs matching declared sizes/hashes + loose video): `OK` with the built-in
  validator and with `jsonschema` 4.26.0 Draft 2020-12.
- Benchmarked a synthetic 3,000-entry manifest on the Windows host: 944.2 KiB compact JSON, host
  Python parse 14.8 ms, semantic validation 14.5 ms (§7.1).
