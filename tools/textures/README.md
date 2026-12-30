# Texture extraction pipeline (task e01)

Reproducible, clean-room pipeline that extracts every cooked texture from the original
Windows UE5 IoStore containers of Drunken Goddess Reflux into standard PNG files under
`C:\dgps4-cache\analysis\textures` (never committed) and produces the committed
`analysis/textures/texture_inventory.json`.

No iOS-port artifacts and no game binaries/media are stored in git. The extractor source,
this wrapper and the JSON inventory are the only committed outputs.

## Quick start

Run from the repository root on a Windows agent with the original cache present
(`python bin\ps4-fetch.py ensure`):

```powershell
# Full extraction (cleans the output directory, regenerates inventory, syncs repo inventory, verifies)
python tools\textures\extract_textures.py

# Verify an existing inventory + PNG output (hashes, sizes, PNG IHDR/IEND, summary counts)
python tools\textures\extract_textures.py --verify-only

# Smoke test into a separate directory (partial run; does not touch repo inventory)
python tools\textures\extract_textures.py --limit 8 --out C:\Users\RDP\AppData\Local\Temp\tex-smoke

# Only ensure the Oodle DLL is downloaded/verified and the C# extractor builds
python tools\textures\extract_textures.py --ensure-deps
```

Defaults:

| Path | Default |
| --- | --- |
| Paks directory | `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks` |
| Shipping exe | `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` |
| Oodle DLL | `C:\dgps4-cache\tools\oodle\oodle-data-shared.dll` |
| usmap cache | `C:\dgps4-cache\tools\usmap\game.usmap` |
| PNG output | `C:\dgps4-cache\analysis\textures` |
| Committed inventory | `repo\analysis\textures\texture_inventory.json` |

## How it works

1. **Dependencies.** The wrapper requires the .NET 10 SDK and Python 3.10+ (stdlib only).
   `oodle-data-shared.dll` is downloaded on demand from the public OodleUE release
   `2026-06-04-1357` (`clang-cl-x64-release.zip`); both the zip and the extracted DLL are
   verified by SHA-256 before use. The DLL stays in `C:\dgps4-cache\tools\oodle`.
2. **Type mappings.** Cooked packages use unversioned properties, so CUE4Parse needs a
   `.usmap`. When `C:\dgps4-cache\tools\usmap\game.usmap` is missing, `TextureExtractor`
   generates it from the shipping executable with CUE4Parse's `UsmapGenerator`
   (`--refresh-usmap` forces regeneration). Evidence in the shipping executable gives
   engine build `++UE5+Release-5.8-CL-58900205`; the extractor uses `EGame.GAME_UE5_8`.
3. **Mount.** `TextureExtractor` (C# / `net10.0`, NuGet `CUE4Parse` and
   `CUE4Parse-Conversion` pinned to `1.2.2.202612`) initializes Oodle, mounts all IoStore
   containers in the Paks directory (`DefaultFileProvider.Initialize()` + `Mount()`), and
   loads `PUKEY_GODDESS_SHOT_TRICK/AssetRegistry.bin` only to annotate coverage.
4. **Discovery.** Every `.uasset` virtual file is scanned and every export whose runtime
   type derives from `UTexture` is selected. Filename prefixes are *not* used: the 1,475
   `T_*` packages under `Bacchus/` contain 864 `UTexture2D`, 519 `UPaperSprite`,
   415 `UBodySetup`, 85 `UFileMediaSource`, 6 `USoundWave` and 1 `UMaterial` exports,
   while texture exports also live inside `UFont` packages.
5. **Decode.** For each texture export the extractor decodes via CUE4Parse-Conversion:
   * `UTexture2D` / `UCurveLinearColorAtlas` / `UMediaTexture` / virtual textures
     (`VTData`): first valid mip (for virtual textures, the largest decodable VT level).
   * `UTexture2DArray`: all layers, each written as its own PNG
     (`<asset>/layer_000.png`, zero-padded to at least 3 digits, more for >999 layers).
   * `UTextureCube` and `UVolumeTexture`: CUE4Parse's vertical slice stack in one PNG
     (width × height × slices, e.g. 128×128×6 → 128×768).
   * All PNGs use CUE4Parse's PNG encoder at compression level 6 with
     `exportHdrTexturesAsHdr=false` (8-bit RGBA/Gray PNG output), written with Skia.
6. **Inventory.** A deterministic JSON inventory (no timestamps, sorted keys/assets) is
   written inside the output directory and copied to `repo/analysis/textures/`.
7. **Verification.** After extraction the wrapper re-reads the inventory and checks every
   PNG: file exists, byte size and SHA-256 match, PNG signature + IHDR dimensions match,
   IEND chunk is present, summary counters/histograms match, and no extra/missing PNGs
   exist on disk for full runs.

## Inventory format (`schema: dgps4.textures.inventory.v1`)

Top-level keys: `schema`, `generator`, `engine`, `source`, `output_root`, `summary`,
`textures`.

Each `textures[]` entry:

* `asset_path` — Unreal asset path (`/Game/...`, `/Engine/...`, or plugin mount like
  `/AudioWidgets/...`).
* `package_path` — virtual path inside the mounted containers.
* `export_name`, `export_class`, `asset_class` — export/subobject name, C# export type
  (`UTexture2D`, ...) and Unreal class (`Texture2D`, `Texture2DArray`, ...).
* `in_asset_registry` — whether `AssetRegistry.bin` registers the package as a texture
  class. Five font-page `UTexture2D` subobjects inside `UFont` packages are `false`; their
  `note` explains the package class.
* `status` — `extracted`, `skipped` (no cooked pixel payload) or `failed` (with `error`).
* `width`, `height`, `slices` — logical mip-0 dimensions and slice/layer count.
* `output_width`, `output_height` — dimensions of the primary PNG (differs from `width` ×
  `height` only for stacked cube/volume PNGs).
* `container_format` — cooked GPU pixel format (`PF_BC7`, `PF_DXT5`, `PF_BC5`, ...);
  `decoded_pixel_format` is the format produced by the decoder before PNG encoding.
* `mip_count`, `virtual_texture`.
* `converted_filename` — primary PNG path relative to the output root.
* `converted_bytes`, `sha256` — size/hash of the primary PNG.
* `converted_files[]` — every PNG produced for the asset as
  `{ filename, width, height, bytes, sha256 }` (always at least one entry when extracted;
  for arrays this lists every layer).
* `size_category` — based on `max(width, height)` of the source mip 0:
  `small` ≤ 256, `medium` 257–1024, `large` 1025–2048, `xlarge` > 2048.
* `note` / `error` — optional annotations.

Naming: virtual paths under `PUKEY_GODDESS_SHOT_TRICK/Content/` are stripped, so
`PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Art/.../T_Foo.uasset` becomes
`Bacchus/Art/.../T_Foo.png`. Engine/plugin packages keep their virtual path prefix
(`Engine/Content/...`, `Engine/Plugins/...`).

## Result of the reference full run (2026-12-29)

* 4,179 `.uasset` packages scanned (3.6 s discovery within the 134 s full decode).
* 1,138 texture exports discovered: 1,128 extracted, 10 skipped, 0 failed.
* 4,264 PNG files, 379,519,616 bytes total, all verified by `--verify-only`.
* Skips (10): 8 `MediaTexture` assets (7 game video placeholders + `/CommonUI/DefaultMediaTexture`,
  no cooked platform data; actual video files are a separate task e04),
  `/Game/Bacchus/Art/Character/Player/Media/T2DArray_Empty` (0 mips), and
  `/GeometryMask/GeometryMask/GeometryMaskDefaultRenderTarget` (`UTextureRenderTarget`,
  runtime render target, 0 mips).
* Container formats (extracted): `PF_BC7` 510, `PF_DXT5` 303, `PF_DXT1` 157, `PF_BC5` 78,
  `PF_B8G8R8A8` 55, `PF_G8` 12, `PF_FloatRGBA` 10, `PF_R16F` 2, `PF_BC6H` 1.
* Size categories: small 216, medium 525, large 375, xlarge 12.
* Root distribution: Game 1,045 (1,037 extracted + 7 `MediaTexture` + 1 empty array skipped),
  Engine 89 (all extracted), AudioWidgets 1, Paper2D 1 (extracted), CommonUI 1 and
  GeometryMask 1 (skipped). Game assets alone produced 1,103 PNGs / 371,552,366 bytes;
  the remaining 3,161 PNGs / 7,967,250 bytes are Engine and plugin assets (including the
  1,024 + 2,048 layer substrate glint arrays).
* Special classes: 12 `Texture2DArray` (11 extracted, 3,147 layer PNGs incl. Engine
  substrate LUT arrays of 1,024 / 2,048 layers), 6 `VolumeTexture`, 2 `TextureCube`,
  2 `CurveLinearColorAtlas`, 6 virtual textures (`*_VT` with `VTData`).
* Two consecutive full runs produced byte-identical PNGs for all 4,264 files (identical
  SHA-256 map).

## Known limits and notes

* Only the first valid mip is decoded (mip 0 normally; VT levels use CUE4Parse's selected
  level). Other mips are not exported.
* HDR float textures (`PF_FloatRGBA`, `PF_R16F`, `PF_BC6H`) are converted by
  CUE4Parse-Conversion to 8-bit PNG with clamp semantics (`exportHdrTexturesAsHdr=false`);
  the PNGs are suitable for viewing/UI/reference, not for exact linear float data. The
  decoded pixel format is recorded in `decoded_pixel_format`.
* Cube and volume textures are stored as vertical slice strips (standard CUE4Parse
  convention), not as six separate face files or DDS cubemaps.
* `UTextureRenderTarget` and `UMediaTexture` assets have no cooked payload and are recorded
  as `skipped` rather than guessed.
* Build warning `MSB3246` from the CUE4Parse NuGet package (native `CUE4Parse-Natives.dll`
  coupled with managed assemblies) is benign; the tool runs correctly. NuGet audit warnings
  `NU1902`/`NU1903` for transitive ImageSharp dependencies are suppressed in the csproj
  because the tool runs offline on trusted local game files.
* The Oodle DLL is third-party tooling fetched at runtime; it is not redistributed in git.
