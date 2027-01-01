# Legacy pak analysis artifacts (task a04)

Source file (not committed, lives in `C:\dgps4-cache\original\`):
`PUKEY_GODDESS_SHOT_TRICK/Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.pak`

- size: 592,471,391 bytes
- sha256: `5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb`
- footer magic `0x5A6F12E1`, pak version 12, one compression method slot: `Oodle`

## Files

- `pak_manifest.json` - metadata + all 4,633 entries (path, offset, header/data
  offsets, compressed/uncompressed sizes, compression method/index, SHA-1 from
  the local FPakEntry header, flags, block count/size, uncompressed SHA-1 check flag).
- `pak_summary.json` - footer/index layout, totals, compression/extension/area
  breakdowns, validation results and sampled offset checks.
- `pak_categories.json` - grouped file lists (fonts, configs, movies,
  localization, ICU data, descriptors, shader cache, plugin/engine/game areas).
- `pak_entries.tsv` - tab-separated flat listing of all entries with sizes,
  offsets, method, flags and SHA-1 (sorted by path).

Regenerate from the repo root:

```powershell
python tools\ue5\pak_legacy_parser.py
python tools\ue5\pak_legacy_parser.py --no-write      # validate only
python tools\ue5\pak_legacy_parser.py --list          # print all entries
```

## Observed pak v12 layout

All integer fields are little-endian. `FString` is an `int32` length (including
trailing NUL; positive = narrow, negative = UTF-16LE) followed by bytes.

### Footer (204 bytes, ends at EOF, at 592,471,187 = 0x23506493)

| field | type | value in this pak |
| --- | --- | --- |
| magic | u32 | `0x5A6F12E1` |
| version | i32 | `12` |
| index_offset | i64 | `592,148,378` (`0x234B779A`) |
| index_size | i64 | `76,402` |
| index_sha1 | 20 bytes | `09ba62b5289b7ac4907090467b4700026bd48fb8` (matches SHA-1 of index bytes) |
| compression method names | 5 x 32 bytes NUL-padded | slot 0 = `Oodle`, slots 1-4 empty |

No encrypted-index byte or 16-byte key GUID appears in this footer variant; the
index is plaintext and its SHA-1 matches. Method index 0 = uncompressed, index 1
= footer slot 0 (`Oodle`).

### Primary index (at footer.index_offset, length footer.index_size)

- `FString mount_point` = `../../../`
- `i32 num_entries` = 4633
- `u64 path_hash_seed` = `0x000000000c0d6196`
- `u32 has_path_hash_index` = 1; if set: `i64 offset`, `i64 size`, `20-byte sha1`
  = 592,224,780 / 135,227 / `04d959a109c42b18b2ce320f46f7472a3cad238c`
- `u32 has_full_directory_index` = 1; if set: `i64 offset`, `i64 size`, `20-byte sha1`
  = 592,360,007 / 111,163 / `8a159ea7d150c24889be3403f485458ba17017a8`
- `i32 encoded_entries_size` = 76,288, followed by that many bytes
- `i32 files_count` = 0 (no legacy `FPakEntry` array; encoded entries are used)

### EncodedPakEntries (76,288 bytes)

Directory entries store a byte offset into this blob. Each entry starts with a
`u32 header`:

- Uncompressed: `header == 0xE0000000`, then `u32 offset`, `u32 size` (12 bytes total).
- Compressed: bits 31..29 = `0b111`; bit 22 = 0; bits 4..0 = 0; bit 5 =
  "multi-block size table present" (true iff block_count > 1); bits 21..6 =
  block_count; bits 28..23 = compression method index (1 = Oodle). Then
  `u32 offset`, `u32 uncompressed_size`, `u32 compressed_size`; if block_count > 1,
  block_count `u32` per-block compressed sizes follow. Single-block entries omit
  the size table (compressed_size is the single block size).

Sorted encoded offsets tile the 76,288-byte blob without gaps.

### Local FPakEntry header (at each entry's absolute `offset`)

`i64 local_offset_field` (0), `i64 compressed_size`, `i64 uncompressed_size`,
`u32 method_index`, `20-byte SHA-1 of uncompressed data`, then if method != 0:
`i32 block_count` + `block_count * (i64 block_start, i64 block_end)` (offsets are
relative to the entry start, end-exclusive), then 5-byte trailer:
`u8 flags` (0 = unencrypted) + `u32 compression_block_size` (0 for uncompressed,
uncompressed size for single-block compressed, 65536 for multi-block).
File data begins at `offset + header_size`, where `header_size` is 53 for
uncompressed entries and `57 + 16 * block_count` for compressed entries.

### Secondary indexes

- Path hash index (135,227 bytes): `i32 count` (4633), then `count * (u64 hash,
  i32 encoded_offset)` (12 bytes each), then a directory/filename map:
  `i32 dirs` (275), each `FString dir`, `i32 nfiles`, each `FString name` +
  `i32 encoded_offset`. Parses exactly to its declared size.
- Full directory index (111,163 bytes): `i32 ndirs` (364), each `FString dir`,
  `i32 nfiles`, each `FString filename` + `i32 encoded_offset` into encoded
  entries. Parses exactly to its declared size.

There are 17 zero bytes between the end of the full directory index
(592,471,170 = 0x23506482) and the footer (592,471,187 = 0x23506493).

## Caveat

Oodle-compressed payloads are not decompressed by this parser (out of scope for
a04; see a06). The SHA-1 of compressed entries is read from the validated local
FPakEntry header, while all 3,041 uncompressed entries have their SHA-1
recomputed from file data and matched.
