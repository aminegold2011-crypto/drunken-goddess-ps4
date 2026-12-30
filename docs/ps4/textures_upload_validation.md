# PS4 texture upload validation (task p62)

Status: **host-validated** over all 1,178 converted bundle textures, including
all 1,178 real payloads from the public release packs. **PS4 console/hardware
upload remains PENDING** (no console or emulator run in this task; the GNM
reference is the host OpenGNM library at pin `4b295ca` plus the five documented
BCn geometry fixes).

This document is the ingress-gate reference for the faithful PS4 port's texture
path: format coverage, exact size accounting, GNM format/descriptor mapping,
tiling choices, zlib handling, unsupported paths and reproduction commands.
It complements task p24's production runtime planner (`src/render/ps4/ps4_gnm_texture.*`,
`docs/ps4/textures_upload.md` on branch `agent-34/p24` at the time of writing,
not yet merged to `main`) and task p60's display-linear GNM 2D sample (report
`reports/tasks/p60.md`; local asset-lock hashes are cited below).

## 1. Components

| File | Role |
| --- | --- |
| `tools/ps4/texture_upload_validate.py` | Validator/planner/stager. Validates manifest metadata, computes GNM plans for `THIN_1D_THIN` (0xd) and `THIN_2D_THIN` (0xe), checks golden vectors, streams real `.dgpack` payloads (zlib included), cross-checks `analysis/textures/texture_fragment.json`, and stages a payload to a tiled upload buffer + 32-byte descriptor + plan JSON with a tile -> detile round-trip. Standard library only unless the native DLL is explicitly requested. |
| `tools/ps4/texture_upload_golden.json` | Committed golden vectors: 203 unique shapes x 2 tiling modes (406 full native plans: data format, descriptor dwords, per-mip tilemode/geometry/alignment/offsets, total size/alignment) generated from the native patched-OpenGNM probe. 452,772 B, compact JSON. |
| `tests/ps4/test_texture_upload_validate.py` | 29 unittest tests: format mapping, descriptor/asuint values, geometry plans, golden-vector comparison, manifest corpus validation, metadata rejection, synthetic payload verification/corruption detection, optional real-bundle and native-probe/stage tests. |
| `tools/ps4/texture_probe/apply_gnm_fix.py` | Applies the five BCn geometry fixes to the pinned OpenGNM `src/gpuaddr/surface.c` (`53a575c1...` -> `8fe732f3...`, LF-normalised SHA-256, idempotent, `--check`). |
| `tools/ps4/texture_probe/build_probe.py` | Clones/copies the pinned OpenGNM tree to a scratch dir, applies the fixes, compiles `gnm_texture_probe.c` + OpenGNM host-generic sources with MinGW-w64 GCC into `gnm_texture_probe.dll`, runs a ctypes self-test. Never modifies the pinned checkout. |
| `tools/ps4/texture_probe/gnm_texture_probe.c` | Native probe DLL (`gnm_probe_texture2`, `gnm_probe_tile`, `gnm_probe_detile`): emits `sceGnmCreateTexture` / `sceGnmTexCalcByteSize` / `sceGpaTpInit` / `sceGpaComputeSurfaceInfo` geometry and runs `sceGpaTileTexture`/`sceGpaDetileTexture` per mip. |
| `tools/ps4/texture_probe/gen_golden.py` | Regenerates `texture_upload_golden.json` from the probe DLL, cross-checking every native plan against the pure-Python planner first. |
| `analysis/textures/texture_upload_validation.json` | Full machine-readable validation report (10,894 B) for the shipped corpus, including exact per-format stats, limits, unsupported-path matrix and payload verification totals. |
| `analysis/textures/texture_fragment.json` | Existing x01 converter texture fragment (task p24) used as an independent metadata cross-check for the 1,101 non-zlib entries. |
| `analysis/bundle/manifest.json` | Committed bundle manifest (source of truth for entries, offsets, stored/raw sizes, SHA-256, codec, residency and texture metadata). |

File SHA-256 (current deliverable):

| File | SHA-256 |
| --- | --- |
| `tools/ps4/texture_upload_validate.py` | `72f6021e4b3674c9a5201d30234949cf5e8bf6de84215aa82d87ea247f4622a2` |
| `tools/ps4/texture_upload_golden.json` | `815ee2e9cf5f26fd25eff27ea5abb1d299426c4a6060b3bb2b4c88497033bc3a` |
| `tests/ps4/test_texture_upload_validate.py` | `c8acfab21edfeaf275a7ac9d8352438151f4382e036305bb24ba912431734306` |
| `tools/ps4/texture_probe/gnm_texture_probe.c` | `8ec3b5b5031e2a5ed2c527012ed2589532bf523de5f84805a287a66308dcd7e5` |
| `tools/ps4/texture_probe/apply_gnm_fix.py` | `c68e39d2c7d7b54d143aacf7e6fd8d8c0eb05320567cf92d3cb4826facdcbd9d` |
| `tools/ps4/texture_probe/build_probe.py` | `a8eb24d00ead09f37c370e1e543ea6f071a182fc896b6dabe27c8f4d5184bddc` |
| `tools/ps4/texture_probe/gen_golden.py` | `925d758ea5744e69a311227bec72fca1ca222c5ff894cda578c2203d1213fda4` |
| `analysis/textures/texture_upload_validation.json` | `1d5d9bbcb0a8486f55e0b1e5000f35b7a5e2b34e82087b0c144b1d8ef4033576` |

No game payloads, OpenGNM sources or OpenGNM binaries are committed. The probe
DLL is a local host-only test oracle built into a temp directory.

## 2. Source inputs and real-payload verification

Source manifest: `analysis/bundle/manifest.json`, 1,111,625 B,
SHA-256 `2e4720f653ec92861d2d9f07afed606812882a5b48cb08c47b95482b79afd4c8`
(identical to the `manifest.json` release asset of `bundle-uniform720-v1`).
It lists 2,633 entries, of which **1,178 are `type=texture`**.

Release pack assets (downloaded from the public `bundle-uniform720-v1`
release; never committed):

| Pack | File bytes | SHA-256 | Texture entries | Stored bytes | Raw bytes |
| --- | ---: | --- | ---: | ---: | ---: |
| `textures.dgpack` | 1,064,824,576 | `7806707ccba4a0076285041f707e539558ae687fa253d006a15d9fd16035de94` | 1,047 | 1,064,602,977 | 2,461,363,286 |
| `ui.dgpack` | 73,603,712 | `cd13831cfc9902cf9383c89086c4ef50b50a8d3c1a2666efcef4783916fc9aab` | 131 | 73,575,152 | 94,435,264 |
| **Total** | | | **1,178** | **1,138,178,129** | **2,555,798,550** |

Both pack SHA-256 values match `SHA256SUMS` in the release. Verification
streams each entry directly from its pack (offset + stored size), inflates
`codec=zlib` entries, and checks `len(raw) == raw_size` plus
`SHA-256(raw) == manifest sha256` (the manifest hash is over the raw payload):

* 1,178 / 1,178 entries `raw_size_ok`
* 1,178 / 1,178 entries `sha256_ok`
* 1,101 entries `codec=none` (raw stored bytes = 1,059,831,930 B)
* 77 entries `codec=zlib` (all RGBA8 sRGB flipbook pages; 78,346,199 B stored
  -> 1,495,966,620 B raw; 37.7% of tight memory)
* 0 errors

Cross-checks against peer artifacts:

* `analysis/textures/texture_fragment.json` (1,101 non-zlib entries):
  1,101/1,101 match metadata (format, sRGB, dimensions, mip count, tight
  size, raw size), 0 missing, 0 extra mismatches.
* Task p24 golden fixture (`tests/render/fixtures/...` on
  `origin/agent-34/p24`): all **49/49** rows match the pure-Python planner
  field-by-field (alignment, pitch, total size, data format, descriptor
  dwords, per-mip offsets/sizes/pitch/heights) for `THIN_1D_THIN` when planned
  with `base_address=0` to match p24's fixture convention. p62's golden uses
  `base_address_reference=0x10000000` (descriptor dword 0
  `0x00100000`); p24's fixture has dword 0 = 0. All other dwords and geometry
  fields are identical.
* Task p24 corpus totals for the 1,101 non-zlib entries match exactly:
  tight 1,059,831,930 B; `THIN_1D_THIN` 1,086,700,800 B;
  `THIN_2D_THIN` 1,246,184,704 B.

## 3. Converted format coverage and memory accounting

### 3.1 Per-format stats (all values in bytes unless noted)

| Format | Entries | sRGB / UNORM | Unique shapes | Pack codec | Stored (pack) | Tight / raw | THIN_1D (0xd) | THIN_2D (0xe) | THIN_1D vs tight | THIN_2D vs tight |
| --- | ---: | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `bc1` | 169 | 152 / 17 | 13 | none | 131,222,752 | 131,222,752 | 136,236,032 | 149,081,088 | +3.82% | +13.61% |
| `bc3` | 290 | 290 / 0 | 33 | none | 385,184,928 | 385,184,928 | 390,763,520 | 446,408,704 | +1.45% | +15.89% |
| `bc5` | 75 | 0 / 75 | 6 | none | 99,726,976 | 99,726,976 | 100,080,640 | 100,199,424 | +0.35% | +0.47% |
| `bc7` | 509 | 507 / 2 | 69 | none | 405,956,512 | 405,956,512 | 421,361,664 | 505,626,624 | +3.79% | +24.55% |
| `bgra8` | 54 | 45 / 9 | 22 | none | 36,560,540 | 36,560,540 | 37,063,168 | 43,484,160 | +1.37% | +18.94% |
| `r8` | 4 | 0 / 4 | 3 | none | 1,180,222 | 1,180,222 | 1,195,776 | 1,384,704 | +1.32% | +17.33% |
| `rgba8` | 77 | 77 / 0 | 57 | zlib | 78,346,199 | 1,495,966,620 | 1,498,966,272 | 1,569,095,680 | +0.20% | +4.89% |
| **Total** | **1,178** | **1,071 / 107** | **203** | 1,101 none / 77 zlib | **1,138,178,129** | **2,555,798,550** | **2,585,667,072** | **2,815,280,384** | **+1.17%** | **+10.15%** |

Every unique shape has a full plan for both tiling modes in the golden file:
203 shapes x 2 tilemodes = 406 golden plans (2,356 per-entry plans checked
across the 1,178 entries). Shape counts by format: bc1 13, bc3 33, bc5 6,
bc7 69, bgra8 22, r8 3, rgba8 57.

MiB totals: stored 1,085.45 MiB; tight/raw 2,437.40 MiB; `THIN_1D` 2,465.88 MiB;
`THIN_2D` 2,684.86 MiB.

### 3.2 Non-zlib and zlib split

| Subset | Entries | Stored | Tight | THIN_1D | THIN_2D | THIN_1D vs tight | THIN_2D vs tight |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `codec=none` (BCn, BGRA8, R8) | 1,101 | 1,059,831,930 | 1,059,831,930 (1010.73 MiB) | 1,086,700,800 (1036.36 MiB) | 1,246,184,704 (1188.45 MiB) | +2.54% | +17.58% |
| `codec=zlib` (RGBA8 flipbooks) | 77 | 78,346,199 | 1,495,966,620 (1426.66 MiB) | 1,498,966,272 (1429.53 MiB) | 1,569,095,680 (1496.41 MiB) | +0.20% | +4.89% |
| All | 1,178 | 1,138,178,129 | 2,555,798,550 | 2,585,667,072 | 2,815,280,384 | +1.17% | +10.15% |

Tiling padding overhead: `THIN_1D` +29,868,522 B total; `THIN_2D`
+259,481,834 B total.

### 3.3 Residency and mip distribution

| Residency | Entries | Tight | THIN_1D | THIN_2D | Largest entry (THIN_1D / THIN_2D) |
| --- | ---: | ---: | ---: | ---: | --- |
| `ondemand` | 1,060 | 2,484,453,078 | 2,512,560,384 | 2,720,908,544 | 66,355,200 / 66,846,720 |
| `preload` | 118 | 71,345,472 | 73,106,688 | 94,371,840 | 5,248,256 / 5,767,168 |

Mip-count distribution (all 1,178 entries): 1 mip = 895; 5 = 1; 8 = 2; 9 = 4;
10 = 56; 11 = 218; 12 = 2. All entries are 2D single-sample textures; no
arrays, cubemaps, 3D or MSAA entries exist in the manifest.

Largest entry per format (tight; `THIN_1D`; `THIN_2D`):

| Format | Entry | Dimensions / mips | Tight B | THIN_1D B | THIN_2D B |
| --- | --- | --- | ---: | ---: | ---: |
| `bc1` | `textures/fab/screenfx/essentials/textures/frost/t_frost` | 3840x2160, 1 | 4,147,200 | 4,177,920 | 4,718,592 |
| `bc3` | `textures/art/shared/basematerial/filter_fam_light` | 3840x2160, 1 | 8,294,400 | 8,355,840 | 8,847,360 |
| `bc5` | `textures/fab/gknight/textures/wp_gothicsword/t_gothicknight_sword_n` | 512x2048, 12 | 1,398,160 | 1,404,928 | 1,404,928 |
| `bc7` | `textures/art/character/fam/texture/t_fam_stand/t_fam_stand1_i_typea` | 2220x4312, 1 | 9,572,640 | 9,676,800 | 10,027,008 |
| `bgra8` | `textures/ui/daialogue/bacchus_gui_01_daialoguebase-01_psd/bacchus_gui_01_daialoguebase-01_dialoguebox` | 1970x660, 1 | 5,200,800 | 5,248,256 | 5,767,168 |
| `r8` | `textures/art/postprocess/levellook/textures/t_levellook_grain` | 1024x1024, 1 | 1,048,576 | 1,048,576 | 1,048,576 |
| `rgba8` | `textures/anim/pf_fam_win_a_typea_back/p0` | 3840x4320, 1 | 66,355,200 | 66,355,200 | 66,846,720 |

Largest entries overall are the zlib RGBA8 flipbook pages (e.g.
`textures/anim/pf_trickeffect_confuse_a/p0` and `p1`, 5000x2979, 59,580,000 B
tight each; `textures/anim/pf_fam_puke_a_02_back/p0` 2154x4870, 41,959,920 B).
Because RGBA8 is linear 32 bpp with `nummiplevels=1`, `THIN_1D` padding is tiny
(+2,999,652 B across all 77 zlib pages).

Per-format dimension / mip ranges from the report:

| Format | Width range | Height range | Mip range |
| --- | --- | --- | --- |
| `bc1` | 16-3840 | 16-2160 | 1-12 |
| `bc3` | 20-3840 | 8-2160 | 1-11 |
| `bc5` | 32-1024 | 32-2048 | 1-12 |
| `bc7` | 20-3584 | 24-4312 | 1-10 |
| `bgra8` | 1-1970 | 1-660 | 1-10 |
| `r8` | 480-1024 | 1-1024 | 1-10 |
| `rgba8` | 195-5000 | 66-7920 | 1 |

## 4. GNM format mapping and descriptors

Converted `pixel_format` -> `GnmDataFormat` (validated against
`GNM_DATA_FORMAT_INIT` and `sceGnmDfGet*` in the native probe):

| Bundle format | sRGB flag | GNM `asuint` | surfacefmt | chantype | channels X,Y,Z,W | Element | Block | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `bc1` | UNORM | `0x00fac023` | `0x23` BC1 | 0 UNORM | 4,5,6,7 | 64 bits | 4x4 | `GNM_FMT_BC1_UNORM` |
| `bc1` | sRGB | `0x00fac923` | `0x23` BC1 | 9 SRGB | 4,5,6,7 | 64 bits | 4x4 | `GNM_FMT_BC1_SRGB` |
| `bc3` | UNORM | `0x00fac025` | `0x25` BC3 | 0 UNORM | 4,5,6,7 | 128 bits | 4x4 | no predefined `GNM_FMT_BC3_SRGB`; construct with `GNM_DATA_FORMAT_INIT` |
| `bc3` | sRGB | `0x00fac925` | `0x25` BC3 | 9 SRGB | 4,5,6,7 | 128 bits | 4x4 | all 290 shipped entries are sRGB |
| `bc5` | UNORM | `0x0022c027` | `0x27` BC5 | 0 UNORM | 4,5,0,1 | 128 bits | 4x4 | `GNM_DATA_FORMAT_INIT(BC5,UNORM,X,Y,CONST0,CONST1)`; UNORM only (sRGB rejected) |
| `bc7` | UNORM | `0x00fac029` | `0x29` BC7 | 0 UNORM | 4,5,6,7 | 128 bits | 4x4 | `GNM_FMT_BC7_UNORM` |
| `bc7` | sRGB | `0x00fac929` | `0x29` BC7 | 9 SRGB | 4,5,6,7 | 128 bits | 4x4 | `GNM_FMT_BC7_SRGB` |
| `bgra8` | UNORM | `0x00f2e00a` | `0x0a` 8_8_8_8 | 0 UNORM | 6,5,4,7 | 32 bits | 1x1 | `GNM_FMT_B8G8R8A8_UNORM`, swizzle Z,Y,X,W |
| `bgra8` | sRGB | `0x00f2e90a` | `0x0a` 8_8_8_8 | 9 SRGB | 6,5,4,7 | 32 bits | 1x1 | `GNM_FMT_B8G8R8A8_SRGB` |
| `rgba8` | UNORM | `0x00fac00a` | `0x0a` 8_8_8_8 | 0 UNORM | 4,5,6,7 | 32 bits | 1x1 | `GNM_FMT_R8G8B8A8_UNORM` (not shipped) |
| `rgba8` | sRGB | `0x00fac90a` | `0x0a` 8_8_8_8 | 9 SRGB | 4,5,6,7 | 32 bits | 1x1 | `GNM_FMT_R8G8B8A8_SRGB`; all 77 shipped entries sRGB + zlib |
| `r8` | UNORM | `0x00204001` | `0x01` R8 | 0 UNORM | 4,0,0,1 | 8 bits | 1x1 | `GNM_FMT_R8_UNORM`, UNORM only (sRGB rejected) |
| `bc4` (helper only) | UNORM | `0x00204026` | `0x26` BC4 | 0 UNORM | 4,0,0,1 | 64 bits | 4x4 | `GNM_DATA_FORMAT_INIT(BC4,UNORM,X,C0,C0,C1)`; 0 shipped entries |

Rejections enforced by `format_info()` / `validate_entry_metadata()`:
unknown pixel formats; sRGB requested for UNORM-only formats (`bc4`, `bc5`,
`r8`); wrong `pitch_bytes` for linear formats (must be `width * 4` for
`bgra8`/`rgba8`, `width` for `r8`); mip-chain tight size mismatch against
`raw_size` / `size`; bad dimension/mip metadata.

### 4.1 Descriptor and plan fields

For each texture shape the probe emits the full 32-byte `GnmTexture` descriptor
image (first 8 32-bit words of `GnmTexture` after `sceGnmCreateTexture`, base
address `0x10000000`), the data format, geometry and byte size/alignment from
`sceGnmTexCalcByteSize`, plus per-mip geometry from `sceGpaTpInit` /
`sceGpaComputeSurfaceInfo` / `sceGpaComputeSurfaceSizeOffset` (tilemode,
surface tilemode, pitch, height, surfacesize, base/pitch/height alignment,
arraymode, banks, tile split, pipe config, swizzle, offset, size offset).

Example - `textures/ui/common/texture/help_icon` (BC3 SRGB 500x500, 1 mip,
250,000 B tight, SHA-256 `028f00d1...c577a578` from p60 lock):

| Tilemode | Size B | Align B | Pitch px | tilingindex | Descriptor hex (32 B) |
| --- | ---: | ---: | ---: | ---: | --- |
| `thin1d` (0xd) | 262,144 | 256 | 512 | 13 | `0000100000005026f3c17c70ac0fd09400e03f00002000000000000000000000` |
| `thin2d` (0xe) | 262,144 | 65,536 | 512 | 14 | `0000100000005026f3c17c70ac0fe09400e03f00002000000000000000000000` |

Other canonical vectors:

| Shape | Tilemode | Size B | Align B | Pitch px | Descriptor hex |
| --- | --- | ---: | ---: | ---: | --- |
| BC7 SRGB 940x164, 1 mip, tight 154,160 B (`base_button_normal_`) | thin1d | 184,320 | 256 | 960 | `0000100000009026abc32870ac0fd09400e07700002000000000000000000000` |
| BC7 SRGB 940x164, 1 mip | thin2d | 262,144 | 65,536 | 1024 | `0000100000009026abc32870ac0fe09400e07f00002000000000000000000000` |
| BC7 SRGB 1024x1024, 11 mips | thin1d | 1,402,880 | 256 | 1024 | `0000100000009026ffc3ff70ac0fda9600e07f00002000000000000000000000` |
| BC7 SRGB 1024x1024, 11 mips | thin2d | 1,402,880 | 65,536 | 1024 | `0000100000009026ffc3ff70ac0fea9600e07f00002000000000000000000000` |
| BC1 SRGB 16x16, 5 mips | thin1d | 2,560 | 256 | 32 | `00001000000030260fc00370ac0fd49600e00300002000000000000000000000` |
| BC1 SRGB 16x16, 5 mips | thin2d | 73,216 | 65,536 | 512 | `00001000000030260fc00370ac0fe49600e03f00002000000000000000000000` |
| BGRA8 SRGB 1x1, 1 mip | thin1d | 256 | 256 | 8 | `000010000000a024000000702e0fd09400e00000002000000000000000000000` |
| BGRA8 SRGB 1x1, 1 mip | thin2d | 32,768 | 32,768 | 128 | `000010000000a024000000702e0fe09400e00f00002000000000000000000000` |

Descriptor words are checked as raw little-endian dwords against the native
probe for all 203 shapes x 2 tilemodes; they are not hand-derived.

`numfragments`: the plans use `GnmTextureCreateInfo.numfragments = 0`, matching
the native probe (non-MSAA 2D; `sceGnmTexGetNumFragments()` reports 1).
The p60 display-linear spike used `numfragments=1`, so do not copy that value
into tiled plans.

## 5. Tiling, geometry and the five OpenGNM BCn fixes

Upstream OpenGNM at pin `4b295ca54c82c83acf308d1c646a2dfa9ae57350` miscomputes
block-compressed geometry because the BCn expansion path is disabled. Task p24
found the issue; p62 applies and verifies the five fixes in
`tools/ps4/texture_probe/apply_gnm_fix.py` (only `src/gpuaddr/surface.c`,
pinned LF SHA-256 `53a575c1aaffa519021b2a7ccfd36179b1455287a8fa687075337d23beb76d78`
-> patched `8fe732f36dd983052a860cdb56fd1c3cb3b05b8432fcf6a652bb205f7078bb36`):

1. uncomment the block-compressed expansion in `sceGpaComputeSurfaceInfo`
   (BCn 4/8 bpp -> 64/128 bits per 4x4 block; expandX/expandY = 4, bits *= 16);
2. restore `out->pitch *= expandX` in `ElemLib::RestoreSurfaceInfo` (the
   upstream restore leaves block-compressed mip pitch 4x too small);
3. propagate the expanded `bitsperfrag` and `isblockcompressed=0` into the
   `tpcopy` used by the surface subfunctions;
4. use `surfinfo.tileinfo` / `surfinfo.tilemode` in `sceGpaInitSurfaceContext`
   instead of recomputing with the unexpanded bpp;
5. set `pOut->tileinfo.arraymode = expTileMode` in
   `ComputeSurfaceInfoMicroTiled` before `gpaAdjustTileMode` so a downgraded
   macro->micro mip keeps consistent tile info and `tp.tilemode`.

Native probe build and verification (Windows, MinGW-w64 GCC 14.2.0,
`C:\mingw64\bin\gcc.exe`, Python 3.12.10):

* pin `4b295ca54c82c83acf308d1c646a2dfa9ae57350`; probe source LF SHA-256
  `8ec3b5b5031e2a5ed2c527012ed2589532bf523de5f84805a287a66308dcd7e5`,
  probe DLL SHA-256
  `54311bac33309bd003c8922415a616c9017bb0aeeddce64d06a337f92678499f`
  (recorded in `reference.probe_source_sha256` / `reference.probe_dll_sha256`
  of the golden file)
* self-test: BC7 940x164 1 mip `THIN_1D_THIN` -> `size=184320`,
  `desc[0..3]=00100000 26900000 7028c3ab 94d00fac`; BC3 500x500 `THIN_2D_THIN`
  -> `size=262144`, `align=65536`

Because upstream OpenGNM geometry for non-aligned BCn is wrong, the golden
vectors are generated only from the patched probe, and the probe build refuses
a tree whose `surface.c` matches neither the pinned nor the patched hash.
Note that a host-built OpenGNM DLL is test-oracle evidence only; firmware on a
retail PS4 is expected to have the same surface rules but that is **console
PENDING** and must be confirmed on hardware.

### 5.1 THIN_1D vs THIN_2D

| Property | `GNM_TM_THIN_1D_THIN` (0xd) | `GNM_TM_THIN_2D_THIN` (0xe) |
| --- | --- | --- |
| Tiling | micro-tiled 1D, tilingindex 13 | macro-tiled 2D, tilingindex 14 (mips > 1 use pow2pad=1) |
| Base alignment | 256 B | 32,768 B / 65,536 B (BCn and most formats report 65,536) |
| Per-mip behavior | every mip stays `tilemode=13`, arraymode 2 (1D thin) | first mip `tilemode=14`, arraymode 4 (2D thin); downgraded mips switch to `tilemode=13`, arraymode 2 |
| Total (1,178 entries) | 2,585,667,072 B (+1.17% vs tight) | 2,815,280,384 B (+10.15% vs tight) |
| Non-zlib (1,101 entries) | 1,086,700,800 B (+2.54%) | 1,246,184,704 B (+17.58%) |
| Largest single entry | 66,355,200 B | 66,846,720 B |

Recommendation (agrees with p24): use **`THIN_1D_THIN` (0xd)** as the
production tiling hint for the converted corpus. It avoids 2D macro-tile
padding and 32-64 KiB alignments per texture: full-corpus size drops from
2,684.86 MiB to 2,465.88 MiB and tiling waste drops from 247.4 MiB (259,481,834
B) to 28.5 MiB (29,868,522 B). The full corpus still exceeds a 1024 MiB pool
in either mode (tight alone is 2,437.40 MiB), so on-demand residency streaming
remains required regardless. Both tilemodes are fully validated and
golden-pinned so the runtime can switch without regenerating vectors.

Task p60 display-linear path (`GNM_TM_DISPLAY_LINEAR_GENERAL`, 0x1f, no tiling):
spike-only reference (samples: `base_button_normal_` BC7 940x164 154,160 B
SHA-256 `6b96aebe6c6a09d91c8738568bd54cf85edeb36f2f21ec2d03645b5964129946`,
`help_icon` BC3 500x500 250,000 B SHA-256
`028f00d1db2ba29b859461a33ac6387a7e10fbed949e77b7a42c29a8c577a578`). It is
documented for hashes and host GNM bring-up, not a production upload plan; the
validator rejects it as a plan tilemode.

## 6. zlib RGBA8 handling

The 77 `rgba8` entries are `codec=zlib` in the packs and map to linear
`GNM_FMT_R8G8B8A8_SRGB` (`nummiplevels=1`, `pitch=width`). The runtime must:

1. read `size` stored bytes at `offset` from `ui.dgpack` (or `textures.dgpack`);
2. inflate to `raw_size` bytes and verify SHA-256 against the manifest entry
   (raw payload hash, not compressed);
3. tile/upload the raw RGBA8 pixels as `THIN_1D` (linear 32 bpp, row pitch =
   width, tile pitch rounds up as shown by the plan e.g. 3840x4320 stays exact,
   5000x2979 -> pitch 5000, height 2984 => 59,680,000 B `THIN_1D`).

`--verify-payloads` implements exactly this and verified all 77 entries
(78,346,199 B stored -> 1,495,966,620 B raw). Synthetic payload tests also
cover `codec=none` RGBA8 (accepted generically, not shipped) and corruption
detection (wrong SHA-256 / wrong raw size / bad zlib stream fail validation).

## 7. Unsupported / out-of-scope paths

These are explicit in `UNSUPPORTED_PATHS` (and mirrored in the JSON report).
No placeholder or silent fallback exists: the validator raises
`ValidationError` / returns exit code 1 for them.

| id | Kind | Status | Evidence | Plan / next step |
| --- | --- | --- | --- | --- |
| `bc2` | pixel_format | unsupported, not shipped | 0 of 1,178 entries; x01 converter emits only bc1/bc3/bc4/bc5/bc7/r8/bgra8/rgba8; pinned OpenGNM has no `GNM_FMT_BC2_*` macro | Reject explicitly. If a future bundle ships BC2, add `GNM_DATA_FORMAT_INIT(BC2=0x24,...,X,Y,Z,W)` + golden vectors + converter path; do not alias to BC3. |
| `bc6h` | pixel_format | unsupported, not shipped | 0 of 1,178 entries; `gnm_dataformat.h` defines surface format 0x28 but no `GNM_FMT_BC6_*` macro and no x01 converter path | Reject explicitly. Add mapping + golden vectors + sRGB/UNORM decision when a converted payload exists. |
| `bc4` | pixel_format | helper-only, no shipped payload | 0 of 1,178 manifest entries and 0 of 1,101 texture_fragment entries; `GNM_DATA_FORMAT_INIT(BC4=0x26,UNORM,X,C0,C0,C1)` validates in the native probe (bc4 37x21: THIN_1D 1024 B, THIN_2D 65,536 B) but there is no converted corpus to gate | Enable as shipped only when a converted bundle contains bc4 entries; add corpus golden shapes and converter gate. Helper tests kept. |
| `rgba8-codec-none` | codec | not shipped | 0 of 77 rgba8 entries use codec=none (all 77 zlib); validator accepts codec=none generically but no shipped uncompressed RGBA8 metadata exists | No action for v1; if bundle v2 adds uncompressed rgba8, payload validation already handles it and a golden shape will be required. |
| `unknown-codec` | codec | unsupported | only codec=none (1,101) and codec=zlib (77) appear in manifest | Reject unknown codec with a clear error; require a verified decoder + raw_size/hash rule before accepting a new codec. |
| `non-2d-msaa` | texture_type | out of scope | all 1,178 entries are 2D single-sample (mips 1..12, no arrays/cubemaps/3D/MSAA metadata) | Tiled planner rejects non-2D / MSAA inputs explicitly; extend only with OpenGNM golden vectors and manifest metadata. |
| `tilemode-other` | tilemode | unsupported | planner covers `THIN_1D_THIN` 0xd and `THIN_2D_THIN` 0xe; p60 display-linear 0x1f is a spike reference path | Reject other tilemodes; add golden vectors from patched OpenGNM before enabling another tilemode. |

Limits enforced: max dimension 16,384 (14-bit width/height fields), max pitch
16,384 (14-bit field), max mips 16 (4-bit baselevel/lastlevel), base address
alignment 256 B (`base_address_reference = 0x10000000`). Every shipped shape
(203 shapes) is within these limits; the maximum width is 5,000 (RGBA8
flipbook), maximum height 7,920 (RGBA8 flipbook), maximum BCn dimension 4,312
(BC7 2220x4312), maximum mip count 12.

## 8. Tests and reproduction

Run from the repository root (`repo/`). Python 3.12.10, standard library only
for the default path; `CAPTURE` / native tests need the local probe DLL and
bundle packs.

1. Metadata + golden validation (no game files needed):

   ```powershell
   python tools/ps4/texture_upload_validate.py
   python tools/ps4/texture_upload_validate.py --json-out build/texture_upload_report.json
   ```

   Observed: `PASS: texture upload validation OK`, 1,178 entries, 203 unique
   shapes, 2,356 plans, golden 203 shapes. Checked JSON report in
   `analysis/textures/texture_upload_validation.json`.

2. Real-payload verification (needs the release packs in a bundle directory):

   ```powershell
   python tools/ps4/texture_upload_validate.py `
       --bundle-dir C:\dgps4-cache\bundle-uniform720-v1 `
       --verify-payloads --json-out analysis/textures/texture_upload_validation.json
   ```

   Observed: 1,178/1,178 verified (`sha256_ok=1178`, `raw_size_ok=1178`,
   stored 1,138,178,129 B -> raw 2,555,798,550 B), 0 errors,
   `PASS: texture upload validation OK`.

3. Plan / stage one texture (stage needs the probe DLL built locally):

   ```powershell
   python tools/ps4/texture_probe/build_probe.py `
       --opengnm C:\dgps4-cache\tools\opengnm `
       --out-dir C:\Users\RDP\AppData\Local\Temp\opencode\gnm_build

   python tools/ps4/texture_upload_validate.py `
       --plan textures/ui/common/texture/help_icon --tilemode both

   python tools/ps4/texture_upload_validate.py `
       --stage textures/ui/common/texture/help_icon `
       --bundle-dir C:\dgps4-cache\bundle-uniform720-v1 `
       --native-dll C:\Users\RDP\AppData\Local\Temp\opencode\gnm_build\gnm_texture_probe.dll `
       --out-dir C:\Users\RDP\AppData\Local\Temp\opencode\p62_stage --tilemode both
   ```

   `--stage` writes `<safe-path>.<tilemode>.tiled.bin`,
   `<safe-path>.<tilemode>.descriptor.bin` (32 B) and
   `<safe-path>.<tilemode>.plan.json`, and fails unless the native probe plan
   equals the Python plan and `detile(tile(raw)) == raw` byte-for-byte.

   Observed on 16 real payload samples covering all 7 shipped formats
   (bc1/bc3/bc5/bc7/bgra8/r8 and zlib rgba8, 1-mip and multi-mip, 1x1..3840x4320):
   16/16 round-trip exact in both tilemodes (32/32 plans). Examples: BC1 16x16
   5 mips -> THIN_1D 2,560 B / THIN_2D 73,216 B; BC3 500x500 -> 262,144 B both;
   BC7 940x164 -> 184,320 / 262,144 B; BGRA8 1970x660 -> 5,248,256 / 5,767,168 B;
   R8 1024x1024 -> 1,048,576 B both; RGBA8 zlib 771x66 -> 223,488 / 458,752 B;
   RGBA8 zlib 496x1000 -> 1,984,000 / 2,097,152 B.

4. Golden regeneration (only when the probe or OpenGNM pin changes):

   ```powershell
   python tools/ps4/texture_probe/gen_golden.py `
       --dll C:\Users\RDP\AppData\Local\Temp\opencode\gnm_build\gnm_texture_probe.dll `
       --out tools/ps4/texture_upload_golden.json
   ```

   Observed: `wrote tools\ps4\texture_upload_golden.json bytes=452772
   sha256=815ee2e9... shapes=203 entries=1178`; totals tight=2,555,798,550,
   thin1d=2,585,667,072, thin2d=2,815,280,384. Geometry/size fields were
   identical to the previous golden; only `reference.probe_source_sha256` and
   `reference.probe_dll_sha256` changed after normalising the probe source to LF
   and rebuilding the DLL.

5. Unit tests:

   ```powershell
   $env:DGPS4_GNM_PROBE_DLL='C:\Users\RDP\AppData\Local\Temp\opencode\gnm_build\gnm_texture_probe.dll'
   $env:DGPS4_BUNDLE_DIR='C:\dgps4-cache\bundle-uniform720-v1'
   python -m unittest tests.ps4.test_texture_upload_validate -v
   ```

   Observed: `Ran 29 tests ... OK` with both env vars set (no skips). Without
   them: `Ran 29 tests ... OK (skipped=2)` (the native-probe plan test and the
   native stage/real-payload test skip; all metadata/golden/synthetic/real-bundle
   payload tests run).

   The suite is registered in the unified CI gate as
   `texture-upload-validate` in `tools/ci/validate_repo.py`
   (`python tools/ci/validate_repo.py --list`); it runs the tests directly with
   no env vars and observed `[PASS] texture-upload-validate 29 tests OK
   (2 skipped)`.

## 9. Console / hardware status and next steps

Confirmed on host: all 1,178 metadata entries, all 1,178 real payloads
(SHA-256 + raw size, zlib inflate), 203 shapes x 2 tilemodes against the
patched-OpenGNM native probe, 32 staged tile/detile round-trips over 16 real
samples across all 7 shipped formats, 29 unit tests, 49/49 p24 golden rows,
1,101/1,101 `texture_fragment.json` entries.

PENDING (console only, not claimed as done):

* Build and run the PS4 upload path on retail hardware / Orbis PC (GNM
  library + GPU): validate `sceGnmCreateTexture`/`sceGnmTexCalcByteSize`/
  `sceGnmUpdateTexture` with `THIN_1D_THIN` buffers on console, compare the
  runtime-reported size/alignment against these host vectors, and sample GPU
  output pixels for BC1/BC3/BC5/BC7/BGRA8/R8/RGBA8 (sRGB decode included).
* Re-run this validator with a console-captured texture feedback trace if any
  firmware surface-rule difference appears; if so, update `apply_gnm_fix.py`
  pin + golden and bump the descriptor coverage.
* Runtime residency streaming is still required regardless of tilemode (full
  corpus tight = 2,437.40 MiB), using the `residency`/`priority`/`gpu_direct`
  fields from the manifest; p24/p60 own the runtime upload implementation.

## 10. Cross-task coordination

* p24 (agent-34): production planner `ps4_gnm_texture.*` + `docs/ps4/textures_upload.md`;
  p62 independently reproduced its five BCn fixes, matched its 49 golden rows
  and its 1,101-entry THIN_1D/THIN_2D totals, and recommends the same
  `THIN_1D_THIN` production tilemode.
* p60 (agent-32): host-built display-linear GNM 2D sample (`tools/ps4/gnm_2d_sample/`,
  asset lock hashes for BC7 `base_button_normal_`, BC3 `help_icon`, R8 grain);
  p62 reuses those hashes and provides the tiled production plan for the same
  assets.
* p57/p61 (asset/converter): `analysis/bundle/manifest.json` +
  `analysis/textures/texture_fragment.json` are the ingress inputs; p62's
  validator cross-checks them and the real release packs, so any future
  converter format/codec change is caught by golden/unsupported-path checks.
