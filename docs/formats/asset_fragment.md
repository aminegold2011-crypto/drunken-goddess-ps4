# Asset fragment schema `dg.asset-fragment/1`

Status: implemented by `tools/assets/build_manifest.py` (task `e11`). Every
converter emits one `dg.asset-fragment/1` document; the manifest builder merges
them into a single validated `dg.asset-manifest/1` manifest and builds the
`.dgpack` packs. The wave3 fragment registry is `x01`-`x11` (textures, audio,
fonts, localization, gameplay, story, UI layouts, models/materials, flipbooks,
video, config); `x13` adds a separate pre-baked font-atlas extra fragment. The
`x12` orchestrator `tools/assets/build_game_bundle.py` drives the whole
registry plus verification, budget reporting and determinism checks - see
`docs/ps4/bundle_build.md` and the committed reference metadata in
`analysis/bundle/`.

Related specifications:

- `docs/ps4/asset_manifest.schema.json` — final manifest schema and type-specific `meta` shapes.
- `docs/ps4/asset_pipeline.md` — pack sizing (§3.2), alignment (§8), compression (§6), budgets (§9).
- `docs/ps4/bundle_build.md` — full wave3 bundle orchestrator (`build_game_bundle.py`, `x12`), fragment registry, budget/video variants and verification.
- `docs/formats/dgpack.md` — canonical `.dgpack` v1.0 container format.
- `docs/ui/font_atlas.md` - `x13` pre-baked font atlas and its extra fragment.
- [`analysis/bundle/README.md`](../../analysis/bundle/README.md) - committed metadata for the reference `game-bundle-v1` build (10 packs, 2,633 entries). [`docs/project_status.md`](../project_status.md) records the `x10`/`x11` lock-vs-tree hash discrepancies found by `q07`.

## 1. Workflow

```text
converter (x01 textures, x02 audio, x03 fonts, x04 localization, x05 gameplay,
           x06 story, x07 UI layouts, x08 models, x09 flipbooks, x10 video,
           x11 config, x13 font atlas; earlier e01-e08 pipeline)
   -> converted payload files on disk (never game originals)
   -> <name>_fragment.json  (dg.asset-fragment/1, one per converter)
tools/assets/build_manifest.py            (fragments -> manifest + packs)
   or tools/assets/build_game_bundle.py   (x12 registry orchestrator)
   -> merges/dedupes, validates, plans packs, runs tools/assets/dgpack.py pack
   -> <assets-root>/packs/<id>.dgpack
   -> <assets-root>/<path>            (loose video only)
   -> <assets-root>/manifest.json     (dg.asset-manifest/1)
   -> optional per-pack dgpack-manifest-v1 JSON (--emit-pack-manifests DIR)
```

Converters describe **logical assets only**. They never choose pack IDs, pack
offsets, stored `size`, compressed `codec`, or final ordering; the builder owns
all physical layout so the result is deterministic and validator-clean.

## 2. Fragment document

```json
{
  "schema": "dg.asset-fragment/1",
  "producer": "x02-convert-audio/1.0",
  "source_root": "../converted",
  "generated_utc": "2026-12-29T00:00:00Z",
  "notes": "optional free-form comment",
  "entries": [
    {
      "path": "audio/se/click",
      "type": "audio",
      "format": "pcm_s16le",
      "source": "audio/se_click.pcm",
      "residency": "ondemand",
      "priority": 100,
      "meta": {
        "sample_rate": 48000,
        "channels": 1,
        "sample_format": "s16le",
        "duration_ms": 40
      }
    }
  ]
}
```

Top-level fields (unknown fields are rejected):

| Field | Required | Type | Meaning |
| --- | --- | --- | --- |
| `schema` | yes | string | Must be exactly `"dg.asset-fragment/1"`. |
| `producer` | yes | string | Non-empty converter/tool identification, `<= 128` chars. Also used to break ties deterministically when two fragments define the same entry. |
| `entries` | yes | array | List of entry objects (may be empty, but a build needs at least one entry overall). |
| `source_root` | no | string | Base directory for relative `source` paths. Relative values are resolved against the fragment file's directory. Defaults to the fragment file's directory. Overridden by CLI `--source-root DIR` in build mode. |
| `generated_utc` | no | string | Informational only (ignored by the builder). |
| `notes` | no | string | Informational only. |

## 3. Entry fields

| Field | Required | Type / values | Notes |
| --- | --- | --- | --- |
| `path` | yes | string | Logical asset path; also the file path under `asset_root` for `storage: "loose"`. Canonical lowercase rules (see §4). Must be unique across the merged build; exact duplicates collapse, conflicting duplicates fail. |
| `type` | yes | `texture`, `audio`, `video`, `data`, `font`, `shader`, `raw` | Selects the type-specific `meta` schema and the default pack group. |
| `format` | yes | string | `[a-z0-9][a-z0-9_+-]*`, max 32 chars (e.g. `bc7`, `ttf`, `pcm_s16le`, `ogg_vorbis`, `json`, `mp4`, `gnm_fetch_bin`). |
| `source` | yes | string | Path to the converted payload (absolute, or relative to the fragment directory / `source_root`). Must exist and be non-empty (`>= 1` byte); max 1 GiB per entry (dgpack raw cap). |
| `residency` | yes | `resident`, `preload`, `ondemand`, `stream` | Load policy (see `asset_pipeline.md` §4.1). `resident` entries always land in `core.dgpack`. |
| `priority` | yes | integer 0..255 | Lower = more urgent. Manifest ordering and pack grouping guidance: boot critical 0-31, menu/UI 32-127, gameplay/optional 128-255. |
| `meta` | yes | object | Copied verbatim into the manifest; must satisfy the strict per-type schema in `docs/ps4/asset_manifest.schema.json` (validated against the manifest schema before any pack is built). |
| `storage` | no | `pack` (default) or `loose` | `loose` is only allowed for `type: "video"` with `residency: "ondemand"`. Loose entries have no pack/offset and always `codec: "none"`; the builder copies the payload to `<assets-root>/<path>`. |
| `align` | no | power of two 16..65536 | Overrides the computed default alignment (see §5). Must be `>= --min-align` and satisfy schema minimums (`>= 256` for `gpu_direct` textures, `>= 4096` for `residency: "stream"`). |
| `gpu_direct` | no | boolean (default `false`) | Only valid for `type: "texture"`; requires `align >= 256`. |
| `codec` | no | `auto` (default), `none`, `zlib` | Requested storage codec; see §6. The builder resolves `auto` to `none` or `zlib` and rejects impossible explicit requests. |
| `chunk_size` | no | integer 4096..16777216 | Required when `residency: "stream"`; optional read-ahead hint otherwise. |
| `deps` | no | array of strings | Logical `path`s that must be loaded first. Must reference entries in the merged build, `<= 64` items, no duplicates/self, and be acyclic. Sorted canonically by the builder. |
| `sha256` | no | 64 lowercase hex | Optional expected raw payload hash; build fails on mismatch. The manifest always records the computed hash. |
| `raw_size` | no | integer `>= 1` | Optional expected raw payload size for a converter self-check; build fails on mismatch. |
| `note` | no | string | Informational only; ignored by the builder. |

Unknown entry fields are rejected so fragment typos fail loudly.

### Type-specific `meta` reminder

The manifest schema is authoritative; see `$defs/*Meta` in
`docs/ps4/asset_manifest.schema.json`. Summary:

| `type` | Required `meta` fields (`additionalProperties: false`) |
| --- | --- |
| `texture` | `width`, `height`, `pixel_format` (`rgba8`/`bgra8`/`bc1`/`bc3`/`bc4`/`bc5`/`bc6h`/`bc7`/`r8`/`rg8`/`rgba16f`), `srgb`, `mip_count`; optional `pitch_bytes`. |
| `audio` | `sample_rate` (8000..192000), `channels` (1..8), `sample_format` (`s16le`/`f32le`/`adpcm`/`at9`/`mp3`/`vorbis`), `duration_ms`; optional `loop`, `bitrate_kbps`. |
| `video` | `container` (`mp4`), `video_codec` (`h264`/`hevc`), `width`, `height`, `duration_ms`; optional `fps`, `has_audio`, `audio_codec`. |
| `font` | `family`, `style`, `glyph_count`, `kind` (`truetype`/`opentype`/`atlas`). |
| `data` | `dataset` (`^[a-z0-9][a-z0-9._-]*$`), `encoding` (`utf-8`/`binary`); optional `schema`. |
| `shader` | `stage` (`vertex`/`fragment`/`compute`/`fetch`), `dialect`. |
| `raw` | `category`. |

The validator also checks PCM audio consistency for `sample_format` in
`{s16le, f32le}` + `codec: "none"`: `raw_size` must be close to
`(sample_rate * duration_ms // 1000) * channels * bytes_per_sample`. Generate
the payload for the declared `duration_ms` accordingly (or use a compressed
sample format such as `vorbis` when the payload is not raw PCM).

## 4. Path rules (manifest `idpath`)

- Lowercase ASCII only: `^[a-z0-9][a-z0-9._-]*(/[a-z0-9][a-z0-9._-]*)*$`.
- Total length 3..120 characters; every `/`-separated segment `<= 64` chars.
- No leading/trailing `/`, no `//`, no `.`/`..` segments, no spaces or `\`.
- No segment ending in `.`; the part before the first `.` must not be a
  reserved DOS device name (`con`, `prn`, `aux`, `nul`, `com1`-`com9`,
  `lpt1`-`lpt9`).
- Packed entries conventionally have no extension (`textures/ui/title_bg`);
  loose video keeps `.mp4` (`video/intro.mp4`).

## 5. Alignment policy

Computed default alignment for an entry (before the policy floor):

| Condition | Default `align` |
| --- | --- |
| `type: "texture"` with `gpu_direct: true` | 256 |
| other `type: "texture"` | 16 |
| `type: "audio"`, `residency: "ondemand"`/`preload`/`resident` | 256 |
| `type: "audio"`, `residency: "stream"` | 4096 |
| `type: "video"` (loose) | 4096 |
| `data`, `font`, `shader`, `raw` | 16 |
| any `residency: "stream"` (minimum) | 4096 |
| any `gpu_direct: true` (minimum) | 256 |

The result is `max(default, --min-align)` where `--min-align` sets
`alignment_policy.min_entry_alignment` (choices `16`, `64`, `256`, `4096`;
default `16`). An explicit `align` replaces the default, but must be a valid
schema enum value (`16..65536` power of two), must be `>= --min-align`, and
must respect the `gpu_direct >= 256` / `stream >= 4096` minimums.

The builder sets each pack manifest's `alignment` to the **maximum** entry
`align` in that pack, so every entry offset emitted by `dgpack.py pack` is a
multiple of its own `align` (and therefore also 4 KiB-aligned for any pack that
contains a streaming entry). `alignment_policy.page_alignment` is fixed at
4096 and `--direct-memory-align` (default 2097152) fills
`alignment_policy.direct_memory_alignment`.

## 6. Codec policy

`codec` in a fragment is a request (`auto` default). The resolved codec is
written to the manifest entry, and the exact compression mode (`stored` or
`zlib`) plus `zlib_level` (default 6, `--zlib-level 1..9`) are written to the
per-pack `dgpack-manifest-v1` passed to `dgpack.py pack`.

| Request / situation | Result |
| --- | --- |
| `storage: "loose"` | Must request `none` or `auto`; resolves to `none`. Explicit `zlib` is an error. |
| `residency: "stream"` | Must request `none` or `auto`; resolves to `none`. Explicit `zlib` is an error. |
| `codec: "none"` | Always stored (`none`). |
| `codec: "zlib"` | Only legal for `residency` `preload`/`ondemand` and `type` `data`/`font`/`shader`/`raw`/`texture`. The builder compresses the payload (zlib level) and requires **at least 10% savings** (`compressed * 10 <= raw_size * 9` and `compressed < raw_size`); otherwise the build fails. |
| `codec: "auto"`, type in `data`/`font`/`shader`/`raw`, residency `preload`/`ondemand` | Compresses and picks `zlib` only if it saves at least 10%; otherwise `none`. |
| `codec: "auto"`, other types or `resident` residency | Resolves to `none`. Textures default to stored because GPU block-compressed payloads rarely shrink; a converter may explicitly request `codec: "zlib"` on a preload/ondemand texture if it genuinely shrinks (the builder still enforces the 10% rule). |

`blocks[]` seekable zlib tables are part of the manifest schema but are **not**
emitted by the v1 builder; all zlib entries are whole-entry compressed.

## 7. Merge, dedupe and ordering

- Fragments may be passed in any order; output does not depend on CLI order or
  file paths.
- Entries are keyed by `path`. Two entries with the same `path` are exact
  duplicates when all semantic fields match: `type`, `format`, `storage`,
  `residency`, `priority`, `align`, `gpu_direct`, `chunk_size`, `deps` (as a
  set), `meta` (key-order-insensitive), resolved `codec`, `raw_size` and
  `sha256`. Exact duplicates collapse (the builder reports
  `duplicates_removed`); conflicts fail with the differing field names.
  `source`, `producer` and `note` are not part of the fingerprint; if two
  duplicates differ only in those, the deterministic winner is chosen by
  sorted `(producer, source)`.
- Manifest `entries[]` order is deterministic:
  `(priority, residency rank resident<preload<ondemand<stream, type rank
  texture<audio<video<data<font<shader<raw, path)`.
- JSON output is compact UTF-8 (separators `,`/`:`) with fixed field order and
  one trailing newline. `generated_utc` comes from `--generated-utc`, else
  `SOURCE_DATE_EPOCH`, else current UTC time; pass either for byte-identical
  rebuilds.

## 8. Pack planning

Packed entries are grouped by the following rules (first match wins); loose
video is staged directly under the asset root and never packed.

| Entry | Pack id (base) | `kind` | Pack `priority` |
| --- | --- | --- | --- |
| `residency: "resident"` (any type) | `core` | `core` | 0 |
| `type: "texture"` and path starts `textures/ui/` or `ui/` | `ui` | `ui` | 32 |
| other `type: "texture"` | `textures` | `texture` | 128 |
| `type: "audio"` and path starts `audio/bgm/` | `audio_bgm` | `audio` | 96 |
| `type: "audio"` and path starts `audio/voice/` | `audio_voice` | `audio` | 96 |
| `type: "audio"` and path starts `audio/se/` | `audio_se` | `audio` | 96 |
| other `type: "audio"` | `audio` | `audio` | 96 |
| `type: "data"` | `data` | `data` | 32 |
| `type: "font"` | `fonts` | `font` | 32 |
| `type: "shader"` (non-resident) | `shaders` | `misc` | 32 |
| `type: "raw"` | `misc` | `misc` | 160 |

Pack path is always `packs/<id>.dgpack`. Within a group, entries are sorted by
ascending `path` (ASCII), matching `dgpack.py` v1.0 canonical payload/index
order. Note: `asset_pipeline.md` §3.2 sketches an ideal physical order of
`(priority, residency, type)`; canonical `.dgpack` v1.0 fixes path order, so
the builder keeps logical `entries[]` in the semantic order above while pack
bytes follow the canonical path order and the manifest reports the real
offsets returned by the packer.

Sizing and splitting:

- If the estimated size of a group (stored payload bytes + alignment/index
  overhead) exceeds `--split-threshold` (default `1610612736` = 1.5 GiB), the
  group is split into sequential packs `<base>_0`, `<base>_1`, ... in path
  order. A single entry larger than the threshold still forms its own pack.
- Each built pack must be `<= 2 GiB` (`2147483648` bytes) and there may be at
  most 64 packs. Actual pack file size (header + index + padding + payloads)
  is checked after building; exceeding the cap fails with a hint to lower
  `--split-threshold`.
- Total payload budget: `--total-budget-bytes` defaults to `2684354560`
  (2.5 GiB). It is checked twice: first on estimated stored payload bytes
  before building, then on the actual sum of pack file bytes + loose file
  bytes after building.
- Entry count must be `<= 200000`; raw payload per entry must be `1..1073741824`
  bytes (dgpack 1 GiB entry cap).
- The builder overwrites the planned `packs/<id>.dgpack` files and staged
  loose files; it does **not** delete unrelated or stale files from earlier
  builds in the asset root. Build into a clean directory for releases.

## 9. Build and verification flow

1. Parse every `--fragment`, verify paths/fields/sources/expected hashes,
   resolve `align` and `codec`.
2. Merge/dedupe, check dependencies exist and are acyclic.
3. Plan pack groups, split oversized groups, check estimated budget.
4. Assemble a dry manifest from estimates and validate it with the schema +
   semantic validator (no files needed) so converter errors — including
   type-specific `meta` mistakes and loose-only builds with zero packs — fail
   before any pack is written.
5. Emit per-pack `dgpack-manifest-v1` docs (kept in a temp dir, or persisted
   with `--emit-pack-manifests DIR`), run
   `python tools/assets/dgpack.py pack <manifest> -o <assets-root>/packs/<id>.dgpack --json`,
   and read back the generated pack headers/indexes to fill exact
   `offset`, `size`, `pack.bytes`, `pack.sha256` (verifying compression mode,
   `raw_size`, and alignment for every entry).
6. Copy loose payloads atomically to `<assets-root>/<path>` and verify size/sha256.
7. Enforce 2 GiB per-pack and total budget caps on the actual artifacts.
8. Assemble the final manifest, validate it again (schema + semantics with
   `--root`, which checks pack file size/sha256), and write it atomically as
   compact JSON.
9. With `--verify` (or verify mode `--manifest FILE --verify`): run the
   canonical validator with `--root --verify-payloads` (inflates zlib entries
   and checks raw sha256), run `dgpack.verify_pack_file` on every pack, and
   cross-check each pack index against the manifest (entry path set,
   compression, offset, stored/raw size, pack size/sha256).

Exit code is `0` on success, `1` on any fragment/build/validation/verification
failure. Diagnostics go to stderr prefixed with `ERROR:`.

## 10. CLI reference

```text
python tools/assets/build_manifest.py --fragment FILE [--fragment FILE ...] --out MANIFEST.json
    [--assets-root DIR] [--source-root DIR]
    [--build-id ID] [--manifest-version N] [--generated-utc RFC3339] [--generator STR]
    [--min-align {16,64,256,4096}] [--direct-memory-align N] [--zlib-level 1..9]
    [--split-threshold N] [--total-budget-bytes N]
    [--default-chunk-bytes N] [--worker-threads N] [--max-open-fds N]
    [--emit-pack-manifests DIR] [--verify] [--json] [--quiet]

python tools/assets/build_manifest.py --manifest MANIFEST.json [--assets-root DIR] [--verify]
```

Verify mode is selected by `--manifest` (mutually exclusive with `--fragment`)
and always performs full payload + dgpack verification. `--assets-root`
defaults to the directory containing `--out` (build) or `--manifest` (verify).
`--json` prints a machine-readable summary (`manifest_sha256`, `entries`,
`duplicates_removed`, per-pack `bytes`/`sha256`/`alignment`/codec counts,
`verified`, ...).

## 11. Handoff commands for converter owners

The synthetic fixture fragments in
`tests/fixtures/manifest_builder/fragments/` are complete working examples for
every asset type (`textures.json`, `fonts.json`, `audio.json`, `video.json`,
`localization.json`, `gameplay.json`, `core.json`). Converters should write
their fragment to a stable committed location (recommended names below) and
validate it standalone before the combined build.

Common test/build pattern (PowerShell; use `python3` on Linux):

```powershell
# 1. Validate only your fragment end-to-end into a scratch directory
python tools\assets\build_manifest.py `
  --fragment <your_fragment.json> `
  --out $env:TEMP\dg_frag_check\manifest.json --verify --json

# 2. Combined wave3 build (order does not matter; canonical orchestrator)
python tools\assets\build_game_bundle.py --video-variant uniform720 `
  --out build\assets\bundle_uniform720 --clean --check-determinism --json

# Equivalent direct manifest build over the x01-x11 fragments
python tools\assets\build_manifest.py `
  --fragment analysis\textures\texture_fragment.json `
  --fragment analysis\audio\audio_fragment.json `
  --fragment analysis\fonts\font_fragment.json `
  --fragment analysis\localization\localization_fragment.json `
  --fragment analysis\gameplay\gameplay_fragment.json `
  --fragment analysis\gameplay\story_fragment.json `
  --fragment analysis\ui\ui_fragment.json `
  --fragment analysis\models\model_fragment.json `
  --fragment analysis\flipbooks\flipbook_fragment.json `
  --fragment analysis\video\video_fragment_uniform720.json `
  --fragment analysis\config\config_fragment.json `
  --out build\assets\manifest.json --build-id local-dev --verify
# Optional extra fragment (not part of the x01-x11 registry):
#   --fragment analysis\fonts\font_atlas_fragment.json  (x13)
# Optional show shader fragment (only if emitted):
#   analysis\shaders\shader_fragment.json

# 3. Re-verify an existing asset tree without rebuilding
python tools\assets\build_manifest.py --manifest build\assets\manifest.json --verify
python tools\ps4\validate_asset_manifest.py build\assets\manifest.json --root build\assets --verify-payloads
```

| Owner | Recommended fragment | Entry guidance |
| --- | --- | --- |
| `x01` textures (supersedes `e01`) | `analysis/textures/texture_fragment.json` | `type: "texture"`, `format: "bc7"`/`"bc5"`/`"bc4"`/`"bc1"`/`"rgba8"`, `gpu_direct: true`, default `align` 256 (explicit `4096`/`65536` accepted for tiled layouts), `meta` with real `width`/`height`/`pixel_format`/`srgb`/`mip_count`. UI textures under `textures/ui/...` (pack `ui`), gameplay under `textures/...` (pack `textures`). Use `residency: "preload"` for UI/first-screen atlases, `"ondemand"` for gameplay; do not request `codec: "zlib"` unless the payload really shrinks. Reference `shaders/...` via `deps` if needed. |
| `x03` fonts (from `e02` extraction) | `analysis/fonts/font_fragment.json` | `type: "font"`, `format: "ttf"`/`"otf"`/`"atlas_bin"`, `meta` with `family`/`style`/`glyph_count`/`kind` (`truetype`/`opentype`/`atlas`). Primary UI font: `residency: "resident"`, priority <= 10 (lands in `core`, always `codec: "none"`). Optional glyph atlases: `residency: "preload"`, path `fonts/...` (pack `fonts`; `auto` picks zlib when >=10% smaller). |
| `x02` audio (from `e03` extraction) | `analysis/audio/audio_fragment.json` | Short SFX: `type: "audio"`, `format: "pcm_s16le"`, `sample_format: "s16le"`, `residency: "ondemand"`, path under `audio/se/...` (pack `audio_se`, default align 256). Ensure `raw_size` matches the PCM estimate for the declared `duration_ms` (or use `sample_format: "vorbis"`/`"adpcm"`/`"at9"`/`"mp3"` for coded payloads). BGM/voice: `residency: "stream"`, `chunk_size` 4096..16777216 (typical 63488/131072), path under `audio/bgm/...` or `audio/voice/...` (packs `audio_bgm`/`audio_voice`), `codec: "none"`, `format: "ogg_vorbis"` with `sample_format: "vorbis"`, align defaults to 4096. |
| `x10` video (optional loose fragment; `analysis/video/video_fragment.json` = action policy, `analysis/video/video_fragment_uniform720.json` = budget-compliant uniform 720p) | `analysis/video/video_fragment_uniform720.json` | `type: "video"`, `format: "mp4"`, `storage: "loose"`, `residency: "ondemand"`, path `video/<name>.mp4` (real extension kept for the system player), `meta` with real `container`/`video_codec`/`width`/`height`/`duration_ms`(+`fps`/`has_audio`/`audio_codec`). Payload `source` points at the converted/faststart MP4; the builder stages it at `<assets-root>/video/<name>.mp4` and records `size`/`sha256`. A fragment containing only loose video is rejected because `packs[]` requires at least one pack, so combine with packed assets. |
| `e07` extracts + `x04` compiled localization | `analysis/localization/localization_fragment.json` | e07's raw extracts live under `analysis/text/extracted/` (long JSON, canonical dg-loc JSON, wide CSV, aggregates/audit) and the brief's `analysis/localization/` source path referred to that output set. x04 emits the runtime fragment: `type: "data"`, `format: "json"`, `meta` `{dataset: "localization", encoding: "utf-8", schema: "dg-loc/1"}` (dataset must match `^[a-z0-9][a-z0-9._-]*$`), path `data/localization/strings`, source `data/localization/localization.json` (1,489,004 B, sha256 `ce6fbc26cec84b8ef32354f1510d23ee1ea0721ac9ffd322e95cd1050abfd854`), `residency: "preload"`, priority 60. Default `codec: "auto"` emits `zlib` automatically when JSON shrinks >=10% (verified in the `data` pack: 477,535 B, 1 zlib entry); `resident` is not allowed to use zlib. Earlier e07 notes suggested `dataset: "loc_ui_strings"` / `schema: "loc.v1"` at `data/loc/<name>`; x04's brief fixes `dataset: "localization"` for the compiled runtime bundle (see `docs/formats/localization_bundle.md`). |
| `x05` gameplay data (from `e08` extraction) | `analysis/gameplay/gameplay_fragment.json` | `type: "data"` for JSON tables (`format: "json"`, `meta` `{dataset, encoding: "utf-8", schema}`): boot config `residency: "resident"`, priority 0-10 (pack `core`, stored); gameplay tables `residency: "preload"`, priority 20-60 (pack `data`, auto zlib when >=10% smaller). Use `type: "raw"` + `meta: {category: ...}` only for opaque binary blobs (pack `misc`). |
| `x06` story | `analysis/gameplay/story_fragment.json` | 2 `data` entries (`format: "json"`) compiled by `tools/assets/compile_story.py` from the 126 decoded EventScripts: the story bundle (`data/story/scripts`, schema `dgps4.story_bundle/1`) and sidecar index (`data/story/index`, schema `dgps4.story_index/1`), both `residency: "preload"` (pack `data`); see [docs/gameplay/story_bundle.md](../gameplay/story_bundle.md). |
| `x07` UI layouts | `analysis/ui/ui_fragment.json` | 1 `data` entry (`format: "json"`) compiled by `tools/assets/compile_ui_layouts.py` from the 101 committed layout packages; preload in the `data` pack (see `docs/formats/ui_runtime_bundle.md`). |
| `x09` flipbooks | `analysis/flipbooks/flipbook_fragment.json` | 152 entries from 74 e05 Paper2D flipbooks: 77 RGBA8 atlas pages as `type: "texture"` plus per-clip `dg.anim-flipbook/1` JSON descriptors and preload index as `data`; payloads stay in cache (see `docs/formats/flipbook_animation.md`). |
| `x11` config | `analysis/config/config_fragment.json` | 5 `data` JSON entries (`format: "json"`): `input_map`, `audio_cues`, `boot_config`, `save_schema`, `replay_version` under `data/config/...`; 3 resident / 1 preload / 1 ondemand (see `docs/formats/config_data.md`). |
| `x13` font atlas (extra fragment, not in x01-x11 registry) | `analysis/fonts/font_atlas_fragment.json` | 47 pre-baked R8 glyph atlas pages (`type: "texture"`, 1 MiB each in cache) plus 1 `data` manifest (`dg.font-atlas/1` metrics); built by `tools/assets/bake_font_atlas.py`; pass with `--extra-fragment` or `--fragment` (see `docs/ui/font_atlas.md`). |
| `e06` shaders (if emitted) | `analysis/shaders/shader_fragment.json` | `type: "shader"`, `format: "gnm_fetch_bin"`, `meta: {stage: "fetch"|"vertex"|"fragment"|"compute", dialect: "gnm-fetch-v1"}`, `residency: "resident"` for boot shaders (pack `core`; non-resident shaders go to `shaders`). No shader fragment was emitted in the wave3 tree (`e09` produced the rendering inventory/analysis only) and none is part of the committed x01-x11 reference bundle. |
| `x08` models/materials | `analysis/models/model_fragment.json` | 89 e05 static-mesh GLBs: `type: "raw"`, `format: "glb"`, `meta: {category: "model_glb"}`, path `models/static/<slug>`, `codec: "none"`, residency `ondemand`, priority 160 (pack `misc`); `deps` list their resolved game-material entries. 263 normalized material JSONs: `type: "data"`, `format: "json"`, `meta: {dataset: "model_material", encoding: "utf-8", schema: "dgps4.material.v1"}`, path `data/models/materials/<slug>`, `codec: "auto"`, residency `ondemand`, priority 180 (pack `data`). Material index (`data/models/materials/index`, dataset `model_materials_index`) and catalog (`data/models/catalog`, dataset `model_catalog`) are `residency: "preload"`, priority 120/110. Current d04/s06 runtime is 2D-only, so models/materials are staged and validated for a future 3D renderer (see `runtime_scope` in the catalog). Payloads live in `C:\dgps4-cache\analysis\models\runtime` (never committed); regenerate with `python tools\assets\convert_models.py`. |

## 12. Tests and reference fixture

- Synthetic fixtures: `tests/fixtures/manifest_builder/source/` (tiny
  generated `.bin`/`.json` payloads, not game content) and
  `tests/fixtures/manifest_builder/fragments/*.json` (8 fragments, 14 entries
  -> 13 unique entries after 1 exact duplicate, 9 packs + 1 loose video).
- Test suite: `python tests/assets/test_build_manifest.py -v` — full build and
  `--verify`, validator `--root --verify-payloads`, `dgpack.py verify` per pack,
  byte-deterministic rebuilds (including reversed fragment order and
  `SOURCE_DATE_EPOCH`), split packs, emitted pack manifests, tamper detection,
  and validation failures (fragment structure, paths, fields, type metas,
  alignment/codec/storage rules, dependencies/cycles, duplicate conflicts,
  budgets, pack-count cap, CLI usage).
