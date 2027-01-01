# Full verified extraction artifacts (task `a13`)

Committed here are the small, deterministic manifest and summary produced by
`tools/ue5/extract_all.py` for the original Windows UE5 build. The extracted
game payloads (2,050,992,390 bytes, 10,604 files) live only in the cache at
`C:\dgps4-cache\extracted\full` and are never committed.

## Files

| File | Bytes | Records | SHA-256 |
|---|---:|---:|---|
| `manifest.part-000.jsonl` | 4,194,251 | 3,645 lines | `0be74b2177440b643d159a8b9504125b684bd83f47ec93b5d99e20c7d75444ac` |
| `manifest.part-001.jsonl` | 4,193,793 | 4,543 lines | `9803edada90463a2082f7dd680e6366155a44605335a093be009adf2ed51f2d1` |
| `manifest.part-002.jsonl` | 2,018,803 | 2,416 lines | `37e77af76a4402715d38ca14974ac14b20e6d08646c21e31a11d1eca82f3028d` |
| `summary.json` | 8,206 | - | `7c71d41e1af9506493b0875199912f924602e5911f6483e9808548c08fa82e5f` |

The manifest is split into deterministic line-boundary chunks of at most
4 MiB (`4,194,304` bytes) so no committed artifact exceeds the 5 MiB
repository hygiene limit. Concatenating the three parts in numeric order
reproduces the original 10,406,847-byte, 10,604-line canonical manifest
byte-for-byte (SHA-256
`e81eca7fcc3332decfbd75685e7379c4d8a8a7087845b7689e1f2459a2fa3772`). The
records are sorted by `output_path` and all artifacts are byte-identical
across reruns with the same inputs (`summary.json` too; timings are printed to
stdout only and are not embedded in either artifact).

`summary.json` records each part's file name, byte count, record count and
SHA-256 under `manifest.parts`, plus `manifest.sha256` (the canonical
concatenation hash), `manifest.bytes` total and `manifest.split` policy. The
pre-split single `manifest.jsonl` blob remains in git history (immutable under
the no-force-push policy) and is pinned as an advisory exemption in
`tools/ci/audit_repo.py`.

## Regeneration

From the repository root (`C:\dgps4-a26\repo` on agent-26):

```powershell
$env:PYTHONPATH = "C:\dgps4-cache\tools\pylibs"   # optional native blake3 1.0.12
python tools\ue5\extract_all.py `
  --oodle-dll C:\dgps4-cache\tools\oodle\extracted\bin\oodle-data-shared.dll `
  --out C:\dgps4-cache\extracted\full `
  --publish-dir analysis\extraction
```

`DG_OODLE_DLL` can replace `--oodle-dll`, and `DG_ORIGINAL_DIR` / `DG_EXTRACT_OUT`
can replace `--original` / `--out`. `--force` replaces a non-empty output
directory. The script refuses to write output inside the repository and
validates the five source containers against the committed `analysis/iostore`
and `analysis/pak` hashes before extracting.

The Oodle runtime DLL (`oodle-data-shared.dll`, 616,448 bytes, SHA-256
`1f28ffecd7ad1b75be89ea5a85ad74b4e7f998994d7dcf5f69eddfd3bca4aeb2` on agent-26)
is supplied by the caller and is not committed. Without the native `blake3`
package the script falls back to pure-Python BLAKE3 (correct but much slower).

## Observed result (agent-26, 2026-12-29)

| Group | Files/chunks | Bytes | Verification |
|---|---:|---:|---|
| IoStore main, directory-indexed | 5,365 | 1,308,801,261 | BLAKE3-160 = TOC meta hash: 5,365/5,365 |
| IoStore main, unindexed (604 `ShaderCode` + 1 `ContainerHeader`) | 605 | 5,559,488 | BLAKE3-160 = TOC meta hash: 605/605 |
| IoStore global (`ScriptObjects`) | 1 | 3,485,858 | BLAKE3-160 = TOC meta hash: 1/1 |
| Legacy pak | 4,633 | 733,145,783 | SHA-1 of raw stored bytes = on-disk header hash: 4,633/4,633 (1,592 Oodle decompressed, 3,041 stored) |
| **Total** | **10,604** | **2,050,992,390** | **0 failures, 0 hash mismatches** |

- Indexed IoStore breakdown: `.uasset` 4,179, `.ubulk` 1,162, `.umap` 22,
  `.ushaderbytecode` 2; chunk types `ExportBundleData` 4,201, `BulkData` 1,162,
  `ShaderCodeLibrary` 2.
- Pak breakdown: `Oodle` 1,592 entries, `None` (stored) 3,041 entries.
- Source container SHA-256 checks: 5/5 matched (`PUKEY_GODDESS_SHOT_TRICK-Windows`
  `.pak`/`.utoc`/`.ucas`, `global.utoc`/`.ucas`).
- Pak parser validation: footer magic, primary index SHA-1, path-hash index
  SHA-1, full directory index SHA-1, encoded entry contiguity, local headers
  4,633/4,633, block tables 1,592/1,592, stored entry SHA-1 3,041/3,041.
- Run time: 28.877 s first run / 28.041 s rerun (native `blake3`; Oodle block
  decompression included in the 28 s).

## Output layout under `--out`

```text
C:\dgps4-cache\extracted\full\
  pak\<pak-relative path>                         4,633 entries
  iostore\<pak-relative path>                     5,365 directory-index files
  iostore_unindexed\main\<toc:04d>_<chunk_id>_<type>.bin    605 chunks
  iostore_unindexed\global\<toc:04d>_<chunk_id>_<type>.bin    1 chunk
  manifest.part-000.jsonl
  manifest.part-001.jsonl
  manifest.part-002.jsonl
  summary.json
```

Unindexed chunk names use the 4-digit TOC index, 24-hex chunk id and chunk
type name (e.g. `0002_27bcecef68498eab00000009_ShaderCode.bin`;
`0000_000000000000000000000005_ScriptObjects.bin` in the global directory).

## Manifest record schema

Each JSONL line has: `path` (logical path; pak-relative path for indexed files,
chunk name for unindexed), `output_path` (relative to output root), `container`
(`iostore`, `iostore_unindexed_main`, `iostore_unindexed_global`, `pak`), `size`,
`sha256`, `sha1` and `blake3` (of the extracted plaintext bytes),
`source` and `verification`.

- IoStore `source`: `kind`, `indexed`, `container_file` (`.utoc`), `container_id`,
  `toc_index`, `chunk_id`, `chunk_type`, `chunk_type_id`, `logical_offset`,
  `length`, `compressed`, `compression_class`, `compression_methods`, `blocks`
  (`[physical_offset, compressed_size, uncompressed_size, method_index]`).
  `verification`: `algorithm: blake3-160`, `expected` (TOC meta hash),
  `actual`, `ok`.
- Pak `source`: `kind`, `indexed`, `container_file`, `directory_index`,
  `entry_offset`, `data_offset`, `header_size`, `stored_size`, `compression`,
  `compression_method_index`, `block_count`, `block_size`.
  `verification`: `algorithm: sha1-raw-stored-bytes`, `expected` (on-disk
  `FPakEntry` hash), `actual`, `ok`.

## Notes and limits

- Raw IoStore `.uasset`/`.umap` payloads are Zen cooked packages, not legacy
  packages; converting them is `extract_original.py extract-cooked` / downstream
  task scope. This runner extracts the exact stored payload bytes and verifies
  them against the container hashes.
- An independent post-run pass re-read all 10,604 files from disk (2,050,992,390
  bytes) and confirmed size + SHA-256 + SHA-1 + BLAKE3 against the manifest:
  0 bad.
- Re-running the command above reproduced byte-identical split manifest parts
  and `summary.json` hashes shown in the table (concatenated manifest SHA-256
  `e81eca7fcc3332decfbd75685e7379c4d8a8a7087845b7689e1f2459a2fa3772`).
