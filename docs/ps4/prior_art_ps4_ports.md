# Prior art: iHaiDeeZ PS4 ports (SMO/NX2Jaguar, ps4-kit, WinePS4)

Reviewed 2026-12-30 from the public repos (source only, no game data). These are
references for our own real port; nothing here changes our rules (no game in shared code,
say what is missing, no silent skips, original data stays out of git).

## Repos worth reading

| Repo | What it is | Why it matters to Drunken Goddess PS4 |
|---|---|---|
| `iHaiDeeZ/Super-Mario-Odyssey-PS4` (NX2Jaguar) | Switch ARM64 game statically lifted to C, linked for Jaguar, NVN replayed on Vulkan/RADV; source-only release | End-to-end pipeline shape, shader miss-record round trip, package/data ID checks |
| `iHaiDeeZ/ps4-kit` | Shared homebrew base: OpenOrbis clang 21 + libc++, runtime, Mesa RADV-on-GNM patches, Vulkan WSI, D3D12-on-vkd3d, D3D9, packaging/upload | Directly reusable host/runtime/GPU pieces for our PS4 target (p21/p22/p23/p24/p34/p66/p80) |
| `iHaiDeeZ/WinePS4` | Wine 11 on PS4, DXVK on RADV-on-GNM, D3D8-11, FFmpeg media, FAudio/XAudio2, DS4 as XInput | Concrete PS4 limits for a Windows UE5.8 shipping exe and an existing UE-on-PS4 proof point (fallback/benchmark path) |

## Concrete lessons

1. **Use a shared kit, not a one-off SDK layer.** `ps4-kit` is built on OpenOrbis (clang 21,
   libc++ 21, musl C runtime, `-march=btver2`) and supplies heap, stdio locking, `*at` file
   layer, thread stacks/priorities, crash log, profiler, RADV build with 37 PS4 Mesa patches,
   VideoOut presenter, and PKG/upload scripts. Anything we hand-roll in our PS4 service shell
   that the kit already has is a bug/risk (p28/p34/p66/p80).
2. **GNM is reached through Mesa RADV patched for PS4, plus a VideoOut WSI.** They report
   RADV-on-GNM with a presenter, a 32-bit index/vertex-fetch set of fixes, GS ring sizing, a
   flight recorder, GPU busy stats (`ac_ps4_get_gpu_busy`), and host-side host profiling. Our
   p21 `.sb` path and p67 shader bank can cross-check against this instead of treating GNM as
   undocumented territory; p79 (UE5.8 material -> GNM study) should read `ps4-kit/gpu/`.
3. **Raster setup matters for fill/blend-heavy 720p/1080p UI and 2D.** Patch 0036 sets the PS4
   raster config to all 8 render backends (Bonaire default reached 4), with an
   `RADV_PS4_RASTER=0` switch. Our 2D UI-heavy game (p22/p24) should measure GPU ms/frame with
   both settings, not guess gains.
4. **Shader misses must be recorded and fed back, never dropped silently.** NX2Jaguar ships an
   empty valid shader pack first, records misses with bound state, translates on the PC, packs
   and compiles pipelines into a driver cache. The same loop fits our `.sb`/PSBC bank: record
   missing variants on real runs/emulator, rebuild offline, and keep a clear "what is missing"
   counter/log (matches our no-silent-skip rule).
5. **Pipelines must be precompiled/cached to avoid hitches.** Measured on ReXGlue ports: new
   pipeline creation caused ~150 freezes of 100-800 ms in minutes; leaving the draw out until
   the pipeline exists, lower-priority creation threads, and setting `MESA_SHADER_CACHE_DIR`
   before device creation removed them. Our GNM/PSBC pipeline should set caches up front (p21/p34).
6. **Package and data belong together.** Their `nx2j.id` stores game ID and SHA-256s of the
   library, module images and RomFS index; console refuses mismatched game/build. Our v2 bundle
   builder (p30/p66/p84) should embed an equivalent manifest hash check rather than trust
   filenames.
7. **PS4 memory/process limits for UE5.** WinePS4 reports a PS4 app gets **7 processes and
   ~1 GiB of memory total**, and UE5 on PS4 is run with D3D11 (not D3D12/Vulkan), fewer worker
   threads, and thread stacks reduced from 11.5 MiB to 2 MiB. Even though our target is a
   native rebuild, these are realistic budgets for p34/p81 and for sizing UE-derived runtime
   allocations in the host/PS4 port.
8. **Unreal-specific optimizations proven on PS4/ports** (`ps4-kit/docs/rexglue-ports.md`):
   - skip UE's depth pre-pass on PS4 only if measurements show CPU draw cost dominates;
   - occlusion queries answered for real without stalling the render thread (Switch Gears:
     -25-28% draws, 23->26-27 fps);
   - repeat-draw shortcut keyed on shader-constant-only differences (validated at session start);
   - native implementations of small hot functions (memcmp/memcpy, FName map find, quaternion
     to matrix), hot-code link ordering, PGO only with console-trained profiles.
   For our 2D/3D mix these translate to p34 draw/pipeline batching and p81 baselines, not blind
   early adoption.
9. **Shader/D3D12 shortcut exists if we ever need a host harness.** `ps4-kit` has
   `ps4_d3d12` (vkd3d on RADV), `ps4_d3dcompile` (helper compiles HLSL on PC), and `ps4_d3d9`.
   We do not need vkd3d for the real port, but their `d3dcompile-helper.py` model is a good
   pattern for compiling our PSBC shaders on the PC with a console-side fallback/cache.
10. **Release hygiene.** SMO ships source only ("bring your own game"), no game data in repo,
    and keeps a no-game-names test for shared code. That matches our existing audit rules.

## Concrete actions for our board

- p21/p67: check ps4-kit Mesa patches and `RADV_PS4_RASTER`/shader-cache settings before final
  GNM ELF; record pipeline misses like NX2Jaguar's miss records.
- p79/p80: cite ps4-kit and WinePS4 findings in the UE5.8->GNM and OpenGNM research reports.
- p22/p24/p34: add GPU ms/frame + 8-backend A/B and pipeline-cache checks to perf baseline.
- p25/p26: WinePS4's FFmpeg/FAudio integration confirms codec and XAudio2 paths on PS4 are
  realistic; align p25 video and p26 audio smoke tests with their PS4 limits (memory, 7 procs).
- p28/p30/p66/p84: adopt manifest/hash binding and source-only release checks in PKG v2 tooling.

## Decision (2026-12-30, user directive)

- **WinePS4 is reference only, not a route.** The user rejected it as non-native.
- **Primary route: wave-5 native C++/GNM rebuild** — decompile the original exe, recover exact
  logic/data/UI/audio/video, compile native PS4 code with OpenOrbis, call PS4 APIs directly,
  render real GNM shaders via PSBC `.sb`, real assets, normal `eboot.bin` + PKG. No Wine, no
  Windows binary on console, no runtime CPU translation.
- **"Same engine" question is open as a feasibility question only:** PS4 and Windows are both
  x86-64 and the exe is monolithic, so running original UE5.8 engine machine code natively
  would require our own native PE loader + Windows API shim + D3D11/12-to-GNM shader/command
  translation (not Wine). SMO-PS4 could use existing lifters/runtime/shader translator;
  no public equivalent exists for Windows x64 UE5.8. Do not change course unless a spike on
  the exe's imports/D3D version/SM6 usage/UE5 features shows it is small and viable.

## Caveats

- These are third-party docs and claims; nothing here has been reproduced on our hardware.
  Treat numbers as their measurements, not ours, and cite the repo path/line when used.
- SMO and WinePS4 contain no game data and use OpenOrbis (no Sony SDK); licensing is MIT /
  LGPL-2.1 per repo. Do not copy code without keeping the license notice.
