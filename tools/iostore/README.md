# tools/iostore

`utoc_parser.py` is a self-contained Python 3 parser for UE5 IoStore TOC files at
`EIoStoreTocVersion = 8` (`ReplaceIoChunkHashWithIoHash`), written for task a02.

## Commands

```powershell
# parse one container and print all validation checks
python tools\iostore\utoc_parser.py parse <file.utoc> [--ucas file.ucas] [--manifest out.json] [--verify-raw-hashes]

# parse both shipped containers into analysis/iostore/
python tools\iostore\utoc_parser.py census --paks-dir <Paks dir> --out-dir analysis\iostore --verify-raw-hashes

# verify the bundled BLAKE3-160 implementation against test vectors
python tools\iostore\utoc_parser.py selftest
```

Importable API: `from tools.iostore.utoc_parser import parse_utoc, build_census, blake3_160,
UtocError, UnsupportedFeature, CHUNK_TYPE_NAMES`.

Supported: `FIoStoreTocHeader` v8 (0x90 bytes), `FIoChunkId`, `FIoOffsetAndLength`, perfect-hash
seeds/overflow tables, `FIoStoreTocCompressedBlockEntry`, compression method names, opaque directory index
range, and `FIoStoreTocEntryMeta` (24 bytes). Unsupported features (TOC versions other than 8, encrypted/signed/
on-demand/patch containers, non-zero EncryptionMethod, PartitionCount != 1, entry size != 12) raise
`UnsupportedFeature` with the parsed header fields instead of guessing.

Exit codes: 0 success, 1 validation failure, 2 I/O or malformed file, 3 unsupported feature.

---

# IoStore package/chunk index tools (task a03)

Pure-Python (stdlib only) extractor and verifier that map every cooked package in the
Drunken Goddess Reflux UE5 IoStore containers to its package id and chunks.

## Run

From the repository root (`repo/`), with the original cache at the default path
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks` (or pass `--paks-dir`):

```powershell
python tools\iostore\package_index.py
python tools\iostore\verify_package_index.py
```

`package_index.py` writes deterministic artifacts to `analysis/iostore/`:

| Artifact | Records | Size | Contents |
| --- | --- | --- | --- |
| `packages.jsonl` | 4201 | 2,347,718 B | One package per line, sorted by `package_path`. |
| `unindexed_chunks.jsonl` | 606 | 147,706 B | Main TOC chunks absent from the directory index plus the global ScriptObjects chunk. |
| `summary.json` | - | 37 KB | Container headers, directory index stats, chunk accounting, folder counts, ContainerHeader verification, source and artifact SHA-256 hashes. |

## `packages.jsonl` schema

```json
{
  "package_path": "/Game/Bacchus/Gameplay/MainGame/SkillItem/DA_SkillItemV2_0010",
  "package_id": "4cba7d48ac2877d6",
  "package_type": "uasset",
  "pak_path": "PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Gameplay/MainGame/SkillItem/DA_SkillItemV2_0010.uasset",
  "container_file": "PUKEY_GODDESS_SHOT_TRICK-Windows.utoc",
  "container_id": "d974a3e09175fabc",
  "chunks": [
    {"id": "d67728ac487dba4c00000001", "type": "ExportBundleData", "type_id": 1, "chunk_index": 0, "toc_index": 0, "offset": 454164480, "length": 3023, "compressed": true}
  ]
}
```

Packages with a sibling `.ubulk` file carry a second chunk, e.g.
`/Game/Bacchus/Art/Enviroment/Fab_Asset/Dices/Textures/T_FireNoise_Mask` has BulkData chunk
`8e4870f2e15fc33400000002` at `toc_index` 3421, offset 1249640448, length 172032.

* `package_path`: mounted UE package path without extension (`/Game/...`, `/Engine/...`, `/<Plugin>/...`).
* `package_id`: 16 lowercase hex digits; equals `CityHash64(lowercase(path).encode("utf-16-le"))` and
  the first 8 bytes (little-endian) of every chunk id belonging to the package.
* `chunks[].offset` / `chunks[].length`: logical IoStore chunk offset (block-grid address) and
  uncompressed byte length. Use the TOC compressed block table for physical `.ucas` offsets.
* `chunks[].toc_index`: index into the `.utoc` chunk id/offset-length/metadata arrays.

`unindexed_chunks.jsonl` records contain `container` (`main` or `global`), `container_file`,
`container_id`, `toc_index`, `id`, `type`, `type_id`, `offset`, `length`, `compressed`.

## Format facts confirmed on the release files

* `.utoc` version 8 (`EIoStoreTocVersion::ReplaceIoChunkHashWithIoHash`), 144-byte header, 5970 main
  TOC entries, 24930 compression blocks, 1 compression method (`Oodle`), 2985 perfect-hash seeds.
* Directory index (`FIoDirectoryIndexResource`) at TOC offset 442616, 263563 bytes, mount point
  `../../../`: 548 directories, 5365 files (4179 `.uasset`, 22 `.umap`, 1162 `.ubulk`,
  2 `.ushaderbytecode`), 5753 strings.
* `user_data` in each file entry is the TOC index. Pak paths map to mounts as:
  `Engine/Content/* -> /Engine/*`, `<Project>/Content/* -> /Game/*`,
  `*/Plugins/.../<Plugin>/Content/* -> /<Plugin>/*`.
* `ContainerHeader` chunk at TOC index 527 (150640 bytes, 3 stored blocks) parses as
  `FIoContainerHeader` v5: 4201 strictly ascending package ids equal to the directory-index package
  set; store-entry buffer 116968 bytes with 8-byte imported-package ids (5920 refs, 2704 unique) and
  8-byte shader-map hashes (299 refs); soft package references tail at offset 150636 (size 4, bool
  false, 4-byte UE bool).
* Chunk accounting: main 5970 = 4201 ExportBundleData + 1162 BulkData + 2 ShaderCodeLibrary
  + 604 ShaderCode + 1 ContainerHeader. Global container: 1 ScriptObjects chunk
  (`000000000000000000000005`, 3,485,858 bytes, 54 stored blocks).

## Verification

`verify_package_index.py` re-runs `build_artifacts()` in memory and requires byte-identical output,
then checks CityHash64 reference vectors, every package id, chunk fields against the source TOC,
complete chunk accounting, ContainerHeader parse, directory index counts, source/artifact SHA-256
hashes and the 10 MB artifact limit. It exits non-zero on any mismatch.

See `reports/tasks/a03.md` for the full task report, counts, hashes and handoff notes.
