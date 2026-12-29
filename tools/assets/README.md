# Converted asset tooling (`.dgpack` v1.0, canonical d03 format)

Canonical format: [`docs/formats/dgpack.md`](../../docs/formats/dgpack.md)
(C++ reader in `src/assets/`, unit tests + deterministic fixture in
`tests/fixtures/dgpack/` and `tests/assets/test_dgpack.cpp`).

## Python tool

`tools/assets/dgpack.py` packs, lists, verifies and extracts `.dgpack` v1.0 bundles:

```sh
python3 tools/assets/dgpack.py pack tests/fixtures/dgpack/manifest.json -o out.dgpack
python3 tools/assets/dgpack.py list out.dgpack --json
python3 tools/assets/dgpack.py verify out.dgpack --json
python3 tools/assets/dgpack.py extract out.dgpack out_dir
```

`tools/assets/make_fixture.py` regenerates the deterministic synthetic fixture
(`tests/fixtures/dgpack/`), and `tools/assets/test_dgpack.py` runs the Python
fixture/CLI tests:

```sh
python3 tools/assets/make_fixture.py --check tests/fixtures/dgpack
python3 tools/assets/test_dgpack.py --fixture-dir tests/fixtures/dgpack
```

The previous d12 chunked-format prototype is superseded; its design document is
retained at `docs/formats/converted_assets.md` for provenance only.
