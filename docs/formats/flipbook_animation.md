# Flipbook animation format (`dg.anim-flipbook/1`, task x09)

Runtime animation atlases converted from the e05 Paper2D flipbook WebPs
(74 `PaperFlipbook` assets, 1,762 playback frames, 624 unique frames). The
converter is `tools/assets/convert_flipbooks.py`.

- Committed metadata:
  - `analysis/flipbooks/flipbook_manifest.json` (`dgps4.flipbook_manifest.v1`,
    449,221 bytes) — compact catalog containing every descriptor.
  - `analysis/flipbooks/flipbook_fragment.json` (`dg.asset-fragment/1`,
    98,510 bytes) — fragment consumed by `tools/assets/build_manifest.py`.
- Cache payloads (never committed):
  `C:\dgps4-cache\analysis\flipbooks\payload\...` — 152 files (77 RGBA8 atlas
  pages + 75 JSON data files), fragment `source` paths are relative to
  `C:\dgps4-cache\analysis\flipbooks`.

## Asset paths and fragment entries

Each flipbook gets a lowercase slug (asset name lowercased, validated against
the manifest `relpath` grammar). `group` is `ui` for the 13 Ghost menu clips
(`/Art/Character/Ghost/Animation_Menu/`) and `fam` for the 61 gameplay/Fam
clips (Fam character, Fam trick, EVENT_010, Ghost, effects, coinflip, glass,
rabbit). Paths are canonical lowercase relative `/app0/assets` paths:

| Path | Entry | Contents |
| --- | --- | --- |
| `textures/ui/anim/<slug>/p<N>` | `texture`, format `rgba8` | RGBA8 atlas page for `group=ui` clips |
| `textures/anim/<slug>/p<N>` | `texture`, format `rgba8` | RGBA8 atlas page for `group=fam` clips |
| `data/anim/<slug>` | `data`, format `json` | `dg.anim-flipbook/1` descriptor (one per flipbook), `deps` = its atlas page paths |
| `data/anim/index` | `data`, format `json` | `dg.anim-flipbook-index/1` catalog of all 74 flipbooks (residency `preload`) |

Texture entries carry only the strict `textureMeta` fields from
`docs/ps4/asset_manifest.schema.json`:

```json
{"width": W, "height": H, "pixel_format": "rgba8", "srgb": true,
 "mip_count": 1, "pitch_bytes": W*4}
```

They use `residency: "ondemand"`, `codec: "zlib"` (all 77 pages compress by
>=10 %; the packer stores them zlib-compressed), `gpu_direct: true`,
`align: 256`, and `priority` 64 (UI) / 128 (Fam character, trick, Event_010) /
160 (other Fam gameplay). Data entries use `dataset: "anim_flipbooks"` (or
`"anim_flipbook_index"` for the index), `encoding: "utf-8"`, `schema` as above.
Frame rectangles, fps, loop and keyframe maps live in the descriptor JSON, not
in `textureMeta` (the schema forbids extra texture metadata fields).

## Descriptor schema — `dg.anim-flipbook/1`

| Field | Meaning |
| --- | --- |
| `id` | Lowercase slug, identical to the asset path leaf |
| `asset_path`, `asset_name` | Original Unreal package path / asset name |
| `group`, `category` | `ui`/`ghost_menu` or `fam` + `fam_character`, `fam_trick`, `fam_event_010`, `ghost`, `effect_fire`, `effect_trick`, `prop_coinflip`, `prop_glass`, `rabbit` |
| `canvas` | Original animated WebP canvas (`width`, `height`); e.g. 1920x1080, 1116x1116, 2560x1440 |
| `content_rect` | Union alpha bounding box of all unique frames in canvas pixels: `{x,y,width,height}`. Every atlas cell is now exactly this size |
| `pixel_format`, `srgb` | Always `rgba8`, `true` |
| `fps` | Exact rational `{num, den}` (12, 15, 24, 40, 60 fps in this data set) |
| `frame_count` | Playback keyframes (= original PaperFlipbook `frames`) |
| `duration_ms`, `duration_seconds` | `round_half_up(frame_count*1000*den/num)` and exact fraction |
| `loop`, `loop_source` | Runtime loop flag. `fam_animation_data_asset` for the 20 flipbooks bound to a `flipbookPair` animation data asset (value copied from its `looping`); `default_policy` otherwise (heuristic: true if name contains `LOOP`, or UI/ghost menu, or `category=ghost`; false otherwise) |
| `default_material` | e05 inventory `defaultMaterial` (or `null`) |
| `render_hints` | `{overlay, depth_test, alpha_test}` derived from the material: `BaseM_SpriteMaterial_DisableDepthTest` -> overlay/no depth test; `MI_SpriteMaterialMask` -> depth test + alpha test; default -> depth test only |
| `fam_bindings` | `[{asset_name, asset_path, side: front\|back, looping, keep_loaded}]` from `famAnimationDataAssets` (`flipbookPair`); empty for unbound clips |
| `source` | WebP provenance: `webp_file`, `webp_sha256`, `webp_bytes`, `container` (`webp-vp8x-anim` or `webp-vp8l-still`/`webp-vp8-still`), `frame_durations_ms` (ANMF durations, `[]` for stills), `duration_source` (`webp-anmf` or `fps-derived`), `duration_ms` |
| `atlas` | `pixel_format: "rgba8"`, `cell_width`, `cell_height`, `page_count`, `pages[]` (each: `page`, `path`, `width`, `height`, `columns`, `rows`, `slots`, `bytes`, `sha256`, `codec`) |
| `frames` | Unique frame slots `{slot, sprite, page, rect: {x,y,width,height}, pixel_sha256, canvas_sha256}`. `sprite` is the source PaperSprite name; `pixel_sha256` is the SHA-256 of the cropped cell RGBA8 bytes; `canvas_sha256` is the SHA-256 of the canonical full-canvas RGBA8 frame (zero RGB where alpha=0) |
| `keyframes` | Playback order `[{slot, pixel_sha256}]`; `len(keyframes) == frame_count`; `pixel_sha256` equals the canonical full-canvas hash |

`dg.anim-flipbook-index/1` is `{schema, animations: [...]}` where each entry
has `id`, `asset_name`, `asset_path`, `group`, `category`, `data_path`,
`atlas_paths[]`, `canvas`, `content_rect`, `fps`, `frame_count`,
`unique_frames`, `duration_ms`, `loop`, `loop_source`, `default_material` and a
compact `fam_bindings` (`asset_name`, `side`, `looping`).

## Atlas payloads and frame reconstruction

Atlas page payloads are raw RGBA8, row-major, tightly packed
(`width*height*4` bytes, `pitch_bytes = width*4`), no mipmaps, sRGB. Every cell
is `content_rect.width x content_rect.height`. Unique frames are placed
row-major into a uniform `columns x rows` grid per page; pages are only split
when a grid would exceed 8192 px per dimension or 4096x4096 = 16,777,216
pixels (2 of 74 clips need multiple pages: `pf_fam_win_a_typea_back` 2 pages,
`pf_trickeffect_confuse_a` 3 pages). Unused cells at the end of a page stay
zero (the `rows` value is the used row count).

Conversion canonicalises every decoded frame by zeroing RGB wherever alpha is
0 (lossy WebP leaves arbitrary RGB under transparency), computes the union
alpha bbox over unique frames as `content_rect`, crops each unique frame to
that rect, de-duplicates by canonical full-canvas SHA-256, and proves the crop
re-pads byte-for-byte to the canonical source frame. `--verify` repeats that
from the original WebPs, checking SHA-256 of page payloads, cell slices and
re-padded frames, plus frame counts and WebP ANMF durations against fps.

To render playback frame `i` on a canvas of size `canvas.width x
canvas.height`:

1. `slot = keyframes[i].slot`; `frame = frames[slot]` (unique slots are ordered
   by first appearance and `rect` is the cell inside `pages[frame.page]`).
2. Copy the `content_rect.width x content_rect.height` cell at `frame.rect`
   (page coordinates, origin top-left) into a canvas at
   `(content_rect.x, content_rect.y)`. Everything outside `content_rect` is
   transparent black. For a GPU/software sprite blit you can instead draw the
   cell directly at canvas position `(content_rect.x, content_rect.y)` scaled to
   the actor plane - no full-canvas allocation is needed.
3. Pixels are straight-alpha RGBA8. Do not premultiply in the asset; the
   renderer applies its blend mode.

### Timing and looping

Per-frame timing uses the same cumulative half-up rounding as the e05 WebP
ANMF durations: `t(i) = round_half_up(i * 1000 * fps.den / fps.num)`,
`duration_ms = t(frame_count)`. Animated clips store the exact per-frame
integer ms in `source.frame_durations_ms` (`webp-anmf`); still single-frame
VP8L clips (4 Event_010 entries) have `frame_durations_ms: []` and
`duration_ms` derived from fps (e.g. 42 ms at 24 fps). Frame `i` is shown for
global clip time in `[t(i), t(i+1))`. When `loop` is false, hold the last
frame after `t(frame_count)`; when true, wrap `clip_time` modulo `duration_ms`.

`loop` is a runtime default, not a recovered PaperFlipbook property: only the
20 flipbooks referenced by the 10 `BCS_FamAnimationDataAsset` flipbookPair
records have an authored `looping` value (`loop_source:
"fam_animation_data_asset"`). The other 54 use the documented `default_policy`
and gameplay state machines may override it.

## Consumer contract (g04 gameplay runtime / r19 renderer)

- **g04 (timeline / sequence runtime):** read `data/anim/index` once (preload)
  to map asset paths/names and Fam DA bindings to `id`, `data_path`,
  `atlas_paths` and frame/loop metadata. Load `data/anim/<slug>` on demand for
  playback. Drive a fixed-step clip clock, map clip time to a keyframe via the
  rational fps / `frame_durations_ms`, honour `loop` (or an explicit per-state
  override such as a one-shot Event_010 or trick cut-in) and `fam_bindings`
  (`side: front|back`, `looping`, `keep_loaded`) when binding to
  `BP_BT0000`'s front/back flipbook components. `asset_path` /
  `asset_name` match `analysis/gameplay/fam_animations.json` and the e05
  inventory, so the 10 flipbook-backed DAs in b11 resolve directly.
- **r19 (renderer / software sprite layer):** treat `textures/{anim,ui/anim}/<slug>/p<N>`
  as ordinary `texture` entries from the validated `dg.asset-manifest/1`.
  Inflate the `zlib` payload if the loader hands back stored bytes (or rely on
  the dgpack loader's decompression), upload/use raw RGBA8 (`width*height*4`,
  no mips, sRGB), and blit `frames[slot].rect` using the descriptor's
  `content_rect` offset and `render_hints`. Front/back Fam components follow
  b11: front `BaseM_SpriteMaterial_DisableDepthTest` (overlay, no depth test)
  and back `MI_SpriteMaterialMask` (alpha-tested; depth test) — also available
  per descriptor as `default_material` + `render_hints`. A CPU renderer can
  sample cells directly from the inflated page buffer with stride
  `pitch_bytes`; no GPU texture compression is required.

## Reproduce and verify

```powershell
# Prerequisite: Pillow with WebP (python -m pip install pillow)
python tools\assets\convert_flipbooks.py
python tools\assets\convert_flipbooks.py --verify
python tools\assets\build_manifest.py `
  --fragment analysis\flipbooks\flipbook_fragment.json `
  --source-root C:\dgps4-cache\analysis\flipbooks `
  --out C:\Users\RDP\AppData\Local\Temp\x09_manifest\manifest.json `
  --assets-root C:\Users\RDP\AppData\Local\Temp\x09_manifest --verify
python tests\assets\test_convert_flipbooks.py -v
```

Confirmed results on the e05 cache (74 flipbooks): 1,762 playback frames ->
624 unique frames, 77 atlas pages, 1,495,966,620 raw atlas bytes
(1,472,876,828 Fam + 23,089,792 UI), source WebPs 138,630,354 bytes. The
validated fragment builds 3 packs / 152 entries totalling 78,493,932 bytes
(data 131,309; ui 2,232,884; textures 76,129,739). Conversion is deterministic:
regenerating produces manifest SHA-256
`1de77a3d2be7b824ca9566c40a08dc41fc94ce1c4f2af926c177ad84c298e243` and
fragment SHA-256
`0ccae13a6c0c147c71508790977d7b66abeb79857afa745418a1c2e83b9fbea6`.

## Limits and notes

- Transparent pixels are canonicalised to RGBA (0,0,0,0); RGB under alpha=0 is
  intentionally not preserved.
- Frames with identical canonical pixels are stored once even when the source
  keyframes repeat them; `keyframes[]` preserves the full playback sequence
  (e.g. 20-frame result clips with 3 unique sprites).
- All 1,762 source ANMF/decoded frames match the inventory frame counts, fps
  schedule and sprite-to-pixel mapping; 0 conversion or verification failures.
