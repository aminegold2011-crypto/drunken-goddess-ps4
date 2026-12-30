# PS4 texture format and GPU upload pipeline (task p24)

Status: host-implemented and tested; golden layout verified against patched
OpenGNM `gpuaddr`; PS4 GNM target translation units compile cleanly against
OpenGNM headers. **PS4 hardware execution is console-PENDING** (no console or
emulator run in this task).

This document is the reference for the PS4 texture path used by the converted
x01 runtime payloads: formats, tight payload sizes, GNM tiling/swizzle, mip
chains, descriptor construction, memory accounting, budgets and reproducible
evidence.

## 1. Components

| File | Role |
| --- | --- |
| `src/render/ps4/ps4_gnm_texture.h` / `.cpp` | Host-testable planner, tiling/swizzle/unswizzle, descriptor builder, FNV-1a and memory/budget accounting. No OpenGNM/OpenOrbis headers. |
| `src/render/ps4/ps4_gnm_device.h` | `GnmTextureUpload` (all 8 formats + mip chain + legacy RGBA8 fields), `validate_gnm_texture_upload`, `Ps4GnmDevice` interface. |
| `src/render/ps4/ps4_gnm_backend.h` / `.cpp` | `Ps4GnmTextureBackend` extended API (`createGnmTexture`, `updateGnmTexture`, `gnmTextureMemory`, `gnmTexturePlan`) implemented by `Ps4GnmBackend`; public `RenderBackend` RGBA8/RGB8 path shares the same planner. |
| `src/render/ps4/ps4_gnm_device_ps4.cpp` | Real PS4 GNM device (`DG_PS4_GNM=1`): allocates tiled direct memory, swizzles tight payloads on upload/update, builds the 8-word `GnmTexture` descriptor directly from the plan. |
| `tools/ps4/texture_plan_cli.cpp` | Host CLI over the real C++ planner for batch planning and swizzle round-trip verification. |
| `tools/ps4/validate_texture_corpus.py` | Validates all 1,101 x01 entries and the 8-format sample set; optionally verifies real `.bin` payloads with `--payload-root`. |
| `tools/ps4/opengnm_texture_probe/` | Reproducible OpenGNM host probe (`build_probe.py`, `probe.c`, `surface_bcn_fix.patch`, `README.md`) that generated the 49-row golden fixture. |
| `tests/render/test_ps4_gnm_texture.cpp` | Planner/swizzle/descriptor/golden/budget host tests. |
| `tests/render/test_ps4_gnm_backend.cpp` | Fake-device backend tests, including all 8 formats, mip chains, sRGB, updates, rejections and live memory accounting. |
| `tests/render/fixtures/ps4_gnm_texture_golden.tsv` | 49-row golden fixture (24 columns) from patched OpenGNM. |
| `tests/render/fixtures/ps4_texture_corpus_summary.json` | Deterministic corpus totals, budget verdicts and 21-sample round-trip manifest. |

## 2. Formats and exact sizes

All eight formats the x01 texture converter can emit/plan are supported
end-to-end. `element` means one pixel for uncompressed formats or one 4x4 block
for BCn formats. `bits/elem` is the GNM `bitsperfrag` value after block
expansion (it drives micro-tile geometry).

| x01 name | `GnmTextureFormat` | GNM surface | Block px | Element bytes | Bits/elem | Channels (x,y,z,w) | sRGB | DataFormat UNORM | DataFormat sRGB |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `rgba8` | `Rgba8` (0) | `0x0a` (`8_8_8_8`) | 1x1 | 4 | 32 | X,Y,Z,W | yes | `0x00fac00a` | `0x00fac90a` |
| `bgra8` | `Bgra8` (1) | `0x0a` (`8_8_8_8`) | 1x1 | 4 | 32 | Z,Y,X,W | yes | `0x00f2e00a` | `0x00f2e90a` |
| `r8` | `R8` (2) | `0x01` (8) | 1x1 | 1 | 8 | X,0,0,1 | no | `0x00204001` | - |
| `bc1` | `Bc1` (3) | `0x23` | 4x4 | 8 | 64 | X,Y,Z,W | yes | `0x00fac023` | `0x00fac923` |
| `bc3` | `Bc3` (4) | `0x25` | 4x4 | 16 | 128 | X,Y,Z,W | yes | `0x00fac025` | `0x00fac925` |
| `bc4` | `Bc4` (5) | `0x26` | 4x4 | 8 | 64 | X,0,0,1 | no | `0x00204026` | - |
| `bc5` | `Bc5` (6) | `0x27` | 4x4 | 16 | 128 | X,Y,0,1 | no | `0x0022c027` | - |
| `bc7` | `Bc7` (7) | `0x29` | 4x4 | 16 | 128 | X,Y,Z,W | yes | `0x00fac029` | `0x00fac929` |

`GnmDataFormat.asuint = surfacefmt | (numformat << 8) | (x << 12) | (y << 15) |
(z << 18) | (w << 21)` with `numformat = 0x0` (UNORM) or `0x9` (SRGB).
`bgra8` payload bytes are BGRA-ordered; the channel selectors `Z,Y,X,W` swap
R/B at sample time while keeping GNM surface `0x0a`. `r8`, `bc4` and `bc5`
reject sRGB; the five color formats accept both UNORM and sRGB.

Limits enforced by `plan_gnm_texture`:

* Width and height in `1..16384` (GNM 14-bit width/height descriptor fields).
* Mip count in `1..min(floor(log2(max(width,height))) + 1, 16)`; `GnmTexture`'s
  `lastlevel` field is 4 bits, so the hard cap is 16 levels.
* Base alignment is always 256 bytes (`kGnmTextureBaseAlign`).
* In the converted corpus the largest texture is
  `textures/art/character/fam/texture/t_fam_stand/t_fam_stand2_i_typea`,
  BC7 sRGB 2220x4312, 1 mip: tight `9,572,640` B, tiled `9,676,800` B.

### Tight payload layout (x01 `.bin`)

Mips are concatenated in level order with no per-mip padding or header. For each
mip `m` with `w = max(1, width >> m)`, `h = max(1, height >> m)`:

* Uncompressed (`rgba8`, `bgra8`, `r8`): `w * h * bpp` bytes (4, 4, 1).
* BCn (`bc1`, `bc3`, `bc4`, `bc5`, `bc7`): `ceil(w/4) * ceil(h/4) * block_bytes`
  bytes (8, 16, 8, 16, 16), including partial edge blocks.

`plan.tight_size` is the sum over mips and must equal the fragment's `raw_size`;
this was checked against all 1,101 entries (section 5).

## 3. GNM tiling, swizzle and descriptor contract

Contract: `GNM_TM_THIN_1D_THIN` (tiling index `0x0d`, micro-tiled), 8x8-element
micro-tiles, mips stored back-to-back.

* One micro-tile has `8 x 8 = 64` elements, so tile bytes are `64 * element_bytes`:
  * `r8`: 8x8 pixels, 64 B
  * `rgba8`, `bgra8`: 8x8 pixels, 256 B
  * `bc1`, `bc4`: 32x32 pixels (8x8 blocks), 512 B
  * `bc3`, `bc5`, `bc7`: 32x32 pixels (8x8 blocks), 1024 B
* Single-mip (`pow2pad = false`): mip 0 element pitch/height are the tight
  block/pixel counts rounded up to 8 elements.
* Multi-mip (`pow2pad = true`): mip 0 element pitch and height are rounded up to
  the next power of two, then to 8 elements, then to a power of two again. For
  mip `m > 0`, width is derived from `(mip0 pitch in pixels >> m)`, height from
  `max(1, height >> m)`; each is expanded to blocks, power-of-two padded, rounded
  to 8, and power-of-two padded again (matching OpenGNM
  `sceGpaComputeSurfaceInfo`). Each mip occupies
  `pitch_elements * height_elements * element_bytes`; `offset` of mip 0 is 0 and
  each following mip starts immediately after the previous one.
* Swizzle within a mip: tightly packed element `(ex, ey)` maps to micro-tile
  `ty * micro_tiles_x + tx` (with `tx = ex >> 3`, `ty = ey >> 3`), element index
  inside the tile
  `(lx & 1) | ((ly & 1) << 1) | (((lx >> 1) & 1) << 2) | (((ly >> 1) & 1) << 3) | (((lx >> 2) & 1) << 4) | (((ly >> 2) & 1) << 5)`
  where `lx = ex & 7`, `ly = ey & 7`; destination byte offset is
  `mip.offset + tile_index * tile_bytes + index * element_bytes`. Padding bytes
  are zero. `unswizzle_gnm_texture` is the exact inverse.
* `GnmTexture` is 32 bytes (8 little-endian `uint32` words), checked with a
  `static_assert` against `sizeof(GnmTexture)` on the PS4 path:

| Word | Bits | Field |
| --- | --- | --- |
| 0 | 31:0 | `baseaddress` = base address bits [39:8] low 32 bits |
| 1 | 5:0 | `baseaddresshi` = base address bits [39:8] high 6 bits |
| 1 | 7:6 | `mtype_l2` (0 for `GNM_MEMORY_READONLY`) |
| 1 | 19:8 | `minlod` (0) |
| 1 | 25:20 | `dataformat` (surface format low 6 bits; see planner table) |
| 1 | 29:26 | `numformat` (0 UNORM / 9 SRGB) |
| 1 | 31:30 | `mtype0` (1 when `readonly`/`!l1cachebypass`) |
| 2 | 13:0 | `width - 1` |
| 2 | 27:14 | `height - 1` |
| 2 | 30:28 | `perfmod` = 7 (`GNM_TEX_PERFMOD_MAX`) |
| 3 | 2:0, 5:3, 8:6, 11:9 | channels x, y, z, w |
| 3 | 15:12 | `baselevel` = 0 |
| 3 | 19:16 | `lastlevel` = `mip_count - 1` |
| 3 | 24:20 | `tilingindex` = `0x0d` |
| 3 | 25 | `pow2pad` = `mip_count > 1` |
| 3 | 26 | `mtype2` (`1` for `GNM_MEMORY_READONLY`) |
| 3 | 31:28 | `type` = `0x9` (`GNM_TEXTURE_2D`) |
| 4 | 12:0 | `depth` = 0 (depth 1) |
| 4 | 26:13 | `pitch - 1` (mip 0 pitch in pixels) |
| 5 | 12:0 | `basearray` = 0 |
| 5 | 25:13 | `lastarray` = `numslices` = 1 (exclusive end, matching `sceGnmCreateTexture`) |
| 6, 7 | all | 0 (`minlodwarn`, counters, `metadataaddr`) |

`gnm_texture_descriptor_with_base` requires a 256-byte-aligned base address and
splits `base >> 8` into word 0 and word 1 bits [5:0]; it never calls OpenGNM's
`sceGnmTexSetBaseAddress`, which truncates the address to 32 bits in 256-byte
units. The device passes `readonly = true`, yielding `mtype_l2 = 0`,
`mtype0 = 1` (word 1 bit 30) and `mtype2 = 1` (word 3 bit 26).

### OpenGNM `4b295ca` BCn bug and probe patch

Pinned OpenGNM `4b295ca54c82c83acf308d1c646a2dfa9ae57350` has a BCn geometry bug
in `src/gpuaddr/surface.c` (four issues, five hunks in
`tools/ps4/opengnm_texture_probe/surface_bcn_fix.patch`, 5 insertions / 10
deletions):

1. The block-compressed expansion block in `sceGpaComputeSurfaceInfo` was
   commented out, so block dimensions/bits-per-element were not expanded.
2. `tpcopy.bitsperfrag = bitsperelem` was not propagated to the micro-tile
   calculation, which kept seeing per-block average bpp (4/8) instead of 64/128.
3. Output `pitch` was not multiplied by `expandX` after the dispatch.
4. `sceGpaInitSurfaceContext` recomputed tile info from the unexpanded
   `tp->bitsperfrag` instead of reusing `surfinfo.tileinfo`.

Without the patch `sceGnmCreateTexture`/`sceGnmTexCalcByteSize` produce wrong
BCn sizes and `sceGpaTileSurface` fails round-trip (documented in the report).
The patch is test-only (applied by `build_probe.py` to a scratch clone, not
vendored), and the PS4 device therefore builds descriptors from the planner
instead of calling OpenGNM texture creation/size APIs.

## 4. Upload APIs and device path

### Pure planner (`ps4_gnm_texture.h`)

* `plan_gnm_texture(format, srgb, width, height, mip_count, &plan, &error)`
  (enum or name overload) fills `GnmTexturePlan`: format, dataformat,
  `pitch_pixels`, `base_align = 256`, `pow2pad`, per-mip geometry
  (`width/height`, element geometry, pitch/height pixels, micro-tile counts,
  `tight_size`, `offset`, `tiled_size`), total `tight_size`, `tiled_size`,
  `padding_bytes` and the 8 descriptor words.
* `swizzle_gnm_texture` / `.mip` and `unswizzle_gnm_texture` / `.mip` convert
  between the tight x01 mip chain and the tiled allocation with strict size/null
  checks.
* `gnm_texture_tight_size`, `gnm_texture_full_mip_count`,
  `gnm_texture_format_info`, dataformat/name helpers.
* `GnmTextureMemoryAccount::add(plan)` accumulates `texture_count`, `mip_count`,
  `tight_bytes`, `tiled_bytes`, `padding_bytes`, `max_texture_tiled_bytes`.
* `evaluate_gnm_texture_budget` classifies bytes as `WithinTarget` (`<=
  target`), `WithinCap` (`<= cap`), `OverCap`.

### Backend (`Ps4GnmTextureBackend`)

```cpp
auto* ext = dynamic_cast<Ps4GnmTextureBackend*>(backend.get());
TextureId id = ext->createGnmTexture(
    {width, height, ps4::GnmTextureFormat::Bc7, true, mip_count, tight, tight_bytes},
    &error);
bool ok = ext->updateGnmTexture(id, new_tight, new_tight_bytes, &error);
ps4::GnmTextureMemoryAccount live = ext->gnmTextureMemory();
ps4::GnmTexturePlan plan = ext->gnmTexturePlan(id);
```

`createGnmTexture` accepts all 8 formats, any valid mip count/sRGB combination,
and a tight mip chain (`pixels`/`pixels_size`, `pixels_size >= plan.tight_size`
for create). When `pixels` is null the backend creates a zero-filled tight chain
of exactly `plan.tight_size` bytes before uploading. `updateGnmTexture` requires
a non-null buffer whose size equals the stored plan's `tight_size` and rejects
cross-API updates (a texture created through the extended API must be updated
through it, and vice versa). Unknown/invalid descriptions, unsupported sRGB,
bad mip counts and short buffers are rejected before touching the device and
increment `RenderStats::rejected_commands`.

The public `RenderBackend::createTexture/updateTexture` contract stays
RGBA8/RGB8-only: RGB8 expands to opaque RGBA8 on the CPU, both are uploaded as
1-mip linear Rgba8 with the same planner (legacy `upload.rgba8`/`upload.size`
fields are still populated so existing device/test expectations remain valid).
Public RGBA8 textures are included in `gnmTextureMemory()` as 1-mip Rgba8 plans.
`destroyTexture` removes the record, so `gnmTextureMemory()` reflects only live
textures.

`GnmTextureUpload` carries `width`, `height`, `format`, `srgb`, `mip_count`,
`pixels`, `pixels_size` plus legacy `rgba8`/`size`.
`validate_gnm_texture_upload` (shared by backend and PS4 device) plans the
description, enforces the exact tight size, resolves the tight pointer (falling
back to legacy `rgba8`/`size` only for a 1-mip Rgba8 upload) and returns the
plan and resolved payload. A null payload is rejected at device level (the
backend zero-fills before calling the device).

### PS4 device (`ps4_gnm_device_ps4.cpp`, `DG_PS4_GNM=1`)

`create_texture_resource`:

1. Calls `validate_gnm_texture_upload` (all formats, exact tight size).
2. Allocates `plan.tiled_size` bytes with `sceGnmDirectMemoryAllocate`:
   `alignment = max(plan.base_align, 256) = 256`,
   `GNM_DIRECT_MEMORY_TYPE_WC_GARLIC`, `GNM_PROT_CPU_GPU_RW`.
3. Swizzles the whole tight mip chain directly into the mapped allocation with
   `swizzle_gnm_texture` (zero-filling padding).
4. Verifies the mapped base is 256-byte aligned, builds descriptor words with
   `gnm_texture_descriptor_with_base(plan, base, true, words)` and copies the 32
   bytes into `TextureResource::texture` (`static_assert(sizeof(GnmTexture) ==
   32)`).
5. Stores width/height/format/srgb/mip_count/plan; `bytes` is `plan.tiled_size`.

`updateTexture` verifies the upload descriptor matches the created texture
format/dimensions/sRGB/mips, re-validates via `validate_gnm_texture_upload`,
checks the plan sizes match the allocation and swizzles into the existing mapped
memory (no reallocation). `destroyTexture`/`shutdown` release the direct memory
and clear the descriptor. The 1x1 white fallback texture also goes through the
same path (a 256-byte tiled Rgba8 micro-tile, white at element 0).

`GnmTextureUpload`-level unit tests (fake device) assert every format reaches
the device with the right format/sRGB/mip count/tight bytes; the PS4 device
implementation is compiled against OpenGNM headers (section 5) but has not run
on a console.

## 5. Verification evidence

### 5.1 OpenGNM golden probe (reproducible)

`tools/ps4/opengnm_texture_probe/build_probe.py` clones OpenGNM at pinned commit
`4b295ca54c82c83acf308d1c646a2dfa9ae57350`, applies `surface_bcn_fix.patch`,
builds the 27-file host library and compiles `probe.c`. Verified output:

```text
host lib: 27 objects, 319910 bytes
probe rows=49 bytes=10554 sha256=a9a3cf0b4427d007842a016f0dbac85381e22ddb4d0380347915d50f825eabcd
OK: matches committed fixture sha256 a9a3cf0b4427d007842a016f0dbac85381e22ddb4d0380347915d50f825eabcd
```

`tests/render/fixtures/ps4_gnm_texture_golden.tsv` is 10,554 bytes / 50 lines
(header + 49 cases), 24 tab-separated columns; all 49 have `align=256`,
`desc6=desc7=0` and `rt=1`. `test_ps4_gnm_texture.cpp` matches every column
(alignment, pitch, total tiled bytes, dataformat, all 8 descriptor words,
per-mip offsets/sizes/pitch/height, tight and tiled FNV-1a, and exact
swizzle→unswizzle round-trip). Known vectors include BC7 940x164 1-mip tight
`154,160` / tiled `184,320` / pitch `960`; BC3 500x500 tiled `262,144`; BC3
3840x2160 tiled `8,355,840`; BC7 1024x1024 11-mip tight `1,398,128` / tiled
`1,402,880`; BC7 2220x4312 tiled `9,676,800`; 1x1 tiled floors: r8 64, rgba8 256,
bc1/bc4 512, bc3/bc5/bc7 1024 bytes.

### 5.2 Host tests

Built with MinGW g++ 14.2.0 / CMake / Ninja (`build/p24-host`):

* `dg_ps4_gnm_texture_tests` → `OK: 2167 checks, 0 failures`
  (format table/dataformats, invalid inputs, descriptor base/memory bits,
  swizzle errors, all 49 golden rows, known sizes/padding, budgets/accounting).
* `dg_ps4_gnm_tests` → `Summary: 710 checks, 0 failures`
  (existing backend contract + fake-device all-8-format create/update/destroy,
  null-pixel zero-fill, rejection errors, `validate_gnm_texture_upload`, live
  memory accounting back to zero after destroy).
* CTests `renderer_host`, `ps4_gnm_backend_host`, `ps4_gnm_texture_host` and
  `ps4_texture_corpus_host` all pass (section 5.3). The last test recompiles
  `texture_plan_cli.cpp` + `ps4_gnm_texture.cpp` with the host compiler and
  runs the full corpus validator against the committed summary fixture.

### 5.3 Corpus validation (all 1,101 entries)

Command:

```powershell
python tools\ps4\validate_texture_corpus.py --check tests\render\fixtures\ps4_texture_corpus_summary.json
```

Input `analysis/textures/texture_fragment.json`
(`dg.asset-fragment/1`, SHA-256
`13ce8727008d037faf111c517f1781dfa1c56979171cf0431501fe32c4effb80`),
1,101 entries. The script checks metadata schema/invariants, computes an
independent Python tight-size expectation, runs the real C++ planner over all
1,101 entries via `texture_plan_cli --batch`, and checks:

* `plans: ok=1101/1101`, every `plan.tight_size == raw_size`;
* `tiled >= tight`, `padding == tiled - tight`, `pitch >= width`, dataformat
  matches UNORM/SRGB table;
* UI entries are preload/priority 32 and runtime entries ondemand/priority 128;
* all 1,101 entries carry a valid SHA-256 and `textures/` source path;
* deterministic output matches the committed summary byte-for-byte.

Aggregate results (bytes):

| Format | Entries | Mips | Tight / raw bytes | Tiled bytes | Padding bytes | Max tiled entry |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `bc1` | 169 | 1,314 | 131,222,752 | 136,236,032 | 5,013,280 | 4,177,920 |
| `bc3` | 290 | 698 | 385,184,928 | 390,763,520 | 5,578,592 | 8,355,840 |
| `bc5` | 75 | 810 | 99,726,976 | 100,080,640 | 353,664 | 1,404,928 |
| `bc7` | 509 | 941 | 405,956,512 | 421,361,664 | 15,405,152 | 9,676,800 |
| `bgra8` | 54 | 72 | 36,560,540 | 37,063,168 | 502,628 | 5,248,256 |
| `r8` | 4 | 22 | 1,180,222 | 1,195,776 | 15,554 | 1,048,576 |
| **Total** | **1,101** | **3,857** | **1,059,831,930** | **1,086,700,800** | **26,868,870** | **9,676,800** |

Other totals: 283 multi-mip entries, 818 single-mip entries, max 12 mip levels;
mip 0 raw bytes `995,309,812`, extra mip-chain bytes `64,522,118`; raw total is
`39.48%` of the 2,560 MiB project budget (`1,059,831,930 / 2,684,354,560`).
The four `r8`, 54 `bgra8`, 169 `bc1`, 290 `bc3`, 75 `bc5` and 509 `bc7` entries
match the six formats present in the converted corpus; `rgba8` and `bc4` are
supported helper formats (not present in this 1,101-entry 2D corpus) and are
covered by tests and synthetic samples.

### 5.4 Sample set covering all 8 formats

The committed summary's `payload_verification` section holds 21 samples
(`mode=synthetic_pattern`, `formats_covered=bc1,bc3,bc4,bc5,bc7,bgra8,r8,rgba8`,
`all_roundtrip_ok=true`): 17 corpus-supplied shapes (smallest/largest/max-mip per
shipped format, deduplicated) plus four synthetic `rgba8`/`bc4` shapes. Each
sample runs the real C++ swizzle→unswizzle round-trip and records FNV-1a hashes.
Representative rows (one or more per format; full 21 rows in
`tests/render/fixtures/ps4_texture_corpus_summary.json`):

| Sample id | Format | sRGB | WxH | Mips | Tight | Tiled | Tiled FNV-1a |
| --- | --- | --- | --- | ---: | ---: | ---: | --- |
| `synthetic:rgba8_unorm_300x200_m1` | rgba8 | 0 | 300x200 | 1 | 240,000 | 243,200 | `e61c8824a138157c` |
| `synthetic:rgba8_srgb_256x256_m9` | rgba8 | 1 | 256x256 | 9 | 349,524 | 350,208 | `cacdf4f000c9b009` |
| `corpus:textures/fab/advstylizedframework/textures/common/t_1x1_white` | bgra8 | 0 | 1x1 | 1 | 4 | 256 | `d7d5bae0139c61ae` |
| `corpus:textures/ui/daialogue/bacchus_gui_01_daialoguebase-01_psd/bacchus_gui_01_daialoguebase-01_dialoguebox` | bgra8 | 1 | 1970x660 | 1 | 5,200,800 | 5,248,256 | `c28eac45a815713a` |
| `corpus:textures/fab/stylizedrenderingsystem/textures/gradients/t_srs_g_smooth` | r8 | 0 | 512x1 | 10 | 1,023 | 8,320 | `53654390b6b212fc` |
| `corpus:textures/art/postprocess/levellook/textures/t_levellook_grain` | r8 | 0 | 1024x1024 | 1 | 1,048,576 | 1,048,576 | `6065a65afecfcf99` |
| `corpus:textures/fab/stylizedrenderingsystem/textures/patterns/t_srs_p_nopattern` | bc1 | 1 | 16x16 | 5 | 184 | 2,560 | `56187c56c34001ce` |
| `corpus:textures/gameplay/maingame/other/t_drunkpostprocessmask` | bc1 | 1 | 3840x2160 | 1 | 4,147,200 | 4,177,920 | `1f8574a5fda31922` |
| `corpus:textures/ui/gameover/triangle_arrow` | bc3 | 1 | 20x28 | 1 | 560 | 1,024 | `5bf26ee2294663ab` |
| `corpus:textures/art/shared/basematerial/filter_fam_shadow` | bc3 | 1 | 3840x2160 | 1 | 8,294,400 | 8,355,840 | `3d87f8fbcc17250d` |
| `synthetic:bc4_unorm_13x7_m1` | bc4 | 0 | 13x7 | 1 | 64 | 512 | `473c4773fe9ee348` |
| `synthetic:bc4_unorm_128x128_m8` | bc4 | 0 | 128x128 | 8 | 10,936 | 13,312 | `611d3d285ea5c3f8` |
| `corpus:textures/fab/advstylizedframework/textures/common/t_pattern_wave_normal` | bc5 | 0 | 32x32 | 1 | 1,024 | 1,024 | `78c1b5dcbcd95fe6` |
| `corpus:textures/fab/gknight/textures/wp_gothicsword/t_gothicknight_sword_n` | bc5 | 0 | 512x2048 | 12 | 1,398,160 | 1,404,928 | `9b91c890ef8c9b27` |
| `corpus:textures/art/character/fam/mouth/t_fammouth_standby_a_typea_08_a1` | bc7 | 1 | 60x24 | 1 | 1,440 | 2,048 | `b099b0183917b769` |
| `corpus:textures/art/character/fam/texture/t_fam_stand/t_fam_stand2_i_typea` | bc7 | 1 | 2220x4312 | 1 | 9,572,640 | 9,676,800 | `c26345cdde399959` |
| `corpus:textures/art/prop/card/t_card_i_99_background` | bc7 | 1 | 452x800 | 10 | 483,664 | 703,488 | `0d490b4c77f278b6` |

Committed summary SHA-256:
`2c059d56fa7fef2a4a9018f065d9db2e916278e1c5a233d6c062b2d170f12172`
(13,606 bytes, deterministic ASCII JSON). The `--check` invocation verifies it
byte-for-byte.

### 5.5 Real x01 payload path (blocked locally)

The original x01 runtime `.bin` payloads live in the cache
(`C:\dgps4-cache\analysis\textures\runtime\<source>`), not in git, and
`C:\dgps4-cache` was absent on this agent at validation time. The validator
therefore ran in `synthetic_pattern` mode. Its `--payload-root DIR` path is
implemented and was exercised on a temporary 8-entry synthetic fragment
covering all 8 formats with matching `.bin` files (fragment SHA-256
`28078eeedbda4564c41466908d24094438cebb576f8770576180ac6eccf29580`): it
hashes each file against the fragment SHA-256/`raw_size` and runs the C++
planner swizzle/unswizzle over the real payload bytes; result
`sample set: 10 samples, formats=bc1,bc3,bc4,bc5,bc7,bgra8,r8,rgba8,
roundtrip_ok=True, mode=verified_files` and `real payloads: 8/8 round-trip ok`.
Once payloads are present, run:

```powershell
python tools\ps4\validate_texture_corpus.py --payload-root C:\dgps4-cache\analysis\textures\runtime
```

### 5.6 PS4 build check

Using OpenGNM `4b295ca` headers (scratch clone at
`%TEMP%\opencode\p24verify\opengnm\include`) and `-DDG_PS4_GNM=1`, all three
PS4-relevant translation units compiled to objects with Clang 20.1.8 and GCC
14.2.0, `-std=c++17 -O2 -Wall -Wextra -Wpedantic`, zero warnings:

* `ps4_gnm_texture.cpp` → 44,230 B object
  (SHA-256 `7096101c576af28299514dd0d0750aa94d3510acd1b403c9a772f75013cab129`)
* `ps4_gnm_backend.cpp` → 128,069 B object
  (SHA-256 `0869b9e77973975d30b46ea7f7d56bff45345d11c28aad2ed0b86d7e26bbca52`)
* `ps4_gnm_device_ps4.cpp` → 149,404 B object
  (SHA-256 `b39667a383c26dd7805c620c60641a54f4e00da99054738060587d256357d240`)

This is a host-compiler object compile against the real OpenGNM headers, not
an Orbis linker/ELF or console run. The repo's `build-ps4.yml` CI job
cross-compiles `DG_TARGET_PS4=ON` with the OpenOrbis v0.5.4 toolchain and
exercises the same sources in `dg_render` and the firstlight/video smoke
targets.

## 6. Memory budgets

Budget constants are defined in `ps4_gnm_texture.h` from
`docs/rendering/texture_pipeline.md`:

| Budget | Target | Cap | Corpus result (tiled unless noted) |
| --- | ---: | ---: | --- |
| UI (`textures/ui/**`, preload) | 128 MiB | 192 MiB | 73,106,688 B (69.72 MiB) → `within_target` (raw 71,345,472 B) |
| Runtime (`/Game` & non-UI, ondemand) | 768 MiB | 1024 MiB | 1,013,594,112 B (966.64 MiB) → `within_cap` (raw 988,486,458 B) |
| All converted textures eagerly | 768 MiB | 1024 MiB | 1,086,700,800 B (1036.36 MiB) → `over_cap` |
| Per-entry cap (1 GiB) | - | 1024 MiB | max 9,676,800 B → `within_target` |
| Project budget | - | 2560 MiB | raw 1,059,831,930 B = 39.48% |

The corpus is `bc7` 509 (40.6% of tiled bytes), `bc3` 290, `bc1` 169, `bc5` 75,
`bgra8` 54, `r8` 4. UI preload stays inside its target; the runtime set fits
the 1 GiB cap only with residency/streaming (the full set cannot be eagerly
resident). Padding overhead is `26,868,870` B (2.54% of tiled bytes) and comes
from micro-tile/tiling rounding. `GnmTextureMemoryAccount` gives the live
runtime accounting; `gnmTextureMemory()` recomputes it from the live texture
map after every create/destroy.

## 7. Known limits and console-PENDING items

* **Console execution:** none of the GNM device path has run on PS4 hardware or
  an emulator. Pending checks: actual GPU sampling of each format/tiling/sRGB
  descriptor on GNM, mip sampler state, and panel output. No console pass is
  claimed.
* **Real x01 payloads:** not present locally; hash/round-trip validation of the
  original `.bin` files is pending `--payload-root` against a populated cache
  or agent-43's `bundle-uniform720-v1` payload bundle (77 rgba8 flipbook pages
  are zlib-compressed in that pack and need inflate first).
* **Sampler/fetch shader wiring:** the 2D UI pipeline binds the `GnmTexture`
  descriptor as a sampled texture; BCn/mip/sRGB sampling end-to-end through the
  compiled `dg_2d.frag.sb` has not been observed on console.
* **Out of scope for this 1,101-entry 2D corpus:** `Texture2DArray`,
  `MediaTexture` dynamic uploads, `FloatRGBA`/`BC6H`/`R16F` source types (not
  part of x01's eight runtime formats; covered by other asset inventories),
  cubemaps, 3D textures, streaming/async uploads, and partial sub-rect updates.
* **No `sceGnmCreateTexture`/`sceGnmTexCalcByteSize` use for textures:** the
  PS4 device deliberately builds descriptors from the verified plan because of
  the OpenGNM BCn bug and 32-bit base-address truncation; if upstream OpenGNM
  is upgraded, re-run `tools/ps4/opengnm_texture_probe/build_probe.py` and the
  golden/host tests before changing this.
