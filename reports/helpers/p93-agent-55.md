# p93 — agent-55 helper: fail-closed audit of agent-19 successor PKGs, published ps4-fake-pkg-v2.1 truth, original-exe U10 gate and OpenH264 wiring

## Summary

I audited the two agent-19 successor PKG candidates built on agent-45 (`515bfc8f…`
p16-only ELF `9f39fd06…`, and `961a4c82…` combined ELF `881542f9…` with
`DG_VIDEO_ENABLE_OPENH264=ON`) against the published `ps4-fake-pkg-v2.1` artifact
(`c1d9a22a…`, ELF `a1b86d9f…`), the current repo/verifier on `origin/agent-51/p93`
(`d8d0a25f`), and the original Windows shipping executable
(`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, sha256 `9c657b78…`).

**Verdict on the successor candidates: NOT release-grade — both FAIL the
single-file release verifier gates and have a source/provenance mismatch.** Their
payload chain is otherwise consistent: the uroot of each candidate is byte-identical
to the published PKG for 421/422 files, with only `eboot.bin` differing, and each
ELF is the canonical ELF plus the p16 delta (and OpenH264 for the combined build).
Concrete blockers:

1. `release-manifest.json` is absent in both candidate out dirs; the verifier
   `verify_release_single()` fails closed with `manifest.exists` (0/1).
2. Both `reproduce.sh` files record `# repo_commit_at_build='unknown'`; the
   single-file verifier check `reproduce.repo_commit_recorded` fails (7/8 pass).
3. The packaging tree (`p93_a19_final/tree`, `p93_a19_oh264_pkg/tree`) has a broken
   `.git` gitfile pointing to `C:/dgps4-a30/repo/.git/worktrees/pkgtree` and a
   stale `src/gameplay/search_collection.cpp` (116,463 B, sha256 `957bfbce…`, git
   blob `3c9eb415…`), whereas the ELFs were built from a separate directory
   `C:\dgps4-a45\work\p93_a19_canon\src` (patched source `6a7ee7e5…`, commit
   `7fbce423`) — replay from the recorded `repo_root_at_build` would not rebuild
   the p16/OpenH264 ELF.

**Verdict on the published release: artifact/tag/evidence are truthful and
self-consistent, with three minor caveats.** The tag `ps4-fake-pkg-v2.1`
(`35e15dee`) is a GitHub **prerelease** (`prerelease=true`) despite the name
"final single-file"; 5 of 8 assets hash-match committed git blobs byte-for-byte,
while 3 JSON assets (`final_delivery.json`, `live_release_verification_v21.json`,
`verify_p30_release_v21_artifact.json`) are CRLF uploads whose LF-normalized bytes
are identical to the committed LF blobs (raw asset sha ≠ blob sha). The official
`mIkbc6ge` package is distinct from the retired crash-report interim `6c411665`
(`izfkEH6A`). The release body itself honestly lists the residual gaps.

**Original-exe comparison (confirmed at machine-code level):** the p16
`native_can_advance_challenge` change (204 → 216 B at `0x31e0c0`) is UB-hardening
with **no runtime behavior difference** vs the canonical ELF or the shipping exe
`0x144e08170` gate. My transcription of all three gate sequences over 490 boundary
vectors + 200,000 random i32 triples gives 0 mismatches for canonical and 0 for
p16. The previously suspected "U10 overflow divergence" in `a1b86d9f` is **not**
present in the machine code (it was a host-compiler UB artifact in test builds).
The p16 delta's new `search_native_rules.{h,cpp}` (U11/U18/U19) is built as a
static lib `dg_search_native_rules` and is **not linked** into any PS4 ELF
(`search_native_rules.cpp` FILE symbol count = 0 in all four ELFs).

**OpenH264 ON (combined candidate `881542f9`):** the pinned Orbis archive
`libdg_openh264_orbis.a` (`b6b52ad1…`, 37 real ELF64 REL members, 908 defined
symbols) is statically linked; the ELF gains 708 symbols, `ps4OpenH264HookCompiled`
returns 1, `createPs4OpenH264DecodeHook` is a real 322 B factory allocating the
`OpenH264DecodeHook` vtable object, and `createPs4VideoDecodeHook` calls it. This
closes the ELF-level decoder gap. **However, the PS4 app flow still never calls
`preload`/`play`** (0 callsites in `src/ps4_app`; only host `AvRuntime` /
`host_av_player` calls them), and the hook handles **no AAC audio** while 84/85
prepared movies contain AAC. So 0/85 movies can play end-to-end in the PS4 app
flow at source level even with OpenH264 ON. This is not a boot/title crash cause.
PS4 console runtime of every artifact remains **PENDING** (no console evidence).

All evidence is recorded in
`reports/evidence/p93/agent55/successor_and_release_audit.json`.

## Findings

### 1. Published `ps4-fake-pkg-v2.1` truth audit (confirmed)

- Tag `ps4-fake-pkg-v2.1` → `35e15deebadc136b9ad76ed51be3d407c6d2afa2`; release
  `draft=false`, `prerelease=true`, published `2027-01-01T01:00:42Z`, name
  "Drunken Goddess Reflux PS4 fake PKG v2.1 - final single-file".
- Branch head `origin/agent-51/p93` = `d8d0a25f634d0058f6997891dc3a73ffde1f6945`; it
  is `35e15dee` plus +27/-3 lines only in `reports/tasks/p93.md` (documents stale
  repo default manifest gap #4).
- Release body (6,644 chars) links `https://gofile.io/d/mIkbc6ge` (content code
  `EEzPvoWF`, file id `e0e540b3-c54d-4588-8dbd-55a3aa9aa773`), declares interim
  `6c411665…` (`izfkEH6A`, 2,783,248,384 B) retired, and states residual gaps:
  OpenH264 OFF, p16 absent from `5ad3c14a`, repo default manifest stale
  `1df0c144`, successor candidates not adopted, console PENDING.
- Asset vs committed blob audit (`origin/agent-51/p93`):

| Asset | Asset bytes | Asset sha256 | Git blob bytes / sha256 | Match |
| --- | ---: | --- | --- | --- |
| `build-info.txt` | 2,776 | `2f973fc0…` | 2,776 / `2f973fc0…` | raw |
| `package-report.json` | 272,190 | `acecfb6f…` | 272,190 / `acecfb6f…` | raw |
| `release-manifest.json` | 789 | `73240031…` | 789 / `73240031…` | raw |
| `reproduce.sh` | 96,268 | `7f539d3a…` | 96,268 / `7f539d3a…` | raw |
| `SHA256SUMS.txt` | 646 | `ff70bcb4…` | 646 / `ff70bcb4…` | raw |
| `final_delivery.json` | 2,383 | `c0cc0e1b…` | 2,331 / `4bdaa760…` | LF-normalized equal (asset CRLF 52) |
| `live_release_verification_v21.json` | 14,826 | `d3caf85c…` | 14,358 / `aa60cfe6…` | LF-normalized equal (asset CRLF 468) |
| `verify_p30_release_v21_artifact.json` | 38,239 | `18245bd2…` | 37,201 / `624cb67f…` | LF-normalized equal |

- `reports/evidence/p93/release_metadata/SHA256SUMS.txt` lists the artifact plus
  report/build-info/reproduce/release-manifest hashes and matches the published
  `c1d9a22a…` identity.
- Published verifier evidence: `verify_p30_release_v21_artifact.json` schema
  `dg.ps4-p30-verification-result/1`, `ok=true`, `verdict=PASS`, 160/160 checks,
  0 failed, 0 warnings, mode `release`, layout `single-file`, bundle 10 packs /
  2681 entries / 85 loose / total 2,563,189,791 B, `pkg_validate_ok_min=28`;
  `live_release_verification_v21.json` schema
  `dgps4.p93.live-release-verification/1` `ok=true`, raw verdict
  `DELIVERY_DOWNLOAD_PASS`, 64/64, observed sha `c1d9a22a…`, bytes 2,784,952,320,
  md5 `2ff15c65…`, tool `verify_delivery_download.py` 1.3.0.
- Canonical published PKG re-hashed on agent-45:
  `C:\dgps4-a45\work\p93_agent45\official_dl\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`
  2,784,952,320 B sha256 `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`
  (matches the published hash).
- Note: `p93_agent45\a44_verify\out` on agent-45 is a verification out copy
  (`reproduce.sh` `b4e44eb0…` 96,235 B, `build-info.txt` `2f973fc0…` 2,776 B,
  `package-report.json` `acecfb6f…`, ELF `a1b86d9f…`, eboot `38ff5b9e…`); its
  `a12_work\extract\uroot` is byte-identical to the published package extract
  (`4de1d490…`), and its small metadata differences vs the release asset are only
  build-path/comment metadata.

### 2. Successor candidates on agent-45: hashes, uroot diff, fail-closed gates

Both candidate out dirs have 18 files, `release-manifest.json` absent, no
`release/` directory, `SHA256SUMS.txt` 17 entries with 0 self-check mismatches.

| | `a19_final_p16_only` | `a19_oh264_p16_plus_openh264` | Published canonical |
| --- | --- | --- | --- |
| PKG bytes | 2,784,952,320 | 2,785,411,072 | 2,784,952,320 |
| PKG sha256 | `515bfc8f17b8776390e09ca101ba80bcbd02f7dcf98e4ac4c5993b5743817fd8` | `961a4c822037266951eb0a55c4e098f60b12cf0ae59056e44214eb7c55c4cbbb` | `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755` |
| ELF bytes / sha256 | 8,561,560 / `9f39fd066c4553e5cc008961f15a8ebc272d6c58aee6d993a38cbb9a347d6dd3` | 9,092,056 / `881542f990d92e116d967c2e5bacb7685650d7226cb15099ac53bf41280dc11d` | 8,561,560 / `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7` |
| eboot bytes / sha256 | 6,904,240 / `b6c790bf7487326b0d6d8dc0d79e3a56276f1fc561d3715ebd8adf70a9140821` | 7,382,464 / `18424a6ae4c02387e4dcac7ec5e8486aec6a426417641ec3412767ed307118dd` | 6,904,240 / `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70` |
| oelf bytes / sha256 | 8,797,320 / `70d51e2c234c55a537398b823851430e9b1fbbd87a83479105513416d5ff0b98` | 9,329,976 / `3806aac89cf18eab51f2e271b55339f5b1e2740d9d238225f2673eed569e3010` | 8,797,320 / `8314eaeba6144850505aae63d02a4accfa29255fc767f51527ca830ab3013ae3` |
| `reproduce.sh` | 114,440 B `2bbef4f8…` | 114,456 B `6d9d7477…` | 96,268 B `7f539d3a…` |
| uroot manifest sha256 | `7515f170…` | `1061e88f…` | `4de1d490…` |
| uroot files / bytes | 422 / 2,762,823,233 | 422 / 2,763,301,457 | 422 / 2,762,823,233 |
| diff vs published uroot | `eboot.bin` only | `eboot.bin` only | — |

- Uroot comparison on agent-45 (`agent55_uroot_cmp.py`): sorted `(relpath, bytes,
  sha256)` manifests for published extract, `a44_verify` extract, `a19_final`,
  `a19_oh264`. `official_dl` vs `a44_verify_a12` = 0 diffs; vs each a19 candidate
  = exactly 1 diff (`eboot.bin`); all other 421 files byte-identical. `param.sfo`
  is absent from all four uroots (normal: it is the `PARAM_SFO` PKG header entry).
- Same shared payload as canonical: 3 × `prepared_movies_manifest.json`
  (`370f53cf…`, 292,017 B), boot pins `blueprint_probe.json` (`f65d1295…`,
  119,926 B), `title.json` (`f393fbe3…`, 8,457 B), `video_inventory.json`
  (`a706f8b9…`, 491,557 B), 7 shaders (`be391a2b`, `411de9fa`, `7a93aa8f`,
  `3bde9545`, `78423400`, `a85b5ac8`, `dbc2c7f4`), `keystone` `d09eb8ab…`,
  `right.sprx` `e3416f9c…`, `libc.prx` `39ad5367…`, `libSceFios2.prx` `3f8236c5…`.
- Both candidates: `pkg_validate` 28 OK / 0 FAIL, `pkg_listentries` 14,
  `pkg_extract` 421/421, `package-report` status ok / mode full / dry_run false,
  bundle 10 packs / 2681 entries / 85 loose / 2,563,189,791 B, manifest
  `e74af7a2…`, extras 321 / 191,388,946 B. The oh264 `pkg-listentries.txt` differs
  from canonical only in PKG-header offsets/sizes due to the larger PKG (e.g.
  `PLAYGO_CHUNK_SHA` size `0x297FC` → `0x29818`, header offsets +0x10).
- **Gate failure 1 — missing release staging:** running the v2.1 verifier
  (`origin/agent-51/p93:tools/ps4/release_gate/verify_p30_release.py`,
  `verify_release_single`) on each candidate metadata dir returns `ok=false`,
  `verdict=FAIL`, `errors=[manifest.exists: missing file: release-manifest.json]`,
  counts `{total:1, passed:0, failed:1}`. Neither out dir contains
  `release-manifest.json` (`schema dg.ps4-release-single/1`) or a `release/` dir.
- **Gate failure 2 — unknown repo commit:** `_validate_reproduce(v, text,
  chunk_bytes=1992294400, single_file=True)` on both candidates: 8 checks, 7 pass,
  1 fail (`reproduce.repo_commit_recorded: single-file reproduce.sh must record
  40-hex repo_commit_at_build`, observed `# repo_commit_at_build='unknown'`). The
  canonical release `reproduce.sh` passes 8/8 with
  `repo_commit_at_build='5ad3c14af19980e608cbaf7f840f82773c52d967'`.
- **Gate failure 3 — provenance/source mismatch:** candidate `reproduce.sh` records
  `repo_root_at_build='C:/dgps4-a45/work/p93_a19_final/tree'` (oh264:
  `.../p93_a19_oh264_pkg/tree`), copied from
  `p93_agent45\pkg_inputs\extracted\tree`. On agent-45 that tree's `.git` is a
  gitfile `gitdir: C:/dgps4-a30/repo/.git/worktrees/pkgtree` (invalid on a45) →
  `git rev-parse HEAD` fails → `'unknown'`. Its
  `src/gameplay/search_collection.cpp` is 116,463 B sha256
  `957bfbce41ad455e382dde237ff231db82dec27bcbc258410da7e4b0da90ea96` (git blob
  `3c9eb415…`), unlike `5ad3c14a` (166,882 B, `50e15489…`) or patched `7fbce423`
  (167,969 B, `6a7ee7e5…`). The actual builds used
  `C:\dgps4-a45\work\p93_a19_canon\src` (`CMakeCache.txt` `CMAKE_HOME_DIRECTORY`
  there; `build/` `DG_VIDEO_ENABLE_OPENH264=OFF`; `build-oh264/` `=ON`;
  `oh264_configure.log`: "OpenH264 software decode hook enabled
  (C:/dgps4-a45/work/p93_a19_oh264/wels)", FFmpeg dev files not found).
  `patch_applied_sha256.txt` confirms the patched tree was a separate copy
  (`6a7ee7e5… search_collection.cpp`, `14114924… search_native_rules.cpp`).

### 3. ELF diff audit (four ELFs; confirmed)

Compared `a44` (`a1b86d9f`), `p16` (`9f39fd06`), `a29oh` (`8a3b199b`,
OpenH264-ON clean rebuild of `5ad3c14a`) and `p16oh` (`881542f9`):

| Pair | common | onlyA | onlyB | FUNC same size | FUNC size diff |
| --- | ---: | ---: | ---: | ---: | --- |
| a44 vs p16 | 16,401 | 0 | 0 | 13,203 | 1: `native_can_advance_challenge` 204→216 @ `0x31e0c0` |
| a29oh vs p16oh | 17,109 | 0 | 0 | 13,750 | 1: `native_can_advance_challenge` 204→216 @ `0x31e0c0` |
| p16 vs p16oh | 16,401 | 0 | 708 | 13,203 | 1: `createPs4OpenH264DecodeHook` 16→322 @ `0x4b8e30` |
| a44 vs a29oh | 16,401 | 0 | 708 | 13,203 | 1: `createPs4OpenH264DecodeHook` 16→322 @ `0x4b8e20` |

- a44→p16: symbol addresses shift 0 B (10,244 symbols) or +16 B (2,811 symbols);
  `.text` 4,998,911 → 4,998,927 (+16 B); other hashed sections
  (`.dynsym/.rodata/.eh_frame/.rela.dyn`) differ only by the layout shift (same
  sizes). The ~2.8 MB raw byte diff is relocation/symtab/address propagation of
  the single 16-byte function change, not a source divergence.
- All four: PIE, no TEXTREL, NEEDED = `libkernel.so, libScePad.so,
  libSceAudioOut.so, libSceUserService.so, libSceGnmDriver.so, libSceVideoOut.so`.
  No host path tokens (`C:/Program Files/Git` = 0; `p93_a19`/`dgps4-a45` = 0);
  `/app0/assets/shaders` = 1 clean token in each; the 4 `/work/` strings are LLVM
  libcxxabi/libunwind source paths in each ELF, not build-host paths.
- `search_native_rules.cpp` FILE symbol = 0 in all four ELFs;
  `ps4_openh264_hook.cpp` FILE symbol = 1 in all four (stub TU in OFF builds).
- OpenH264 ON details (`8a3b199b`, `881542f9`): `ps4OpenH264HookCompiled()` 8 B
  returns 1; `createPs4OpenH264DecodeHook()` 322 B allocates 0x200 B
  `OpenH264DecodeHook`, vtable `0x6bfe30` (referenced `0x6bfe40` in disasm),
  methods `0x4b8f80..0x4bb7f0`; `createPs4VideoDecodeHook()` (345 B, identical in
  all four) calls `createPs4OpenH264DecodeHook` at `0x4b7b40` (p16oh) after
  `queryPs4VideoBackendAvailability`/`selectPs4DecodeBackend`;
  `WelsCreateDecoder` ×2, `ps4-openh264-software-decode` ×1 only in ON builds;
  13 new libkernel imports resolve against `libkernel.so` (982 exports); no dynamic
  OpenH264 dependency (statically linked).

### 4. Original-exe comparison of `native_can_advance_challenge` (U10 gate; confirmed)

- Original exe: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
  151,393,064 B, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
  imagebase `0x140000000`. Function at VA `0x144e08170`; gate at VA `0x144e08212`
  (file offset `0x4e07812`), bytes
  `8b8774020000ffc083f8017cd185db7ecd398f380200007cc5486396a800000085d27eba4863c84803cb483bca7faf`
  (matches expected bytes exactly):
  `eax = win+1 (32-bit wrap); if (int32)eax < 1 fail; rounds > 0; required_wins > 0;
  rcx = (int64)(int32)eax + (int64)rounds; if (rcx > (int64)required_wins signed 64) fail`.
- Canonical `a1b86d9f`/`8a3b199b` (`0x31e16a..0x31e187`): `test r8d,r8d; js
  false`; `mov eax,[rcx+0x2c]; test; jle false`; `lea ecx,[rdx+r8]; inc ecx; cmp
  ecx,eax; setbe al` (32-bit unsigned compare). Source at `5ad3c14a`:
  `if (win + 1 < 1) return false; ... if ((win + 1) + rounds >
  it->second.required_wins) return false;` in signed `int`.
- p16 `9f39fd06`/`881542f9` (`0x31e16e..0x31e193`): `cmp r8d,0x7ffffffe; ja
  false`; `movsxd rax,[rcx+0x2c]; test; jle false`; `inc r8d; mov ecx,r8d; mov
  edx,edx; add rdx,rcx; cmp rdx,rax; setbe al` (64-bit unsigned compare). Source
  at `7fbce423` uses explicit `uint32` wrap + `memcpy` to `int` + `long long`
  sum.
- Equivalence simulation (Python transcription of the three gate sequences, 490
  boundary vectors = 10 win × 7 rounds × 7 required_wins values including
  `INT_MIN/INT_MAX/±1/0/INT_MAX-1/INT_MAX-2`, plus 200,000 random i32 triples):
  **0 mismatches canonical vs original, 0 mismatches p16 vs original** (200,490
  vectors). Reason: with `rounds ∈ [1, INT_MAX]` and `win ∈ [0, INT_MAX]`,
  `win + rounds + 1 ≤ 0xFFFFFFFF` never wraps uint32, and `win == INT_MAX` fails
  in all three (canonical: sum ≥ `0x80000001` > `required_wins ≤ 0x7FFFFFFF`;
  original/p16: explicit gate). Both canonical and p16 are therefore semantically
  identical to the shipping exe over the i32 domain. This matches agent-33's
  independent audit (5/1284 host parity mismatches are host-compiler UB effects,
  not present in `a1b86d9f` machine code).
- p16 also adds `src/gameplay/search_native_rules.{h,cpp}` (9,024 B `9bd8cc2e…`,
  7,847 B `14114924…`, U11/U18/U19) and `dg_search_native_rules` STATIC in
  `src/gameplay/CMakeLists.txt` (`e4cfddd5…`); not linked into the PS4 app ELF.
- Committed p16 parity evidence: `analysis/gameplay/p16_agent6_search_parity_results.json`
  at `7fbce423`, `total_compared_items=1284`, `mismatch_count=0`, inputs sha256
  `7db13c19…`, probe binary `d272d411…` (host-model evidence; not re-run here, not
  console evidence).

### 5. OpenH264 archive + PS4 app wiring (confirmed source/binary, console PENDING)

- `libdg_openh264_orbis.a`: 680,894 B, sha256
  `b6b52ad12010a8a990d556f65f7deb0d43bc0079bab174b837043ed80328aba6` (matches
  `docs/ps4/video_backend_v2.md` and agent-29 evidence pin). 37 members
  (`llvm-ar t`): 16 `codec__common__src__*`, 20 `codec__decoder__core__src__*`,
  1 `codec__decoder__plus__src__welsDecoderExt`; all 37 are ELF64 REL x86-64
  OSABI FreeBSD; 908 defined symbols, 379 referenced names, 52 unresolved external
  names (libc/pthread/C++ runtime) resolved at final link in the ON ELFs.
- `src/video/ps4_openh264_hook.cpp` at `7fbce423` (19,654 B): `OpenH264DecodeHook`
  capabilities `hardwareDecodeAvailable=false`, `softwareDecodeAvailable=true`,
  `supportsSeek=true`; in-tree MP4/H.264 demuxer (avc1/avc3 avcC, stss keyframe
  seek) + OpenH264 software decode; outputs RGBA8/YUV420p/NV12; rejects
  `asset://` and empty paths; no `sceVideodec2`; **no audio/AAC handling**.
- PS4 app wiring at `7fbce423`: `src/ps4_app/ps4_runtime_ports.cpp` constructs a
  `VideoService` with `makePs4VideoServiceConfig`, loads manifest candidates
  (`/app0/assets/prepared_movies_manifest.json`, `/app0/prepared_movies_manifest.json`,
  default), creates `Ps4VideoPresentation` and calls `presentation->tick(dt)` in
  `stepFrame()`; `src/ps4_app/runtime_engine.cpp` calls `video_service->update(dt)`;
  `src/ps4_app/ps4_entry.cpp` selects manifest paths. **None of these calls
  `preload`/`play`** (grep over `src/ps4_app` and runtime engine/facade/entry
  flow = 0 callsites). `src/runtime/ps4_video_presentation.cpp` holds preload
  wrappers but is not called by app code. Only `src/runtime/av_runtime.cpp`
  (line 132 `video_.preload`, line 164 `video_.play`) and `av_loop_adapter.cpp`
  call playback, used by host-only `src/host_av/host_av_player.cpp`.
- Consequence: OpenH264 ON closes the compile-time/ELF decoder gap and would make
  a `VideoService` preload/decode succeed instead of failing with "PS4 decode hook
  factory returned null", but the PS4 app currently never initiates movie playback
  and the hook cannot decode the AAC audio tracks present in 84/85 prepared movies.
  Movies/cut-ins therefore remain non-functional end-to-end at source level; this
  is a residual functional gap, not a boot/title crash cause.

### 6. Movie manifest audit (confirmed)

- `analysis/video/extracted_manifest.json` (401,626 B, sha256
  `5a3c8e2bcfc87cea16d02f59fcb49260259365f12ca03a1c0518b3669f0f7a9b`, schema
  `dgps4.video-extraction.v1`, task e04): 85 movies, all `yuv420p`; 84 H.264+AAC
  and 1 H.264 video-only; input resolutions 66 × 2560×1440, 18 × 1920×1080,
  1 × 1320×600; e04 actions 66 `transcode_1080p_h264_l42`, 18 `copy`,
  1 `remux_faststart`. Only 19/85 fit the PS4 hardware H.264 envelope baseline.
- Repo default `analysis/video/prepared_movies_manifest.json` (165,744 B, sha256
  `1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab`, schema
  `dgps4.prepared-movies.v1`, task e10, policy `action`): 66 transcode / 18 copy /
  1 remux, output bytes 376,766,973, mixed resolutions (66 × 1280×720, 18 ×
  1920×1080, 1 × 1320×600), pack_digest `0ad3fad8…` — stale, not the bundle-v2
  payload.
- Release manifest `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`
  (292,017 B, policy `uniform720`, described by
  `reports/evidence/p93/agent12/uniform720_manifest_regeneration.json`; file not
  committed as its own blob in the tag tree — `git grep 370f53cf` finds only
  references): 85/85 transcode to 1280×720 High@L4.0, output bytes 118,386,369,
  pack_digest `a670e088…`, all 85 outputs match bundle-v2 loose payload sha256 and
  bytes. This matches the 3 manifest copies in every uroot and the bundle loose
  totals.

## Changes

- Added `reports/evidence/p93/agent55/successor_and_release_audit.json` — machine-readable
  audit record (published release asset/blob table, canonical/a19 hashes, uroot diff
  manifests, verifier gate results, ELF diff, original-exe U10 gate disassembly and
  200,490-vector equivalence simulation, OpenH264 archive/symbol/wiring audit, movie
  manifest audit, exact commands and open items). Contains no binaries or original
  game data.
- Added `reports/helpers/p93-agent-55.md` — this report.
- No source/tool changes; no board/script/config changes. Remote agent-45 was used
  read-only (plus `C:\dgps4-a45\work\agent55_uroot_cmp.py` for the uroot comparison).

## Verification

All checks were real commands; labels: confirmed (observed), PENDING (not tested).

- `ssh RDP@agent-45` → `python C:\dgps4-a45\work\agent55_uroot_cmp.py`:
  - `official_dl` PKG re-hash = `c1d9a22a…` (2,784,952,320 B);
  - manifests: `official_dl` `4de1d490…` / 422 files / 2,762,823,233 B;
    `a44_verify_a12` identical; `a19_final` `7515f170…` / 422 / 2,762,823,233;
    `a19_oh264` `1061e88f…` / 422 / 2,763,301,457;
  - diffs: official vs a44_verify = 0; vs a19_final = 1 (`eboot.bin`
    `38ff5b9e` 6,904,240 → `b6c790bf` 6,904,240); vs a19_oh264 = 1 (`eboot.bin`
    → `18424a6a` 7,382,464); `param.sfo` absent in all four.
- Candidate out-dir checks on agent-45: both 18 files, `release-manifest=False`,
  `release_dir=False`, `SHA256SUMS.txt` 17 entries / 0 mismatches; `pkg_validate`
  28/0, `pkg-extract.log` 423 lines = 1 header + 422 unique `uroot` paths.
- Verifier simulation (local merge of `origin/agent-51/p93` verifier,
  `verify_p30_release_origin_a51.py`):
  - `verify_release_single(Path(a19 out metadata))` → `ok=False verdict=FAIL`
    `manifest.exists` for both candidates;
  - `_validate_reproduce(..., single_file=True)` → canonical 8/8 pass
    (`repo_commit=5ad3c14a…`), a19_final 7/8 fail `reproduce.repo_commit_recorded`,
    a19_oh264 7/8 fail same.
- `git show`/`git diff` at `5ad3c14a`, `7fbce423`, `origin/agent-51/p93`:
  - `search_collection.cpp` 5ad3c14a 166,882 B `50e15489…`; 7fbce423 167,969 B
    `6a7ee7e5…`; packaging tree copy 116,463 B `957bfbce…` (git blob `3c9eb415…`);
  - `search_native_rules.{h,cpp}` only at `7fbce423` (`9bd8cc2e…`, `14114924…`);
  - `git grep 370f53cf` in tag tree: only reference files, no manifest blob.
- ELF comparison (`work\agent55_p93\elf_compare.py`, four ELFs, 8.5–9.1 MB):
  symbol-size/address tables and key function disassembly as in Findings §3.
- Original exe: `objdump -d --start-address=0x144e08150 --stop-address=0x144e08270`
  on the PE confirmed the gate instruction stream and 47-byte hex at file offset
  `0x4e07812`; gate simulation 490 boundary + 200,000 random vectors = 200,490
  vectors, **0 mismatches** canonical vs original, **0** p16 vs original.
- `readelf -h` on `libdg_openh264_orbis.a`: 37/37 `ELF64`, `REL`, `X86-64`,
  `UNIX - FreeBSD`; `llvm-ar t`: 37 members; `nm -A --defined-only` / `-u`: 908
  defined, 379 referenced, 52 external; `libdg_openh264_orbis.a` sha256
  `b6b52ad12010a8a990d556f65f7deb0d43bc0079bab174b837043ed80328aba6`.
- `git show origin/agent-51/p93:analysis/video/...`: extracted manifest 401,626 B
  `5a3c8e2b…` (85 movies, 84 AAC + 1 video-only, input resolutions and actions
  above); default prepared manifest 165,744 B `1df0c144…` (output 376,766,973 B,
  pack_digest `0ad3fad8…`); uniform720 evidence 292,017 B `370f53cf…` (85 ×
  1280×720 High@L4.0, output 118,386,369 B, pack_digest `a670e088…`).
- GitHub API + downloaded assets: 8 asset digests match `sha256:` values; 5 raw
  blob matches, 3 LF-normalized matches; release metadata `draft=false`,
  `prerelease=true`, `target_commitish=35e15dee…`.
- Source grep/read at `7fbce423` for `ps4_app`, `runtime_engine`, `ps4_entry`,
  `ps4_video_presentation`, `av_runtime`, `av_loop_adapter`, `host_av_player`,
  `ps4_openh264_hook.cpp`, `ps4_video_decoder_selection.cpp`, `video_service.cpp`.
- **PENDING:** PS4 console/hardware boot or runtime test of `c1d9a22a`, `515bfc8f`,
  `961a4c82` (and of OpenH264 decoding / movie playback on hardware) — no console
  evidence was produced or observed by me. Host-boot slice results for the
  canonical extract are reported by other helpers (e.g. agent-42, agent-30) and
  were not re-run by me.

## Handoff / Next steps

- Do not adopt `515bfc8f` or `961a4c82` as-is: they are not release-staged and fail
  `verify_release_single` / `reproduce.repo_commit_recorded`; their packaging tree
  has an invalid `.git` gitfile and stale source that does not match the ELF build
  source. If a successor rebuild is desired:
  1. Build the ELF from a clean committed tree (record the real 40-hex
     `repo_commit_at_build`, include the p16 delta if desired and OpenH264 ON);
  2. Stage a real single-file release (`release-manifest.json` schema
     `dg.ps4-release-single/1`, `SHA256SUMS.txt`, `release_metadata` equivalent)
     and run the full `verify_p30_release.py` single-file mode (expect 8/8
     reproduce checks, 160/160 checks) plus live-download verification;
  3. Fix the PS4 app playback wiring: at least one call path must invoke
     `VideoService::preload`/`play` (or `Ps4VideoPresentation` preload) from the
     PS4 app/EventScript flow, play the 85/85 uniform720 movies, and handle the
     AAC audio tracks present in 84/85 movies (or document video-only playback);
  4. Update the tracked repo default `analysis/video/prepared_movies_manifest.json`
     from stale `1df0c144` to the uniform720 `370f53cf` content (or make the
     packaging override explicit in repo) so tag-tree replay does not depend on
     out-of-repo `C:/dgps4-a30/work/p93/final_inputs/...` files;
  5. Run a physical PS4 console test before any "final" claim.
- Published `ps4-fake-pkg-v2.1` facts to carry into release notes: `prerelease=true`
  on the tag, 3 CRLF JSON assets (semantically equal to LF blobs), official
  `mIkbc6ge` package `c1d9a22a…` is not the retired interim `6c411665…`, and the
  residual gaps (OpenH264 OFF, p16 absent, repo default manifest stale) are already
  disclosed in the release body.
- Opening the successor provenance gap to the owner: candidate `reproduce.sh`
  points to trees with `repo_commit_at_build='unknown'` and broken `.git`; clarify
  which commit/tree produced `9f39fd06…`/`881542f9…` (`C:\dgps4-a45\work\p93_a19_canon\src`
  with `patch_applied_sha256.txt` `6a7ee7e5…`/`14114924…` is the only direct
  evidence on agent-45).
