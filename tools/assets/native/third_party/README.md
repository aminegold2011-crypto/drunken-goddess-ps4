# Vendored codec headers (task x01)

These single-file C/C++ libraries are vendored unmodified from their public
upstream releases so the native texture helper (`../texture_codec.cpp`) can be
compiled offline with only a host C/C++ compiler. They are used exclusively to
encode/decode texture pixels; no game content is stored here.

| File | Version | Upstream | License | Bytes | SHA-256 (vendored copy) |
| --- | --- | --- | --- | ---: | --- |
| `stb_image.h` | 2.34 | https://github.com/nothings/stb (`stb_image.h`) | Public domain / MIT (dual, see end of file) | 278,444 | `9f13d407801bf548693b63245e6364866ec37176836b2d2e2052541e8e85c5da` |
| `stb_dxt.h` | 1.13 | https://github.com/nothings/stb (`stb_dxt.h`) | Public domain / MIT (dual, see end of file) | 28,421 | `8f1a6cc3af7057679a36d32915aff15894521170bcdf95f47c101fdbb1f90500` |
| `bc7enc.c` | 2020-03-31 | https://github.com/richgel999/bc7enc | MIT or public domain (dual, see end of file) | 83,197 | `817bfa5d30a2c4702e8c387ebb5a69398034c95905f580a6b8cd4261da901058` |
| `bc7enc.h` | 2020-03-31 | https://github.com/richgel999/bc7enc | MIT or public domain (see `bc7enc.c`) | 3,065 | `6a129cd608eebf9f2796dd1ad4659f8c4fbe2a2ace371b728fc4ece92f449c90` |
| `bcdec.h` | 0.985 | https://github.com/iOrange/bcdec | MIT or public domain (dual, see end of file) | 79,427 | `c805f17b810f39b313db1e114ba329194189183fa68b7ecfd072eb3b88badfbe` |

## Usage in `texture_codec.cpp`

* `stb_image.h` (`STB_IMAGE_IMPLEMENTATION`, `STBI_ONLY_PNG`): decodes the
  extracted PNG (or PNG bytes piped on stdin) to 8-bit RGBA. Input is forced to
  4 channels; alpha is preserved or fully opaque for 3-channel sources.
* `stb_dxt.h` (`STB_DXT_IMPLEMENTATION`): BC1/DXT1 (`stb_compress_dxt_block`
  alpha=0, high quality) and BC3/DXT5 (`stb_compress_dxt_block` alpha=1, high
  quality), plus BC4 (`stb_compress_bc4_block`) and BC5 (`stb_compress_bc5_block`).
* `bc7enc.c` / `bc7enc.h`: BC7 encoder (modes 1/5/6/7, default perceptual
  weights for sRGB=true and `bc7enc_compress_block_params_init_linear_weights`
  for sRGB=false). Compiled as C, linked into the helper.
* `bcdec.h` (`BCDEC_IMPLEMENTATION`): independent decoder used **only** by the
  helper's `selftest` command to measure PSNR of every encoded format. It is not
  part of the conversion path.

## Local deviations

* `bcdec.h`: one stray leading byte before the opening `/*` comment was removed
  so the file starts with `2f 2a 20 62` (`/* b`). Body and license text are
  unchanged from v0.985. The table above lists the SHA-256 of the vendored copy.
* All other files are byte-identical to the upstream releases listed.

## Reproducing the helper

The converter compiles the helper on demand into a temp cache keyed by the
SHA-256 of `texture_codec.cpp` + these five files, runs `selftest`, then encodes;
no compiled binary is committed. Manual equivalent (MinGW-w64 on Windows):

```powershell
gcc -O2 -DNDEBUG -ffp-contract=off -c tools\assets\native\third_party\bc7enc.c -o bc7enc.o
g++ -O2 -std=c++17 -DNDEBUG -ffp-contract=off -static -I tools\assets\native `
  tools\assets\native\texture_codec.cpp bc7enc.o -o texture_codec.exe
.\texture_codec.exe selftest
```
