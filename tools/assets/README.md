# `tools/assets` — `.dgpack` packer

`dgpack.py` packs converted runtime assets into a deterministic, chunked,
checksummed `.dgpack` archive (format v1.0) and provides `list`, `verify` and
`extract` commands. It uses only the Python 3 standard library.

- Normative format specification: `docs/formats/converted_assets.md`
- Reader quick reference: `docs/formats/dgpack.md`
- Synthetic fixture + tests: `tests/assets/`

```powershell
python tools/assets/dgpack.py pack --manifest manifest.json --out game.dgpack
python tools/assets/dgpack.py list game.dgpack --chunks
python tools/assets/dgpack.py verify game.dgpack --json
python tools/assets/dgpack.py extract game.dgpack --out extracted
```

PS4 alignment profiles are selected at pack time without changing manifests:
`--align 4096` (default/host), `--align 16384` (16 KiB page profile) or
`--align 65536` (streaming profile); `--chunk-size`, `--codec` override
manifest/root defaults. Never commit original game files; only manifests,
converted outputs outside git, and small synthetic fixtures belong here.
