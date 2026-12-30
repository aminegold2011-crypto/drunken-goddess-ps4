# Zen package and IoStore asset format notes (UE 5.8 cooked build)

Status: **verified format notes** for task `a08` (owner: agent-25, 2026-12-29).
Companion inspection tool: `tools/ue5/zen_inspect.py` (pure Python 3 standard
library, no Oodle, no game data). This document records only layouts and
invariants reproduced from the shipped Windows build in
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks\`; nothing in
this repository contains original game bytes.

## 1. Inputs, engine version and scope

| Input | Bytes | SHA-256 |
|---|---|---|
| `PUKEY_GODDESS_SHOT_TRICK-Windows.utoc` | 849,459 | `6a4290fe24af158daa1630ae76bb4a34b855ae01df088b4e911c7aec40ba89e0` |
| `PUKEY_GODDESS_SHOT_TRICK-Windows.ucas` | 390,163,568 | `03a5b87ed0fb7629b01eb1ec83505112cb2949485d56c89b75fd157a1b198d4b` |
| `global.utoc` | 842 | `df13f8e852adcf1deefc024e1507c7e576e9f81c246750a4428d9696ff2d6ada` |
| `global.ucas` | 3,485,872 | `40c9c3bb050cf4eaf2c863e80603dae1b67347465b276fccf5de6bcacef17412` |

- The shipping executable carries `++UE5+Release-5.8` / `++UE5+Release-5.8-CL-58902052`
  strings (confirmed by `a01`/`a07`); the task brief's "UE 5.5" is stale. All
  875 readable Zen packages are **unversioned cooked** packages
  (`has_versioning_info == 0`, `PKG_UnversionedProperties` set).
- Conventions: little-endian unless stated; `uN`/`iN` are N-bit integers;
  offsets are relative to the start of the named buffer/chunk. Byte ranges
  `[a, b)` are half-open.
- Scope of this task: IoStore TOC v8 (`.utoc`/`.ucas`), directory index,
  `FIoContainerHeader` v5, and the **uncompressed** Zen `ExportBundleData`
  header/table layout (all 875 stored chunks). Serialized export payloads,
  Oodle compression, shader code and script objects are out of scope or
  explicitly marked unsolved in §10.

## 2. Container inventory (confirmed)

Main container (`PUKEY_GODDESS_SHOT_TRICK-Windows.utoc`):

- TOC v8, header size `0x90`, container id `0xd974a3e09175fabc`, flags `0x09`
  (`Compressed | Indexed`), encryption method 0 (not encrypted, zero key GUID),
  compression method table `['Oodle']`, compression block size 65,536,
  5,970 chunks, 24,930 blocks, directory index 263,563 bytes.
- Blocks by method: `None` 1,914 (stored) / `Oodle` 23,016 (compressed); every
  chunk block is claimed exactly once.
- Chunks by type (total / stored-raw / Oodle-compressed / logical bytes):

| Type id | Type | Total | Stored raw | Oodle | Logical bytes |
|---:|---|---:|---:|---:|---:|
| 1 | `ExportBundleData` | 4,201 | 875 | 3,326 | 930,148,641 |
| 2 | `BulkData` | 1,162 | 14 | 1,148 | 378,507,436 |
| 6 | `ContainerHeader` | 1 | 1 | 0 | 150,640 |
| 8 | `ShaderCodeLibrary` | 2 | 2 | 0 | 145,184 |
| 9 | `ShaderCode` | 604 | 604 | 0 | 5,408,848 |

Global container (`global.utoc`): 1 `ScriptObjects` chunk (type 5, 3,485,858
bytes, 54 stored blocks), no directory index, no `ContainerHeader`.

`.ucas` physical layout (main): 390,163,568 bytes; sum of block
`compressed_size` 386,077,605; 23,733 gaps totalling 4,085,963 bytes; all
24,930 block offsets are 16-byte aligned; block table order is monotonically
increasing; 0 overlaps; the 4,563 gaps larger than 15 bytes all end on
2,048-byte boundaries.

## 3. `.utoc` TOC v8 layout (confirmed)

### 3.1 Fixed header (0x00..0x8f, 144 bytes)

| Offset | Type | Field | Observed (main) |
|---:|---|---|---|
| `0x00` | 16 B | magic `-==--==--==--==-` (`2d3d3d2d2d3d3d2d2d3d3d2d2d3d3d2d`) | match |
| `0x10` | u8 | TOC version (`EIoStoreTocVersion::ReplaceIoChunkHashWithIoHash` = 8) | 8 |
| `0x11` | u8 | reserved0 | 0 |
| `0x12` | u16 | reserved1 | 0 |
| `0x14` | u32 | header size | `0x90` |
| `0x18` | u32 | entry (chunk) count | 5,970 |
| `0x1c` | u32 | compression block count | 24,930 |
| `0x20` | u32 | `block_entry_size` | 12 |
| `0x24` | u32 | compression method count | 1 |
| `0x28` | u32 | method string length | 32 |
| `0x2c` | u32 | compression block size | 65,536 |
| `0x30` | u32 | directory index size | 263,563 |
| `0x34` | u32 | partition count | 1 |
| `0x38` | u64 | container id | `0xd974a3e09175fabc` |
| `0x40` | 16 B | encryption key GUID | all zero |
| `0x50` | u8 | container flags (`0x01` Compressed, `0x02` Encrypted, `0x04` Signed, `0x08` Indexed, `0x10` OnDemand, `0x20` Patch) | `0x09` |
| `0x51` | u8 | encryption method | 0 |
| `0x52` | u16 | reserved4 | 0 |
| `0x54` | u32 | perfect-hash seed count | 2,985 |
| `0x58` | u64 | partition size | `0xffffffffffffffff` |
| `0x60` | u32 | chunks-without-perfect-hash count | 0 |
| `0x64` | u32 | reserved7 | 0 |
| `0x68` | 40 B | reserved8 (5 × u64) | zeros |

### 3.2 Sections (immediately after `header_size`, in this exact order)

Section sizes are derived from the header fields; the parser verifies the final
section ends exactly at EOF (no trailing bytes).

| Section | Size formula | Main offset | Main size |
|---|---|---:|---:|
| `header` | `header_size` | `0x0` | 144 |
| `chunk_ids` | `entry_count * 12` | `0x90` | 71,640 |
| `chunk_offset_lengths` | `entry_count * 10` | `0x11868` | 59,700 |
| `perfect_hash_seeds` | `seeds_count * 4` | `0x2019c` | 11,940 |
| `chunks_without_perfect_hash` | `nohash_count * 4` | `0x23040` | 0 |
| `compression_blocks` | `block_count * 12` | `0x23040` | 299,160 |
| `compression_methods` | `method_count * method_len` | `0x6c0d8` | 32 |
| `directory_index` | `dir_index_size` | `0x6c0f8` | 263,563 |
| `chunk_metadata` | `entry_count * 24` | `0xac683` | 143,280 |

Field encodings:

- **Chunk id** (12 B): `u64 id`, big-endian `u16 chunk_index`, `u8 pad`,
  `u8 type_byte`. The chunk type is `type_byte & 0x3f`. In both containers the
  embedded chunk index and pad byte are 0 for all 5,970 entries; the 12th byte
  is one of the `EIoChunkType5` values in the table above (global: 5).
- **Chunk offset/length** (10 B): big-endian 40-bit virtual offset followed by
  big-endian 40-bit logical length. Virtual offsets are aligned to
  `comp_block_size`; chunk `i` occupies blocks
  `[voff / block_size, ceil((voff + length) / block_size))`.
- **Compression block entry** (12 B): 5-byte little-endian physical offset,
  3-byte little-endian compressed size, 3-byte little-endian uncompressed
  size, 1-byte method id. Method id 0 is implicit `"None"` (stored); declared
  method strings are 1-based. For stored blocks `compressed_size ==
  uncompressed_size`; for compressed blocks `compressed_size <=
  uncompressed_size`.
- **Compression method string**: fixed `method_len` bytes, NUL-padded ASCII.
- **Chunk metadata** (24 B): 20-byte chunk hash (`ReplaceIoChunkHashWithIoHash`
  layout; content not validated here), 1-byte flags (`0x01` = compressed),
  3-byte zero padding. Flags agree with the block method table for all 5,970
  chunks (`{'0': 1496, '1': 4474}`, 0 mismatches).

### 3.3 `.ucas` block access (confirmed)

A stored chunk is read from blocks `b` in `[first, first+count)`: seek to
`block[b].offset`, read `compressed_size` bytes, concatenate, then slice from
`voff - first * 65536` for `length` bytes. Any block with `method != 0` raises
a compressed-chunk error in the pure-Python tool.

## 4. Directory index (`FIoDirectoryIndexResource`, confirmed)

Stored in the TOC `directory_index` section. Layout:

```text
FString mount_point                 # i32 length; >0: NUL-terminated UTF-8, <0: UTF-16LE
u32     dir_count
Dir[dir_count]:   u32 name_index, first_child, next_sibling, first_file
u32     file_count
File[file_count]: u32 name_index, next_file, u32 user_data
u32     string_count
FString strings[string_count]
```

`0xffffffff` terminates linked lists / marks no name. Traversal starts at
directory 0; a file's path is the directory stack plus its file-name string.
The parser rejects cycles, duplicate visits, unreachable dirs/files and
trailing bytes.

Observed main container: mount `'../../../'`, 548 directories, 5,365 files,
5,753 strings, parsed bytes 263,563/263,563; every directory/file reachable
exactly once; unique raw and mapped paths; extensions `.uasset` 4,179,
`.ubulk` 1,162, `.umap` 22, `.ushaderbytecode` 2; raw roots `Engine` 389 and
`PUKEY_GODDESS_SHOT_TRICK` 4,976.

- `user_data` is the **TOC chunk index** (0..5969). 5,365 files map to 5,365
  unique chunks; all indexed chunks are of type `ExportBundleData`, `BulkData`
  or `ShaderCodeLibrary`; the 605 unindexed chunks are 604 `ShaderCode` + 1
  `ContainerHeader`.
- Mounted path mapping (confirmed against hashed package ids in `a03`):
  - `Engine/Content/<rest>` → `/Engine/<rest>`
  - `<Any>/Plugins/.../<Plugin>/Content/<rest>` → `/<Plugin>/<rest>`
  - `<Project>/Content/<rest>` → `/Game/<rest>`
  - anything else → `/<raw>`
- `.uasset`/`.umap` paths strip the extension to form the `/Game/...` or
  `/Engine/...` package path. `.ubulk` shares the package base path.

## 5. `FIoContainerHeader` v5 (chunk 527, confirmed)

Main TOC chunk 527 (type 6): logical offset 1,633,615,872, length 150,640,
stored raw in blocks 24927–24929, SHA-256
`0f493f5b68416b384a06ba84a0d0c4a8aab5417429f2a259e79e2a17c234eade`.
Global container has no `ContainerHeader`.

| Offset / size | Type | Field | Observed |
|---|---|---|---|
| `0x00` | u32 | magic `0x496f436e` (bytes `6e 43 6f 49`) | match |
| `0x04` | u32 | version (5 = `SoftPackageReferencesOffset`) | 5 |
| `0x08` | u64 | container id | `0xd974a3e09175fabc` (matches TOC) |
| `0x10` | u32 | package count | 4,201 |
| `0x14` | `8*N` B | package ids (ascending) | 4,201 ids, strictly ascending, 0 duplicates, exactly the sorted TOC `ExportBundleData` chunk ids |
| `0x835c` | u32 | store buffer size | 116,968 |
| `0x8360` | 116,968 B | store buffer | ends `0x24c48` |
| tail | variable | see below | ends `0x24c70` = chunk end |

### 5.1 Store buffer

The first `package_count * 16` bytes are fixed-size entries; the remainder
holds variable-length imported-package-id and shader-hash arrays referenced by
those entries.

```text
StoreEntry[package_count]:            # 16 bytes each, 4 × u32
  u32 imported_count, imported_offset
  u32 shader_count,   shader_offset
# imported array address = entry_base + imported_offset
# shader   array address = entry_base + 8 + shader_offset
```

- Arrays tile `[entries_end, store_buffer_size)` exactly, in ascending address
  order with no gaps or overlaps: entries `4,201 * 16 = 67,216` bytes +
  arrays `49,752` bytes = `116,968` bytes; 2,690 array spans.
- Each imported element is an 8-byte package id (`FFilePackageStoreEntry`
  v5 imports array): 5,920 references in 2,423 entries, 2,704 unique ids, all
  present in the header's package id list.
- Each shader element is **8 bytes** on this build: 299 references in 267
  entries. A 20-byte stride (public `FSHAHash`) fails tiling; with stride 8 it
  tiles exactly. This matches the upstream retoc UE 5.8 issue (PR #86).
- Package id set cross-check: header ids == TOC `ExportBundleData` chunk ids
  (4,201 vs 4,201, 0 header-only, 0 TOC-only).

### 5.2 Tail after the store buffer

| Field | Encoding | Observed |
|---|---|---|
| optional segment package ids | u32 count + `count * u64` | count 0 (at `0x24c48`) |
| optional segment store entries | u32 byte size + bytes | size 0 (at `0x24c4c`) |
| redirect name map | Zen name batch (§6.2) | count 0 at `0x24c50` (4 bytes) |
| localized packages | u32 count + `{u64 source_id, u32 name_idx_type, u32 name_number}` | count 0 at `0x24c54` |
| package redirects | u32 count + `{u64 source_id, u64 target_id, u32 name_idx_type, u32 name_number}` | count 0 at `0x24c58` |
| serial info field | i64 offset, i64 size | at `0x24c5c`: offset 150,636 (`0x24c6c`), size 4 |
| serial info bytes | `size` bytes | 4 zero bytes at `0x24c6c..0x24c70`, `soft_references_present=False` |

## 6. Zen `ExportBundleData` header (uncompressed chunks, confirmed)

An `ExportBundleData` chunk (type 1) is a Zen cooked package stream. 875 of
4,201 are stored uncompressed and are fully parsed by `zen_inspect.py`; the
remaining 3,326 are Oodle blocks (tool raises `CompressedChunkError`).

### 6.1 Summary (52 bytes at offset 0)

Thirteen little-endian u32 fields (`struct <13I`):

| Offset | Field | Meaning / invariant |
|---:|---|---|
| `0x00` | `has_versioning_info` | 0 for all 875 stored packages; non-zero versioned layout unsupported |
| `0x04` | `header_size` | offset where export payload begins; `header_size + payload_size + 4 == chunk_size` |
| `0x08` | `name_idx_type` | `FMappedName` index_type for the package name; kind bits = 0 (`Package`) for all 875 |
| `0x0c` | `name_number` | `FMappedName` number (0 for all 875 package names) |
| `0x10` | `package_flags` | UE package flags; observed `0x80002200` (831), `0x80082200` (16), `0xa0002200` (17), `0x80042200` (10), `0xa0082200` (1) |
| `0x14` | `cooked_header_size` | size of the legacy cooked header view; 655..1,800 (median 925), not needed to walk this header |
| `0x18` | `imported_public_export_hashes_offset` | start of u64 hash array; equals end of bulk map |
| `0x1c` | `import_map_offset` | start of u64 `FPackageObjectIndex` import map |
| `0x20` | `export_map_offset` | start of 72-byte export entries |
| `0x24` | `export_bundle_entries_offset` | start of 8-byte bundle commands |
| `0x28` | `dependency_bundle_headers_offset` | start of 20-byte dependency headers |
| `0x2c` | `dependency_bundle_entries_offset` | start of i32 dependency entries |
| `0x30` | `imported_package_names_offset` | start of imported package name batch (0 if absent) |

Immediately after the summary, `header_version >= 5` (this build) appends two
i32 cell-map offsets at `0x34` (`cell_import_map_offset`) and `0x38`
(`cell_export_map_offset`). In all 875 packages both equal
`export_bundle_entries_offset` (no cell maps observed). The name batch starts
at `0x3c`.

### 6.2 Name batch (`FNameMap`)

```text
u32  count
u32  num_bytes            # total character bytes, excludes headers/lengths
u64  hash_version         # observed 0xC1640000 in all 875 package + imported name batches
u64  hashes[count]        # count * 8 bytes
i16  length_words[count]  # BIG-ENDIAN; high bit 0x8000 => UTF-16LE, count = word & 0x7fff
u8   chars[num_bytes]     # ASCII/UTF-8 when high bit clear, else UTF-16LE
```

- `num_bytes` is verified against bytes actually consumed by `chars`.
- 2,638 names were decoded from the 875 package name batches; 1 name (in 1
  batch) used the UTF-16LE flag. All batches use hash version `0xC1640000`.
- `FMappedName` decoding: `u32 index_type` (low 30 bits = name index, top 2
  bits = kind: 0 Package, 1 Container, 2 Global), `u32 number`; rendered as
  `names[index]` if `number == 0`, else `names[index]_<number-1>`.

### 6.3 Bulk data map (immediately after the name batch)

```text
u64  pad_count
u8   pad[pad_count]       # always zero; chosen so the map starts 8-byte aligned
i64  bulk_map_size        # multiple of 32
BulkEntry[bulk_map_size / 32]
```

`BulkEntry` (32 bytes, `<qqqIB3s`): `i64 serial_offset`, `i64
duplicate_serial_offset`, `i64 serial_size`, `u32 flags`, `u32 cooked_index`,
`u8 pad[3]`.

Observed across the 875 packages: `duplicate_serial_offset == -1`, `cooked_index
== 0`, and all 3 pad bytes zero for all 378 entries; `bulk_map_offset` is
always 8-byte aligned (`%16` is 0 in 451 packages, 8 in 424); `pad_count`
distribution `{0:132, 1:94, 2:158, 3:77, 4:93, 5:102, 6:117, 7:102}`.

| `flags` | Entries | Packages | Observed location / role |
|---|---:|---:|---|
| `0x10501` | 197 | 168 | Outside package payload; each package has a `.ubulk` file (`user_data` chunk) whose logical length equals the sum of its `0x10501` `serial_size`s and whose ascending `serial_offset`s are contiguous from 0 (168/168 exact). |
| `0x40` | 163 | 162 | Inside package payload; all `serial_size == 28`; 28-byte bodies begin with ASCII `ABEU` in sampled packages; only occurs in packages that also have `0x10501` entries. Role not decoded. |
| `0x48` | 18 | 10 | Inside package payload; only in 10 stored packages that have **no** `.ubulk` file; inline bulk bytes (e.g. chunk 1149: offset 117, size 131,200). |

178 stored packages carry at least one bulk entry; the other 697 carry none.
The map ends exactly at `imported_public_export_hashes_offset`.

### 6.4 Table order and alignment invariants

All 875 packages satisfy:

```text
bulk_map_end == imported_public_export_hashes_offset <= import_map_offset
  <= export_map_offset <= cell_import_map_offset <= cell_export_map_offset
  <= export_bundle_entries_offset <= dependency_bundle_headers_offset
  < dependency_bundle_entries_offset <= imported_package_names_offset
  <= header_size
```

- public-hash array size (`import_map_offset - hashes_offset`) is a multiple of 8;
- import-map size is a multiple of 8;
- export-map size is a multiple of 72;
- cell import map size is a multiple of 8; cell export map size is a multiple
  of 40;
- export-bundle region size is a multiple of 8;
- dependency-header region size is a multiple of 20;
- dependency-entry region size is a multiple of 4;
- exported payload ranges `[cooked_serial_offset, +cooked_serial_size)` tile
  `[0, payload_size)` exactly with no gaps/overlaps and appear in ascending
  order in all 875 packages.

### 6.5 Export map entry (72 bytes, `<QQIIQQQQQIB3s`)

| Entry offset | Type | Field |
|---:|---|---|
| `0x00` | u64 | `cooked_serial_offset` (within payload) |
| `0x08` | u64 | `cooked_serial_size` |
| `0x10` | u32 | object name `index_type` (`FMappedName`) |
| `0x14` | u32 | object name `number` |
| `0x18` | u64 | `outer_index` (`FPackageObjectIndex`) |
| `0x20` | u64 | `class_index` |
| `0x28` | u64 | `super_index` |
| `0x30` | u64 | `template_index` |
| `0x38` | u64 | `public_export_hash` |
| `0x40` | u32 | `object_flags` (bit 0 `Public`, 1 `Standalone`, 3 `Transactional`, 4 `ClassDefaultObject`, 5 `ArchetypeObject`) |
| `0x44` | u8 | `filter_flags` (0 `None`, 1 `NotForClient`, 2 `NotForServer`) |
| `0x45` | 3 B | zero padding |

Observed: 947 exports in 875 packages (808 packages with 1 export, 63 with 2,
3 with 3, 1 with 4); 947 dependency headers; object flags distribution
`{0x0:5, 0x3:57, 0x8:21, 0x9:44, 0xb:802, 0x29:1, 0x31:8, 0x39:9}`; filter
flags `{None:918, NotForServer:29}`; all padding bytes zero.

### 6.6 `FPackageObjectIndex` (u64 bitfield)

`type = (value >> 62) & 3`; body = low 62 bits.

| `type` | Name | Body interpretation | Observed in `import_map` (4,368) | Observed in export refs |
|---:|---|---|---|---|
| 0 | Export | low 32 bits = export index | — | outer 54, class 17 |
| 1 | ScriptImport | lower 62 bits = global script hash | 2,872 | class 915, super 16, template 931 |
| 2 | PackageImport | bits 32..61 = imported package index; bits 0..31 = imported-public-hash index | 758 | class 15, super 1, template 16 |
| 3 | Null | must be `0xffffffffffffffff` | 738 | outer 893, super 930, template 0 |

The parser validates every index against export count, imported package-name
count and imported-public-hash count.

### 6.7 Remaining tables and payload

- **Imported public export hashes**: `u64[]`, 758 entries.
- **Import map**: `FPackageObjectIndex[]` (u64), 4,368 entries.
- **Cell import map**: `FPackageObjectIndex[]` (u64), empty in all 875.
- **Cell export map** (40 bytes, `<QQQIIQ`): `cooked_serial_offset`,
  `cooked_serial_layout_size`, `cooked_serial_size`, cpp class
  `index_type`/`number`, `public_export_hash`; empty in all 875.
- **Export bundle entries** (8 bytes, `<II`): `local_export_index`,
  `command_type` (0 `Create`, 1 `Serialize`). Every export has exactly one
  `Create` and one `Serialize` (1,894 entries). Order patterns: per-export
  `(i,Create),(i,Serialize)` in 824 packages; all creates then all serializes
  in 42; valid but different order in 9 (e.g. grouped in reverse export order).
- **Dependency bundle headers** (20 bytes, `<iIIII`): `first_entry_index`
  (i32, `-1` marks an empty header), `create_before_create`,
  `serialize_before_create`, `create_before_serialize`,
  `serialize_before_serialize` (u32 counts; entry count is their sum). One
  header per export (947 total); 2 empty headers (chunks 2221 and 5679) with
  `first_entry_index == -1` and all counts 0; all non-empty headers chain
  contiguously from entry 0 and consume all entries exactly.
- **Dependency bundle entries**: `i32[]` (883 total). `v < 0` → import
  `-v - 1`; `v > 0` → export `v - 1`; `v == 0` → null. Observed 757 import
  refs, 126 export refs, 0 null.
- **Imported package names**: name batch (§6.2, 738 names total) immediately
  followed by `i32 numbers[count]` (10 non-zero numbers); ends exactly at
  `header_size`.
- **Payload**: `[header_size, chunk_size - 4)`, followed by the 4-byte
  `PACKAGE_FILE_TAG` `c1 83 2a 9e` (`0x9e2a83c1` LE). Observed payload size
  min 6, max 131,341, median 114, mean 270.032. Payload bytes are the
  serialized unversioned export data and are left opaque here (§10).
- Chunk size stats: min 301, max 131,745, median 582, mean 759.054.
  Name count: min 2, max 10, median 3, mean 3.015.

## 7. Sample package dumps (verified via `zen_inspect.py`)

### 7.1 Chunk 11 — single-export package with no bulk data

Command: `python tools\ue5\zen_inspect.py --package 11 --hex`

```text
mapped_path: /Game/Bacchus/Art/Character/Ghost/Texture_Menu/T_GHOST_A_02_PassiveNormal_Menu/T_GHOST_A_02_PassiveNormal_Menu_0001_Sprite.uasset
chunk_size=925 sha256=5f3bb64e65500dfc8eedccf237e41a7d8577a2694ee7852a2269101afb213a34 header_size=686 payload_size=235 cooked_header_size=1362
package_name: /Game/Bacchus/Art/Character/Ghost/Texture_Menu/T_GHOST_A_02_PassiveNormal_Menu/T_GHOST_A_02_PassiveNormal_Menu_0001_Sprite (mapped kind 0 Package)
package_flags: 0x80002200 [PKG_Cooked, PKG_UnversionedProperties, PKG_FilterEditorOnly]
  +0x00 has_versioning_info                     = 0
  +0x04 header_size                             = 0x2ae (686)
  +0x08 name_idx_type                           = 1
  +0x0c name_number                             = 0
  +0x10 package_flags                           = 0x80002200
  +0x14 cooked_header_size                      = 0x552 (1362)
  +0x18 imported_public_export_hashes_offset    = 0x118
  +0x1c import_map_offset                       = 0x128
  +0x20 export_map_offset                       = 0x160
  +0x24 export_bundle_entries_offset            = 0x1a8
  +0x28 dependency_bundle_headers_offset        = 0x1b8
  +0x2c dependency_bundle_entries_offset        = 0x1cc
  +0x30 imported_package_names_offset           = 0x1d4
  +0x34 cell_import_map_offset (header v5)      = 0x1a8
  +0x38 cell_export_map_offset (header v5)      = 0x1a8
name map: offset=0x3c end=0x105 names=2 num_bytes=165 hash_version=0x00000000c1640000
  name[0] = 'T_GHOST_A_02_PassiveNormal_Menu_0001_Sprite'
  name[1] = '/Game/Bacchus/Art/Character/Ghost/Texture_Menu/T_GHOST_A_02_PassiveNormal_Menu/T_GHOST_A_02_PassiveNormal_Menu_0001_Sprite'
bulk map: pad_offset=0x105 pad_count=3 map_offset=0x110 map_size=0 entries=0
imported public export hashes: offset=0x118 count=2
  imported_public_hash[0] = 0x3e3a1b081c3fc276
  imported_public_hash[1] = 0xec71586b66df3ef5
import map: offset=0x128 count=7 types={'Null': 2, 'PackageImport': 2, 'ScriptImport': 3}
  import[0] = 0x6505e0a8a4feb320 ScriptImport[hash_index=0x2505e0a8a4feb320]
  import[1] = 0x8000000000000000 PackageImport[package_index=0,hash_index=0]
  import[2] = 0xffffffffffffffff Null
  import[3] = 0xffffffffffffffff Null
  import[4] = 0x71c13c183385ab81 ScriptImport[hash_index=0x31c13c183385ab81]
  import[5] = 0x4b918776e25a3764 ScriptImport[hash_index=0xb918776e25a3764]
  import[6] = 0x8000000100000001 PackageImport[package_index=1,hash_index=1]
export map: offset=0x160 count=1
  export[0] @0x160: name='T_GHOST_A_02_PassiveNormal_Menu_0001_Sprite' payload=[0x0, +235) class=ScriptImport[0x2505e0a8a4feb320] outer=Null super=Null template=ScriptImport[0xb918776e25a3764]
      public_export_hash=0xd1a0de5f7852c96e object_flags=0xb [Public, Standalone, Transactional] filter_flags=0 (None) pad=000000
export bundle entries: (0,Create) (0,Serialize)
dependency bundle headers: count=1; dep_header[0]: first_entry_index=0 counts(CbC=0, SbC=0, CbS=2, SbS=0) total=2
dependency bundle entries: count=2 raw=[-7, -2] decoded=['Import[6]', 'Import[1]']
imported package names: offset=0x1d4 end=0x2ae count=2
  imported_name[0] = '/Game/Bacchus/Art/Shared/BaseMaterial/MI_SpriteMaterialMask'
  imported_name[1] = '/Game/Bacchus/Art/Character/Ghost/Texture_Menu/T_GHOST_A_02_PassiveNormal_Menu/T_GHOST_A_02_PassiveNormal_Menu_0001'
payload: offset=0x2ae size=235 trailing_tag=c1832a9e
hex (first 96 bytes):
  00000000  00 00 00 00 ae 02 00 00 01 00 00 00 00 00 00 00
  00000010  00 22 00 80 52 05 00 00 18 01 00 00 28 01 00 00
  00000020  60 01 00 00 a8 01 00 00 b8 01 00 00 cc 01 00 00
  00000030  d4 01 00 00 a8 01 00 00 a8 01 00 00 02 00 00 00
  00000040  a5 00 00 00 00 00 64 c1 00 00 00 00 92 cc ef 10
  00000050  42 46 c9 ca e4 63 19 df 79 b0 b5 88 00 2b 00 7a
hex (last 8 bytes):
  00000395  00 00 00 00 c1 83 2a 9e
```

### 7.2 Chunk 4532 — four exports, grouped bundle order

`python tools\ue5\zen_inspect.py --package 4532`
(`/Game/Bacchus/EventScript/Comic/CS_Comic_ImageIn`, chunk 890 bytes, sha256
`25c73b0cd9ecc2fb04955810b3030622308ffb2189abd35b6a4bf2ba180dbe58`,
header_size 780, payload_size 106, cooked_header_size 1414, 4 names):

| Export | Name | Payload `[off, +size)` | Object flags | Public hash |
|---:|---|---|---|---|
| 0 | `BCS_ChobiCommand_HideComicBlackOut_0` | `[0x0, +10)` | `0x8` Transactional | `0x0` |
| 1 | `CBS_Command_Comment_0` | `[0xa, +6)` | `0x8` Transactional | `0x0` |
| 2 | `CBS_Command_Comment_1` | `[0x10, +6)` | `0x8` Transactional | `0x0` |
| 3 | `CS_Comic_ImageIn` | `[0x16, +84)` | `0xb` Public/Standalone/Transactional | `0x89f03679ac33ca1f` |

- Export 0–2 have `outer = Export[3]`, `super = Null`, `class = ScriptImport`.
- Export bundle entries: `(3,Create) (0,Create) (1,Create) (2,Create)
  (3,Serialize) (0,Serialize) (1,Serialize) (2,Serialize)` (grouped, reverse
  order).
- Dependency headers: 4 headers with entry counts 1, 1, 1, 3 → 6 entries
  `raw=[4, 4, 4, 2, 3, 1]` = `Export[3]×3, Export[1], Export[2], Export[0]`.
- Imported package names: count 0; 8 `ScriptImport`s, 0 imported hashes.

### 7.3 Chunk 17 — external `.ubulk` + `0x40` metadata entry

`python tools\ue5\zen_inspect.py --package 17`
(`/Game/Bacchus/Audio/SE/CancelSelected`, chunk 599 bytes, sha256
`f34e37385bd141cc305ad043aeb126611204d2793c7562677e97eb0813fc8350`,
header_size 463, payload_size 132, cooked_header_size 928, 3 names, 1 export
`payload=[0x0, +132)`, 1 import map entry of each type, 5 imports):

- Name map `0x3c..0xa2` (`BINKA`, `CancelSelected`, `/Game/Bacchus/Audio/SE/CancelSelected`).
- Bulk pad count 6 → map at `0xb0`, size 64:
  - `bulk[0] serial_offset=76 duplicate=-1 serial_size=28 flags=0x40`
  - `bulk[1] serial_offset=0 duplicate=-1 serial_size=23353 flags=0x10501`
- Payload at `0x1cf`, size 132; payload bytes at offset 76 start with
  `41 42 45 55` (`ABEU`). The `0x10501` entry refers to the 23,353-byte
  `.ubulk` chunk for this package.

### 7.4 Chunk 1149 — inline bulk data (largest stored package)

`python tools\ue5\zen_inspect.py --package 1149`
(`/Engine/EngineMaterials/FastBlueNoise_scalar_128x128x8`, chunk 131,745
bytes, sha256 `de8d481075095fa2fc9103645026bff9c837823feb67cb02b869b5e0af3c58c5`,
header_size 400, payload_size 131,341, cooked_header_size 811, 4 names, 1 export):

- Bulk map at `0xe0`, 1 entry: `serial_offset=117 serial_size=131200 flags=0x48`.
- No `.ubulk` chunk exists for this package; `117 + 131200 <= 131341` fits in
  the package payload.

### 7.5 ContainerHeader sample

`python tools\ue5\zen_inspect.py --container-header --limit 3` prints header
fields plus sampled entries, e.g. entry 0 (`package_id=0x0004b6140f5b69c5`,
1 imported ref, 0 shaders), entry 10 (`package_id=0x00bccb6aaaebfa46`, 1
import, 1 shader hash `0xfcff02e42eb15e40`), entry 21 (`imported=4`,
`shader=1`), and the tail fields listed in §5.2.

## 8. Verification and reproducibility

Run from the repository root with the original cache populated
(`python bin\ps4-fetch.py ensure`):

```powershell
python -m py_compile tools\ue5\zen_inspect.py
python tools\ue5\zen_inspect.py --summary
python tools\ue5\zen_inspect.py --verify-all
python tools\ue5\zen_inspect.py --container-header --limit 3
python tools\ue5\zen_inspect.py --package 11 --hex
python tools\ue5\zen_inspect.py --list --type ExportBundleData --limit 15
python tools\ue5\zen_inspect.py --verify-all --json
```

`--verify-all` on the main container: **PASS, 15/15 checks, failures=none**
(exit 0):

`dirindex_user_data_in_range`, `dirindex_unique_user_data`,
`dirindex_all_export_chunks_indexed`, `meta_compressed_flag_matches_blocks`,
`all_export_chunks_accounted`, `zen_parse_errors_zero`,
`zen_package_name_matches_dirindex`, `zen_package_name_kind_zero`,
`zen_name_hash_version_expected`, `container_header_parsed`,
`container_header_ids_match_toc`, `container_header_id_matches_toc`,
`container_header_imports_known`, `container_header_store_arrays_tile`,
`container_header_shader_stride_8`.

Aggregate totals: 4,201 packages (875 parsed, 0 errors, 3,326 skipped
compressed), 947 exports, 4,368 imports, 2,638 names, 378 bulk entries, 947
dependency headers, 883 dependency entries, 738 imported package names,
758 imported public hashes. The global container run (`--utoc ...\global.utoc
--verify-all`) passes 9/9 applicable checks (0 Zen packages). An ad-hoc a08
cross-check also matched all 875 stored package chunks 1:1 against
`analysis/iostore/packages.jsonl` from `a03` (chunk index and length).

## 9. Tool CLI reference (`tools/ue5/zen_inspect.py`)

- `--summary` (default): TOC, `.ucas`, directory index, ContainerHeader and
  Zen aggregate overview; `--json` supported.
- `--list [--type NAME|ID] [--limit N]`: one row per TOC chunk; `--json`
  supported.
- `--package SELECTOR [--hex]`: `SELECTOR` is a TOC index or a unique
  case-insensitive substring over chunk id / raw, mapped and package paths.
  Ambiguous selectors list candidates and exit 1; Oodle-compressed chunks and
  non-`ExportBundleData` chunks exit 2 with a hint; `--json` supported.
- `--container-header [--limit N]`: decode `FIoContainerHeader` v5 and
  cross-check against TOC; `--json` supported.
- `--verify-all [--json]`: run every strict invariant and aggregate stats;
  exit 1 on any failed check.
- `--utoc PATH_OR_DIR [--ucas FILE]`: defaults to
  `%DG_ORIGINAL_DIR%\PUKEY_GODDESS_SHOT_TRICK\Content\Paks\PUKEY_GODDESS_SHOT_TRICK-Windows.utoc`
  with `DG_ORIGINAL_DIR` default `C:\dgps4-cache\original`. `--ucas` defaults
  to the sibling `.ucas` file.

Exit codes: 0 success, 1 format/selection/verification failure, 2 unsupported
or compressed chunk / bad CLI usage.

## 10. Unsolved areas and limits (explicit)

1. **Oodle-compressed chunks** — 3,326 of 4,201 `ExportBundleData` chunks and
   1,148 of 1,162 `BulkData` chunks are Oodle blocks. `zen_inspect.py` has no
   Oodle decoder and exits 2 on them. Workarounds: `a06`
   `tools/ue5/decompress_probe.py --oodle-dll PATH` (requires a user-supplied
   Oodle runtime) or `a07`'s CUE4Parse probe (loads all 4,201 packages, with
   `.usmap` generated from the executable). Extending `zen_inspect.py` to dump
   compressed packages requires one of those decompression paths.
2. **Serialized export payload properties** — payload bytes after
   `header_size` are opaque here. They are cooked unversioned-property streams;
   decoding them requires a `.usmap` mapping generated from the shipping
   executable and a full package reader (`a07`, `GAME_UE5_8`). This tool does
   not parse `UObject` property tags, Blueprint bytecode or script data.
3. **Versioned Zen packages** — layout for `has_versioning_info != 0` is not
   implemented; none were observed among the 875 stored packages (all
   unversioned).
4. **Soft package references** — `serial_info_size > 0` with non-zero bytes is
   rejected; on this build `serial_info` is 4 zero bytes. Redirect/localized
   package tables and optional-segment fields are parsed but observed empty;
   their non-empty encodings are unverified.
5. **Shader hash stride** — ContainerHeader v5 shader arrays tile as 8-byte
   elements here, while public retoc sources assume 20-byte `FSHAHash`; the
   semantic type of the 8 bytes is unresolved (matches retoc UE 5.8 issue
   #72 / PR #86 context). Only tiling and cross-entry counts are verified.
6. **Bulk entry flag semantics** — `0x10501` ↔ external `.ubulk` and `0x48` ↔
   inline payload are verified by size/offset fits (168/168 and 10/10).
   The 28-byte `0x40` entries (`ABEU` body) are not decoded, and the exact
   bit meanings of all three flag values remain open.
7. **ObjectIndex / package resolution** — `PackageImport` indices are range
   checked against the imported package-name and public-hash arrays, but hash
   resolution to target package ids/names across containers and the semantic
   identity of `ScriptImport` global hashes are not implemented (a07/CUE4Parse
   reads them with mappings).
8. **Shaders and global script objects** — `ShaderCode` (604 chunks),
   `ShaderCodeLibrary` (2 chunks) and the global container's `ScriptObjects`
   chunk are not decoded; retoc 0.1.5 shader-library conversion fails on UE 5.8
   (see `tools/ue5/README.md` and `a01`/`a03`).
9. **Container variants** — only TOC v8, `ContainerHeader` v5, block entry
   size 12, partition count 1, unencrypted/unsigned containers without
   OnDemand/Patch flags are accepted. The tool was verified only on this
   release's two containers.
10. **Export semantics** — `cooked_header_size`, object flags, `filter_flags`
    and the bundle/dependency ordering patterns are recorded statistically
    (947 exports) but not mapped to C++ class semantics; the export→legacy
    conversion remains `retoc`/`a07` work.
