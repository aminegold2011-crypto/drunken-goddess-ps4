> **INTEGRATION NOTE (canonical decision):** This document describes the earlier d12 chunked
> `.dgpack` proposal. The canonical runtime format is the d03 layout specified in
> `docs/formats/dgpack.md` and implemented by `src/assets/` + `tools/assets/dgpack.py`.
> This file is retained for design provenance only; do not implement against it.

# Converted runtime assets and `.dgpack` container format (v1.0)

Status: **normative specification** for task `d12` (owner: agent-9, 2026-12-29).
Wire-format quick reference for readers: `docs/formats/dgpack.md`.
Reference implementation: `tools/assets/dgpack.py` (Python 3 standard library only).
Synthetic verification fixture and tests: `tests/assets/`.

This document specifies how converted, clean-room runtime assets for the
Drunken Goddess Reflux PS4 port are packaged into a single deterministic
archive (`.dgpack`) and how the host/PS4 runtime is expected to consume it. It
does **not** specify the original UE5 cooked formats (see `a02`/`a08`), and no
original game files, media, fonts, or binaries are stored in git or embedded in
this format by the tooling here.

---

## 1. Goals and non-goals

### 1.1 Goals

- **Single-file, self-describing archive** with an eagerly readable manifest
  (header + fixed-size asset/chunk tables + UTF-8 path string table).
- **Chunked, independently decompressible payloads** so large textures, audio
  streams, fonts, data tables, and localization files can be streamed with
  bounded memory instead of loading a whole pack or asset at once.
- **Streaming-friendly and PS4-friendly layout**: metadata contiguous at the
  start, payloads in ascending file offset order, every chunk aligned to a
  configurable power-of-two alignment (default 4 KiB; 16 KiB / 64 KiB PS4
  profiles), per-asset runtime buffer alignment hint.
- **Integrity**: CRC-32 for every stored chunk, every uncompressed chunk, every
  logical asset, and the whole metadata index; SHA-256 for every logical asset.
- **Deterministic packing**: identical inputs and options produce identical
  bytes on a given zlib implementation; no timestamps, host paths, or
  filesystem enumeration order leak into the output.
- **Extensible asset type registry** covering textures, audio, external video
  references, data tables, localization, fonts/font atlases, UI layouts,
  shaders, text and generic binary blobs, with an extension range.
- **Simple, bounds-checkable little-endian layout** readable by a small C++
  reader (`d03` / `src/assets/`) and by the PS4 runtime without host-specific
  alignment or endianness assumptions.

### 1.2 Non-goals

- Not a replacement for the UE5 IoStore/legacy `.pak` parsers (`a02`–`a08`).
- No encryption/DRM/signing; integrity only (CRC-32/SHA-256).
- No codec implementations: audio/video/font/texture payload encodings are
  chosen by the conversion pipelines (`e01`–`e09`, `c06`–`c10`); the pack
  stores the bytes and a semantic type ID.
- Large videos are **not embedded**; `video_ref` assets hold small UTF-8 JSON
  descriptors that point at external movie files installed beside the pack
  (see §4.3), keeping the pack small and letting the video subsystem stream
  files directly.
- Not a general-purpose archive utility: only logical converted assets with
  validated relative paths are accepted.

---

## 2. Conventions and terminology

- All multi-byte integers are **unsigned little-endian** (`u16`, `u32`, `u64`).
- "Logical payload" of an asset = the concatenation of its uncompressed chunks
  in chunk order; equals the converted file bytes the producer supplied.
- "Stored bytes" of a chunk = exact bytes on disk at `file_offset`
  (`stored_size` bytes), compressed or not.
- `metadata_end` = `string_table_offset + string_table_size` (end of the index;
  payload may start at the next aligned boundary).
- **CRC-32** means standard IEEE 802.3 / zlib CRC-32: reflected polynomial
  `0xEDB88320`, initial value `0xFFFFFFFF`, final XOR `0xFFFFFFFF`, equivalent
  to `zlib.crc32(data) & 0xFFFFFFFF` in Python. CRC-32 of empty input is `0`.
- **SHA-256** means FIPS 180-4 SHA-256 over the logical payload bytes.
- Alignment must be a power of two; `align_up(x, a) = (x + a - 1) & ~(a - 1)`.
- Sizes/offsets are checked with overflow-safe 64-bit arithmetic by readers
  (Python integers do not overflow; C++ must check `offset + size <= file_size`
  without wrapping).
- The format is intentionally **strict/canonical in v1.0**: readers reject
  unknown flags, non-zero reserved fields, unexpected layout gaps, or trailing
  bytes so corrupted or non-canonical files fail loudly.

---

## 3. Asset type ID registry (v1.0)

Type IDs are `u16` semantic tags. The ID identifies how a payload is
interpreted, not its byte encoding details (which are fixed by the converter
that produced it).

| ID | Name | Payload convention | Produced/used by | Typical hints |
|---|---|---|---|---|
| `0x0000` | `binary` | Arbitrary opaque bytes | generic/fallback | — |
| `0x0001` | `text` | UTF-8 text | tooling/config | — |
| `0x0010` | `texture` | Converted texture payload (RGBA8/ASTC/etc. as defined by texture converter; may carry its own small header) | `e01`, renderer `d04` | `stream`, `load_align` 4096+ |
| `0x0011` | `texture_atlas` | Texture atlas payload + metrics convention | `e01`, `d05` | `stream` |
| `0x0020` | `audio` | Converted audio: PCM (e.g. s16le 48 kHz stereo) or encoded container as defined by `e03`/`d06` | `e03`, audio `d06` | `stream` for BGM/Voice |
| `0x0030` | `video_ref` | Small UTF-8 JSON external video reference descriptor (§4.3); video bytes stay outside the pack | `e04`, `d11` | `stream` |
| `0x0040` | `data_table` | UTF-8 JSON (or CSV) data table | `b03`, `e08` | `prefetch` |
| `0x0050` | `localization` | UTF-8 JSON/CSV localization table | `a12`, `e07`, `d10` | `prefetch` |
| `0x0060` | `font` | TTF/OTF font file bytes | `e02`, `d05` | `prefetch` |
| `0x0061` | `font_atlas` | Rasterized glyph atlas + metrics | `d05` | `prefetch` |
| `0x0070` | `ui_layout` | UTF-8 JSON UI layout/widget description | `e06`, UI runtime | `prefetch` |
| `0x0080` | `shader` | Compiled shader blob (e.g. SPIR-V or platform shader package) | `c06`, `e09` | `prefetch` |
| `0x0002`–`0x7FFF` | reserved | Reserved for future registered types; **rejected** by v1.0 tools | — | — |
| `0x8000`–`0xFFFF` | extension | Project/application extension range; named `ext_0xNNNN` by tools | projects | — |

Unknown numeric IDs in the reserved range are rejected by the packer and
verifier. Extension IDs are accepted as `u16` values.

### 3.1 Asset flags (`u16` at asset record offset `0x0A`)

| Bit | Mask | Name | Meaning |
|---|---|---|---|
| 0 | `0x0001` | `has_sha256` | **Mandatory in v1.0**; `content_sha256` is populated. Applied automatically by the packer; manifests cannot set/clear it. |
| 1 | `0x0002` | `prefetch` | Hint: runtime should preload/stream eagerly at load time (UI/localization/fonts/tables). |
| 2 | `0x0004` | `stream` | Hint: large/streamable asset (textures, BGM/voice, video ref); do not require full materialization up front. |
| 3–15 | — | reserved | Must be zero in v1.0; readers reject non-zero bits. |

Flags are hints only; they do not change how bytes are parsed.

---

## 4. Logical assets and manifest input

### 4.1 Logical path rules

Every asset has a unique logical path, compared **case-sensitively as raw UTF-8
bytes**:

- valid UTF-8, 1–1024 bytes;
- relative, `/` separators only; no leading or trailing `/`;
- no empty, `.` or `..` segments; no backslashes;
- no ASCII control characters (`< 0x20`, `0x7F`);
- no characters `<>:"|?*` and no segment ending in `.` or a space;
- no Windows-reserved device segment (`CON`, `PRN`, `AUX`, `NUL`, `COM1`–`COM9`,
  `LPT1`–`LPT9`, matched case-insensitively on the segment before the first dot);
- no file/directory prefix conflict: a path may not be a directory prefix of
  another path (`dir` and `dir/file` cannot both exist).

The subset keeps logical paths portable for Windows host tooling and extraction
while remaining plain UTF-8 for PS4/Linux.

### 4.2 Packer manifest (`dgpack-manifest/1`)

`dgpack.py pack` consumes a UTF-8 JSON manifest. Unknown keys are rejected to
catch typos.

```json
{
  "format": "dgpack-manifest/1",
  "description": "optional human note",
  "chunk_size": 262144,
  "alignment": 4096,
  "codec": "zlib",
  "assets": [
    {
      "path": "textures/ui/title.rgba",
      "type": "texture",
      "file": "../converted/textures/title.rgba",
      "codec": "zlib",
      "flags": ["stream"],
      "load_align": 4096
    },
    {
      "path": "loc/ja.json",
      "type": "localization",
      "text": "{\"ui.play\":\"プレイ\"}\n",
      "flags": ["prefetch"]
    },
    {
      "path": "bin/empty.bin",
      "type": "binary",
      "text": ""
    }
  ]
}
```

Root keys:

| Key | Type | Default | Notes |
|---|---|---|---|
| `format` | string | optional | If present must be `"dgpack-manifest/1"`. |
| `description` | string | absent | Ignored by packer; for humans. |
| `chunk_size` | integer | `262144` | Power of two in `[4096, 16777216]`. CLI `--chunk-size` overrides. |
| `alignment` | integer | `4096` | Power of two in `[4096, 1048576]`. CLI `--align` overrides. |
| `codec` | string | `"zlib"` | `"store"` or `"zlib"` default for assets. CLI `--codec` overrides all assets. |
| `assets` | array | required | May be empty (valid 64-byte empty pack). |

Asset object keys:

| Key | Type | Required | Notes |
|---|---|---|---|
| `path` | string | yes | Logical path (§4.1). Unique. |
| `type` | string or integer | yes | Registry name (§3) or numeric ID (registered or `0x8000`–`0xFFFF`). Booleans rejected. |
| `file` | string | one of `file`/`text` | Source file path; relative paths resolve against the manifest's directory, absolute paths also accepted. Must be a regular file. |
| `text` | string | one of `file`/`text` | UTF-8 inline payload (useful for small JSON/text/ref assets and tests). Exactly one of `file` or `text` must be present. An empty string creates a zero-length asset. |
| `codec` | string | no | `"store"` or `"zlib"`; overrides root default for this asset (CLI `--codec` still wins). |
| `flags` | array of strings | no | Subset of `["prefetch", "stream"]`; duplicates/unknown values rejected. |
| `load_align` | integer | no | Runtime buffer alignment hint in bytes; power of two in `[1, 2097152]`, default `4096`. Stored as `log2` in asset record. |
| `comment` | string | no | Ignored by packer. |

Packer behavior:

- Assets are sorted by `path` raw UTF-8 bytes (canonical order) regardless of
  manifest order.
- Source files are streamed in `chunk_size` blocks, so packing does not hold a
  whole source file or pack in memory.
- Output is written to a temporary file in the destination directory and
  atomically renamed; no partial pack is left on error.
- Output is deterministic for a given input set, options, and zlib
  implementation (zlib level 6). Compressed byte streams can differ across
  zlib implementations/versions; logical bytes and all logical checksums are
  implementation-independent.

### 4.3 `video_ref` descriptor schema

A `video_ref` asset's logical payload is a small UTF-8 JSON object. The pack
container treats it as opaque bytes; the video subsystem validates it and opens
the referenced external file (which is installed/deployed next to the pack,
never embedded in the `.dgpack`). Suggested fields:

| Field | Type | Required | Meaning |
|---|---|---|---|
| `kind` | string | yes | Must be `"video_ref"`. |
| `file` | string | yes | Relative path (forward slashes, no `..`, no leading `/`) under the runtime's external media root. |
| `codec` | string | no | e.g. `"h264"`, `"hevc"`, `"vp9"`. |
| `audio` | string | no | e.g. `"aac"`, `"none"`. |
| `container` | string | no | e.g. `"mp4"`. |
| `width`, `height` | integer | no | Display dimensions. |
| `fps` | number | no | Frame rate. |
| `duration_ms` | integer | no | Duration hint. |
| `size_bytes` | integer | no | External file size check. |
| `sha256` | string | no | Lowercase hex SHA-256 of the external file for deployment verification. |
| `source` | string | no | Provenance note (e.g. original asset name/synthetic marker). |

Example (used in the synthetic fixture):

```json
{"kind":"video_ref","file":"movies/opening.mp4","codec":"h264","audio":"aac","width":1280,"height":720,"fps":30,"duration_ms":30000,"source":"synthetic-fixture"}
```

---

## 5. `.dgpack` wire format v1.0

### 5.1 File layout

```text
offset 0            Header                        64 bytes
offset 64           Asset table                   N * 80 bytes
offset 64 + 80*N    Chunk table                   M * 32 bytes
offset ...          String table                  S bytes (concatenated asset paths)
offset metadata_end Zero or more 0x00 padding bytes up to alignment (only if M > 0)
offset payload_off  Chunk 0 stored bytes
offset ...          Zero padding to next alignment, Chunk 1 stored bytes, ...
                    Last chunk ends exactly at EOF (no trailing padding)
```

All table offsets are fixed and contiguous; there is no footer and no index at
the end of the file. If `M == 0` (no chunks), the file is exactly
`metadata_end` bytes long with no payload/padding.

### 5.2 Header (64 bytes at offset 0)

Struct format (little-endian): `<4sHHIIIIIIQQQII>`.

| Offset | Size | Type | Field | v1.0 value / meaning |
|---|---|---|---|---|
| `0x00` | 4 | bytes | `magic` | `"DGPK"` bytes `44 47 50 4B` (LE `u32` `0x4B504744`). |
| `0x04` | 2 | `u16` | `version_major` | `1`. |
| `0x06` | 2 | `u16` | `version_minor` | `0`. |
| `0x08` | 4 | `u32` | `header_size` | `64`. |
| `0x0C` | 4 | `u32` | `flags` | `0x00000001` in v1.0 (bit 0 = SHA-256 asset digests present; all other bits zero). |
| `0x10` | 4 | `u32` | `asset_count` (`N`) | Number of asset records, `<= 1,000,000`. |
| `0x14` | 4 | `u32` | `chunk_count` (`M`) | Number of chunk records, `<= 64,000,000`. |
| `0x18` | 4 | `u32` | `chunk_size` | Logical chunk size: power of two in `[4096, 16777216]`, default `262144`. |
| `0x1C` | 4 | `u32` | `alignment` | Chunk payload alignment: power of two in `[4096, 1048576]`, default `4096`. |
| `0x20` | 8 | `u64` | `asset_table_offset` | Must be `64`. |
| `0x28` | 8 | `u64` | `chunk_table_offset` | Must be `64 + 80 * N`. |
| `0x30` | 8 | `u64` | `string_table_offset` | Must be `chunk_table_offset + 32 * M`. |
| `0x38` | 4 | `u32` | `string_table_size` (`S`) | Byte length of string table. |
| `0x3C` | 4 | `u32` | `index_crc32` | CRC-32 of bytes `[0, metadata_end)` with bytes `0x3C..0x3F` set to zero. |

### 5.3 Asset record (80 bytes each, starting at offset 64)

Struct format (little-endian): `<IIHHHHIIQQII32s>`.

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| `0x00` | 4 | `u32` | `path_offset` | Offset into string table; must equal cumulative offset of preceding paths. |
| `0x04` | 4 | `u32` | `path_length` | UTF-8 path length in bytes, `1..1024`. |
| `0x08` | 2 | `u16` | `type_id` | Asset type ID (§3). |
| `0x0A` | 2 | `u16` | `flags` | Asset flags (§3.1); bit 0 mandatory, unknown bits rejected. |
| `0x0C` | 2 | `u16` | `codec` | Requested asset codec: `0 = store`, `1 = zlib`. |
| `0x0E` | 2 | `u16` | `load_align_log2` | Runtime buffer alignment hint as `log2(bytes)`, `0..21` (default `12` = 4096). |
| `0x10` | 4 | `u32` | `first_chunk` | Index of first chunk record; equals cumulative chunk count of preceding assets. |
| `0x14` | 4 | `u32` | `chunk_count` | `0` if `logical_size == 0`, otherwise `ceil(logical_size / chunk_size)`. |
| `0x18` | 8 | `u64` | `logical_size` | Size of logical (uncompressed) payload in bytes. |
| `0x20` | 8 | `u64` | `stored_size` | Sum of `stored_size` of this asset's chunks. |
| `0x28` | 4 | `u32` | `content_crc32` | CRC-32 of the complete logical payload (`0` for empty). |
| `0x2C` | 4 | `u32` | `reserved0` | Must be `0`. |
| `0x30` | 32 | bytes | `content_sha256` | SHA-256 of the complete logical payload (`sha256("")` for empty). |

### 5.4 Chunk record (32 bytes each)

Struct format (little-endian): `<QIIIHHII>`.

| Offset | Size | Type | Field | Meaning |
|---|---|---|---|---|
| `0x00` | 8 | `u64` | `file_offset` | Absolute file offset of stored chunk bytes; must equal canonical layout offset and be a multiple of `alignment`. |
| `0x08` | 4 | `u32` | `stored_size` | Bytes on disk for this chunk (`> 0`). |
| `0x0C` | 4 | `u32` | `uncompressed_size` | Logical bytes in this chunk (`1..chunk_size`). |
| `0x10` | 4 | `u32` | `stored_crc32` | CRC-32 of the stored (possibly compressed) bytes on disk. |
| `0x14` | 2 | `u16` | `codec` | Actual chunk codec: `0 = store`, `1 = zlib`. |
| `0x16` | 2 | `u16` | `flags` | Reserved; must be `0`. |
| `0x18` | 4 | `u32` | `uncompressed_crc32` | CRC-32 of the uncompressed chunk bytes. |
| `0x1C` | 4 | `u32` | `reserved0` | Must be `0`. |

### 5.5 String table

Concatenation, in asset table order, of each asset's raw UTF-8 path bytes
(no separators, no NUL terminators). v1.0 requires:

- `path_offset` of asset 0 is `0`; `path_offset[i+1] == path_offset[i] + path_length[i]`;
- total of all `path_length` equals `string_table_size` (no unused/trailing bytes);
- raw path bytes are **strictly ascending** lexicographically (UTF-8 byte order),
  which also guarantees uniqueness;
- each path satisfies §4.1 and no path is a directory prefix of the next path.

Readers may rely on sorted order for binary search or build a hash map at load
time. Asset order is canonical and deterministic.

### 5.6 Chunking and compression

For an asset with `logical_size = L > 0` and header `chunk_size = C`:

- `chunk_count = ceil(L / C)`; chunks `0 .. n-2` have
  `uncompressed_size = C`; the final chunk has
  `uncompressed_size = L - (n-1)*C` (in `1..C`).
- `L == 0` requires `chunk_count == 0`, `stored_size == 0`,
  `content_crc32 == 0`, `content_sha256 == SHA-256("")`.

Codec rules:

- Asset `codec == 0 (store)`: every chunk must have `codec == 0`,
  `stored_size == uncompressed_size`, `stored_crc32 == uncompressed_crc32`,
  and stored bytes equal the logical chunk bytes.
- Asset `codec == 1 (zlib)`: each chunk is compressed independently with zlib
  (RFC 1950 stream; packer uses level 6) **only if** the compressed length is
  strictly less than `uncompressed_size`. Otherwise that chunk falls back to
  `codec == 0` and is stored raw. Thus for a zlib chunk:
  `stored_size < uncompressed_size`; for a stored chunk:
  `stored_size == uncompressed_size`. Asset-level `codec` remains `1` even if
  some/all chunks fall back to store.
- Chunks are independently decompressible; readers must bound decompression to
  the declared `uncompressed_size` and reject truncated streams or trailing
  bytes after the zlib end-of-stream marker.

### 5.7 Checksums and index CRC

- `stored_crc32`: CRC-32 of `stored_size` bytes at `file_offset`.
- `uncompressed_crc32`: CRC-32 of the chunk's logical bytes after decoding.
- `content_crc32`: CRC-32 of the concatenated logical payload bytes.
- `content_sha256`: SHA-256 of the concatenated logical payload bytes.
- `index_crc32`: CRC-32 of bytes `[0, metadata_end)` with the 4-byte
  `index_crc32` field itself (`0x3C..0x3F`) treated as zero. Equivalently in
  Python: `zlib.crc32(metadata_with_field_zeroed) & 0xFFFFFFFF`.
- Padding bytes between chunks (and between metadata end and first chunk) are
  written as `0x00` by the packer; readers skip them using offsets.

### 5.8 Canonical layout invariants (all enforced by `verify` / `read_pack`)

1. Header fields, magic, version `(1,0)`, `header_size == 64`,
   `flags == 0x00000001`, limits, and exact table offsets hold.
2. `index_crc32` matches.
3. Every asset record: reserved zeros, valid flags (`has_sha256` set), valid
   codec, `load_align_log2 <= 21`, valid type ID, contiguous path slice,
   sorted path order, valid path, contiguous chunk range, derived `chunk_count`
   matching `logical_size` and `chunk_size`.
4. Every chunk record: reserved zeros, valid codec, alignment and exact
   canonical `file_offset`, positive sizes, `uncompressed_size <= chunk_size`,
   codec/size rules, and `file_offset + stored_size <= file_size`.
5. Cross-record sums: asset `stored_size` equals sum of chunk stored sizes;
   asset `logical_size` equals sum of chunk uncompressed sizes; final chunk
   sizes match remainders; chunk codec compatible with asset codec.
6. Canonical offset chain:
   - if `M > 0`: first chunk at `align_up(metadata_end, alignment)`; each next
     chunk at `align_up(previous_offset + previous_stored_size, alignment)`;
     EOF equals end of last chunk;
   - if `M == 0`: EOF equals `metadata_end` (empty pack is 64 bytes).
7. Payload verification (`verify` / `extract`): read each stored chunk, check
   bounds, `stored_crc32`, decode (bounded zlib), check `uncompressed_crc32`,
   accumulate `content_crc32` and `content_sha256`, and compare with the asset
   record.
8. `list` validates the full metadata index and canonical layout without
   reading payload bytes; `verify` additionally reads and checks all chunks.

### 5.9 Numeric limits (v1.0)

| Limit | Value |
|---|---|
| Asset count | `1..1,000,000` (0 allowed for valid 64-byte empty pack) |
| Chunk count | `0..64,000,000` |
| Logical path length | 1–1024 UTF-8 bytes |
| `chunk_size` | power of two, 4096–16,777,216 bytes (default 262,144) |
| `alignment` | power of two, 4096–1,048,576 bytes (default 4,096) |
| `load_align` | power of two, 1–2,097,152 bytes (stored `log2` 0–21; default 4,096) |
| Chunk `stored_size` / `uncompressed_size` | `u32`, both `<= chunk_size` in practice (`stored_size < uncompressed_size` for zlib chunks) |
| File offsets / sizes | `u64` |

---

## 6. PS4 alignment, memory and streaming rationale

### 6.1 Alignment profiles

The packer keeps `alignment` independent from `chunk_size` so the same logical
pack can be built for host development or PS4 deployment:

| Profile | `--align` | Recommended `--chunk-size` | Rationale | Worst-case padding per chunk |
|---|---|---|---|---|
| Default / host dev | `4096` (`4k`) | `262144` (256 KiB) | Safe minimum I/O block alignment, low padding; matches default tool behavior and compact fixtures. | `< 4 KiB` (~1.6% at 256 KiB) |
| PS4 page profile | `16384` (`16k`) | `262144` (256 KiB) | Assumption to confirm with `c05`/`c08`: Orbis OS maps memory in 16 KiB pages; aligning every chunk to 16 KiB avoids a chunk sharing a page with another extent and matches 16 KiB-aligned runtime buffers. | `< 16 KiB` (~6.3% worst at 256 KiB) |
| PS4 streaming profile | `65536` (`64k`) | `524288`–`1048576` (512 KiB–1 MiB) | Coarser alignment for large streaming media/packs; reduces read boundary straddling and matches large read-ahead/DMA-friendly buffers; only economical when chunks are large. | `< 64 KiB` (~12.5% worst at 512 KiB) |

Rationale details:

- 4 KiB is the conservative minimum block/sector alignment understood by
  Windows/Linux hosts and PS4 storage I/O. Every chunk offset in the file is a
  multiple of `alignment`, and `chunk_size` is a power of two so uncompressed
  chunk buffers can be allocated with the same alignment without rounding.
- The PS4 page-size claim above is flagged as a design assumption (not
  hardware-verified in this task; `c05`/`c08` own platform confirmation). The
  format makes it a build-time option, so increasing alignment to 16 KiB or
  64 KiB never requires a format change.
- Padding overhead is bounded per chunk (`< alignment - 1` bytes, average about
  `alignment/2`). Keep `chunk_size >= 16 * alignment` for real packs to keep
  expected overhead around 3% or less. Small test fixtures may use 4 KiB chunks
  where overhead is irrelevant.
- `load_align` (asset record) is a **runtime buffer** hint expressed as
  `log2(bytes)`; e.g. `12` = 4 KiB, `14` = 16 KiB, `16` = 64 KiB. Buffers used
  for decoded texture/audio/font data should be allocated with this alignment.
- Padding bytes are zero when written by `dgpack.py`; readers locate chunks
  solely through table offsets and skip padding.

### 6.2 Metadata size and load model

Metadata is fully described by header counts and fits in one contiguous extent
at the start of the file:

```text
metadata_bytes = 64 + 80*N + 32*M + sum(path_length)
```

Examples:

- 1,000 assets, 4,000 chunks, 40-byte paths: `64 + 80,000 + 128,000 + 40,000
  = 248,064` bytes (~242 KiB).
- 10,000 assets, 40,000 chunks, 40-byte paths: `64 + 800,000 + 1,280,000 +
  400,000 = 2,480,064` bytes (~2.37 MiB).

Runtime loading model:

1. Read header (64 bytes) and validate magic/version/limits/offsets.
2. Read `[64, metadata_end)` once (small pread or read-only mapping), verify
   `index_crc32`, parse/validate tables (or keep raw metadata + build a path →
   asset index).
3. Resolve assets by logical path (binary search over sorted string table or
   hash map built once).
4. Read chunks on demand by `(file_offset, stored_size)` from the chunk table;
   decompress independently; stream to consumer or assemble the asset.
5. `prefetch` assets (localization, data tables, fonts, small UI layouts) can
   be loaded at boot; `stream` assets (textures, BGM/voice, video refs) are
   consumed chunk-by-chunk or on demand. `video_ref` payloads are tiny and
   point to external movie files streamed by the video subsystem.

No footer scan, whole-file decompression, or central directory at EOF is
needed; a reader can fetch one chunk with a single positioned read.

### 6.3 Memory budget rationale

- Decoder scratch is bounded by one chunk: `stored_size <= uncompressed_size
  <= chunk_size` (validated structurally before reading). The verifier/reader
  therefore reads at most `chunk_size` bytes per chunk and bounds zlib output
  to the declared `uncompressed_size`.
- With the default `chunk_size = 256 KiB`, a double-buffered streaming decoder
  needs `2 × align_up(256 KiB, 16 KiB) = 512 KiB` of I/O scratch per active
  stream; six concurrent streams cost ~3 MiB plus their destination buffers.
  A 64 KiB-chunk profile lowers per-stream scratch to 128 KiB if latency is
  acceptable.
- If an asset is fully materialized (e.g. JSON table, font file), the runtime
  allocates `align_up(logical_size, load_align)` and fills it chunk-by-chunk;
  the packer does not require the whole file in memory at once during packing
  or verification either (streaming file reads; bounded chunk buffers).
- Video data is never in the `.dgpack`; `video_ref` assets are ~100–300 bytes,
  so large movies do not inflate pack size or memory footprint.
- `metadata` for a typical 1k–10k asset port fits in a fraction of a MiB to a
  few MiB and can stay resident for the lifetime of the game.

### 6.4 Filesystem / deployment notes

- A single `.dgpack` file avoids thousands of tiny files on FAT32/exFAT or
  package installs; alignment padding keeps chunk extents page/sector friendly.
- Host development can use default 4 KiB alignment; PS4 release builds can use
  `--align 16k` or `--align 64k` without changing manifests or code.
- External videos referenced by `video_ref` live in a documented media root
  outside the pack (deployment/verification responsibility of `e04`/`d11`).

---

## 7. Tooling (`tools/assets/dgpack.py`)

Pure Python 3 (stdlib only), deterministic packer + parser/verifier/extractor.
Run `python tools/assets/dgpack.py <command> --help` for options.

```powershell
# Build a pack from a manifest (CLI options override manifest values)
python tools/assets/dgpack.py pack --manifest manifest.json --out game.dgpack
python tools/assets/dgpack.py pack --manifest manifest.json --out game.dgpack `
    --chunk-size 256k --align 16k --codec zlib

# List header + asset table (add --json / --chunks for machine-readable output)
python tools/assets/dgpack.py list game.dgpack
python tools/assets/dgpack.py list game.dgpack --json --chunks

# Verify structure, layout, chunk CRCs, asset CRCs and SHA-256
python tools/assets/dgpack.py verify game.dgpack --json

# Verify while extracting logical assets to a directory
python tools/assets/dgpack.py extract game.dgpack --out extracted
python tools/assets/dgpack.py extract game.dgpack --out extracted --path loc/en.json
```

CLI exit codes: `0` success, `1` manifest/pack/verification/extract error (message
on stderr, `dgpack: error: ...`), `2` argparse usage error. `--json` output is
UTF-8 JSON printed to stdout with `ensure_ascii=False`.

Python API (`import dgpack`): `load_manifest`, `pack`, `read_pack`,
`verify_pack`, `extract_pack`, `pack_to_dict`, plus constants/struct formats.

### 7.1 Synthetic fixture and tests

`tests/assets/synthetic_fixture.py` deterministically generates fake source
assets (no game data) covering textures/atlas, audio, `video_ref`, data table,
localization (UTF-8 Japanese), fake font bytes, UI layout, text, extension type,
zero-length asset, store chunks, zlib chunks, incompressible fallback and all
flag/load-align variants. `tests/assets/fixtures/synthetic.dgpack` is the
committed 14-asset/21-chunk pack (`86,152` bytes, SHA-256
`f39472e068584c32f10407e128f9caffcc42f956b193552c5c5eb9ff4d325ee6` on
Python 3.12.10 / zlib 1.3.1), accompanied by `fixtures/README.md`.

Tests (`tests/assets/test_dgpack.py`, stdlib `unittest`) cover: fixture
verify/list/extract; documented byte offsets; deterministic packing; CLI
overrides; inline text + Unicode paths + empty asset/pack; corruption detection
(payload bit flips, truncation, trailing bytes, bad magic/version, index CRC
tampering, re-signed manifest/record tampering, corrupt zlib stream); manifest
validation (types, paths, codecs, flags, alignment/chunk sizes, file/directory
conflicts); and error paths.

```powershell
python tests/assets/synthetic_fixture.py --work-dir build/dgpack_fixture `
    --pack tests/assets/fixtures/synthetic.dgpack
python -m unittest discover -s tests/assets -p "test_*.py" -v
```

---

## 8. Reader contract for `d03` / C++ runtime

At the time this specification was written (2026-12-29), task `d03` was still
open/unclaimed on the board, so no C++ `src/assets/` reader existed to
cross-check against. The following contract is written so `d03` can implement
the reader directly from §5 and `docs/formats/dgpack.md`:

- Parse header with explicit little-endian integer loads (e.g. `read_u16_le`,
  `read_u32_le`, `read_u64_le` or `memcpy` into packed members); do not rely on
  host struct padding/alignment or direct unaligned casts.
- Validate `magic`, version `(1,0)`, `header_size`, `flags`, limits, table
  offsets and file bounds before allocating or indexing using header counts.
- Read metadata bytes `[64, metadata_end)`, compute CRC-32 with `0x3C..0x3F`
  zeroed, compare `index_crc32`.
- Parse asset records and string table; validate contiguity, ascending UTF-8
  paths, path rules, chunk ranges, `chunk_count` derivation, and chunk record
  layout invariants (§5.8). Use overflow-checked `offset + size`.
- API surface expected by `d03`: open/close (host file or PS4 file handle),
  `asset_count`, lookup by path (binary search works because paths are sorted),
  asset metadata (type, flags, codec, load_align, sizes, crc/sha), chunk count
  and chunk descriptors, `read_chunk(index, buffer, capacity)` / streaming
  iterator, `read_asset(path)` with optional verification, and error codes/strings.
- Optional zlib: `zlib` chunks decode via standard inflate (raw zlib wrapper
  RFC 1950). Enforce output limit `uncompressed_size` and reject truncated or
  trailing data. `store` chunks copy bytes directly.
- Integrity: `verify` operations check `stored_crc32`, `uncompressed_crc32`,
  `content_crc32`, `content_sha256`; normal loads may check per-chunk CRCs
  and/or asset digests depending on cost/PS4 profile.
- Endianness/alignment: PS4 x86-64 and host x86-64 are little-endian; readers
  must still use little-endian loads for portability. Allocate decode buffers
  aligned to `align_up(load_align, chunk_size)` as needed; chunk file offsets
  are already aligned to header `alignment`.
- `d03` documentation path: `docs/formats/dgpack.md` (wire quick reference)
  plus this spec. A synthetic fixture (`tests/assets/fixtures/synthetic.dgpack`)
  and generator are ready for C++ unit tests.

---

## 9. Versioning and compatibility

- `version_major = 1`, `version_minor = 0` is this specification. Readers
  reject other major versions (`!= 1`) and, in v1.0 tooling, other minor
  versions.
- Future backward-compatible revisions increment `minor` for additive fields
  only where reserved bits/fields permit; v1.0 readers reject unknown header
  flags, unknown asset flag bits, non-zero reserved fields, and unknown
  reserved type IDs. Type registry additions inside `0x0002..0x7FFF` are not
  made silently in v1.0 (extension range `0x8000..0xFFFF` is available today).
- Compression codec IDs `2+` are reserved for future codecs (e.g. zstd/Oodle);
  v1.0 supports only `0 = store`, `1 = zlib`. Adding a codec requires a format
  revision or negotiated support.
- Manifest format is versioned as `dgpack-manifest/1`.

---

## 10. Open assumptions / follow-ups

- **Confirmed in this repo/environment**: `dgpack.py` packs/lists/verifies/
  extracts the synthetic 14-asset, 21-chunk fixture; 21 unit/CLI tests pass on
  Python 3.12.10 / zlib 1.3.1. (See `reports/tasks/d12.md` for exact commands
  and outputs.)
- **Assumption to confirm (`c05`/`c08`)**: PS4 Orbis memory page granularity
  16 KiB and optimal streaming alignment; the format exposes `alignment` and
  `chunk_size` overrides so confirming different values does not change the
  spec.
- **Pending cross-check (`d03`)**: C++ reader implementation/tests; this spec
  supplies the binary contract, fixture, and test vectors. Once `d03` lands,
  its reader should be run against `tests/assets/fixtures/synthetic.dgpack`
  and a `--align 16k` multi-chunk pack.
- **Payload conventions (`e01`–`e09`, `d05`, `d06`, `d11`)**: exact byte
  headers for texture/audio/font-atlas payloads are owned by those pipelines;
  `dgpack` deliberately stores opaque payloads tagged with type IDs so those
  formats can evolve independently.
- **No original game files** were needed or inspected for this task; all
  verification uses synthetic data.
