# OpenGNM texture geometry probe (task p24)

This directory reproduces `tests/render/fixtures/ps4_gnm_texture_golden.tsv`,
the 49-row golden fixture used by the PS4 GNM texture planner/swizzle host
tests (`tests/render/test_ps4_gnm_texture.cpp`).

## Upstream source

* Project: [PS4-OpenGNM/opengnm](https://github.com/PS4-OpenGNM/opengnm) (MIT;
  see `UPSTREAM_LICENSE.txt`).
* Pinned commit: `4b295ca54c82c83acf308d1c646a2dfa9ae57350`
  (`docs: update VULKAN_PS4_PLAN.md - multi-queue support done`).
* Only `include/` and the host-compilable `src/` files listed in
  `build_probe.py` are compiled. No Orbis SDK, PS4 hardware, or GPU driver is
  used: the probe exercises the pure `gpuaddr` surface/tiling math.

## Why a patch is required

Upstream `4b295ca` has a BCn geometry bug in `src/gpuaddr/surface.c`
(`surface_bcn_fix.patch`, 5 hunks, 1 file):

1. The block-compressed expansion block in `sceGpaComputeSurfaceInfo` was
   commented out (`/*if (params->isblockcompressed) { ... }*/`), so BCn block
   dimensions/bits-per-element were never expanded to the 4x4-block element
   grid. The patch enables it.
2. `sceGpaComputeSurfaceInfo` did not propagate the expanded
   `bitsperfrag` (bits per element: 64/128) into `tpcopy`, so the micro-tile
   geometry (`HwlComputeSurfaceInfo*` / `sceGpaComputeTileInfo`) still saw the
   per-block average (4/8 bpp). The patch sets
   `tpcopy.bitsperfrag = bitsperelem`.
3. After `DispatchComputeSurfaceInfo`, `out->pitch` was not restored by
   `expandX` while `height`/alignments were. The patch adds
   `out->pitch *= expandX`.
4. `sceGpaInitSurfaceContext` recomputed `tileinfo` from the unexpanded
   `tp->bitsperfrag` instead of using the already-computed
   `surfinfo.tileinfo`, so `sceGpaTileSurface` swizzled with the wrong element
   layout. The patch uses `surfinfo.tileinfo`.

With these hunks, every one of the 49 probe cases tiles the tight payload with
`sceGpaTileSurface` and untiles it back byte-exact (`rt=1`), and per-mip
offsets/sizes sum to `sceGnmTexCalcByteSize`. Without them, BCn cases produce
sizes far too small and fail the round-trip (documented in
`docs/ps4/textures_upload.md` and the p24 report).

The patch is applied at build time only; it is not vendored into the repo's
OpenGNM build (the PS4 device builds `GnmTexture` descriptors directly from
`GnmTexturePlan`, avoiding the upstream `sceGnmCreateTexture` /
`sceGnmTexCalcByteSize` BCn geometry path).

## Reproduce

Requirements: Python 3.8+, `git`, a C compiler (`gcc`/`clang`) and `ar`.
On Windows, MSYS2/MinGW `gcc`, `ar` and Git for Windows work (verified with
MinGW-w64 GCC and Python 3.12).

```sh
python tools/ps4/opengnm_texture_probe/build_probe.py \
  --out tests/render/fixtures/ps4_gnm_texture_golden.tsv
```

Options:

* `--work-dir DIR` - scratch directory (default `%TEMP%\dg_p24_opengnm_probe`
  or `/tmp/dg_p24_opengnm_probe`).
* `--opengnm-url URL_OR_PATH` - clone source (default the GitHub URL; a local
  unmodified checkout of the pinned commit also works).
* `--cc`, `--ar`, `--jobs` - toolchain and parallel compile count.

The script clones the pinned commit, applies `surface_bcn_fix.patch`, builds
the 27-file host library, compiles `probe.c`, runs it, prints the row count
and SHA-256, writes `--out`, and fails unless the output matches:

```
probe rows=49 bytes=10554 sha256=a9a3cf0b4427d007842a016fdbac85381e22ddb4d0380347915d50f825eabcd
OK: matches committed fixture sha256 a9a3cf0b4427d007842a016fdbac85381e22ddb4d0380347915d50f825eabcd
```

## Fixture columns

`probe.c` emits one header plus 49 rows (LF line endings, 24 tab-separated
columns):

| Columns | Meaning |
| --- | --- |
| `format`, `srgb`, `width`, `height`, `mips` | case inputs (rgba8, bgra8, r8, bc1, bc3, bc4, bc5, bc7; particular dimensions, 1..12 mips) |
| `align`, `pitch_px`, `total`, `dataformat` | `sceGnmTexCalcByteSize` alignment, `sceGnmTexGetPitch`, total bytes, `GnmDataFormat.asuint` |
| `desc0..desc7` | raw 8 `uint32` words of `GnmTexture` after `sceGnmTexBuildInfo` |
| `mip_offsets`, `mip_sizes`, `mip_pitch`, `mip_height` | per-mip `sceGpaComputeSurfaceSizeOffset` offsets/sizes and `sceGpaComputeSurfaceInfo` pitch/height (comma-separated) |
| `tight_fnv`, `tiled_fnv` | FNV-1a 64 of the deterministic tight chain and the tiled allocation |
| `rt` | 1 when every mip tiled+untiled byte-exact and offsets summed to total |

The deterministic tight pattern is reproduced in
`tests/render/test_ps4_gnm_texture.cpp` (`pattern_byte`), and the tiled FNV
is verified there against `swizzle_gnm_texture`.
