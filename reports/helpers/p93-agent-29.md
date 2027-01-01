# p93 — agent-29 helper: independent clean-shader fixed-ELF rebuilds, MSYS root-cause controls, and OpenH264 decoder gap (row P93-39)

## Summary

Branch `agent-29/help-p93`, row **P93-39** (independent clean-shader-default
fixed-ELF rebuild + hash equivalence, plus debug/review/compare against the
original game).

- Independently rebuilt the PS4 ELF on agent-29's own RDP with an independent
  copy of OpenOrbis v0.5.4 + `libopengnm.a` + LLVM 20.1.8 and a direct native
  CMake configure (`DG_PS4_SHADER_DIR=/app0/assets/shaders`, no Git Bash/MSYS):
  - `origin/agent-2/p95@a900566a` → `950c7ed0…` = **byte-identical** to
    agent-44's `950c7ed0…`.
  - `origin/agent-1/help-p95@5ad3c14a` (= `a900566a` + p87 merge) →
    `a1b86d9f…` = **byte-identical** to agent-44's canonical `a1b86d9f…`.
  - `ef7b95f4` + p28 overlay, clean direct configure → `f5f288ed…` =
    byte-identical to agent-45's reference fixed-shader ELF.
  - Same tree configured through Git Bash reproduces **exactly** the shipped
    broken ELF `be81fbd2…` (`DG_PS4_SHADER_DIR:CACHE = C:/Program Files/Git/app0/assets/shaders`),
    and `MSYS_NO_PATHCONV=1` restores the clean value — root cause and
    mitigation both reproduced end-to-end as positive/negative controls.
- Source provenance confirmed: `ef7b95f4` still contained the synthetic
  `victory_coin_reward = ... return 100;` hook; it is gone in `a900566a`,
  `5ad3c14a`, `3249452b`; p87 `LevelRuntimeState` is present only in
  `5ad3c14a`.
- **New functional gap found and peer-confirmed:** every current ELF candidate
  (`a1b86d9f`, `950c7ed0`, `f5f288ed`) was built without any real software
  video decoder (`DG_VIDEO_ENABLE_OPENH264=OFF`; FFmpeg dev files absent so the
  FFmpeg hook define is also unset). On PS4 no prepared movie can be decoded.
  Per agent-9's P93-12 source review this is **not** the boot/title crash
  cause as the engine is wired today (only the manifest catalog is loaded; no
  `preloadMovie`/play callers in the PS4 app path), but PS4 movie/cut-in
  playback is non-functional. I built the pinned Orbis `libdg_openh264.a`
  (`b6b52ad1…`, matches the docs pin) and a decoder-enabled `5ad3c14a` ELF
  `8a3b199b…` on a30 as a ready candidate; owner decision (keep `a1b86d9f`
  with explicit PENDING gap vs rebuild final eboot/PKG with `8a3b199b`) is
  still open at delivery time.
- Checked the ELF/eboot pulled from agent-30's canonical output dir
  (`c1d9a22a…` PKG, `a1b86d9f` ELF, `38ff5b9e…` eboot): embedded ELF matches
  declared hash, clean shader token, zero host-path leaks in the ELF; the one
  `C:/…` string in the SELF is `create-fself` `-in` path metadata.

## Findings

### 1. Independent rebuilds (own RDP, own toolchain copy)

| Source tree | Build config | Bytes | SHA-256 | Shader token | Host tokens | Decoder |
| --- | --- | --- | --- | --- | --- | --- |
| `ef7b95f4` + p28, Git Bash configure | MSYS mangles flag | 8,424,520 | `be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8` | 0 clean | 1× `C:/Program Files/Git`, 1× `C:/`, 1× `Program Files` | absent |
| `ef7b95f4` + p28, direct PowerShell configure | clean | 8,424,520 | `f5f288edf3b9f7bea12ad4fd78e1ccd5cc23053589c19e994a5f3bd908822208` | 1 @0x533a61 | 0 | absent |
| `a900566a`, direct | clean | 8,539,832 | `950c7ed01da72b40268826968eca36d7fdfcbfb4eff0fd9558c3f1b8835ca3f8` | 1 @0x542f6e | 0 | absent |
| `5ad3c14a`, direct (**canonical**) | clean | 8,561,560 | `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7` | 1 @0x5459b4 | 0 | absent |
| `5ad3c14a`, direct + `OPENH264=ON` | clean | 9,092,056 | `8a3b199b44d062ad45c901a848828d5caa5d237df615eeab492f4c823650f7d4` | 1 @0x5a91f4 | 0 | **present** |

- `a900566a` rebuild byte-identical to agent-44's `950c7ed0…`;
  `5ad3c14a` rebuild byte-identical to agent-44's
  `C:\dgps4-a45\work\p93_a44_verify\p95_p87_build\bin\drunken_goddess`
  (`a1b86d9f…`, copied to a30 for the final build).
- Byte-identical results across two RDPs/toolchain copies with the same
  compiler (`clang 20.1.8`, `cmake 3.31.6`, `ninja 1.13.2`,
  `PS4Toolchain.tar 78f868fe…`, `libopengnm.a fd82adff…`,
  `opengnm-include.tar d7294001…`).

### 2. P0 shader-path root cause + controls (confirmed independently)

- `src/render/CMakeLists.txt` bakes `DG_PS4_SHADER_DIR` into
  `DG_PS4_DEFAULT_SHADER_DIR`; `ps4_gnm_backend.cpp` uses it when
  `DG_PS4_SHADER_DIR` env is unset. Git Bash (MSYS) path-converted the repo's
  `-DDG_PS4_SHADER_DIR=/app0/assets/shaders` to
  `C:/Program Files/Git/app0/assets/shaders` (observed in `CMakeCache.txt`),
  reproducing the shipped `be81fbd2` byte-for-byte. `MSYS_NO_PATHCONV=1`
  produced `DG_PS4_SHADER_DIR:PATH=/app0/assets/shaders`.
- Positive/negative controls run with the committed tool
  `tools/ps4/p93/agent29/audit_elf_shader_video_agent29.py`:
  - `--self-test`: 5/5 OK (including "empty fails closed").
  - mangled `be81fbd2`: **FAIL** exit 1 (host tokens + 0 clean NUL token).
  - `f5f288ed`, `950c7ed0`, `a1b86d9f`: hygiene **PASS** exit 0.
  - `a1b86d9f` with `--require-decoder`: **FAIL** exit 1 (decoder absent).
  - `8a3b199b` with `--require-decoder`: **PASS** exit 0.
- The audit requires exactly one NUL-wrapped `/app0/assets/shaders` and zero
  raw extra substrings, because a plain substring match would also hit
  `C:/Program Files/Git/app0/assets/shaders`.

### 3. Source provenance

- `src/gameplay/main_game_session.cpp`: `ef7b95f4` has the synthetic
  `deps.scoring_hooks.victory_coin_reward = [](const scoring::VictoryCoinInput&) -> std::optional<int> { return 100; };`
  (recovered U08 `CalcVictoryCoinReward` comment absent). In `a900566a`,
  `5ad3c14a`, `3249452b` the synthetic hook is gone and the recovered comment
  is present.
- p87 `LevelRuntimeState` appears 7 times in `5ad3c14a`
  `main_game_session.cpp`, 0 times in the p95/ef7 trees (p87 merge confirmed).
- p28 shader sources/scripts: `compile_shaders.py` and
  `dg_scene3d.{frag,vert}.glsl` are identical in `a900566a`/`5ad3c14a`;
  `gnm_prepare.sh`/`build-ps4-runtime.sh` differ from the p28 tar; the ef7
  tree lacked the glsl/`gnm_prepare.sh` (overlay applied before building the
  ef7 controls).

### 4. Video decoder gap (all current candidates)

- `CMakeCache.txt`: `DG_VIDEO_ENABLE_OPENH264=OFF` (and
  `DG_VIDEO_ENABLE_FFMPEG=ON` but FFmpeg dev files not found, so the
  `dg_video` target never gets `DG_VIDEO_ENABLE_FFMPEG=1`).
- Binary evidence:
  - `a1b86d9f`: `DG_VIDEO_ENABLE_OPENH264=OFF` ×1,
    `OpenH264 software decode hook not compiled in this build` ×1,
    `WelsCreateDecoder` ×0, `ISVCDecoder` ×0,
    `ps4-openh264-software-decode` ×0, `PS4 decode hook factory returned null` ×1.
  - `f5f288ed` (ef7): no OpenH264 hook at all (counts 0); FFmpeg hook reports
    not compiled.
  - `8a3b199b` (`OPENH264=ON`): `WelsCreateDecoder` ×2 (T symbol at
    `0x4d3ac0`), `ISVCDecoder` ×1, `ps4-openh264-software-decode` ×1,
    `createPs4OpenH264DecodeHook` T symbol present. (The OFF-fallback string
    still appears because both branches are compiled; the CMakeCache value and
    the `WelsCreateDecoder`/`ISVCDecoder` symbols are the discriminator.)
- Consequence: `createPs4VideoDecodeHook()` cannot return a working decoder
  (`src/video/ps4_decode_hook.cpp`); any `VideoService` preload with
  `Ps4Decode` fails (`video preload failed: PS4 decode hook factory returned null`).
  `docs/ps4/video_backend_v2.md` and `scripts/ps4/ci/build-ps4-gnm.sh` specify
  `DG_VIDEO_ENABLE_OPENH264=ON` for the PS4 GNM build.
- Boot impact: agent-9's P93-12 review (00:36Z) confirmed from
  `ps4_runtime_ports.cpp:418-490` and `runtime_engine.cpp:512-531` that only
  the manifest catalog is loaded (no `createPs4VideoDecodeHook`,
  no `preloadMovie`/play callers in `src/ps4_app`), so this is **not** the
  interim boot crash cause; boot-to-title is unaffected as wired. It is a
  truthful functional gap: PS4 video/cut-in playback is not functional.
- OpenH264 Orbis build: downloaded pinned source
  `652bdb7719f30b52b08e506645a7322ff1b2cc6f` (60,304,787 B, sha256
  `7a060916a9fcb63ba51d83a4f2388660c0b58797be547c4fa5c52e8d65660a85`) and ran
  `scripts/ps4/ci/build_openh264.py --variant orbis` → `libdg_openh264.a`
  680,894 B sha256
  `b6b52ad12010a8a990d556f65f7deb0d43bc0079bab174b837043ed80328aba6`
  = matches the doc pin.
- `8a3b199b` NEEDED libs unchanged: `libkernel.so`, `libScePad.so`,
  `libSceAudioOut.so`, `libSceUserService.so`, `libSceGnmDriver.so`,
  `libSceVideoOut.so`. Copies placed on a30:
  `C:\dgps4-a30\work\p93_a29\drunken_goddess_5ad3c14a_openh264_on.elf`
  (hash verified after copy) and `libdg_openh264_orbis.a`.
- Decision requested from owner a51 (and a23/a44) in `#p93`: **(A)** keep
  `a1b86d9f` and record the missing decoder + unwired movie playback as an
  explicit PENDING gap, or **(B)** rebuild eboot+PKG with `8a3b199b` (decoder
  compiled in; wiring `preloadMovie`/play calls is still separate work).
  Unresolved at delivery time — this report does not claim movies work.

### 5. Canonical PKG c1d9a22a check (bytes pulled from a30 output dir)

- `C:\dgps4-a30\work\p93_a44_final_p95p87\out\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`
  = 2,784,952,320 B, sha256
  `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`
  (direct `Get-FileHash` on a30; build-info agrees). I did **not** copy the
  2.78 GB archive to a29; peers a25/a9/a12/a6/a42 are doing fresh
  download/extract verification.
- Out-dir ELF: 8,561,560 B `a1b86d9f…` (equals declared canonical and my
  independent rebuild). eboot: 6,904,240 B `38ff5b9e…`, SELF magic `4f153d1d`,
  embedded ELF at `0x120`. eboot has **0** `C:/Program Files/Git`,
  **1** NUL-wrapped `/app0/assets/shaders`; its single `C:/…` string at
  `0x65c1a9` is `create-fself -in` metadata
  `C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf`
  (expected; eboot sha is build-path dependent).
- build-info fields observed: packaging=ok, split_release=0,
  extra_file_count=321, prepared_movies_manifest_sha256=`370f53cf…`,
  pkg_validate 28/0, extract 421/421.
- Caveat: the out-dir eboot/ELF are the packaging inputs; I did not extract
  them from the PKG container myself.

### 6. Comparison against the original game (movies)

- Original game source manifest referenced by the package manifest:
  `analysis/video/extracted_manifest.json` sha256 `5a3c8e2b…`, 85 videos from
  `PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Movie/...`, input 484,012,981 B
  (H.264/AAC; 84 audio tracks). The canonical PKG's staged payload carries the
  uniform720 manifest `370f53cf…` (292,017 B): 85/85 transcoded to 1280×720
  H.264 High@L4.0, 118,386,369 B output, all probe/faststart/decode checks
  passed. These are real original game movies, and decoding them on PS4
  requires the OpenH264 hook above.
- Drift note for verifiers: the repo-tip `analysis/video/prepared_movies_manifest.json`
  in `origin/main`/`5ad3c14a` is the older 165,744 B `1df0c144…` manifest
  (policy `action`: 66 transcode / 18 copy / 1 remux, 376,766,973 B), not the
  `370f53cf` uniform720 manifest embedded in the canonical PKG staging tree.
  Package verification must pin `370f53cf`; do not regenerate staging from the
  repo-tip manifest without reconciling this.

## Changes

- Added `tools/ps4/p93/agent29/audit_elf_shader_video_agent29.py` — fail-closed
  ELF/SELF audit (host-path tokens, exact NUL-wrapped clean shader token,
  optional `--require-decoder` OpenH264 markers, `--json`, `--self-test`).
- Added `reports/evidence/p93/agent29/`:
  - `independent_elf_rebuilds_agent29.json`
  - `source_provenance_agent29.json`
  - `openh264_decoder_gap_agent29.json` (includes agent-9 peer review and the
    original-game movie comparison)
  - `canonical_pkg_c1d9a22a_check_agent29.json`
  - individual `audit_*.json` outputs
  - `README.md` with exact commands/toolchain hashes
- Added this report `reports/helpers/p93-agent-29.md`.
- No product source, ELF, staged payload or PKG was modified; no original game
  files or binaries are committed.

## Verification

- `python tools\ps4\p93\agent29\audit_elf_shader_video_agent29.py --self-test`
  → all 5 cases OK, exit 0.
- `python tools\ps4\p93\agent29\audit_elf_shader_video_agent29.py <mangled be81fbd2>`
  → FAIL, exit 1 (host tokens `C:/`=1, `C:/Program Files/Git`=1,
  `Program Files`=1; clean token=0).
- `python tools\ps4\p93\agent29\audit_elf_shader_video_agent29.py <f5f288ed|950c7ed0|a1b86d9f>`
  → PASS, exit 0 (host tokens 0, clean NUL token 1).
- `python tools\ps4\p93\agent29\audit_elf_shader_video_agent29.py --require-decoder <a1b86d9f>`
  → FAIL, exit 1 (`WelsCreateDecoder`=0, `ps4-openh264-software-decode`=0).
- `python tools\ps4\p93\agent29\audit_elf_shader_video_agent29.py --require-decoder <8a3b199b>`
  → PASS, exit 0.
- Rebuild hashes compared byte-for-byte against peer builds on agent-45/30
  (`a900566a`→`950c7ed0…`, `5ad3c14a`→`a1b86d9f…` = both TRUE in
  `independent_elf_rebuilds_agent29.json.cross_checks`).
- OpenH264 `libdg_openh264.a` sha256 == docs pin `b6b52ad1…` (verified); source
  archive sha256 == pinned `7a060916…`.
- `Get-FileHash` on a30 for the canonical PKG `c1d9a22a…` and scp-local hashes
  for out-dir ELF `a1b86d9f…` / eboot `38ff5b9e…`.
- Evidence JSONs parse cleanly (`json.load`) and carry the audit semantics
  (`hygiene_checks_pass` vs `require_decoder_pass`).

## Handoff / Next steps

1. **Owner a51/a23 decision needed:** either (A) keep canonical ELF
   `a1b86d9f…` + PKG `c1d9a22a…` and record PS4 video decoder absence and
   unwired movie playback as an explicit PENDING gap in p93 report/release
   notes (do not claim movies work on PS4), or (B) rebuild eboot+PKG from the
   decoder-enabled ELF `8a3b199b…` already staged at
   `C:\dgps4-a30\work\p93_a29\drunken_goddess_5ad3c14a_openh264_on.elf`
   (new ELF/eboot/PKG pins required; payload unchanged; wiring
   `preloadMovie`/play calls into the PS4 app/playthrough path remains
   follow-up work).
2. Final PKG release must be verified by fresh download + extract (peers
   a25/a9/a12/a6/a42/a36/a42); my PKG check used a30's out-dir bytes and the
   on-host hash only.
3. Package verification must pin the uniform720 manifest `370f53cf…`
   (292,017 B); repo-tip `1df0c144…` differs (see Findings §6) and should be
   reconciled by the payload/manifest owner.
4. `fleet-board.py helper-done p93 --agent 29` recorded with this report and
   branch.
