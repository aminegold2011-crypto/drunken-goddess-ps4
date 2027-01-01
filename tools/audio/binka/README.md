# Vendored BINKA (UE Bink Audio 2 / `ABEU`) decoder

This directory contains the clean-room, open-source **vgmstream** BINKA decoder
sources used by `tools/audio/extract_audio.py` to decode the game's `ABEU`
(Unreal Bink Audio 2) SoundWave payloads.

## Provenance

Copied verbatim from `vgmstream/vgmstream` at commit
`cd98dc3337de202a7bf641a3e6e718546f1ecb99` (2026-12-29) and then built locally.
No proprietary RAD Game Tools / Bink SDK code or binaries are included.

| Local file | Upstream path | Notes |
| --- | --- | --- |
| `binka_dec.c` | `src/coding/libs/binka_dec.c` | Only change: `#include "../../util/bitstream_lsb.h"` -> `#include "bitstream_lsb.h"` |
| `binka_dec.h` | `src/coding/libs/binka_dec.h` | verbatim |
| `binka_transform.c` | `src/coding/libs/binka_transform.c` | verbatim |
| `binka_transform.h` | `src/coding/libs/binka_transform.h` | verbatim |
| `binka_data.h` | `src/coding/libs/binka_data.h` | verbatim |
| `bitstream_lsb.h` | `src/util/bitstream_lsb.h` | verbatim |
| `COPYING` | `COPYING` | vgmstream license / attribution notice |

Upstream: <https://github.com/vgmstream/vgmstream>

The vgmstream sources are distributed under a permissive ISC-style license
(see `COPYING`): permission to use, copy, modify, and distribute for any
purpose with or without fee is granted provided the copyright and permission
notices are retained.

## Local wrapper

`binka_wrap.c` is a small C ABI shim written for task `e03`. It exports:

- `binka_open(sample_rate, channels, mode)` (`mode == 1` selects `BINKA_UEBA`)
- `binka_frames(handle)` -> output frames per packet (1920 for 44.1/48 kHz)
- `binka_decode_packet(handle, src, src_len, float* dst)` -> raw float output
- `binka_decode_pcm16(handle, src, src_len, channels, int16_t* dst)` -> decodes
  one BINKA packet and converts the decoder's PCM16-like float output
  (`SFMT_F16`, +-32767 full scale) to signed 16-bit PCM via
  `clamp(lrintf(x), -32768, 32767)`, matching vgmstream's f16 -> s16 copy.
- `binka_reset_state(handle)`, `binka_close(handle)`

## Building

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File tools\audio\build_binka.ps1
```

or on Linux/macOS:

```sh
sh tools/audio/build_binka.sh
```

The build needs `clang-cl`, `cl`, or `gcc` on `PATH`. Outputs go to
`tools/audio/_build/` (`binka.dll` on Windows, `libbinka.so` elsewhere), which
is git-ignored; binaries are never committed.
