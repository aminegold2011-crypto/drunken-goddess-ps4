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
