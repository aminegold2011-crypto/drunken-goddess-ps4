# fix05 — AAC production closure wiring notes (for owner agent-44)

Owner snapshot reviewed: `agent-44/fix05` @ `973c6bec` (AAC commit `1bbc3ca5`).
State verified by agent-53: host decoder + demuxer audio + tests PASS; Orbis
archive `libdg_aac.a` exists and is self-contained; production ELF still has
zero AAC symbols and all three production build entry points have no AAC logic.
This file lists the exact wiring still required so the packaged game actually
decodes movie audio instead of returning `AAC: decoder is not compiled in this
build` (the fail-closed stub in `src/video/aac_decoder.cpp` with
`DG_VIDEO_ENABLE_AAC=OFF`).

## 1. `.github/workflows/build-ps4.yml` (top-level env, next to OPENH264_*)

```yaml
# Pinned FDK-AAC v2.0.3 source for the Orbis AAC-LC decoder subset (fix05).
AAC_VERSION: "v2.0.3"
AAC_SHA256: "e25671cd96b10bad896aa42ab91a695a9e573395262baed4e4a2ff178d6a3a78"
AAC_URL: "https://github.com/mstorsjo/fdk-aac/archive/refs/tags/v2.0.3.tar.gz"
AAC_SRC: "/opt/pacbrew/ps4/fdk-aac-2.0.3"
```

Add a fetch step next to the OpenH264 fetch step in every job that builds
`drunken_goddess` or `dg_ps4_video_smoke` and runs host video tests
(`ps4-runtime`, `ps4-full-package`, host tests job if it enables AAC):

```yaml
      - name: Fetch pinned FDK-AAC v2.0.3 source for the Orbis AAC decoder
        run: bash scripts/ps4/ci/fetch-aac-ci.sh
```

## 2. `scripts/ps4/ci/build-ps4-runtime.sh` (mirror the OpenH264 closure block)

- Add `AAC_SRC="${AAC_SRC:-/opt/pacbrew/ps4/fdk-aac-2.0.3}"` near
  `OPENH264_SRC`; fail closed if `libAACdec/include/aacdecoder_lib.h` is missing.
- Build or reuse the Orbis archive:

```bash
LIBAAC="$BUILD_ROOT/aac-orbis/libdg_aac.a"
if [[ -n "${AAC_ORBIS_LIBRARY:-}" ]]; then
    [[ -s "$AAC_ORBIS_LIBRARY" ]] || die "AAC_ORBIS_LIBRARY missing: $AAC_ORBIS_LIBRARY"
    cp "$AAC_ORBIS_LIBRARY" "$LIBAAC"
else
    run_logged "$OUT_DIR/aac-orbis-build.log" \
        "$PYTHON_BIN" "$REPO_ROOT/scripts/ps4/ci/build_aac.py" \
        --variant orbis --src "$(native "$AAC_SRC")" --out-dir "$(native "$BUILD_ROOT/aac-orbis")" \
        --toolchain "$TOOLCHAIN_NATIVE" --cxx "$(native "$CXX_BIN")" --ar "$(native "$AR_BIN")" \
        --jobs "$JOBS" || die "FDK-AAC Orbis build failed (log: $OUT_DIR/aac-orbis-build.log)"
    cp "$BUILD_ROOT/aac-orbis/libdg_aac.a" "$LIBAAC"
fi
```

- Pass to CMake alongside the OpenH264 flags:

```
"-DDG_VIDEO_ENABLE_AAC=ON"
"-DDG_AAC_INCLUDE_DIR=$(native "$AAC_SRC")"
"-DDG_AAC_LIBRARY=$(native "$LIBAAC")"
```

- Post-link closure assertions (same style as the OpenH264 block):
  `readelf -sW` must show defined `aacDecoder_Open`, `aacDecoder_DecodeFrame`,
  `aacDecoder_ConfigRaw`, `aacDecoder_Close`, and `AacDecoder` C++ symbols
  (mangled names contain `11AacDecoder`); the binary must contain string
  `ps4-openh264-software-decode` (existing backend) and `aacDecoder_Open`.
  Write `aac-closure.txt` with `aac_decoder_enabled=ON`,
  `libdg_aac_orbis_bytes=`, `libdg_aac_orbis_sha256=`, `aac_elf_defined=1`.

## 3. `scripts/ps4/ci/build-ps4-full-package.sh`

Apply the same `AAC_SRC` + fetch/build/CMake/closure block. `build-ps4-gnm.sh`
only builds the GNM smoke target; if that target compiles `dg_video` sources
with `DG_VIDEO_ENABLE_AAC=OFF` that is fine for the smoke binary, but the
packaged `drunken_goddess` ELF must have AAC ON.

## 4. `scripts/ps4/ci/validate-workflow.py`

Mirror the OPENH264 checks: pin `AAC_VERSION`/`AAC_SHA256`/`AAC_URL`/`AAC_SRC`,
require `fetch-aac-ci.sh` (`100644` or `100755`) and `build_aac.py`,
`build-aac.sh` in the script allowlist, require `fetch-aac-ci.sh` steps in
`ps4-runtime` + `ps4-full-package`, and require `DG_VIDEO_ENABLE_AAC=ON`,
`DG_AAC_INCLUDE_DIR`, `DG_AAC_LIBRARY`, `aacDecoder_Open` in the runtime
script.

## 5. Verification after wiring

1. On agent-44: rebuild runtime with `AAC_SRC=C:/dgps4-a44/work/fix05/aac-ci-src`
   (and `OPENH264_SRC=.../openh264-2.6.0`) with the committed host/Orbis
   archives; expected new ELF sha != `d411aab3...` (old ELF predates AAC).
2. Assert `aacDecoder_Open`, `aacDecoder_Fill`, `aacDecoder_DecodeFrame`,
   `aacDecoder_Close`, `AacDecoder` symbols present in ELF and undefined-only
   imports are libc/libm only.
3. Re-run host suite with `DG_VIDEO_ENABLE_AAC=ON`: originals
   `hash64=57d6d32059f9047e`, prepared3 `hash64=aa7230b517382cd8`; with the
   round-2 patch (`round2_owner_snapshot_flush_test.patch`) originals PASS 1630
   checks and prepared3 PASS 73 checks (includes logo hash pin + flush contract).
4. Console playback of boot logo + event movie audio remains PENDING until a
   PS4 hardware run; do not claim console audio PASS from host tests.
