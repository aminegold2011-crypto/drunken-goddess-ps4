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

## Manifest builder (`build_manifest.py`)

`tools/assets/build_manifest.py` merges converter fragments
(`dg.asset-fragment/1`) into a validated `dg.asset-manifest/1` manifest,
assigns deterministic pack IDs/alignment, calls `tools/assets/dgpack.py pack`
for every pack, stages loose video files and can re-verify the result:

```sh
# Build packs + manifest (repeat --fragment for every converter, any order)
python3 tools/assets/build_manifest.py \
  --fragment tests/fixtures/manifest_builder/fragments/core.json \
  --fragment tests/fixtures/manifest_builder/fragments/textures.json \
  --fragment tests/fixtures/manifest_builder/fragments/fonts.json \
  --fragment tests/fixtures/manifest_builder/fragments/audio.json \
  --fragment tests/fixtures/manifest_builder/fragments/video.json \
  --fragment tests/fixtures/manifest_builder/fragments/localization.json \
  --fragment tests/fixtures/manifest_builder/fragments/gameplay.json \
  --out build/assets/manifest.json --build-id fixture-v1 --verify

# Verify an existing tree without rebuilding (validator --root --verify-payloads
# + dgpack.py verify + manifest/pack index cross-check)
python3 tools/assets/build_manifest.py --manifest build/assets/manifest.json --verify
python3 tools/ps4/validate_asset_manifest.py build/assets/manifest.json \
  --root build/assets --verify-payloads
```

Fragment schema, alignment/codec/pack rules, CLI options and per-converter
handoff commands (`e01`-`e08`) are documented in
[`docs/formats/asset_fragment.md`](../../docs/formats/asset_fragment.md).
Synthetic fixtures live in `tests/fixtures/manifest_builder/` and tests run
with:

```sh
python3 tests/assets/test_build_manifest.py -v
```

## Audio converter (`convert_audio.py`)

Task `x02`: converts e03's decoded WAVs into raw PCM s16le runtime payloads
(cache only) and emits metadata-only `analysis/audio/audio_fragment.json`
(890 game entries, streaming BGM/long Voice, ondemand SE/short Voice/ME):

```sh
python tools/assets/convert_audio.py
python tests/assets/test_convert_audio.py -v
python tools/assets/build_manifest.py \
  --fragment analysis/audio/audio_fragment.json \
  --out /tmp/dg_x02_check/manifest.json --verify --json
```

Conversion rules, path/cue mapping, loop/priority/residency policy, pack
budgets, exclusions and reproduce commands are documented in
[`docs/audio/audio_conversion.md`](../../docs/audio/audio_conversion.md).

## Flipbook animation atlases (`convert_flipbooks.py`, x09)

`tools/assets/convert_flipbooks.py` converts the 74 e05 Paper2D flipbook WebPs
into runtime RGBA8 atlas pages, `dg.anim-flipbook/1` descriptors and a
`dg.asset-fragment/1` fragment (committed metadata in `analysis/flipbooks/`,
payloads in `C:\dgps4-cache\analysis\flipbooks\`). See
[`docs/formats/flipbook_animation.md`](../../docs/formats/flipbook_animation.md)
and `analysis/flipbooks/README.md`; tests are in
`tests/assets/test_convert_flipbooks.py` (requires Pillow for WebP cases).

## Model/material converter (`convert_models.py`)

`tools/assets/convert_models.py` (task x08) validates the e05 static-mesh GLBs and material
params JSON from the derived cache (`C:\dgps4-cache\analysis\models`), emits byte-identical
GLB copies + normalized material JSON + catalog/index under the cache runtime directory, and
writes the committed `analysis/models/model_fragment.json`:

```powershell
python tools\assets\convert_models.py
python tests\assets\test_convert_models.py -v
python tools\assets\build_manifest.py --fragment analysis\models\model_fragment.json `
  --out $env:TEMP\dg_x08_manifest\manifest.json --verify --json
```

Fragment entries: 89 `raw/glb` (`models/static/<slug>`) and 265 `data/json` (263 materials,
catalog, index). The current d04/s06 runtime is 2D-only; see `analysis/models/README.md`
§ "Runtime asset conversion (task x08)" for counts, schema and runtime scope.
