# Texture conversion pipeline (task x01)

This document specifies the clean-room pipeline that turns the e01 extracted
PNG texture cache into runtime texture payloads and the committed metadata
fragment `analysis/textures/texture_fragment.json`. The converter is
`tools/assets/convert_textures.py` (Python orchestrator) plus
`tools/assets/native/texture_codec.cpp` (deterministic C++17 block encoder
compiled on demand into the temp cache).

* Payloads are binary runtime data and stay in the cache
  (`C:\dgps4-cache\analysis\textures\runtime\**\*.bin`); they are never
  committed.
* Only metadata is committed: `analysis/textures/texture_fragment.json`
  (`dg.asset-fragment/1`, 1,101 entries), `analysis/textures/texture_semantics.json`
  (sRGB/compression sidecar derived from the e09 render probe) and the tool
  sources/docs/tests.
* Fragment/schema contract: [`docs/formats/asset_fragment.md`](../formats/asset_fragment.md)
  and [`docs/ps4/asset_manifest.schema.json`](../ps4/asset_manifest.schema.json).

## 1. Inputs

| Input | Location | Notes |
| --- | --- | --- |
| e01 inventory | `analysis/textures/texture_inventory.json` (committed, SHA-256 `27992b2a5d431bdc9f5511fd816b89619a650406902139d2a0b7ec300874047b`) | 1,138 texture records (`dgps4.textures.inventory.v1`), with per-file PNG name/size/SHA-256/dimensions. |
| e01 PNG cache | `C:\dgps4-cache\analysis\textures\**\*.png` | 4,264 PNGs / 379,519,616 B extracted from the original UE 5.8 IoStore containers; never committed. |
| sRGB/compression sidecar | `analysis/textures/texture_semantics.json` (committed, SHA-256 `33cfd61b0b39d3a6965b7167f90d0ad979ceb14b3011fd3b9ede6a7cb65fcf88`) | 1,035 `/Game/` Texture2D/Texture2DArray entries from the e09 CUE4Parse probe dump. |
| Native helper source | `tools/assets/native/texture_codec.cpp` + `tools/assets/native/third_party/` | Vendored MIT/public-domain decoders/encoders (`stb_image` 2.34, `stb_dxt` 1.13, `bc7enc` 2020-03-31, `bcdec` 0.985); see `tools/assets/native/third_party/README.md`. |

The raw e09 render-probe dump (~31 MB JSONL) is not committed. The sidecar is
regenerated from it with `tools/assets/derive_texture_semantics.py` (reproduce
the dump with `pwsh tools/rendering/run_dump.ps1 -ProbeDll <ProbeE09.dll>` as
documented in `reports/tasks/e09.md`):

```powershell
python tools\assets\derive_texture_semantics.py `
  --render-dump C:\dgps4-cache\tools\render_pipeline\render_dump_all.jsonl `
  --out analysis\textures\texture_semantics.json
```

Each sidecar entry records `srgb` (explicit `SRGB` property, else default
`true` per e09 R-15 / UTexture semantics), `srgb_explicit`, `compression`,
`lod_group`, `never_stream`, `virtual_texture`, `pixel_format`, `mip_count`
and `class`. During conversion the sidecar's `class`, `pixel_format` and
`mip_count` are cross-checked against the inventory record; any mismatch is a
hard error.

## 2. Selection and exclusions

Scope: every extracted `/Game/` `Texture2D` / `Texture2DArray` record with a
supported cooked format. From 1,138 inventory records, **1,035 assets** are
selected and **103 records are excluded**:

| Exclusion bucket | Count | Reason / items |
| --- | ---: | --- |
| `excluded_engine` | 89 | `/Engine/...` textures are engine defaults/dev content, not game runtime textures. |
| `excluded_non_game_plugin` | 2 | `/AudioWidgets/Resources/ScrubHandleDown_Clamped`, `/Paper2D/PlaceholderTextures/DummySpriteTexture` — plugin editor widgets/defaults outside `/Game/`. |
| `excluded_curve_linear_color_atlas` | 2 | `/Game/_Fab/AnimeAuraVFX/Curves/CA_Default`, `/Game/_Fab/AnimeAuraVFX/Curves/HardEdge/CA_HardBlue` — `CurveLinearColorAtlas`, `PF_FloatRGBA` (high-precision curve LUT data, not an 8-bit texture; needs its own float/curve path if used). |
| `skipped_media_texture` | 8 | Inventory records already skipped by e01 (no cooked pixels): `/CommonUI/DefaultMediaTexture`, `/Game/Bacchus/Art/UI/Boot/MT_Boot_Fam`, `/Game/Bacchus/Art/UI/Comic/MT_Comic_Movie`, `/Game/Bacchus/Art/UI/MainGame/RunSkill/MP_MainGame_Runskill_Video`, `/Game/Bacchus/Gameplay/Character/Fam/MT_MainGame_Fam_00`, `/Game/Bacchus/Gameplay/Character/Fam/MT_MainGame_Fam_01`, `/Game/Bacchus/Movie/Event/MT_EventScript`, `/Game/Bacchus/Movie/Logo/MP_Logo_Video` — media/video playback textures, not sampled textures. |
| `skipped_empty_texture_array` | 1 | `/Game/Bacchus/Art/Character/Player/Media/T2DArray_Empty` — zero-slice placeholder array. |
| `skipped_render_target` | 1 | `/GeometryMask/GeometryMask/GeometryMaskDefaultRenderTarget` — `TextureRenderTarget2DArray` engine render target, not sampled content. |
| **Total** | **103** | 1,138 − 103 = 1,035 selected assets. |

There are no `/Game/` Texture2D/Texture2DArray assets with unsupported cooked
formats in the shipped build (the `excluded_unsupported_format` bucket exists
and is unit-tested for future builds, but is 0 here).

`/Game/_Fab/` assets are **retained** (34 supported textures, 34 entries):
the e09 probe dump contains 379 distinct `/Game/_Fab/...` references from
game packages, and even plugin example content is referenced at runtime — for
example `/Game/_Fab/ExampleContent/Effects/Textures/T_WaterNormal` is
referenced by `/Game/Bacchus/Gameplay/MainGame/Other/M_PostProcess_Drunk`.
Excluding `/Game/_Fab/` as "dev content" would break shipped materials.

## 3. Format mapping

| Cooked UE format | Runtime `format` / `meta.pixel_format` | Encoding | Bytes per 4×4 block / pixel | Assets → entries in corpus |
| --- | --- | --- | --- | --- |
| `PF_BC7` | `bc7` | `bc7enc` modes 1/5/6/7, 16 B/block | 16 B/block | 509 entries, 405,956,512 B |
| `PF_DXT5` | `bc3` | `stb_dxt` BC3 high quality, 16 B/block | 16 B/block | 290 entries, 385,184,928 B |
| `PF_DXT1` | `bc1` | `stb_dxt` opaque 4-colour BC1 (3-colour + punch-through only for blocks containing `A < 128`), 8 B/block | 8 B/block | 169 entries, 131,222,752 B |
| `PF_BC5` | `bc5` | two BC4 channel blocks (R,G only copied from the decoded PNG; Z reconstructed in shader) | 16 B/block | 75 entries, 99,726,976 B |
| `PF_B8G8R8A8` | `bgra8` | tightly packed 4 B/pixel, channel order B,G,R,A, top-down | 4 B/pixel | 54 entries, 36,560,540 B |
| `PF_G8` | `r8` | tightly packed 1 B/pixel, R channel only, top-down | 1 B/pixel | 4 entries, 1,180,222 B |

The helper library also supports `rgba8` and `bc4` (unit/integration tested),
but no shipped `/Game/` asset uses them (`PF_B8G8R8A8` maps to `bgra8`, not
`rgba8`). `rgba8` remains available for runtime-generated or future assets.
Payloads are raw GPU-ready texel data (`codec: "none"`, no zlib/dgpack
recompression), with `gpu_direct: true` and `align: 256` so each entry starts
on a 256-byte boundary inside its `.dgpack` for direct GDDR5 upload.

The encoder is lossy for BCn formats (no decoder-side reference pixels are
stored). `selftest` verifies every format against the independent `bcdec`
reference decoder on synthetic blocks: BC1 40.17 dB, BC1 alpha 40.17 dB, BC1
solid 52.90 dB, BC3 35.78 dB, BC4 28.67 dB, BC5 31.14 dB, BC7 51.14 dB, BC7
alpha 51.14 dB. This is a sanity check, not a claim of parity with UE5's
original Oodle/BC7 encoders.

## 4. Arrays, canonical paths, and chunking

### 4.1 Texture arrays

The 8 selected `/Game/` `Texture2DArray` assets (the other extracted arrays are
3 `/Engine/` arrays that are excluded) are flattened to one entry per slice,
74 layer entries total. Every slice entry has the asset's canonical path plus
`/layer_NNN`, where `NNN` is the zero-based index from the e01
`converted_files[]` filename (`layer_000.png` …). Single-slice arrays still get
`/layer_000` (`T2DArray_Player_WaitCheer`), so array membership is uniform;
`Texture2D` assets never get a layer suffix. The original asset path and slice
name are preserved in the fragment entry `note`
(`asset=<ue path>; slice=<layer>; srgb_source=<...>`).

| Asset | Dimensions | Format | Layers |
| --- | --- | --- | ---: |
| `/Game/Bacchus/Art/Character/Player/Media/T2DArray_Choise_No` | 1920×1080 | bc1 | 6 |
| `/Game/Bacchus/Art/Character/Player/Media/T2DArray_Choise_Wait` | 1920×1080 | bc1 | 4 |
| `/Game/Bacchus/Art/Character/Player/Media/T2DArray_Choise_Yes` | 1920×1080 | bc1 | 5 |
| `/Game/Bacchus/Art/Character/Player/Media/T2DArray_Player_Cheer` | 1920×1080 | bc1 | 7 |
| `/Game/Bacchus/Art/Character/Player/Media/T2DArray_Player_Drink` | 1920×1080 | bc1 | 12 |
| `/Game/Bacchus/Art/Character/Player/Media/T2DArray_Player_WaitCheer` | 1920×1080 | bc1 | 1 |
| `/Game/Bacchus/Art/PostProcess/Noise/T2D_ColorNoise` | 1280×720 | bc1 | 15 |
| `/Game/Bacchus/Art/UI/Common/Number/T2DA_Number` | 317×438 | bgra8 | 24 |

### 4.2 Canonical logical paths

Every fragment entry `path` is a canonical lowercase logical path; the payload
file is `<path>.bin` under the runtime output directory (`source`). Rules
(deterministic ASCII, no Unicode normalisation):

1. Prefix mapping from the UE asset path:
   * `/Game/Bacchus/Art/UI/<rest>` → `textures/ui/<rest>` (pack `ui`, preload, priority 32)
   * `/Game/Bacchus/<rest>` → `textures/<rest>` (pack `textures`, ondemand, priority 128)
   * `/Game/_Fab/<rest>` → `textures/fab/<rest>` (pack `textures`)
   * other `/Game/<rest>` → `textures/game/<rest>` (pack `textures`; 0 shipped assets)
2. Per segment: `A–Z` → lowercase; ASCII alnum and `. _ -` kept; each non-ASCII
   code point → `u%04x` (e.g. Hiragana ひも → `u3072u3082`); other ASCII
   punctuation/control → `_`; runs of `_` collapse to one; leading/trailing `.`
   stripped; empty → `t`; a leading non-alnum gets `t_`; Windows reserved DOS
   device names (`con`, `prn`, `aux`, `nul`, `com1..9`, `lpt1..9`, including
   dotted forms like `con.txt`) get `t_`.
3. A segment longer than 64 chars becomes `<prefix>_<sha256(old_segment)[:8]>`
   (prefix trimmed to fit, never empty).
4. If the full path still exceeds 120 chars, the longest segment (leftmost on
   ties) is shortened with an 8-hex hash of the current segment, preserving the
   `textures/...` prefix, until ≤ 120 chars.
5. Logical paths must match `^[a-z0-9][a-z0-9._-]*(/[a-z0-9][a-z0-9._-]*)*$`,
   start with `textures/`, be ≤ 120 chars with segments ≤ 64 chars; duplicate
   paths are a hard error.

Result over the 1,101 entries: unique, max path length 120, max segment
length 54; 12 entries hash-shortened (1 long Fab filename segment and 11 UI
paths of the `bacchus_gui_06_handui_*` family whose original paths exceeded
120 chars); the Hiragana UI asset maps to
`textures/ui/daialogue/bacchus_gui_11_item_layout_psd/bacchus_gui_11_item_layout_u3072u3082_1_psd`.
The full original path is kept verbatim in the entry `note` so runtime/tools
can map UE asset names back for debugging.

## 5. Mip policy, payload layout, pitch

* **UI single mip:** every entry whose logical path starts with `textures/ui/`
  is forced to `mip_count = 1`, even if the cooked asset had mips (in the
  shipped corpus all 95 UI assets are already 1 mip, so 0 were forced).
* **Everything else:** `mip_count = min(cooked source mip_count, full_chain)`
  where `full_chain = max(1, max(width, height)).bit_length()` (e.g. 8×8 → 4,
  452×800 → 10, 2220×4312 → 13). The shipped corpus has 0 clamped entries.
* **Dimensions per level:** `max(1, w >> level)` × `max(1, h >> level)`.
* **Layout:** one `.bin` per entry, mip 0 first, then mip 1 … mip_count−1,
  each level tightly packed with no per-level padding (the whole entry is
  256-byte aligned by the manifest packer). BC levels are
  `ceil(w/4) × ceil(h/4) × block_bytes`; uncompressed levels are
  `w × h × bytes_per_pixel`.
* **Mip generation:** exact-area box filter of the previous level
  (`dst = (sum + count/2) / count` per channel) down to the requested count;
  works for odd sizes and 1-pixel dimensions. It is a simple deterministic
  filter, not a Kaiser/Lanczos resampler.
* **Block edges:** 4×4 blocks that straddle odd dimensions replicate the last
  valid column/row pixel.
* **Pitch:** `meta.pitch_bytes` is present only for uncompressed formats
  (`bgra8`: `width × 4`, `r8`: `width`; tight row pitch at mip 0) and omitted
  for all BCn formats, where pitch is implied by the block layout.

Corpus mip snapshot: 3,857 total mip levels across 1,101 entries; 283 entries
have more than one level (max 12); 818 entries are single-level (all 118 UI
entries plus 700 single-mip non-UI textures); mip-0-only bytes would be
995,309,812 B, so the mip chain adds 64,522,118 B (6.1%).

## 6. sRGB flag

`meta.srgb` is the exact cooked `SRGB` boolean from the sidecar for all 1,034
matched assets (explicit `false` on 107 assets, explicit `true` or omitted
default-true on 927). One asset — the Hiragana UI texture
(`/Game/Bacchus/Art/UI/Daialogue/Bacchus_GUI_11_Item_layout_psd/Bacchus_GUI_11_Item_layout_ひも__1__psd`)
— is present in the e01 inventory but missing from the e09 probe dump copy
(the package key is not representable in the dump); it falls back to `srgb =
true`, recorded as `srgb_source=fallback_default_true` in the entry `note`
(all others use `srgb_source=semantics`). The fallback is safe for UI (sRGB
authoring is the UTexture default).

By runtime format, `srgb=false` entries are: bc5 75 (normal maps), bc1 17
(ORM/occlusion/mask/noise data textures), bgra8 9 (post-process LevelLook
LUT/blob tables plus `T_FireNoise`), r8 4 (LevelLook grain/screen and Stylized
gradient strips), bc7 2 (LevelLook smoke textures
`T_LevelLook_Smoke_L2`/`L3`); 994 entries are sRGB true.
`srgb` is stored as metadata for the runtime sampler/shader; texel bytes are
not gamma-converted. For BC7, `srgb=false` switches `bc7enc` to linear
perceptual weights, so the encoded block decisions follow the intended colour
space.

## 7. Residency, priority, alignment, packs

| Entry group | Entries | Bytes | `residency` | `priority` | Builder pack |
| --- | ---: | ---: | --- | ---: | --- |
| `textures/ui/...` (95 UI assets, incl. 24 `T2DA_Number` layers) | 118 | 71,345,472 (68.04 MiB) | `preload` | 32 | `ui` (kind `ui`) |
| All other textures (940 assets, incl. 8-level arrays flattened) | 983 | 988,486,458 (942.69 MiB) | `ondemand` | 128 | `textures` (kind `texture`) |
| **Total** | **1,101** | **1,059,831,930 (1,010.73 MiB)** | | | |

All entries use `type: "texture"`, `align: 256`, `gpu_direct: true`,
`codec: "none"`. `build_manifest.py` classifies `textures/ui/...` entries into
the `ui` pack and everything else into the `textures` pack; both are far below
the 1.5 GiB (1,610,612,736 B) single-pack split threshold.

Corpus by runtime format:

| Format | Entries | Raw bytes |
| --- | ---: | ---: |
| `bc7` | 509 | 405,956,512 |
| `bc3` | 290 | 385,184,928 |
| `bc1` | 169 | 131,222,752 |
| `bc5` | 75 | 99,726,976 |
| `bgra8` | 54 | 36,560,540 |
| `r8` | 4 | 1,180,222 |
| **Total** | **1,101** | **1,059,831,930** |

UI formats: bc7 56, bgra8 38, bc3 24. `_Fab` (34 entries): bc1 14, bgra8 7,
bc5 7, bc3 4, r8 2.

### Budgets

* UI target 128 MiB / cap 192 MiB: 68.04 MiB → **within target**.
* Runtime texture pool target 768 MiB / cap 1,024 MiB: 1,010.73 MiB →
  **exceeds the 768 MiB soft target by 242.73 MiB but is within the 1,024 MiB
  cap** (18.7 MiB / 1.8% headroom). Residency/priority streaming must keep the
  simultaneous resident set at or below the pool target; all non-UI textures
  are `ondemand`, and only the 68 MiB UI pack is `preload`.
* Per-entry raw cap 1 GiB: max entry 9,572,640 B
  (`textures/art/character/fam/texture/t_fam_stand/t_fam_stand1_i_typea`,
  2220×4312 bc7, single mip; its sibling `t_fam_stand2_i_typea` is identical in
  size).
* Whole-project converted-asset budget 2.5 GiB (2,684,354,560 B): textures
  alone use 1,059,831,930 B (39.5%); other converters' fragments are merged
  separately by `build_manifest.py`.
* Pack sizes observed in the validation build: `ui.dgpack` 71,370,880 B (118
  entries, 12,806 B entry padding), `textures.dgpack` 988,695,040 B (983
  entries, 84,332 B entry padding); total pack bytes 1,060,065,920 B = payload
  1,059,831,930 B + 97,138 B 256-byte entry padding + 136,852 B dgpack
  container/index overhead.

### Oversize assets (> 2048 max dimension)

10 selected assets are larger than 2048 px on their long edge; they are kept at
their cooked resolution (no downscale was requested and BCn dimensions are
preserved as authored):

| Asset | Width×Height | Runtime format |
| --- | --- | --- |
| `/Game/Bacchus/Art/Character/Fam/Texture/T_FAM_PUKE_A_02/BACK/2K/T_FAM_PUKE_A_02_BACK_0009_2K` | 2560×1440 | bc3 |
| `/Game/Bacchus/Art/Character/Fam/Texture/T_FAM_STAND/T_FAM_STAND1_I_TYPEA` | 2220×4312 | bc7 |
| `/Game/Bacchus/Art/Character/Fam/Texture/T_FAM_STAND/T_FAM_STAND2_I_TYPEA` | 2220×4312 | bc7 |
| `/Game/Bacchus/Art/Enviroment/Prop/Texture/T_MAT_BASE` | 2160×792 | bc1 |
| `/Game/Bacchus/Art/Shared/BaseMaterial/FILTER_FAM_Light` | 3840×2160 | bc3 |
| `/Game/Bacchus/Art/Shared/BaseMaterial/FILTER_FAM_Shadow` | 3840×2160 | bc3 |
| `/Game/Bacchus/EventScript/Event/EVENT_000/T_EVENT_000_060_Wave` | 3584×2048 | bc7 |
| `/Game/Bacchus/EventScript/Event/EVENT_END02/T_EVENT_030_025` | 2560×1440 | bc7 |
| `/Game/_Fab/ScreenFX/Essentials/Textures/Frost/T_Frost` | 3840×2160 | bc1 |
| `/Game/Bacchus/Gameplay/MainGame/Other/T_DrunkPostProcessMask` | 3840×2160 | bc1 |

## 8. Fragment format and determinism

The fragment is `analysis/textures/texture_fragment.json`:

```json
{
  "schema": "dg.asset-fragment/1",
  "producer": "x01-convert-textures/1.0",
  "source_root": "C:/dgps4-cache/analysis/textures/runtime",
  "notes": "Task x01 runtime texture fragment: 1101 entries from 1035 /Game ...",
  "entries": [
    {
      "path": "textures/art/postprocess/levellook/textures/t_levellook_blobs_l4",
      "type": "texture",
      "format": "bgra8",
      "source": "textures/art/postprocess/levellook/textures/t_levellook_blobs_l4.bin",
      "residency": "ondemand",
      "priority": 128,
      "align": 256,
      "gpu_direct": true,
      "codec": "none",
      "sha256": "<payload sha256>",
      "raw_size": 518400,
      "meta": {"width": 480, "height": 270, "pixel_format": "bgra8",
               "srgb": false, "mip_count": 1, "pitch_bytes": 1920},
      "note": "asset=/Game/Bacchus/Art/PostProcess/LevelLook/Textures/T_LevelLook_Blobs_L4; srgb_source=semantics"
    }
  ]
}
```

* Entries are sorted by `path`; `notes` is the only top-level free-text field;
  `note` is stripped by `build_manifest.py` when producing the manifest and
  carries the original asset path, optional `slice=<layer>`, and `srgb_source`.
* JSON is written ASCII-only (`ensure_ascii=True`) with 2-space indentation and
  a trailing newline.
* No `generated_utc` field is emitted by default so the committed fragment is
  byte-deterministic. `--generated-utc <ISO-Z>` adds it only when a caller
  explicitly wants a timestamp.
* Encoding is deterministic: each entry is encoded by a fresh helper process
  with fixed flags (`-ffp-contract=off`, `-O2 -DNDEBUG`, static binary), in
  parallel worker threads only for scheduling; output order and bytes do not
  depend on `--jobs`. Two full runs (4 workers each) produced identical
  fragment SHA-256
  `13ce8727008d037faf111c517f1781dfa1c56979171cf0431501fe32c4effb80`
  (843,707 bytes, 1,101 entries).
* Every source PNG is re-hashed and size-checked against the e01 inventory
  before encoding; the helper reports the encoded dimensions, mip count, byte
  count and block count, which must match the planned values exactly. Payloads
  are written to `<target>.tmp` then atomically replaced; payload SHA-256/size
  are computed from the final bytes and recorded in the fragment.
* Native helper source hash (SHA-256 over `texture_codec.cpp` + the five
  third-party files with relative-path framing):
  `37c69bd6454a04c2597732875ea5365f839e829f7d67ae48f73ad481c80040ea`.

## 9. Regeneration and validation

Prerequisites: e01 PNG cache populated (`python tools\textures\extract_textures.py`
or `python tools\textures\extract_textures.py --verify-only`), and a host C/C++
compiler (MinGW-w64 `gcc`/`g++` or `clang`; override with `CC`/`CXX`). No
Python packages beyond the standard library are required.

```powershell
# 1. Optional: derive sRGB sidecar from an e09 render-probe dump
python tools\assets\derive_texture_semantics.py `
  --render-dump C:\dgps4-cache\tools\render_pipeline\render_dump_all.jsonl `
  --out analysis\textures\texture_semantics.json

# 2. Plan/validate without compiling or writing (fast)
python tools\assets\convert_textures.py --dry-run --json

# 3. Full conversion (payloads -> cache, fragment -> repo metadata)
python tools\assets\convert_textures.py --jobs 4 --progress
# ~75 s on the 60-agent host, 1,101 entries / 1,010.73 MiB, 1,101 payload files

# 4. Build + self-verify a manifest from the fragment with real payloads
$v = "$env:TEMP\x01_validate\assets"
Remove-Item -Recurse -Force "$env:TEMP\x01_validate" -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force $v | Out-Null
python tools\assets\build_manifest.py `
  --fragment analysis\textures\texture_fragment.json `
  --source-root C:\dgps4-cache\analysis\textures\runtime `
  --out "$v\manifest.json" --build-id x01-check --verify --json
python tools\ps4\validate_asset_manifest.py "$v\manifest.json" --root $v --verify-payloads

# 5. Unit/integration tests (synthetic PNGs; compiles the helper into a temp cache)
python tests\assets\test_convert_textures.py -v
```

Converter options: `--inventory`, `--semantics`, `--source-root`, `--out-dir`,
`--fragment`, `--jobs N` (0 = auto, up to min(CPU, 8)), `--build-dir`,
`--generated-utc`, `--dry-run`, `--progress`, `--json`, `--quiet`. Failures
print `ERROR: ...` to stderr and exit 1; no fragment is written on failure.

Expected manifest result (verified 2026-12-29 with build id `x01-check`,
`generated_utc` `2026-12-29T00:00:00Z`): 1,101 entries, 0 duplicates/loose
entries, two packs (`ui` 118 entries / 71,370,880 B, `textures` 983 entries /
988,695,040 B), manifest 494,330 B, total pack bytes 1,060,065,920 B;
`validate_asset_manifest.py --verify-payloads` reports OK with all payload
hashes verified.

## 10. Limitations and handoff items

* **No PS4 hardware test:** the pipeline was verified on the Windows host only
  (payload bytes, hashes, manifest/pack validation). PS4 GNM texture upload,
  tiling/swizzle, GPU format support for BC7/BC5/BC1/BC3/BGRA8/R8 and real
  memory behaviour must be validated on PS4 hardware by the runtime/GPU tasks.
* **No runtime uploader/consumer yet:** the fragment and packs are produced;
  wiring the manifest entries into the PS4 renderer (sampler creation, sRGB
  view selection, streaming/preload scheduling, texture cache eviction) is
  follow-up work. BC5 normal maps need the shader to reconstruct Z from X,Y
  (`z = sqrt(max(0, 1 - x² - y²))`); the stored payload has only R,G.
* **Pool soft target exceeded:** 1,010.73 MiB raw versus a 768 MiB target
  (within the 1,024 MiB cap). Downscaling oversized textures, stronger BC7
  usage, or streaming/eviction tuning would be needed if the runtime cannot
  stay under the soft target; no downscale is done silently here.
* **Oversize source dimensions:** two BC7 textures are 2220×4312 (7.6 Mpx,
  9.57 MB each), plus eight other >2048-px assets. If the PS4 GPU API limit is
  below 4096/4312, those assets need an explicit downscale/tile policy in a
  follow-up; the converter preserves cooked dimensions.
* **Lossy BCn quality:** BCn payloads are re-encoded from e01 PNGs with
  `stb_dxt` / `bc7enc`; they are visually valid but not bit-identical to the
  original UE5 Oodle-compressed blocks (which were not extracted). Box-filtered
  mips may differ from UE5's build-time mip filter.
* **Sidecar coverage:** the committed sidecar covers 1,034 of 1,035 selected
  assets; the Hiragana UI asset falls back to `srgb=true`. Re-deriving from a
  complete probe dump with the package key fixed will remove the fallback.
* **Excluded float curve atlases:** `CA_Default` / `CA_HardBlue` (`PF_FloatRGBA`,
  `CurveLinearColorAtlas`) are not converted; if runtime effects sample them,
  a separate float/half-float path is needed.
* **No premultiplied-alpha or channel repacking:** PNG alpha is encoded as
  stored (BC3 alpha / BC7 alpha / bgra8 A); BC1 punch-through is used only for
  blocks with `A < 128` (0 blocks in the shipped corpus were punch-through).
* **RGBA8 path unused by shipped data:** helper supports `rgba8`/`bc4` and tests
  cover them, but no shipped `/Game/` asset maps to them.
