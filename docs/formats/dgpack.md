# `.dgpack` wire-format quick reference (v1.0)

Reader-focused companion to the normative specification in
[`converted_assets.md`](converted_assets.md). Source of truth for constants and
parser behavior: `tools/assets/dgpack.py`; synthetic test pack:
`tests/assets/fixtures/synthetic.dgpack`.

## File layout

```text
0x00                     Header (64 B)
0x40                     Asset table (N × 80 B)
0x40 + 80*N              Chunk table (M × 32 B)
0x40 + 80*N + 32*M       String table (S bytes; concatenated sorted UTF-8 paths)
metadata_end             start of padding to `alignment` (only when M > 0)
align_up(metadata_end, alignment)   Chunk 0 payload; later chunks follow at
                         align_up(previous_offset + previous_stored_size, alignment)
EOF                      exactly last chunk end (or metadata_end when M == 0)
```

All integers are **little-endian**, unsigned. No footer, no trailing padding.

## Header — 64 bytes (`<4sHHIIIIIIQQQII>`)

| Off | Size | Field | v1.0 rule |
|---|---|---|---|
| 0x00 | 4 | `magic` | bytes `44 47 50 4B` (`"DGPK"`, LE u32 `0x4B504744`) |
| 0x04 | 2 | `version_major` | `1` |
| 0x06 | 2 | `version_minor` | `0` |
| 0x08 | 4 | `header_size` | `64` |
| 0x0C | 4 | `flags` | `0x00000001` (bit0 = SHA-256 digests present; others zero) |
| 0x10 | 4 | `asset_count` N | `<= 1,000,000` |
| 0x14 | 4 | `chunk_count` M | `<= 64,000,000` |
| 0x18 | 4 | `chunk_size` | power of two, `4096..16777216` (default `262144`) |
| 0x1C | 4 | `alignment` | power of two, `4096..1048576` (default `4096`) |
| 0x20 | 8 | `asset_table_offset` | `== 64` |
| 0x28 | 8 | `chunk_table_offset` | `== 64 + 80*N` |
| 0x30 | 8 | `string_table_offset` | `== chunk_table_offset + 32*M` |
| 0x38 | 4 | `string_table_size` S | bytes; `metadata_end = string_table_offset + S <= file_size` |
| 0x3C | 4 | `index_crc32` | CRC-32 of `[0, metadata_end)` with bytes `0x3C..0x3F` zeroed |

## Asset record — 80 bytes (`<IIHHHHIIQQII32s>`)

| Off | Size | Field | Rule |
|---|---|---|---|
| 0x00 | 4 | `path_offset` | contiguous cursor; starts at 0 |
| 0x04 | 4 | `path_length` | `1..1024` UTF-8 bytes |
| 0x08 | 2 | `type_id` | registered ID or `0x8000..0xFFFF`; `0x0002..0x7FFF` rejected |
| 0x0A | 2 | `flags` | bit0 `0x1` has_sha256 (mandatory), bit1 `0x2` prefetch, bit2 `0x4` stream; others zero |
| 0x0C | 2 | `codec` | `0` store, `1` zlib |
| 0x0E | 2 | `load_align_log2` | `0..21`, buffer alignment = `1 << value` (default 12 = 4096) |
| 0x10 | 4 | `first_chunk` | contiguous chunk cursor; starts at 0 |
| 0x14 | 4 | `chunk_count` | `0` if `logical_size == 0`; else `ceil(logical_size / chunk_size)` |
| 0x18 | 8 | `logical_size` | bytes of uncompresssed payload |
| 0x20 | 8 | `stored_size` | sum of this asset's chunk `stored_size` |
| 0x28 | 4 | `content_crc32` | CRC-32 of full logical payload (`0` if empty) |
| 0x2C | 4 | `reserved0` | `0` |
| 0x30 | 32 | `content_sha256` | SHA-256 of full logical payload (`SHA-256("")` if empty) |

## Chunk record — 32 bytes (`<QIIIHHII>`)

| Off | Size | Field | Rule |
|---|---|---|---|
| 0x00 | 8 | `file_offset` | alignment multiple; must equal canonical offset chain |
| 0x08 | 4 | `stored_size` | `> 0`; bytes on disk |
| 0x0C | 4 | `uncompressed_size` | `1..chunk_size` |
| 0x10 | 4 | `stored_crc32` | CRC-32 of stored bytes at `file_offset` |
| 0x14 | 2 | `codec` | `0` store, `1` zlib |
| 0x16 | 2 | `flags` | `0` |
| 0x18 | 4 | `uncompressed_crc32` | CRC-32 of decoded chunk bytes |
| 0x1C | 4 | `reserved0` | `0` |

## Format constants

- `MAGIC = "DGPK"`; version `1.0`; `HEADER_SIZE = 64`; `ASSET_RECORD_SIZE = 80`;
  `CHUNK_RECORD_SIZE = 32`.
- Codecs: `0 = store` (`stored_size == uncompressed_size`,
  `stored_crc32 == uncompressed_crc32`); `1 = zlib` (RFC 1950, packer level 6,
  only used when `stored_size < uncompressed_size`; otherwise chunk falls back
  to codec 0 even though asset codec stays 1).
- CRC-32 = IEEE/zlib CRC-32 (`zlib.crc32(data) & 0xFFFFFFFF`); SHA-256 standard.
- Registry: `0x0000 binary`, `0x0001 text`, `0x0010 texture`,
  `0x0011 texture_atlas`, `0x0020 audio`, `0x0030 video_ref`, `0x0040 data_table`,
  `0x0050 localization`, `0x0060 font`, `0x0061 font_atlas`, `0x0070 ui_layout`,
  `0x0080 shader`; `0x8000..0xFFFF` extension.
- Limits: N `<= 1,000,000`; M `<= 64,000,000`; path `1..1024` UTF-8 bytes;
  chunk_size power of two `4096..16 MiB`; alignment power of two `4096..1 MiB`;
  load_align power of two `1..2 MiB` (log2 `0..21`).

## Canonical layout invariants (reject if violated)

1. Header magic/version/header_size/flags/limits/exact table offsets valid;
   `file_size >= metadata_end`; read `[64, metadata_end)` and verify
   `index_crc32` over `[0, metadata_end)` with `0x3C..0x3F` zeroed.
2. String table: each asset path slice starts at the running cursor; total
   lengths `== string_table_size`; raw path bytes strictly ascending
   (`raw[i] > raw[i-1]`); valid UTF-8; path rules (relative, `/` separators, no
   empty/`.`/`..` segments, no backslash, no control or `<>:"|?*`, no segment
   ending `.` or space, no Windows reserved device names, no file/dir prefix
   conflict such as `a` + `a/b`).
3. Asset records: reserved zero; flags bit0 set and no unknown bits; codec 0/1;
   type registered or extension; `load_align_log2 <= 21`; `first_chunk` equals
   running chunk cursor; `chunk_count` matches `logical_size`/`chunk_size`;
   `logical_size == 0` implies zero chunks and zero stored size; final running
   chunk cursor `== chunk_count`.
4. Chunk records: reserved/flags zero; codec 0/1; `0 < sizes`;
   `uncompressed_size <= chunk_size`; canonical offsets:
   - `expected = align_up(metadata_end, alignment)` if `M > 0`, else
     `file_size` must equal `metadata_end`;
   - each `file_offset == expected`, `offset % alignment == 0`,
     `offset + stored_size <= file_size`;
   - update `expected = align_up(offset + stored_size, alignment)`;
   - after last chunk, `file_size == last_offset + last_stored_size`.
5. Per-asset chunk ranges: non-final chunks `uncompressed_size == chunk_size`,
   final chunk equals remaining bytes; sums of uncompressed sizes and stored
   sizes match asset record; all chunk codecs compatible with asset codec
   (store asset ⇒ all store chunks; zlib asset ⇒ store or zlib chunks).
6. Payload verification (`verify`/`extract` only): for each chunk read
   `stored_size` bytes at `file_offset`, check stored CRC; if codec 1 inflate
   bounded to `uncompressed_size` (reject truncated/trailing data or expansion
   beyond declared size); check uncompressed CRC; accumulate CRC-32 and SHA-256
   over logical bytes; compare `content_crc32` and `content_sha256`.

`list` checks metadata + layout (1–5) without touching payload bytes; `verify`
does 1–6; `extract` verifies while writing each logical asset.

## C++ reader checklist (d03 / runtime)

- Read 64-byte header and all metadata with explicit little-endian loads; do
  not cast raw buffers to packed structs (alignment/UB risk).
- Use `uint64_t` with overflow checks (`a > SIZE_MAX - b`) for all
  offset+size/file-size comparisons.
- Validate counts/limits and table offsets before indexing; reject unknown
  header flags/version, unknown asset flags, non-zero reserved fields.
- Check `index_crc32` before trusting tables; CRC-32 IEEE/zlib; SHA-256 optional
  for full verify.
- Keep asset paths sorted; binary search or build a hash map once.
- Chunk read bound: at most `chunk_size` bytes stored; decode output bounded to
  `uncompressed_size`; zlib inflate with end-of-stream check and no trailing
  bytes.
- Streaming API: open pack, map/load metadata, fetch chunk by index with
  positioned read (`pread` / PS4 file read), optional double buffer aligned to
  `align_up(chunk_size, load_align/alignment)`.
- Synthetic fixture `tests/assets/fixtures/synthetic.dgpack` (14 assets,
  21 chunks, 4096-byte chunks/alignment, logical 46718 B, stored 17458 B,
  file 86152 B, index CRC `0xCE2430DE`, file SHA-256
  `f39472e068584c32f10407e128f9caffcc42f956b193552c5c5eb9ff4d325ee6`) and
  `tests/assets/synthetic_fixture.py` provide known-good/known-bad test data.
