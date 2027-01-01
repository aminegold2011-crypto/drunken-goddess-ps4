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
