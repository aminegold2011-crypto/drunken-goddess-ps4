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

## Texture converter (`convert_textures.py`, `derive_texture_semantics.py`; x01)

`tools/assets/convert_textures.py` converts the e01 extracted PNG cache
(`C:\dgps4-cache\analysis\textures`) into 1,101 runtime texture payloads
(1,035 `/Game/` Texture2D/Texture2DArray assets; 8 arrays flattened to 74
layers) and emits metadata-only `analysis/textures/texture_fragment.json`
(`dg.asset-fragment/1`, 843,707 B, sorted by path, deterministic). Formats:
PF_BC7→bc7, PF_DXT5→bc3, PF_DXT1→bc1, PF_BC5→bc5 (R,G), PF_B8G8R8A8→bgra8,
PF_G8→r8; 256-byte GPU-direct alignment; UI entries single-mip preload
priority 32 (`ui` pack), other textures ondemand priority 128 (`textures`
pack). Binary payloads stay in cache under
`C:\dgps4-cache\analysis\textures\runtime`.

The encoder is the C++17 helper `tools/assets/native/texture_codec.cpp`
(compiled on demand into temp cache, with vendored `stb_image`, `stb_dxt`,
`bc7enc`, `bcdec`; see `tools/assets/native/README.md`). sRGB flags come from
`analysis/textures/texture_semantics.json`, derived from the e09 render-probe
dump with `tools/assets/derive_texture_semantics.py`.

```sh
python tools/assets/derive_texture_semantics.py \
  --render-dump C:\dgps4-cache\tools\render_pipeline\render_dump_all.jsonl \
  --out analysis/textures/texture_semantics.json
python tools/assets/convert_textures.py --dry-run --json
python tools/assets/convert_textures.py --jobs 4
python tests/assets/test_convert_textures.py -v
python tools/assets/build_manifest.py \
  --fragment analysis/textures/texture_fragment.json \
  --source-root C:\dgps4-cache\analysis\textures\runtime \
  --out "$env:TEMP\x01_validate\assets\manifest.json" --build-id x01-check --verify --json
```

Full policy, format/mip/sRGB/path rules, exclusion table, budgets and
limitations are in
[`docs/rendering/texture_pipeline.md`](../../docs/rendering/texture_pipeline.md).
