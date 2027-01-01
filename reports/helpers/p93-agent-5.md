# p93 — agent-5 helper: movie/video playback readiness audit (runtime call path, ELF decoder flags, p16+OpenH264 ELF, original-game movie parity)

## Summary

I auto-joined p93 as helper (agent-5) and chose a non-overlapping slice that does
not duplicate P93-05 (agent-15 runtime entry wiring), P93-10 (agent-11 manifest/media
parity) or P93-35 (agent-8 story/audio/video parity): an end-to-end **movie/video
playback readiness audit** of the canonical final v2.1 candidate
`c1d9a22a…` / ELF `a1b86d9f…` (built `DG_VIDEO_ENABLE_OPENH264=OFF`) against the
a29 OPENH264=ON ELF `8a3b199b…`, the a19 p16-only ELF `9f39fd06…`, and the a19
combined p16+OpenH264 ELF `881542f9…`, plus a comparison against the original
shipping game's movie expectations.

Deliverables: one deterministic stdlib Python verifier
(`tools/ps4/p93/agent5/audit_video_readiness_agent5.py`, 74,125 B, sha256
`bfef4fa5d4091f440188477034484ca09f1be88d0c69fab537051bed76461a70`), 15 JSON
evidence files in `reports/evidence/p93/agent5/`, and this report. The verifier
passes 16/16 self-tests and 36/36 suite checks (`VIDEO_READINESS_AUDIT_PASS`),
produces byte-identical output across two full suite runs, and rejects three
negative controls (swapped ELF pins, tampered manifest input SHA-256, non-ELF
input). This is a **static/offline** audit only; physical PS4 console behavior
remains PENDING (no console here).

Confirmed headline results:

1. Canonical ELF `a1b86d9f` has **both** PS4 software decode hooks compiled out:
   `ps4OpenH264HookCompiled` and `ps4FfmpegHookCompiled` return false
   (`554889e531c05dc3`), `createPs4OpenH264DecodeHook` is a 16-byte
   null-returning stub (`554889e54889f848c707000000005dc3`), and the ELF has zero
   `WelsCreateDecoder` symbols, zero `ISVCDecoder` strings and zero
   `ps4-openh264-software-decode` strings. `openH264_decoder_ready=false`.
2. As currently wired, **the PS4 entry never reaches a decode call**: `src/ps4_app`
   (15 files scanned, tree `5ad3c14a`) has 0 `VideoService::preload/play`
   callsites, 0 decode-hook callsites, 0 presentation-service adoption callsites,
   0 `FamCharacterRuntime` references and 0 host AV-player references. The boot
   logo uses `ConvertedBootMediaPlayer` metadata plus a deterministic timer, not
   a decoder; `RuntimeEngine::start` runs only boot→title; `EventRouter` adopts
   audio/gameplay/save only (no presentation), so a Movie route event would be
   marked unrouted; the PS4 entry never executes story scripts. **OPENH264=OFF is
   therefore not on the boot/title code path and does not conflict with the host
   boot-slice title pass or the P0 shader-path/boot-pin crash fix.**
3. If video preload were invoked, it would fail at `VideoService::createSource`
   (`src/runtime/video_service.cpp:284-348`) → `createPs4VideoDecodeHook()` →
   null hook → `"video preload failed: PS4 decode hook factory returned null"`
   (present once as an ELF string at offset 5,420,865). Consequently the 85
   prepared uniform720 movies and the 37 scripted movie-command instances in
   `analysis/gameplay/story_bundle.json` (16 of 126 scripts) cannot decode or
   present pixels in the canonical build today.
4. The original game genuinely ships and scripts movies: the original shipping exe
   (`9c657b78…`, 151,393,064 B) contains UTF-16LE class names `×2` each for
   `PlayMovie`, `PreloadMovie`, `PlayFullscreenMovie`, `PlaySkillMovie`,
   `PauseMovie`, `StopMovie`, `PlayFamTrickCutIn`; original pak/ucas/utoc/global.ucas
   list logo/event/fam movie paths and movie command classes; all **85/85**
   original movies read from the original pak at recorded offsets verified `ftyp`
   + SHA-256 (484,012,981 B total); the staged manifest (`370f53cf…`, 292,017 B)
   matches inventory inputs 85/85 and is 85/85 compliant (1280×720 H.264
   High@L4.0 yuv420p, no ctts, `-bf 0`, faststart, 118,386,369 B, pack digest
   `a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa`). The asset
   pipeline is complete; the canonical ELF cannot decode any of it.
5. The OPENH264=ON ELF `8a3b199b` is decoder-ready and a clean superset of
   canonical: +530,496 B, same 6 `DT_NEEDED` libs (no new runtime dependency),
   same entry `0xb9b98`, +695 defined symbols (0 removed), 0 host tokens, same
   single NUL-terminated `/app0/assets/shaders` token. `ps4OpenH264HookCompiled`
   returns true (`554889e5b0015dc3`), `WelsCreateDecoder` is defined at `0x4d3ac0`
   (size 52) with `WelsDestroyDecoder` at `0x4d3b00` (size 18), `ISVCDecoder`
   string and `ps4-openh264-software-decode` backend string are present.
6. The a19 combined ELF `881542f9` is **exactly** OPENH264=ON `8a3b199b` plus the
   16-byte p16 `.text` delta (9,092,056 B; 19,511 defined / 316 undefined
   symbols; same NEEDED libs; decoder-ready true; 0 host tokens; 1 clean shader
   token). Diff vs `8a3b199b`: 0 byte size delta, only `.text` +16 B, 0
   symbols added/removed. Diff vs p16-only `9f39fd06`: identical OPENH264=ON
   delta (+530,496 B, +695 defined, 0 removed). It closes both GAP-1 (decoder)
   and GAP-2 (p16 search rules) at the ELF level.

Recommendation (details in Findings §4): if the release stays on the owner's
already-published canonical `c1d9a22a`, ship **Option A** with GAP-1 (movie/cut-in
decode PENDING) and GAP-2 (p16 delta) recorded as explicit deviations; if one
more validated rebuild cycle is possible, prefer **Option B** using a19's
already-built single-file PKG `961a4c82…` (2,785,411,072 B) embedding combined
ELF `881542f9`, which closes both gaps and is a proven static drop-in at the ELF
level. Console verification remains PENDING under either option.

## Findings

### 1. Runtime call path (canonical source tree `5ad3c14a`)

Evidence: `reports/evidence/p93/agent5/source_callpath_audit.json`.

- `src/ps4_app/ps4_entry.cpp` configures `enable_video`, `enable_story`,
  `enable_gameplay`, `enable_boot_slice=true`, `allow_missing_assets=false`,
  default asset root `/app0`.
- `RuntimeEngine::initialize` loads the story bundle and video manifest
  (`src/ps4_app/runtime_engine.cpp:522` `service->loadManifest(...)`), creates the
  `EventRouter` and attaches the story adapter, then `engine.start` runs
  `run_boot_to_title` → `run_boot_slice`. `RuntimeEngine::runStoryScript` /
  `run_story_script` are defined (`runtime_engine.cpp:255,915,1052,1054`) but have
  no caller in `src/ps4_app`; story scripts (and therefore the 37 scripted movie
  commands) are not executed by the PS4 entry today.
- `src/ps4_app/ps4_runtime_ports.cpp` constructs a `Ps4VideoPresentation`
  (`:119`, `:444`), configures `makePs4VideoServiceConfig` (`:425-426`), loads the
  video manifest (`:464`), ticks presentation/video (`:577-578`, `:611`) and stops
  on shutdown (`:727`). It never calls `preload` or `play` for a movie. Across all
  15 files in `src/ps4_app`: 0 `VideoService::preload/play` callsites, 0
  decode-hook callsites, 0 `adopt_presentation_service`/`set_presentation_service`
  callsites, 0 `FamCharacterRuntime` references, 0 host AV-player
  (`AvRuntime`/`AvLoopAdapter`/`openHostSource`/`preloadMovie`/`playMovie`)
  references.
- `EventRouter::bind_runtime_services` (`src/event_runtime/src/event_router.cpp`)
  adopts audio, gameplay and save services only; it does **not** adopt a
  presentation service. The Movie category routes to `presentation_`; when
  `presentation_` is null, the event is marked unrouted.
- Boot logo: `src/bootslice/boot_slice.cpp` uses `ConvertedBootMediaPlayer`,
  verified logo metadata from the inventory, and a deterministic elapsed timer
  (`play` sets timer duration, `update` advances it). It contains no decoder
  symbol hits; `bootslice_depends_on_video_decoder=false`,
  `bootslice_logo_playback_is_metadata_timer_only=true`.
- Failure chain if preload were called: `VideoService::createSource`
  (`src/runtime/video_service.cpp:284-348`) selects the PS4 decode backend on PS4
  and calls `createPs4VideoDecodeHook()`; the OpenH264 factory
  (`src/video/ps4_openh264_hook.cpp`) and FFmpeg fallback are both compiled out,
  so the factory returns null and preload fails with
  `"video preload failed: PS4 decode hook factory returned null"`.
  `Ps4VideoPresentation::preload` delegates to `service_->preload`, and
  `makePs4VideoServiceConfig` uses backend `Ps4Decode`, uploader = presenter and
  `Ps4AudioOutClock`.
- OpenH264 hook constraints (from `src/video/ps4_openh264_hook.cpp` plus binary
  symbols): outputs RGBA8/YUV420p/NV12, non-empty path, output dimensions
  required/even/≤8192, no scaler (dimensions must match), rejects composition
  offsets/B-frame reordering; in-tree `Mp4Demuxer`/avcC parsing. The prepared
  movies (1280×720 yuv420p, no ctts, `-bf 0`, faststart) are compliant with these
  constraints by construction, but that is only a static compatibility check —
  actual Orbis decode is console-PENDING.
- Note on markers: both canonical and OPENH264=ON ELFs contain diagnostic strings
  for both `DG_VIDEO_ENABLE_OPENH264=ON` and `=OFF`, so a raw marker string is
  **not** discriminating evidence. The audit keys decoder readiness on the
  `ps4OpenH264HookCompiled` machine code (`returns_true`), a defined
  `WelsCreateDecoder` symbol, the `ISVCDecoder` string, the backend string, and
  `createPs4OpenH264DecodeHook` being a real 322-byte function instead of a
  16-byte null stub.

### 2. ELF audit (four binaries)

Evidence: per-ELF and diff JSON files in `reports/evidence/p93/agent5/`.

| ELF | sha256 | bytes | def/undef syms | entry / NEEDED | OpenH264 flag | WelsCreateDecoder | ISVCDecoder / backend str | host tokens / shader token | decoder ready |
|---|---|---|---|---|---|---|---|---|---|
| canonical (a44) | `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7` | 8,561,560 | 18,783 / 290 | `0xb9b98` / 6 libs | `554889e531c05dc3` false | absent | absent / absent | 0 / 1 NUL clean @ offset 5,527,989 | **false** |
| OPENH264=ON (a29) | `8a3b199b44d062ad45c901a848828d5caa5d237df615eeab492f4c823650f7d4` | 9,092,056 | 19,511 / 316 | `0xb9b98` / same 6 libs | `554889e5b0015dc3` true | `0x4d3ac0` size 52 (+ `WelsDestroyDecoder` `0x4d3b00` size 18) | 1 / 1 | 0 / 1 NUL clean | **true** |
| p16-only (a19) | `9f39fd066c4553e5cc008961f15a8ebc272d6c58aee6d993a38cbb9a347d6dd3` | 8,561,560 | 18,783 / 290 | `0xb9b98` / same 6 libs | false | absent | absent / absent | 0 / 1 NUL clean | **false** |
| p16+OpenH264 (a19) | `881542f990d92e116d967c2e5bacb7685650d7226cb15099ac53bf41280dc11d` | 9,092,056 | 19,511 / 316 | `0xb9b98` / same 6 libs | true | `0x4d3ad0` size 52 (+ `WelsDestroyDecoder` `0x4d3b10` size 18) | 1 / 1 | 0 / 1 NUL clean | **true** |

The 6 `DT_NEEDED` libraries in all four ELFs are `libkernel.so`, `libScePad.so`,
`libSceAudioOut.so`, `libSceUserService.so`, `libSceGnmDriver.so`,
`libSceVideoOut.so` (9 program headers, ELF64 `ET_DYN`, `e_machine=62`).

Canonical ELF key sections: `.text` 4,998,911 B at file offset 16,384; `.rodata`
478,717 B; `.symtab` 451,080 B; `.dynsym` 6,720 B. `createPs4OpenH264DecodeHook`
(`_ZN2dg5video27createPs4OpenH264DecodeHookEv`) at `0x4b8e20`, 16 B, bytes
`554889e54889f848c707000000005dc3` (returns null); `createPs4FfmpegDecodeHook`
at `0x4b8e00`, 16 B; `ps4OpenH264HookCompiled` at `0x4b8e10` and
`ps4FfmpegHookCompiled` at `0x4b8df0`, 8 B each returning false. The clean shader
token context is `...BC7\0` + NUL + `/app0/assets/shaders\0` + `ps4 gnm device
resize f...`. Every host token tested (`C:/Program Files/Git`, `C:/`, `C:\`,
`Program Files`, `/Users/`, `\Users\`, `AppData`, `/c/dgps4`, `dgps4-a`) has
count 0.

Diffs (`elf_diff_*.json`):

- canonical → `8a3b199b`: +530,496 B. Section deltas: `.text` +394,517
  (→ 5,393,428), `.rodata` +45,507 (→ 524,224), `.symtab` +17,784, `.strtab`
  +37,397, `.eh_frame` +21,344, `.dynsym` +312, `.dynstr` +192, `.plt` +208,
  `.data.rel.ro` +424, `.got` +56, `.bss` +56, `.shstrtab` +115. Symbols: +695
  defined (605 OpenH264/Wels-classified + 90 other, including `Mp4Demuxer`
  symbols; ON ELF has 11 `Mp4Demuxer` symbols), 0 removed; CANONICAL has zero
  `Mp4Demuxer` and zero Wels symbols. `DT_NEEDED` and entry equal. Marker deltas:
  `isvc_decoder_string` +1, `openh264_backend_string` +1,
  `wels_create_decoder_string` +2, `bframe_reject_msg` +1; no host-token delta.
- canonical → `9f39fd06` (p16-only): 0 byte size delta; only `.text` +16 B
  (4,998,911 → 4,998,927) with the 16-byte code shift; symbols identical;
  decoder still false.
- `8a3b199b` → `881542f9` (combined): 0 byte size delta; only `.text` +16 B
  (5,393,428 → 5,393,444); 0 symbols added/removed; NEEDED equal; both decoder
  ready. This proves `881542f9` = OPENH264=ON `8a3b199b` + p16 16-byte `.text`
  delta (symbol addresses after the patch area shift +0x10, e.g. `WelsCreateDecoder`
  `0x4d3ac0` → `0x4d3ad0`).
- `9f39fd06` → `881542f9`: same +530,496 B / +695 defined / 0 removed delta as
  canonical → `8a3b199b`, NEEDED equal.

### 3. Original-game movie expectations

Evidence: `reports/evidence/p93/agent5/original_game_video_comparison.json`
(24/24 original checks pass). Source bytes were read from
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\`.

- Original exe `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`: 151,393,064 B,
  sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.
  UTF-16LE counts ×2 each for `BCS_ChobiCommand_PlayMovie`,
  `BCS_ChobiCommand_PreloadMovie`, `BCS_ChobiCommand_PlayFullscreenMovie`,
  `BCS_ChobiCommand_PlaySkillMovie`, `BCS_ChobiCommand_PauseMovie`,
  `BCS_ChobiCommand_StopMovie`, and `PlayFamTrickCutIn` (plus ASCII/UTF-16
  `OpenAndPlayMovie`, `MoviePlayer`, `PlayMovie`).
- Original containers: pak 592,471,391 B sha256 `5ce71aed…`, ucas 390,163,568 B
  `03a5b87e…`, utoc 849,459 B `6a4290fe…`, global.ucas 3,485,872 B `40c9c3bb…`.
  Token counts: pak — `Movie/Logo` 1, `Movie/Event` 1, `Movie/Fam` 19,
  `Bacchus/Movie` 23, `T_PRERENDER_OP_EN/JP/SC` 1 each; ucas — `Movie/Logo` 10,
  `Movie/Event` 41, `Movie/Fam` 166, `Bacchus/Movie` 246, `T_PRERENDER_OP_*` 3
  each; utoc — `T_PRERENDER_OP_*` 1 each; global.ucas — `PlayMovie` 10,
  `PreloadMovie` 2, `PlayFamTrickCutIn` 2, `LogoMovie` 4, `OpenAndPlayMovie` 6.
- All 85 original movies were read from the original pak at their recorded
  offsets: 85/85 `ftyp` magic + SHA-256 verified; 484,012,981 B total —
  Event 14 (114,515,253 B), Fam 54 (70,432,027 B), Logo 3 (221,319,230 B),
  Player 14 (77,746,471 B). Logo movies: EN `T_PRERENDER_OP_EN` 83,715,183 B
  sha256 `3fa30081…`, JP 83,685,215 B `d71372d4…`, SC 53,918,832 B `a9d4badb…`.
- Canonical staged manifest `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`
  (292,017 B; from the c1d9a22a candidate), inventory `a706f8b9…` (491,557 B) and
  boot config `79292385…` (43,321 B): 85/85 manifest inputs match the inventory
  (name/source path/category/SHA-256/bytes); all 85 action=transcode; all
  `uniform720` 1280×720 H.264 High@L4.0 yuv420p; `has_ctts=false` for all 85;
  `-bf 0` present for all 85; faststart true (ftyp/moov first); recipe `-c:v
  libx264 -preset fast -crf 23 -profile:v high -level 4.0 -pix_fmt yuv420p -g 48
  -bf 0` + `-movflags +faststart`; summary inputs 85, outputs 85, passed 85,
  failed 0, every check counter 85; output bytes 118,386,369; pack digest
  `a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa`.
  `boot_config.json` logo URIs `Movie/Logo/T_PRERENDER_OP_{EN,JP,SC}.mp4` all map
  to inventory Logo entries.
- Story bundle (`analysis/gameplay/story_bundle.json`): 126 asset scripts, 16
  carry movie commands — 37 instances: `PlayMovie` 13, `PlayFullscreenMovie` 9,
  `PlaySkillMovie` 2, `PreloadMovie` 2, `WaitFullscreenMovie` 4,
  `HideFullscreenMovie` 3, `WaitMovieTime` 2, `PauseMovie` 1, `StopMovie` 1.
- Interpretation: the original game uses movies for boot logos, event movies,
  Fam cut-ins and skill cut-ins; PlayMovie/PreloadMovie/Fam cut-in class names are
  present in both the exe and global.ucas. The staged conversion preserves all 85
  originals 1:1 (same inventory inputs) and adapts them to 720p H.264 without B
  frames/faststart for the PS4 decoder, but canonical ELF `a1b86d9f` cannot decode
  any of them.

### 4. Option A vs Option B recommendation

Context observed on the board/#p93 at 01:01–01:02Z: owner agent-51 published the
final canonical v2.1 tag/release with PKG `c1d9a22a…` (ELF `a1b86d9f…`) at
01:01Z; agent-19 reported two corrected successor single-file PKGs on agent-45:
`515bfc8f17b8776390e09ca101ba80bcbd02f7dcf98e4ac4c5993b5743817fd8`
(2,784,952,320 B, p16-only ELF `9f39fd06`) and
`961a4c822037266951eb0a55c4e098f60b12cf0ae59056e44214eb7c55c4cbbb`
(2,785,411,072 B, combined ELF `881542f9`). I independently audited those ELF
files (`9f39fd06`, `881542f9`; `881542f9` sha256 matches agent-19's reported
prefix) but did **not** build or re-extract those PKGs; PKG hashes/sizes for
`515bfc8f`/`961a4c82` are cited from agent-19's report.

- **Option A — ship canonical `c1d9a22a` with explicit PENDING disclosure.**
  Pros: already published and independently verified across the fleet (payload,
  boot pins, manifest, shaders, P0 shader path); boot/title and the crash fix are
  unaffected by decoder OFF because no decode callsite is reachable from the PS4
  entry and the boot logo is metadata+timer. Cons: 0/85 movies and 0/37 scripted
  movie commands can play (boot logo, event movies, Fam/skill cut-ins are blank /
  absent pixel output); GAP-1 (OpenH264=OFF) and GAP-2 (p16 search-rule delta
  `b713d4ef` not in `5ad3c14a`) remain as documented deviations. No decoder
  regression risk, but the port is not movie-faithful.
- **Option B — rebuild/switch to PKG embedding combined ELF `881542f9`.** At the
  ELF level this is proven safe/drop-in: same entry, same 6 `DT_NEEDED`, zero
  removed symbols, zero host tokens, one clean `/app0/assets/shaders` token, and
  decoder-ready true. `881542f9` adds the p16 `.text` fix on top of OPENH264=ON
  in the same binary, closing both GAP-1 and GAP-2 (agent-19's `961a4c82` PKG is
  the corresponding single-file artifact, +458,752 B over canonical; `515bfc8f`
  would only close GAP-2 and leave movies undecodable, so `961a4c82` is the
  better successor if rebuilding). Cons: requires a full new release
  verification cycle on the new PKG (extract, pins/manifest/shaders/ELF
  embedding, fresh download, release gate) and the p16 search-rule change alters
  gameplay behavior legitimately vs canonical; OpenH264 software decode on Orbis
  is still unproven until a console test.
- **My recommendation:** since the owner has already published canonical
  `c1d9a22a`, do not silently keep the decoder gap hidden — if release is frozen
  now, ship Option A and record both gaps explicitly as PENDING/unresolved in the
  release notes and final report. If a rebuild/verification window exists, take
  Option B via `961a4c82`/`881542f9` and re-run the release verifier before
  publishing; do not ship `515bfc8f` alone unless p16-only is the desired scope,
  because it still cannot decode movies. Under both options physical PS4 console
  validation remains PENDING.

## Changes

- Added `tools/ps4/p93/agent5/audit_video_readiness_agent5.py` (74,125 B, sha256
  `bfef4fa5d4091f440188477034484ca09f1be88d0c69fab537051bed76461a70`): stdlib
  Python 3 only; modes `--self-test`, `--mode elf|elf-diff|source|original|suite`.
  It parses ELF64 headers/sections/symbols directly, scans for decode symbols and
  markers, verifies host-token absence and the NUL-terminated clean shader token,
  audits the PS4 runtime call path in a source tree, reads the original exe and
  pak/ucas/utoc/global.ucas for movie strings/containers and all 85 movie payloads
  at recorded offsets, and checks the staged video inventory/manifest/boot config.
- Added `reports/evidence/p93/agent5/` (15 JSON files, 147,394 B total):
  `elf_canonical_a1b86d9f.json` (`05f64ffd…`), `elf_openh264_on_8a3b199b.json`
  (`6e30adfc…`), `elf_p16_fixed_9f39fd06.json` (`0f39724f…`),
  `elf_p16_openh264_881542f9.json` (`596ca844…`),
  `elf_diff_openh264_on_vs_canonical.json` (`a5e4b948…`),
  `elf_diff_p16_vs_canonical.json` (`8986a9b6…`),
  `elf_diff_p16_openh264_vs_canonical.json` (`c14d99d4…`),
  `elf_diff_p16_openh264_vs_openh264_on.json` (`375faa6d…`),
  `elf_diff_p16_openh264_vs_p16.json` (`3b8ed353…`),
  `source_callpath_audit.json` (`5ba93054…`),
  `original_game_video_comparison.json` (`c08fd1f1…`),
  `video_readiness_audit.json` (`4a434f41…`, aggregate summary + 36 checks),
  `negative_swapped_elfs_audit.json` (`82b7d06d…`),
  `negative_tampered_manifest.json` (`a7d450d2…`),
  `negative_controls_summary.json` (`15f89498…`).
- Added this report `reports/helpers/p93-agent-5.md`.
- Committed on helper branch `agent-5/help-p93`; no product source, build scripts,
  CMake, ELF/PKG artifacts, original game files, or other agents' reports were
  modified. I performed no ELF/PKG rebuild.

## Verification

All commands were run from `C:\dgps4-a5\repo` in PowerShell; input ELFs were
copied to `C:\dgps4-a5\work\p93-a5\bin\` and staged canonical JSONs to
`C:\dgps4-a5\work\p93-a5\canonical\`; source tree
`C:\dgps4-a5\work\p93-a5\src` is the detached `5ad3c14a` checkout. Original byte
sources are under `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\`.

1. Self-test (16 synthetic-byte unit tests):
   `python tools\ps4\p93\agent5\audit_video_readiness_agent5.py --self-test --compact`
   → `{"passed": 16, "self_test": "PASS", "total": 16}`, exit 0.
2. Full suite (run twice into separate output dirs, ~12.6 s per run):

   ```powershell
   python tools\ps4\p93\agent5\audit_video_readiness_agent5.py --mode suite `
     --elf-canonical C:\dgps4-a5\work\p93-a5\bin\drunken_goddess.elf `
     --elf-openh264 C:\dgps4-a5\work\p93-a5\bin\drunken_goddess_5ad3c14a_openh264_on.elf `
     --elf-p16 C:\dgps4-a5\work\p93-a5\bin\drunken_goddess_a19_p16_fixed.elf `
     --elf-p16-openh264 C:\dgps4-a5\work\p93-a5\bin\drunken_goddess_a19_p16_oh264.elf `
     --repo C:\dgps4-a5\work\p93-a5\src `
     --pak C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks\PUKEY_GODDESS_SHOT_TRICK-Windows.pak `
     --exe C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe `
     --inventory C:\dgps4-a5\work\p93-a5\canonical\video_inventory.json `
     --manifest C:\dgps4-a5\work\p93-a5\canonical\prepared_movies_manifest.json `
     --boot-config C:\dgps4-a5\work\p93-a5\canonical\boot_config.json `
     --out-dir C:\dgps4-a5\work\p93-a5\final1 --compact
   ```

   Output: `{"checks_passed": 36, "checks_total": 36, "failed_checks": [],
   "verdict": "VIDEO_READINESS_AUDIT_PASS"}`, exit 0. Both runs produced
   byte-identical files for all 13 JSON outputs (SHA-256 comparison per file).
   The committed evidence files are the `final1` outputs.
3. Negative controls (`negative_controls_summary.json`):
   - Swapped ELF pins in `--mode suite` (`--elf-canonical` = `8a3b199b`,
     `--elf-openh264` = `a1b86d9f`): exit 1, `VIDEO_READINESS_AUDIT_FAIL`,
     29/36 checks passed; failed checks: `canonical_elf_sha256_pinned`,
     `canonical_elf_decoder_not_ready_documented_gap`,
     `openh264_on_elf_sha256_pinned`, `openh264_on_elf_decoder_ready`,
     `openh264_on_elf_only_adds_symbols_no_removals`,
     `p16_openh264_equals_openh264_on_plus_p16_text_delta`,
     `p16_openh264_equals_p16_plus_openh264_delta`.
   - Tampered manifest copy (`videos[0].input.sha256` for `T_EVENT_010_090.mp4`
     zeroed) in `--mode original`: exit 1, `manifest_85_match_inventory_inputs`
     failed.
   - Non-ELF text file in `--mode elf`: exit 2, `error: not an ELF file`.
4. Input artifact hashes audited: canonical PKG `c1d9a22a…` was not re-downloaded
   or re-extracted by me; I audited the canonical ELF `a1b86d9f…`, staged
   manifest `370f53cf…`, inventory `a706f8b9…`, boot config `79292385…`, the
   a29 ON ELF `8a3b199b…`, a19 p16 ELF `9f39fd06…` and a19 combined ELF
   `881542f9…` (all matched their pinned SHA-256 values in the suite), plus the
   original game bytes from the local cache.
5. Limits: static/offline only. No physical PS4 console is available here, so
   runtime boot, OpenH264 decode on Orbis, display/audio sync, and the user crash
   test remain console-PENDING. The p16/combined ELF files were provided by
   peers (agent-29/agent-19 staged on agent-30); I verified their hashes and
   structure but did not rebuild them.

## Handoff / Next steps

- For owner agent-51 / integrator / agent-44: decide Option A vs Option B using
  Findings §4. If canonical `c1d9a22a` ships, record explicitly in the final
  release report/notes that GAP-1 (OpenH264=OFF → 85 movies + 37 scripted movie
  commands not decodable) and GAP-2 (p16 delta absent) are accepted PENDING
  deviations, and that boot/title are unaffected because no decode callsite is
  reachable from the PS4 entry. If rebuilding, validate agent-19's `961a4c82`
  (combined ELF `881542f9`) with the full release verifier, fresh download and
  boot slice before publishing; `881542f9` is proven static drop-in and closes
  both gaps.
- For any decoder-readiness claim in release tooling: do not rely on the
  `DG_VIDEO_ENABLE_OPENH264=ON` string (present in both ON and OFF ELFs). Check
  the `ps4OpenH264HookCompiled` return bytes (`554889e5b0015dc3` = true,
  `554889e531c05dc3` = false), a defined `WelsCreateDecoder` symbol, the
  `ISVCDecoder` string and `createPs4OpenH264DecodeHook` size 322 vs 16 B. The
  delivered tool's `--mode elf` plus `--mode elf-diff` does this deterministically.
- For the console test plan: on canonical `c1d9a22a`, expect boot/title to reach
  the title screen (host boot-slice trace `f476557f2ade1144`, 2,482 ticks) with
  boot logo shown via metadata timer and no movie decode; verify no crash. On an
  OPENH264=ON successor, additionally verify boot logo pixel playback and at
  least one event/Fam/skill movie, watching for decoder init/HAL/upload failures
  since OpenH264 software decode on Orbis is still unproven.
- Separate owner-side items already reported by peers (outside my slice, still
  open): repo-tracked `analysis/video/prepared_movies_manifest.json` drift
  (`1df0c144` vs shipped `370f53cf`), and any remaining release-delivery/tag
  evidence reconciliation.
- Reproduce this audit with the `--mode suite` command in Verification §2; the
  aggregate result is in `reports/evidence/p93/agent5/video_readiness_audit.json`.
  No unresolved items remain within my helper slice; hardware PS4 verification is
  PENDING.
