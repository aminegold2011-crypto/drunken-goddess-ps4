# Vendored `stb_truetype.h`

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

## Why it is vendored

- Permissive license compatible with the clean-room port; no code from the
  original game or any third-party engine SDK is involved.
- One self-contained header (C99/C++), no build system, no OS font APIs, no
  external libraries; compiles with MinGW GCC, Clang and the OpenOrbis clang
  toolchain.
- Deterministic antialiased glyph coverage (8-bit alpha) and metrics suitable
  for the d05 atlas/rasterizer.

## Integration notes

- Exactly one translation unit defines `STB_TRUETYPE_IMPLEMENTATION`
  (`src/ui/font_face.cpp`, immediately before `#include <stb_truetype.h>`).
- `src/ui/CMakeLists.txt` adds this directory as a **private** include path of
  `dg_ui`; headers under `src/ui/` do not include `stb_truetype.h`, so the
  dependency stays an implementation detail.
- The upstream file is unmodified. To upgrade: replace the file, update the
  version/size/hash above, rebuild `dg_ui_tests` and regenerate the sample PPM
  hashes in `reports/tasks/d05.md` if rasterization changed.
- The example/test `main()` snippets near the top of the header are wrapped in
  `#if 0` upstream and are not compiled; only the library implementation is
  emitted by `font_face.cpp`.
