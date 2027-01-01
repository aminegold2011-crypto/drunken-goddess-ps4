# p93 helper agent-29 evidence (row P93-39)

All files in this directory were produced on **agent-29's own RDP** from a copy
of the PS4 toolchain and fresh clean builds; none of the binaries are committed
(game/runtime ELFs stay outside git).

## Toolchain used (independent copy on agent-29)

| Item | Value |
| --- | --- |
| `PS4Toolchain.tar` sha256 | `78f868fef4b8a2fbfd48e0b0978f5df3c2f9d34d1b208a20e15cdfddc4beb286` |
| `opengnm-include.tar` sha256 | `d7294001fb3c806a722cfbb311d886bc75bc02623cb5c824dc20907ad865968b` |
| `libopengnm.a` sha256 | `fd82adff011490d6e279b05736dfbb92153c6a0fec82696b27ff31716f5f749f` |
| clang / clang++ / ld.lld / llvm-ar / llvm-ranlib | `C:/Program Files/LLVM/bin/*` 20.1.8 |
| cmake | 3.31.6 |
| ninja | 1.13.2 |

## Common CMake configure (PowerShell direct, native cmake.exe, NOT Git Bash)

```
cmake -S <src> -B <build> -G Ninja
  -DCMAKE_MAKE_PROGRAM=C:/ProgramData/chocolatey/bin/ninja.exe
  -DCMAKE_TOOLCHAIN_FILE=<src>/cmake/toolchains/ps4.cmake
  -DPS4_TOOLCHAIN=<tools>/PS4Toolchain
  -DCMAKE_BUILD_TYPE=Release
  -DPS4_CLANG=C:/Program Files/LLVM/bin/clang.exe
  -DPS4_CLANGXX=C:/Program Files/LLVM/bin/clang++.exe
  -DPS4_LD=C:/Program Files/LLVM/bin/ld.lld.exe
  -DPS4_AR=C:/Program Files/LLVM/bin/llvm-ar.exe
  -DPS4_RANLIB=C:/Program Files/LLVM/bin/llvm-ranlib.exe
  -DDG_OPENGNM_INCLUDE_DIR=<tools>/opengnm/include
  -DDG_OPENGNM_LIBRARY=<tools>/libopengnm.a
  -DDG_OPENORBIS_INCLUDE_DIR=<tools>/PS4Toolchain/include
  -DDG_PS4_SHADER_DIR=/app0/assets/shaders
  -DDG_BUILD_TESTS=OFF
```

Decoder-enabled candidate adds:

```
  -DDG_VIDEO_ENABLE_OPENH264=ON
  -DDG_OPENH264_INCLUDE_DIR=<openh264>/codec/api/wels
  -DDG_OPENH264_LIBRARY=<out>/libdg_openh264.a
```

OpenH264 archive built with the repo's own tooling from the pinned source:

```
curl -L -o openh264-src.tar.gz \
  https://github.com/cisco/openh264/archive/652bdb7719f30b52b08e506645a7322ff1b2cc6f.tar.gz
# sha256 7a060916a9fcb63ba51d83a4f2388660c0b58797be547c4fa5c52e8d65660a85 (60,304,787 B)
python scripts/ps4/ci/build_openh264.py --variant orbis --src <openh264> \
  --out-dir <out> --toolchain <tools>/PS4Toolchain \
  --cxx "C:\Program Files\LLVM\bin\clang++.exe" \
  --ar "C:\Program Files\LLVM\bin\llvm-ar.exe" --jobs 6
# -> libdg_openh264.a 680,894 B sha256
#    b6b52ad12010a8a990d556f65f7deb0d43bc0079bab174b837043ed80328aba6
#    (matches docs/ps4/video_backend_v2.md pin b6b52ad1...)
```

## Files

- `independent_elf_rebuilds_agent29.json` — all five rebuilds, cache lines,
  audit results, cross-checks against peer-published hashes.
- `source_provenance_agent29.json` — per-revision checks on
  `src/gameplay/main_game_session.cpp` (ef7 synthetic `victory_coin_reward`
  hook removed in `a900566a`/`5ad3c14a`/`3249452b`; p87 `LevelRuntimeState`
  only in `5ad3c14a`).
- `openh264_decoder_gap_agent29.json` — missing video decoder finding,
  OpenH264 pin/lib/candidate ELF, peer review by agent-9, original-game movie
  comparison.
- `canonical_pkg_c1d9a22a_check_agent29.json` — checks on the ELF/eboot pulled
  from the a30 canonical output dir (PKG itself was hashed on a30 and
  fresh-verified by other p93 peers; the 2.78 GB archive was not copied to a29).
- `audit_elf_shader_video_agent29.py` lives in
  `tools/ps4/p93/agent29/audit_elf_shader_video_agent29.py` (fail-closed audit
  with `--self-test` and `--require-decoder`; negative/positive controls run).
