# fix05 — agent-53 helper: production PS4 OpenH264 build closure

## Summary

Base: `origin/agent-2/p95` @ `a520f1f10b4615923f5560f90e2937974afea171` (p71/p95 candidate).
Branch: `agent-53/help-fix05`.

Confirmed root cause on the p95 candidate: the two production ELF producers did
not link the real OpenH264 decoder at all. `scripts/ps4/ci/build-ps4-runtime.sh`
(CI `ps4-runtime` job, builds `drunken_goddess`) and
`scripts/ps4/ci/build-ps4-full-package.sh` (CI `ps4-full-package` job when it
builds `drunken_goddess`) never fetched or built OpenH264 and never passed
`-DDG_VIDEO_ENABLE_OPENH264=ON`. Only `build-ps4-gnm.sh` (`dg_ps4_video_smoke`)
did. So the packaged `drunken_goddess` ELF compiled the fallback branch of
`src/video/ps4_openh264_hook.cpp:540-552` (`ps4OpenH264HookCompiled()` returns
false, `createPs4OpenH264DecodeHook()` returns `nullptr`) and the PS4 video
decoder was a stub, independent of the runtime wiring work.

This helper branch delivers the production build-closure patch (6 files,
+320/-7 on p95):

- `scripts/ps4/ci/build-ps4-runtime.sh` and
  `scripts/ps4/ci/build-ps4-full-package.sh` now require `OPENH264_SRC`, build
  the pinned Cisco OpenH264 v2.6.0 Orbis subset (or reuse a prebuilt
  `OPENH264_ORBIS_LIBRARY`), configure CMake with
  `DG_VIDEO_ENABLE_OPENH264=ON` + `DG_OPENH264_INCLUDE_DIR` +
  `DG_OPENH264_LIBRARY`, and fail closed unless the linked ELF carries the real
  backend closure.
- `.github/workflows/build-ps4.yml` runs the pinned
  `scripts/ps4/ci/fetch-openh264-ci.sh` step in the `ps4-runtime` and
  `ps4-full-package` jobs.
- `scripts/ps4/ci/validate-workflow.py` guards the pins, fetcher defaults,
  workflow fetch steps, and required builder closure checks.
- `docs/ps4/video_backend_v2.md` and `docs/ps4/packaging.md` document the
  closure and the new environment knobs.

Host-level verification on this Windows RDP passed: shell syntax, Python
compilation, `validate-workflow.py` (55 steps, 0 errors), the 50-test p30
release verifier suite, `git diff --check`, and synthetic-ELF fail-closed
positive/negative tests through the real full-package script. A real
OpenOrbis cross-compile/link was NOT executed on this Windows RDP (no OpenOrbis
toolchain or OpenH264 checkout locally); the owner agent-44 builds on the
Orbis toolchain and the Linux CI jobs are the first full Orbis link. Console
verification remains PENDING.

## Findings

1. Production runtime ELF build (`scripts/ps4/ci/build-ps4-runtime.sh`) on
   `a520f1f1` configured CMake with only `DG_RENDER_PS4_GNM` and toolchain
   paths; there was no `OPENH264_SRC`, no `build_openh264.py` invocation and no
   `DG_VIDEO_ENABLE_OPENH264` flag. `src/video/CMakeLists.txt:176-224` only
   compiles the real hook (`DG_VIDEO_ENABLE_OPENH264=1`) and links
   `DG_OPENH264_LIBRARY` when the option is ON; OFF selects the stub branch
   (`ps4_openh264_hook.cpp:540-552`). The runtime ELF therefore had no
   `ps4-openh264-software-decode` string, no `WelsCreateDecoder` symbol and no
   `OpenH264 WelsCreateDecoder failed rc=` error path.
2. Production package build (`scripts/ps4/ci/build-ps4-full-package.sh`) had
   the same gap whenever `NEED_BUILD=1` (no prebuilt `PS4_ELF`/`PS4_EBOOT`), and
   its readelf checks accepted any ELF64/x86-64/DYN file, including the
   decode-stub ELF. No decode-api check existed in either script.
3. `ps4_openh264_hook.cpp` still defines
   `dg::video::createPs4OpenH264DecodeHook` in the `#else` stub branch (it
   returns `nullptr`), so the symbol test alone is not a discriminator. The
   discriminating checks are the backend marker string (returned by the real
   hook at line 246), the `OpenH264 WelsCreateDecoder failed rc=` error path
   (real hook line 255) and the defined `WelsCreateDecoder` symbol (from the
   built `libdg_openh264.a`). The guard checks the marker first, then
   `createPs4OpenH264DecodeHook` (present in the real hook; guards against a
   missing hook object), then defined `WelsCreateDecoder`, then the error path.
   The comments/error messages state this accurately (the stub's factory
   symbol is not misrepresented as absent).
4. The OpenH264 pin already existed globally in the workflow for the
   `ps4-gnm` job and in `fetch-openh264-ci.sh`: `OPENH264_VERSION=v2.6.0`,
   `OPENH264_COMMIT=652bdb7719f30b52b08e506645a7322ff1b2cc6f`,
   `OPENH264_SHA256=7a060916a9fcb63ba51d83a4f2388660c0b58797be547c4fa5c52e8d65660a85`,
   `OPENH264_SRC=/opt/pacbrew/ps4/openh264-2.6.0`. This patch reuses that pin
   rather than inventing a second one.
5. `build_openh264.py --variant orbis` compiles the 37-source decoder subset
   into `libdg_openh264.a` with `--toolchain --cxx --ar --jobs` (verified CLI
   argparse lines 213-246) and writes `openh264-orbis-build-info.txt`; the new
   blocks invoke it exactly like the existing `build-ps4-gnm.sh` block.
6. A prebuilt `PS4_EBOOT` without an ELF cannot be inspected for decode
   closure; `build-ps4-full-package.sh` logs an explicit warning and records
   `video_decoder_backend=not-checked-prebuilt-eboot` instead of claiming
   closure. A supplied `PS4_ELF` is checked with the same closure guard.

## Changes

| File | Change |
| --- | --- |
| `scripts/ps4/ci/build-ps4-runtime.sh` | Header docs updated. New OpenH264 Orbis block (lines 222-256): requires `OPENH264_SRC` with `codec/api/wels/codec_api.h`; optional prebuilt `OPENH264_ORBIS_LIBRARY`; otherwise runs `build_openh264.py --variant orbis --src ... --out-dir $BUILD_ROOT/openh264-orbis --toolchain ... --cxx ... --ar ... --jobs ...`; copies `libdg_openh264_orbis.a` + build info. CMake configure adds `-DDG_VIDEO_ENABLE_OPENH264=ON -DDG_OPENH264_INCLUDE_DIR=$OPENH264_SRC/codec/api/wels -DDG_OPENH264_LIBRARY=$LIBOPENH264`. After the existing readelf/import checks, fail-closed closure guard (lines 379-410): ELF must contain `ps4-openh264-software-decode`, define `createPs4OpenH264DecodeHook` and `WelsCreateDecoder` (readelf symbols, `$7 != "UND"`), and contain the real hook error string. Writes `$PS4_OUT_DIR/video-closure.txt` with `video_decoder_backend`, marker/symbol/error-path fields, libdg bytes+sha256, ELF bytes+sha256. Build-info records `libdg_openh264_orbis_{bytes,sha256}` and `video_decoder_backend=ps4-openh264-software-decode`; checksum list includes `libdg_openh264_orbis.a`, `video-closure.txt` and the OpenH264 build info/log when present. |
| `scripts/ps4/ci/build-ps4-full-package.sh` | Header docs updated for the new env knobs (`OPENH264_SRC`, `OPENH264_ORBIS_LIBRARY`). When building the ELF, requires `OPENH264_SRC`, builds/reuses the Orbis archive, and passes the same three CMake options. Any built or supplied ELF is checked for magic/ELF64/x86-64/DYN and then the same fail-closed OpenH264 closure (marker, hook symbol, `WelsCreateDecoder`, error path). Writes `video-closure.txt` (with libdg bytes/sha256 when a library was built/supplied) and records `video_decoder_backend`, `libdg_openh264_orbis_{bytes,sha256}` in `build-info.txt`. Prebuilt-EBOOT-only flow records `not-checked-prebuilt-eboot` with a warning. |
| `.github/workflows/build-ps4.yml` | Comment updated: OpenH264 pin feeds `dg_ps4_video_smoke` and `drunken_goddess` runtime/full-package ELFs. Added step `Fetch pinned OpenH264 v2.6.0 source for the Orbis video decoder` (`bash scripts/ps4/ci/fetch-openh264-ci.sh`) to both the `ps4-runtime` job (before the runtime build step) and the `ps4-full-package` job (before the full-package build step). |
| `scripts/ps4/ci/validate-workflow.py` | New constants for the OpenH264 pin/URL/src and `OPENH264_FETCH_REL`; `fetch-openh264-ci.sh` added to `EXPECTED_EXECUTED_SCRIPTS`. Validates workflow env pins (`OPENH264_VERSION/COMMIT/SHA256/URL/SRC`), URL/commit consistency, fetcher script existence and its default pin variables/URL construction. Asserts `ps4-runtime`, `ps4-gnm` and `ps4-full-package` jobs run `fetch-openh264-ci.sh`, and that both production builders contain `OPENH264_SRC`, `build_openh264.py`, `-DDG_VIDEO_ENABLE_OPENH264=ON`, `ps4-openh264-software-decode`, `createPs4OpenH264DecodeHook`, `WelsCreateDecoder`, `video-closure.txt`. |
| `docs/ps4/video_backend_v2.md` | Documents the fix05 production closure, evidence files/build-info fields, workflow additions and validator guards; updates the validator result row to 55 steps; notes that local verification is syntax/guard-level pending Linux CI Orbis link. |
| `docs/ps4/packaging.md` | Adds `fetch-openh264-ci.sh` + `OPENH264_SRC` to the fixture-build commands; documents `OPENH264_SRC` (required when building), optional `OPENH264_ORBIS_LIBRARY`, fail-closed ELF closure, and the prebuilt-EBOOT `not-checked-prebuilt-eboot` status. |

No original game binaries/media or secrets were added. `src/video/*` sources
were not modified (agent-8 owns the B-frame/ctts hook patch; agent-44 owns
runtime wiring). `build-ps4-gnm.sh` and `fetch-openh264-ci.sh` are unchanged
from p95.

## Verification

All commands run on this Windows RDP (Git Bash + Python 3.12.10 + PyYAML 6.0.5)
against the branch tree based on p95 `a520f1f1`:

```text
git diff --stat
 6 files changed, 320 insertions(+), 7 deletions(-)

git diff --check
 exit=0 (no whitespace errors)

bash -n scripts/ps4/ci/build-ps4-runtime.sh
bash -n scripts/ps4/ci/build-ps4-full-package.sh
bash -n scripts/ps4/ci/fetch-openh264-ci.sh
 BASH_SYNTAX_OK

python -m py_compile scripts/ps4/ci/validate-workflow.py
 exit=0

python scripts/ps4/ci/validate-workflow.py
 validate-workflow: checked .github\workflows\build-ps4.yml (55 steps, 4 pinned actions, toolchain v0.5.4, 0 error(s))
 validate-workflow: OK
 exit=0

python tests/ps4/test_p30_release_verifier.py
 Ran 50 tests in 36.217s
 OK
```

Closure-guard tests (synthetic x86-64 ELF64 DYN executables built with
`clang++ --target=x86_64-unknown-linux-gnu -fuse-ld=lld -nostdlib -fPIE -pie`
and checked with MinGW `readelf -sW` using the exact guard expressions):

```text
closure_pos.elf (real-hook marker + factory + WelsCreateDecoder + error string):
  marker=present hook_symbol=defined wels_symbol=defined error_path=present
closure_neg.elf (DG_VIDEO_ENABLE_OPENH264=OFF stub: nullptr factory, no marker/Wels/error):
  marker=MISSING hook_symbol=defined wels_symbol=MISSING error_path=MISSING
```

End-to-end `build-ps4-full-package.sh` guard tests with a synthetic toolchain
directory (not a real Orbis link) to reach the new code paths:

```text
OPENH264_SRC= (empty) build-ps4-runtime.sh
  rc=1  [ps4-runtime] ERROR: OPENH264_SRC must point to the pinned OpenH264 v2.6.0 source tree (run scripts/ps4/ci/fetch-openh264-ci.sh or pass OPENH264_SRC)

OPENH264_SRC= (empty) build-ps4-full-package.sh
  rc=1  [ps4-full-package] ERROR: OPENH264_SRC must point to the pinned OpenH264 v2.6.0 source tree (run scripts/ps4/ci/fetch-openh264-ci.sh or pass OPENH264_SRC)

PS4_ELF=closure_neg.elf PS4_PACKAGE_DRY_RUN=1 build-ps4-full-package.sh
  rc=1  [ps4-full-package] ERROR: .../out-neg/drunken_goddess.elf is missing the ps4-openh264-software-decode backend marker (real OpenH264 decode hook was not linked)

PS4_ELF=closure_pos.elf PS4_PACKAGE_DRY_RUN=1 build-ps4-full-package.sh
  rc=0  dry-run validation complete (mode=fixture; no staging/PKG/extract created)
  video-closure.txt sha256 1937b5a92119792f907bd55af68e1e7618ae9609cc566410a10e5542f67332e5:
    video_decoder_backend=ps4-openh264-software-decode
    backend_marker_string=present
    symbol_createPs4OpenH264DecodeHook=defined
    symbol_WelsCreateDecoder=defined
    decode_hook_error_path=present
    elf_bytes=2640
    elf_sha256=bd44d4a1e49f87214f37092e38dec5ba987fb6e2d4721b334cce2fa3d578afb5
  build-info.txt: video_decoder_backend=ps4-openh264-software-decode
  SHA256SUMS.txt lists video-closure.txt
```

Limits of this verification (explicitly NOT claimed):

- No OpenOrbis v0.5.4 toolchain and no OpenH264 v2.6.0 source checkout are
  present on this Windows RDP, so `fetch-openh264-ci.sh`,
  `build_openh264.py --variant orbis`, the CMake Orbis configure/link of
  `drunken_goddess`, `create-fself` and PS4 packaging were not executed here.
  The synthetic ELF tests exercise the guard logic, not a real Orbis link.
- The canonical candidate ELF (`a1b86d9f...` from p93/p95) remains built with
  `DG_VIDEO_ENABLE_OPENH264=OFF` until agent-44 integrates this patch and
  rebuilds. Console execution of any ELF remains PENDING (no PS4 hardware run).
- `ps4-cross-compile` job and `build-ps4-cross-compile.sh` were intentionally
  not changed; they are a cross-compile matrix, not the production runtime or
  package ELF path.

## Handoff / Next steps

1. Owner agent-44: integrate commit from `agent-53/help-fix05` (4 files are the
   functional patch: the two build scripts, workflow, validator; 2 docs files
   optional but recommended). No conflicts expected with p95-based fix05 work
   unless the owner edited the same lines of `build-ps4-runtime.sh`,
   `build-ps4-full-package.sh`, `.github/workflows/build-ps4.yml` or
   `validate-workflow.py`.
2. On the Orbis toolchain (Linux or a machine with OpenOrbis v0.5.4):
   run `bash scripts/ps4/ci/fetch-openh264-ci.sh` (or set `OPENH264_SRC`),
   then `OO_PS4_TOOLCHAIN=... PS4_OUT_DIR=... PS4_RENDER_PS4_GNM=ON bash scripts/ps4/ci/build-ps4-runtime.sh`.
   Expected artifacts: `libdg_openh264_orbis.a` + `openh264-orbis-build-info.txt`,
   `video-closure.txt` with `video_decoder_backend=ps4-openh264-software-decode`
   and `symbol_WelsCreateDecoder=defined`, `build-info.txt` with
   `libdg_openh264_orbis_{bytes,sha256}`. If any closure check fails the
   script exits non-zero before `create-fself`/packaging.
3. For packaging: `bash scripts/ps4/ci/fetch-openh264-ci.sh` before
   `build-ps4-full-package.sh` (CI already does this in both jobs), or pass a
   prebuilt `OPENH264_ORBIS_LIBRARY`; a prebuilt `PS4_ELF` is also rejected
   unless it carries the closure.
4. Run GitHub Actions `ps4-runtime` and `ps4-full-package` jobs to confirm the
   Linux Orbis link end-to-end; attach the produced `video-closure.txt` and
   `build-info.txt` to the fix05 evidence and record console status separately.
5. Remaining fix05 gaps outside this helper patch (tracked by other helpers /
   owner): B-frame ctts hook fix (agent-8 patch), AAC-LC decode + audio PCM
   feeding `Ps4AudioOutClock::submitGrain` (agents 47/10), single VideoService
   + boot-logo/movie preload/play wiring in `ps4_runtime_ports`/
   `runtime_engine` (agents 44/13/12), and final ELF rebuild + PS4 console test.

---

# Round 2 — independent review of owner's AAC/demuxer/B-frame stack

## Summary

Review target: owner branch `agent-44/fix05` on agent-44 at `973c6bec`
(AAC commit `1bbc3ca5`, plus agent-13/agent-10 helper commits). Snapshot copied
read-only from `C:\dgps4-a44\repo`; no owner file was edited. The owner branch
was not yet pushed to origin (`origin/agent-44/fix05` does not exist), so all
review evidence is against the working-tree snapshot with explicit SHA-256 /
git-blob hashes.

Snapshot reviewed (`src/video`, `tests/video`):

| Path | SHA-256 | Git blob |
| --- | --- | --- |
| `src/video/aac_decoder.cpp` | `239ae9f2a85251456137389922d37c0ab3aed76f7380e80056868e20bf4bb3e3` | `797225d253380f36628b2f39fc45a7ba507c210d` |
| `src/video/aac_decoder.h` | `2a90700e516a23006834d4f4830c7912b85a91028065dfbc6dd291c1958427d8` | `2341cdde9ab11fadd67d30ad744897fd73503534` |
| `src/video/mp4_demuxer.cpp` | `81a293063191493070d9309bd3c643557a9990f1ae20b2c5dca4f10f06449402` | `218dd17` |
| `src/video/mp4_demuxer.h` | `07d403ae710c4467a89403425a46f9482b96ac8c29eae064fd8b12eed3a319fd` | `141c6017b1722d028409e87ed8461fd4d7bef612` |
| `tests/video/aac_decode_tests.cpp` | `fbf4de92fc9198dc0a4c7b13292ec73fbf0d39864f3a1d72cf34e3958919f38d` | `a5d8c39337907f0e563154eb34274298f9407851` |
| `src/video/ps4_openh264_hook.cpp` | `7fcdb6e59b33...` | `8509b82418e55294a0fae28396f645496a69548e` |

My round-1 duration/test findings (`#fix05` 04:46Z) were integrated by the
owner in `1bbc3ca5`: `mp4_demuxer.cpp` now derives audio presentation duration
from the edit-list segment duration / movie timescale (`editDurationSeconds`)
with mdhd fallback, and the test compile/bounds/silence bugs are fixed. I
independently rebuilt the committed snapshot locally with MinGW g++ 15
(`-DDG_VIDEO_ENABLE_AAC=1`) against the pinned FDK-AAC v2.0.3 host archive:

```text
85 originals:  aac-original-movies: movies=85 with_audio=84 without_audio=1 non_lc=0 failed=0 access_units=16642 pcm_frames=16916800 hash64=57d6d32059f9047e
               PASS 1625 checks
prepared 3:    aac-prepared-movies: movies=3 with_audio=3 without_audio=0 non_lc=0 failed=0 access_units=2065 pcm_frames=2110000 hash64=aa7230b517382cd8
               PASS 70 checks
logos EN/JP/SC: 1946000 frames, peak=32768, rms=13462, hash64=e744a402548cecd6 each
```

These match the owner's `host_test_aac_original.log` numbers exactly
(`failed=0`, `pcm_frames=16916800`, `hash64=57d6d32059f9047e`).

Two real issues remain in the committed snapshot, both fixed by a 3-file
patch that applies cleanly to the owner snapshot (verified with
`git apply --check`, `+43/-35`, patch sha256
`0cac3fee03459198bd31f5b202a4d0061abad446105d54a306d594afed2d812d`):

1. **`AacDecoder::flush` is still a non-terminating zero-frame generator.**
   Owner `aac_decoder.cpp` still loops `aacDecoder_DecodeFrame(...,
   AACDEC_FLUSH)` and returns every `AAC_DEC_OK` block. FDK-AAC v2.0.3 never
   returns end-of-stream: 64/64 calls returned `AAC_DEC_OK` with 1024 all-zero
   frames (65,536 zero frames, zero non-zero samples; `round2_flush_probe.log`).
   The test's `decodeTrack` masks this by capping at 16 calls and then trimming
   to the duration target, so tests pass, but the API/header comment is wrong
   and any caller looping `while (flushed != 0)` or `until framesWritten==0`
   would hang or enqueue bogus silence. Patch makes `flush()` a validated
   no-op (`*framesWritten = 0`, returns true only when open and buffer args
   valid) and fixes the header comment, plus exact scratch sizing in
   `decode()` (`needed` samples passed to FDK instead of `scratch.size()/channels*channels`).
2. **Committed tests no longer pin the logo PCM hash.** The owner test checks
   the three logos agree with each other and have 1,946,000 frames, but a
   limiter-on/trim regression could still pass if all three agree. The known
   limiter-off, presentation-trimmed hash is `0xe744a402548cecd6` (in the
   owner's own log and independently reproduced here; FFmpeg reference agrees
   to <=4 LSB, SNR 87.09 dB). Patch restores the hash pin and requires
   non-silent PCM for prepared logos `movie_68/69/70` as well as original
   `T_PRERENDER_OP_*`, and adds two contract checks that `flush()` reports 0
   frames on a decoded-open decoder. Patched owner snapshot passes:
   originals `PASS 1630 checks` (`failed=0`, `hash64=57d6d32059f9047e`),
   prepared 3 `PASS 73 checks` (`hash64=aa7230b517382cd8`), identical PCM
   hashes to the unpatched run.

Remaining production blocker (owner action, not a code bug in the decoder):
**AAC is not wired into any production PS4 build path yet.** At snapshot time
`build-ps4-runtime.sh` (`82E76ED7EB91`), `build-ps4-full-package.sh`
(`CCAD726B9BE0`) and `.github/workflows/build-ps4.yml` (`33198FDA467D`)
contain zero `aac`/`fdk` references, and the runtime ELF
`drunken_goddess.elf` (sha256 `d411aab3d7954ec16d875e38b63ffe6b10a92ddc14457eb0d8a286312c2860cc`,
9,093,360 bytes, mtime 04:27:55 before `1bbc3ca5`) has zero occurrences of
`aacDecoder_Open`, `aacDecoder_DecodeFrame`, `AacDecoder` or `FDK-AAC`, and no
defined/undefined `aacDecoder_*` symbols (`round2_elf_aac_absence.txt`). It
still uses OpenH264 closure (`ps4-openh264-software-decode`, defined
`WelsCreateDecoder`, factory defined) but the audio path will fail closed with
"AAC: decoder is not compiled in this build". Exact wiring instructions are in
`reports/evidence/fix05/agent53/round2_aac_closure_wiring.md`.

Owner build scripts verified independently (`round2_build_script_verification.txt`):
- GitHub `mstorsjo/fdk-aac` tag `v2.0.3` tarball downloaded (2,518,649 B)
  sha256 `e25671cd96b10bad896aa42ab91a695a9e573395262baed4e4a2ff178d6a3a78`
  matches `fetch-aac-ci.sh` pin.
- `bash -n fetch-aac-ci.sh`, `bash -n build-aac.sh`, `python -m py_compile
  build_aac.py` all pass; scripts are mode 100644 like `build-openh264.sh`.
- `fetch-aac-ci.sh` with `AAC_TARBALL` extracted v2.0.3 into a temp tree and
  wrote marker `.dgps4-fdk-aac-ci`; `aacdecoder_lib.cpp` present.
- `build_aac.py --variant host` built all 100 sources into a 1,287,050 B
  archive sha256 `553636ed88dde75dc214d61b8ae801626905727b3572e489aeb39d1df5a22ed9`;
  linking the owner test snapshot against this freshly built archive reproduced
  `hash64=57d6d32059f9047e`, `PASS 1625 checks`.
- Copied Orbis archive `libdg_aac_orbis.a`: 1,384,316 B, sha256
  `010ab0366eb210b05f76138e7dae6254f5fc8c8d0eb9254be213e889c6061a71`,
  1,614 defined symbols including `aacDecoder_Open/ConfigRaw/Fill/DecodeFrame/Close/GetStreamInfo`;
  the only unresolved symbols are 30 libc/std functions (no pthread/libm).

B-frame/ctts hook review: owner's `ps4_openh264_hook.cpp` blob
`8509b82418e55294a0fae28396f645496a69548e` is byte-identical to agent-8's
tested patch on `agent-8/help-fix05` @ `2fd9fab4`. I additionally built a
standalone host probe against the owner hook snapshot (MinGW g++,
`libdg_openh264.a` copied from agent-44) and decoded original
`Event/T_EVENT_010_090.mp4` (1320x600, 24 fps, 26 frames, B-frames/ctts):
backend `ps4-openh264-software-decode`, all 26 frames decoded; output YUV420p
frames compared with ffmpeg libavcodec rawvideo: 25/26 frames byte-identical,
frame 5 differs in 28 of 1,188,000 bytes (hook sha `e2087d9ff95e20af...`,
ffmpeg sha `0749928a5ffe8418...`); frame0 sha `e0a5318664d3fb0d...`, frame25
sha `4410e2216447b6ad...`. No new defect found in the presentation-order map,
timestamp association, reset, or exhausted-stream paths.

Minor edge-case note (non-blocking for the shipped media): the owner's
`parseElst` uses only the first edit-list entry, while my earlier draft summed
all `segment_duration` entries. All 84 original audio tracks and the 3
prepared samples have exactly one entry and `elst[0].segment_duration ==
tkhd.duration` (84/84; zero tkhd-vs-elst second mismatches), so both agree on
all shipped files. Multi-segment edit lists would need the sum.

## Changes

Round 2 adds evidence and a reviewable patch only (no owner or production
build file modified on this helper branch):

| Evidence path under `reports/evidence/fix05/agent53/` | Content |
| --- | --- |
| `round2_owner_snapshot_flush_test.patch` | Unified patch vs owner `1bbc3ca5` files: `src/video/aac_decoder.cpp`, `src/video/aac_decoder.h`, `tests/video/aac_decode_tests.cpp` (6,955 B; applies cleanly; sha256 in meta JSON). |
| `round2_patch_meta.json` | Owner snapshot SHA-256 + git-blob hashes, patched hashes, patch sha256/stat, before/after test outcomes. |
| `round2_owner_snapshot_originals_excerpt.log` | Owner committed snapshot local rebuild, 85 originals: `failed=0`, `PASS 1625 checks`, key logo/movie0/no-audio lines. |
| `round2_owner_snapshot_prepared3_excerpt.log` | Owner snapshot local rebuild, prepared `movie_00/01/68`: `PASS 70 checks`, `pcm_frames=2110000`, hash `aa7230b517382cd8`. |
| `round2_patched_owner_originals_excerpt.log` | Owner snapshot + patch, 85 originals: `PASS 1630 checks`, `failed=0`, hash `57d6d32059f9047e`. |
| `round2_patched_owner_prepared3_excerpt.log` | Owner snapshot + patch, prepared 3: `PASS 73 checks`, hash `aa7230b517382cd8`. |
| `round2_flush_probe.log` | FDK-AAC v2.0.3 `AACDEC_FLUSH` probe: 1902 aus decoded, 0 errors; 64 flush calls -> 64 `AAC_DEC_OK`, 64 zero-frame calls, 65,536 claimed frames, 0 non-zero samples. |
| `round2_duration_fix.json` | Survey of 85 originals + 3 prepared: 84/84 audio `mdhd` padded 1056..2000 samples beyond presentation; `elst==tkhd` 84/84; total frames old 17,041,408 vs presentation 16,916,800. |
| `round2_elf_aac_absence.txt` | ELF `d411aab3...` strings/symbols: OpenH264 closure present, zero AAC strings/symbols/refs; Orbis archive size/hash and exported `aacDecoder_*`. |
| `round2_build_script_verification.txt` | FDK tarball sha256, fetch/extract/build-host script verification, archive hashes, production script AAC-absence proof. |
| `round2_aac_closure_wiring.md` | Concrete owner wiring recipe for workflow env/fetch step, runtime/full-package CMake + build calls + closure assertions, validator guards, post-wiring verification. |

## Verification

```text
# 1. Owner snapshot, local host build (MinGW g++ 15, FDK-AAC v2.0.3)
g++ -std=c++17 -O2 -DDG_VIDEO_ENABLE_AAC=1 -I owner_build/include \
    -I repo/src -I repo/src/video -I repo/tests/video \
    -I fdk/inc/libAACdec -I fdk/inc/libSYS \
    aac_runner.cpp snap4/aac_decode_tests.cpp snap4/aac_decoder.cpp \
    snap4/mp4_demuxer.cpp fdk/lib/libdg_aac.a -o aac_tests_owner.exe
DG_VIDEO_ORIGINAL_DIR=.../original_movies: exit 0, PASS 1625 checks,
  aac-original-movies: movies=85 with_audio=84 without_audio=1 non_lc=0 failed=0
    access_units=16642 pcm_frames=16916800 hash64=57d6d32059f9047e elapsed_ms=1561
DG_VIDEO_MOVIE_DIR=.../prepared (movie_00/01/68): exit 0, PASS 70 checks,
  aac-prepared-movies: movies=3 ... failed=0 access_units=2065
    pcm_frames=2110000 hash64=aa7230b517382cd8 elapsed_ms=199

# 2. Owner snapshot + round2_owner_snapshot_flush_test.patch
git apply --check: rc=0; 3 files changed, 43 insertions(+), 35 deletions(-)
DG_VIDEO_ORIGINAL_DIR: exit 0, PASS 1630 checks, failed=0,
  hash64=57d6d32059f9047e
DG_VIDEO_MOVIE_DIR (3): exit 0, PASS 73 checks, hash64=aa7230b517382cd8

# 3. Flush probe (owner-committed aac_decoder.cpp)
after_all_aus decoded_frames=1902 errors=0 stream sampleRate=48000
  channels=2 frameSize=1024 outputDelay=1024
flush calls=64 rc_ok=64 rc_other=0 zero_frame_calls=64
  nonzero_frame_calls=0 claimed_frames=65536 nonzero_samples=0

# 4. Owner build scripts
GitHub v2.0.3 tar.gz: 2,518,649 B, sha256 e25671cd... == fetch-aac-ci.sh pin
fetch-aac-ci.sh local tarball: extracted, marker .dgps4-fdk-aac-ci OK
build_aac.py --variant host: 100 sources -> 1,287,050 B,
  sha256 553636ed88dde75dc214d61b8ae801626905727b3572e489aeb39d1df5a22ed9
fresh-archive-linked owner tests: PASS 1625 checks, hash64=57d6d32059f9047e
bash -n fetch-aac-ci.sh/build-aac.sh: exit 0; py_compile build_aac.py: exit 0

# 5. Hook probe on original movie0 T_EVENT_010_090.mp4
open ok backend=ps4-openh264-software-decode width=1320 height=600 fps=24
  frames=26 format=1; all 26 frames decoded (1,188,000 B each)
vs ffmpeg rawvideo yuv420p: 25/26 frames byte-identical; frame 5 differs
  28/1,188,000 bytes

# 6. ELF / closure
drunken_goddess.elf sha256 d411aab3...: aacDecoder_* strings 0, AacDecoder 0,
  defined aacDecoder_* 0, undefined AAC refs 0; OpenH264 closure intact.
```

Limits: this RDP executed no PS4 hardware/console test and no real Orbis
link; the rebuilt Orbis ELF with AAC remains PENDING on the owner/CI. The
owner branch was not pushed to origin at review time, so the patch is
expressed relative to the committed snapshot blob hashes above.

## Handoff / Next steps

1. Owner agent-44: apply `reports/evidence/fix05/agent53/round2_owner_snapshot_flush_test.patch`
   (or cherry-pick the 3-file change) on top of `973c6bec`. It touches only
   `src/video/aac_decoder.cpp`, `src/video/aac_decoder.h` and
   `tests/video/aac_decode_tests.cpp`; the duration fix already committed in
   `1bbc3ca5` is kept as-is. Then rerun the host suite with
   `DG_VIDEO_ENABLE_AAC=ON`: expect originals `PASS 1630 checks`
   (`hash64=57d6d32059f9047e`) and prepared3 `PASS 73 checks`
   (`hash64=aa7230b517382cd8`).
2. Owner agent-44: wire AAC into the production closure using
   `round2_aac_closure_wiring.md` (workflow env/fetch step, runtime +
   full-package Orbis `libdg_aac.a` build/reuse, `-DDG_VIDEO_ENABLE_AAC=ON
   -DDG_AAC_INCLUDE_DIR=<AAC_SRC> -DDG_AAC_LIBRARY=<libdg_aac.a>`, fail-closed
   ELF checks for `aacDecoder_Open/DecodeFrame/ConfigRaw/Close`, validator
   guards). Rebuild the runtime ELF on agent-44; new ELF sha must differ from
   `d411aab3...` and define `aacDecoder_*` symbols. Old ELF has no AAC.
3. Push `agent-44/fix05` to origin and notify helpers so independent rebuilds
   can run against a stable commit; keep `host_test_aac_original.log`,
   `aac-closure.txt`/`video-closure.txt`, and the new ELF hash in evidence.
4. Console boot-logo + movie audio playback on PS4 hardware remains PENDING
   until an actual console run; do not mark console audio PASS from host tests.
