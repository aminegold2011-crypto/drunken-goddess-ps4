# Vendored stb headers

Single-header public-domain libraries from
[`nothings/stb`](https://github.com/nothings/stb), unmodified copies.

## `stb_truetype.h`

Single-header TrueType/OpenType font parser and rasterizer used by
`src/ui/font_face.cpp` (task `d05`).

| Field | Value |
| --- | --- |
| Upstream | <https://github.com/nothings/stb> (`stb_truetype.h`) |
| Source URL | <https://raw.githubusercontent.com/nothings/stb/master/stb_truetype.h> |
| Version | `v1.28` (reported in the header banner) |
| File size | 209,182 bytes |
| SHA-256 | `428cfe93520f2aed5e413a220b0db5bba5b17e2ebe5a64e4a8efa9eeeb67ec5f` |
| License | Dual public domain / MIT (see the end of `stb_truetype.h`) |

## `stb_image.h`

PNG/JPEG/etc. image loader used by `src/render/scene3d/image_io.cpp` and
`src/render/scene3d/scene3d_cli.cpp` for host capture/overlay image decoding
(task `p23`).

| Field | Value |
| --- | --- |
| Upstream | <https://github.com/nothings/stb> (`stb_image.h`) |
| Source URL | <https://raw.githubusercontent.com/nothings/stb/master/stb_image.h> |
| Version | `v2.30` (reported in the header banner) |
| File size | 283,010 bytes |
| SHA-256 | `594c2fe35d49488b4382dbfaec8f98366defca819d916ac95becf3e75f4200b3` |
| License | Public domain / MIT (see the end of `stb_image.h`) |

## `stb_image_write.h`

PNG writer used by `src/render/scene3d/image_io.cpp` to write host capture
frames (task `p23`).

| Field | Value |
| --- | --- |
| Upstream | <https://github.com/nothings/stb> (`stb_image_write.h`) |
| Source URL | <https://raw.githubusercontent.com/nothings/stb/master/stb_image_write.h> |
| Version | `v1.16` (reported in the header banner) |
| File size | 71,221 bytes |
| SHA-256 | `cbd5f0ad7a9cf4468affb36354a1d2338034f2c12473cf1a8e32053cb6914a05` |
| License | Public domain / MIT (see the end of `stb_image_write.h`) |

## Why they are vendored

- Permissive license compatible with the clean-room port; no code from the
  original game or any third-party engine SDK is involved.
- Self-contained headers (C99/C++), no build system, no OS APIs, no external
  libraries; compile with MinGW GCC, Clang and the OpenOrbis clang toolchain.
- Deterministic image I/O for host evidence capture (p23) and deterministic
  antialiased glyph coverage (8-bit alpha) and metrics for the d05 atlas.

## Integration notes

- `stb_truetype.h`: exactly one translation unit defines
  `STB_TRUETYPE_IMPLEMENTATION` (`src/ui/font_face.cpp`, immediately before
  `#include <stb_truetype.h>`). `src/ui/CMakeLists.txt` adds this directory as
  a **private** include path of `dg_ui`.
- `stb_image.h` / `stb_image_write.h`: `src/render/scene3d/image_io.cpp`
  defines `STB_IMAGE_IMPLEMENTATION` and `STB_IMAGE_WRITE_IMPLEMENTATION`;
  `dg_scene3d` exposes this directory as a `SYSTEM` include path.
- The upstream files are unmodified. To upgrade: replace the file, update the
  version/size/hash above, rebuild the relevant target, and regenerate the
  sample/capture evidence if output changed.
- The `stb_image.h` header comments mention iPhone/iOS PNG formats upstream;
  it contains no iOS-port code and is allowlisted as a vendor file in
  `tools/ci/audit_repo.py` (same as the existing asset-tool copy).
- The example/test `main()` snippets near the top of `stb_truetype.h` are
  wrapped in `#if 0` upstream and are not compiled; only the library
  implementation is emitted by `font_face.cpp`.
