# Native texture codec helper (task x01)

`texture_codec.cpp` is the deterministic C++17 encoder used by
`tools/assets/convert_textures.py`. It is compiled on demand into a temp cache
(`%TEMP%\dg_texture_codec_build\texture_codec_<source-hash16>.exe` on Windows,
or the directory passed with `--build-dir`) keyed by the SHA-256 of
`texture_codec.cpp` plus all files in `third_party/`. Only source is committed.

The Python orchestrator pipes each verified source PNG to the helper on stdin
(`--input -`) so non-ASCII file names (for example the Hiragana UI texture)
never pass through the Windows argv code page, and the bytes hashed against the
e01 inventory are the same bytes stb_image decodes.

## CLI

```text
texture_codec selftest
texture_codec convert --input PNG|- --output RAW --format FMT --mips N [--srgb 0|1]
```

* Formats: `bc1`, `bc3`, `bc4`, `bc5`, `bc7`, `rgba8`, `bgra8`, `r8`.
  (The game conversion maps PF_BC7→bc7, PF_DXT5→bc3, PF_DXT1→bc1,
  PF_BC5→bc5, PF_B8G8R8A8→bgra8, PF_G8→r8; `rgba8` and `bc4` are supported by
  the helper/library for runtime and test use but are not present in this
  inventory.)
* Mips: level 0 first, then `1..mips-1`, tightly packed. Level dimensions are
  `max(1, w >> level)`, `max(1, h >> level)`. Each next level is an exact-area
  box filter of the previous level with `(sum + count/2) / count` rounding.
  BC levels are `ceil(w/4) * ceil(h/4) * block_bytes`; block edges that extend
  past odd dimensions replicate the last valid column/row pixel.
* Channel layout: `rgba8` R,G,B,A; `bgra8` B,G,R,A; `r8` R only (1 byte per
  pixel); `bc4` R channel; `bc5` R and G channels (two BC4 blocks; Z is
  reconstructed by the shader as `sqrt(1 - x² - y²)`).
* BC1 uses the opaque 4-colour mode whenever all 16 block pixels have
  `A >= 128`; blocks with any `A < 128` use a 3-colour + transparent
  punch-through fallback. BC3 stores the alpha block (`stb_dxt.h` high
  quality). BC7 uses `bc7enc` default parameters, switching to linear
  perceptual weights when `--srgb 0`.
* Output on stdout is one JSON line: `ok, format, width, height, mip_count,
  bytes, blocks, bc1_punchthrough_blocks, alpha_min, alpha_max`.

## Build flags

`convert_textures.py` compiles `third_party/bc7enc.c` with the C compiler and
links `texture_codec.cpp` + the object with the C++ compiler, both with
`-O2 -DNDEBUG -ffp-contract=off`; Windows links `-static` so the helper is
self-contained. `CXX`/`CC` environment variables override compiler discovery
(`g++`/`clang++`/`c++` and `gcc`/`clang`/`cc`, plus MinGW fallback paths).

## Selftest

`selftest` builds synthetic 4×4 blocks for every format, encodes them, decodes
with the independent `bcdec.h` reference decoder and checks PSNR/alpha
thresholds. Expected JSON with the vendored versions:

```json
{"ok":true,"bc1_psnr":40.17,"bc1_vertical_psnr":40.17,"bc1_solid_psnr":52.90,"bc3_psnr":35.78,"bc4_psnr":28.67,"bc5_psnr":31.14,"bc7_psnr":51.14,"bc7_alpha_psnr":51.14}
```

Third-party provenance, versions, licenses and hashes are in
[`third_party/README.md`](third_party/README.md).
