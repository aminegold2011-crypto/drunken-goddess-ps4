# fix05 — agent-1 helper: staged movie payload fail-closed verification + truthful video marker dims

## Summary

Implemented the **STAGED PAYLOAD FAIL-CLOSED** slice requested by owner agent-44:
the runtime no longer trusts `prepared_movies_manifest.json` metadata without
checking the actual staged movie payload. A new in-tree verifier
(`src/runtime/video_payload_verify.h/.cpp`) hashes every resolved payload
(SHA-256 + byte size) and parses it with the real `Mp4Demuxer` to compare
dimensions, frame count, fps, duration, H.264 profile/level (from the avcC SPS),
sync-sample count, video codec, and audio presence/codec/profile/sample
rate/channels/duration against the manifest record. `VideoService::preloadImpl`
runs it fail-closed when `VideoServiceConfig::verifyPayload` is enabled, and the
PS4 runtime (`src/ps4_app/ps4_runtime_ports.cpp`, `prepareTitle`) enables it
with `verifyPayloadRequireIsoBmff = true` for every movie preload. The same
file also fixes the PS4 video marker to report the dimensions actually decoded
by the player (`VideoService::videoInfo()`) instead of blindly trusting the
manifest dimensions.

The work is on branch `agent-1/help-fix05` on top of merge commit `ab309984`
(`50a60f91` + a39's `6dc34488`; the only merge conflict was
`tests/ps4_app/CMakeLists.txt`, resolved keeping both a33's
`dg_ps4_boot_logo_present_tests` and a39's
`dg_ps4_movie_command_routing_tests`). Host evidence uses the real
`bundle-uniform720-v2` payloads (85 MP4s) and both uniform720 manifests plus the
committed action-policy manifest.

## Findings

1. **Staged manifest/payload pairing is a real, reproducible misconfiguration.**
   The 85 `bundle-uniform720-v2` payloads (119,547,844 B downloaded; manifest
   `output_bytes = 118,386,369`, pack digest
   `a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa`) all match
   the regenerated compact uniform720 manifest `a11_u720.json` (180,459 B, sha256
   `beaff219d22afe6f6ece27a8440d546be446d7a57f0cf1946c76967db05fef26`, policy
   `uniform720`): **85/85 verified, 0 failed, 85 inspected, 0 non-ISO-BMFF skipped**
   (dims 1280x720 High@L4.0, 84 audio tracks, `T_FAM_RULE_CUTIN.mp4` index 51 has
   no audio).
2. **`u720_manifest.json` is not shippable as-is.** The 180,483 B manifest (sha256
   `3fed24fa17b9d0b4622b4e73de63fa20211fa70c4524df64f9e2a38dd0a60ce9`) is
   rejected by the runtime manifest validator:
   `summary.escalated: must be 0 (got 19)`. `a11_u720.json` has `escalated = 0`
   and validates cleanly. The packager must ship a validated uniform720 manifest
   (`a11_u720.json` or an equivalent `escalated = 0` regeneration), not
   `u720_manifest.json`.
3. **Committed action manifest vs uniform720 payloads fails 19/85.** Running the
   C++ verifier with `analysis/video`'s action-policy manifest (copy in
   `work/fix05_a1/action_manifest.json`, 165,744 B, sha256
   `1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab`, policy
   `action`) against the uniform720 payloads gives **66 passed / 19 failed** at
   indices `[0, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 51, 68, 69, 70, 83, 84]`.
   All 19 mismatch `bytes`, `sha256`, `width`, `height`, `sync_samples` and
   `level`; indices 0 and 51 also mismatch `profile` (`Main` vs `High`,
   `profile_idc=100`). Concrete example (index 0, `T_EVENT_010_090.mp4`): the
   action manifest says 1320x600 Main@L3.1, 1,265,876 B, sha
   `6a3a4002...`, 2 sync samples; the uniform720 payload is 1280x720 High@L4.0,
   129,552 B, sha `2d677fa4...`, 1 sync sample. Index 51
   (`T_FAM_RULE_CUTIN.mp4`): manifest 1920x1080 Main@L4.2 vs payload 1280x720
   High@L4.0. Index 68 (`T_PRERENDER_OP_EN.mp4`): manifest 83,715,183 B vs payload
   20,567,661 B. Before this change `VideoService::preloadImpl` trusted such a
   record (wrong marker dimensions, no integrity or parse validation at all);
   with `verifyPayload` enabled it fails closed before creating any source,
   audio or uploader state.
4. **End-to-end fail-closed behaviour on real media.** In a host build with
   OpenH264 2.6.0 + FDK-AAC 2.0.3 (FFmpeg not present), `VideoService` with
   `verifyPayload=true, verifyPayloadRequireIsoBmff=true`, `Ps4Decode` backend
   and memory uploader loads `a11_u720.json`, preloads index 0
   `T_EVENT_010_090.mp4` through OpenH264 and reaches `Ready` with
   `videoInfo() = 1280x720`, 26 frames. With the action manifest against the same
   uniform720 payloads, preload returns false, state is `Error`, the diagnostic
   contains `payload verification failed` plus the width/height/profile/level/
   sha256 mismatches, and the uploader records zero attempts.
5. **Marker truthfulness.** The video marker in `ps4_runtime_ports.cpp` now
   prefers the decoded `impl_->video->videoInfo()` width/height (falling back to
   manifest `output` then `input` dimensions when the player has already closed
   its stream) in both the Error and playing branches. Combined with fail-closed
   verification, a successful preload on PS4 cannot emit a marker dimension that
   disagrees with the decoded stream.
6. **Console coverage is PENDING.** `src/ps4_app/ps4_runtime_ports.cpp` is
   compiled only when `DG_TARGET_PS4=1` (`src/ps4_app/CMakeLists.txt` line 52), so
   the enablement and marker changes were source-reviewed but not compiled on
   host. The verifier and `VideoService` wiring are host-tested; a real Orbis
   build and on-console preload remain to be run.

## Changes

- Added `src/runtime/video_payload_verify.h` / `src/runtime/video_payload_verify.cpp`
  (added to `dg_video_runtime` in `src/runtime/CMakeLists.txt`):
  `verifyPreparedMoviePayload(const PreparedMovieInfo&, path, PayloadVerifyOptions)`,
  `verifyPreparedManifestPayloads(manifest, app0Root, options)`, helper
  `parseH264SpsProfileLevel()` / `h264ProfileName()`, and result/report
  structures. Checks: file size vs `output.bytes`, SHA-256 vs `output.sha256`
  (using `runtime/sha256.h`), full `Mp4Demuxer::openFile` parse comparing
  width/height/nb_frames/fps (`fps` or rational, 0.01 tolerance)/duration
  (0.01 s tolerance)/keyframe count vs `sync_samples`/video codec/H.264
  profile_idc+level_idc from the first SPS/audio present vs `has_audio`, audio
  codec (`aac` vs `aac-lc`), AAC-LC object type, sample rate, channels, audio
  duration. Non-ISO-BMFF synthetic DGFV fixtures pass byte checks with
  `inspected=false` unless `requireIsoBmff=true`; malformed ISO-BMFF or other
  non-MP4 bytes fail closed. Peak memory is bounded by one payload because the
  `Mp4Demuxer` is destroyed before `VideoService` opens its source.
- Modified `src/runtime/video_service.h` / `.cpp`: appended opt-in
  `VideoServiceConfig` fields (`verifyPayload=false`, `verifyPayloadSha256=true`,
  `verifyPayloadRequireIsoBmff=false`, fps/duration tolerances) at the end of
  the struct, and a fail-closed verification block in `preloadImpl` immediately
  after `resolvePreparedMoviePath` and before `createSource`/audio/player open.
  Error text: `video preload failed: payload verification failed for '<file>'
  [<relpath>, key '<key>']: <mismatches/error>`.
- Modified `src/ps4_app/ps4_runtime_ports.cpp`: set
  `video_config.verifyPayload = true` and
  `video_config.verifyPayloadRequireIsoBmff = true` in `prepareTitle` (covers
  both the unified presenter path and the VideoOut fallback path); changed marker
  dimension selection to `impl_->video->videoInfo()` with manifest fallback.
- Added `tests/runtime/video_payload_verify_tests.cpp` and a separate executable
  `dg_video_payload_verify_tests` in `tests/runtime/CMakeLists.txt` (keeps the
  pinned `dg_runtime_tests` count untouched). Deterministic tests cover SPS
  profile/level parsing, DGFV byte/hash pass/skip/fail, malformed ISO-BMFF,
  text-as-MP4 rejection, missing file, and `VideoService` fail-closed preload
  (matching DGFV passes with verify on; tampered file fails with bytes+sha
  diagnostics and zero uploads; fake manifest sha/bytes fail; `requireIsoBmff`
  rejects DGFV; default off path unchanged). Env-gated real-media mode
  (`DG_VIDEO_VERIFY_TEST_MANIFEST`, `DG_VIDEO_VERIFY_TEST_MOVIES`,
  `DG_VIDEO_VERIFY_TEST_ACTION_MANIFEST`) runs the 85-payload manifest check and
  real OpenH264 preload success/fail-closed checks. The same executable is a
  verifier CLI: `--manifest <json> --movies-root <app0-root> [--expect-failures N]
  [--no-require-iso-bmff] [--no-sha256] [--verbose]`.
- Merge commit `ab309984` on `agent-1/help-fix05` merged a39 `6dc34488` into
  `50a60f91` and resolved `tests/ps4_app/CMakeLists.txt` keeping both a33 and a39
  test targets; no other files differ from that merge.
- Added evidence under `reports/evidence/fix05/agent1/`:
  `verify_a11_uniform720_vs_u720_payloads.txt`,
  `verify_action_manifest_vs_u720_payloads.txt`,
  `verify_u720_manifest_validation.txt`,
  `video_payload_verify_tests_deterministic.txt`,
  `video_payload_verify_tests_real_media.txt`, `regression_tests.txt`.

## Verification

Environment: Windows RDP `C:\dgps4-a1`, MinGW g++ + Ninja, build dir
`C:\dgps4-a1\work\fix05_a1\build_base` (Release; `-DDG_VIDEO_ENABLE_OPENH264=ON`
with OpenH264 2.6.0 host lib; `-DDG_VIDEO_ENABLE_AAC=ON` with FDK-AAC 2.0.3 host
lib; FFmpeg NOTFOUND). Commands and observed results:

- `cmake --build . --target dg_video_payload_verify_tests` -> links cleanly.
- `.\bin\dg_video_payload_verify_tests.exe` -> deterministic tests:
  `[video_payload_verify] checks=98 failures=0`, exit 0
  (`video_payload_verify_tests_deterministic.txt`).
- Real-media env-gated run (`DG_VIDEO_VERIFY_TEST_MANIFEST=a11_u720.json`,
  `DG_VIDEO_VERIFY_TEST_MOVIES=...\u720`,
  `DG_VIDEO_VERIFY_TEST_ACTION_MANIFEST=action_manifest.json`,
  `DG_VIDEO_VERIFY_EXPECT_FAILURES=0`):
  `videos=85 passed=85 failed=0 inspected=85 non_iso_skipped=0`,
  `service_verified_preload index=0 dims=1280x720 frames=26`,
  `service_action_manifest_fail_closed=yes`,
  `[video_payload_verify] checks=122 failures=0`, exit 0
  (`video_payload_verify_tests_real_media.txt`).
- `dg_video_payload_verify_tests.exe --manifest ...\a11_u720.json --movies-root ...\u720`
  -> manifest_bytes=180459, sha256 `beaff219...`, policy=uniform720, videos=85
  passed=85 failed=0 inspected=85, exit 0
  (`verify_a11_uniform720_vs_u720_payloads.txt`).
- Same CLI with `--manifest ...\action_manifest.json --movies-root ...\u720
  --expect-failures 19` -> manifest_bytes=165744, sha256 `1df0c144...`,
  policy=action, videos=85 passed=66 failed=19 inspected=85, exit 0;
  19 FAIL lines with full mismatch details
  (`verify_action_manifest_vs_u720_payloads.txt`).
- Same CLI with `--manifest ...\u720_manifest.json --movies-root ...\u720` ->
  exit 1: `summary.escalated: must be 0 (got 19)` (manifest validation fails
  before payload inspection; `verify_u720_manifest_validation.txt`).
- Regression builds and runs (all exit 0, `regression_tests.txt`):
  `dg_runtime_tests` -> `checks=6694`, `ALL TESTS PASSED` (pinned count
  unchanged, committed action manifest sha `1df0c144...`, pack digest
  `0ad3fad8...`); `dg_ps4_video_presentation_tests` -> 683 checks, 0 failures;
  `dg_ps4_boot_logo_present_tests` -> PASS checks=66 (real-logo env-gated case
  skipped, `DG_FIX05_LOGO_MP4`/`DG_VIDEO_ORIGINAL_DIR` unset);
  `dg_ps4_movie_command_routing_tests` -> PASS checks=205 (real-movies
  env-gated case skipped, dirs unset); `dg_movie_audio_playback_tests` ->
  checks=21 failures=0 (env-gated cases skipped); `dg_ps4_runtime_engine_tests`
  -> PASS.
- Limitations: no PS4 console hardware/orbis build run; no real-original
  boot-logo/movie env-gated cases run in this slice; `ps4_runtime_ports.cpp`
  enablement/marker edits are source-review only on this host.

## Handoff / Next steps

- Owner a44: integrate branch `agent-1/help-fix05` (merge parent `ab309984`,
  report commit on top). It contains the a39 `6dc34488` merge plus this
  verifier/fail-closed/marker fix; no changes to `analysis/video/*` manifests.
- Packaging gate (p93/p95 owners): pair the uniform720 payloads
  (`bundle-uniform720-v2`, pack digest `a670e088...`) with a validated
  uniform720 manifest such as `a11_u720.json` (`escalated=0`, sha
  `beaff219...`); do **not** ship `u720_manifest.json` as-is (validator rejects
  it) and do not pair the action manifest `1df0c144...` with uniform720 payloads
  (19/85 fail, now fail-closed at runtime). Re-run the verifier on any candidate
  stage before packaging:
  `dg_video_payload_verify_tests.exe --manifest <app0>/movies/prepared_movies_manifest.json --movies-root <app0> --expect-failures 0`
  (the `--movies-root` directory must be the `/app0` root that contains
  `movies/movie_XX.mp4`).
- PS4 closure: rebuild the Orbis target (`DG_TARGET_PS4=1`) so
  `ps4_runtime_ports.cpp` compiles with the new config fields and marker lambda,
  then on console preload representative uniform720 movies (for example index 0
  audio-bearing, index 51 audio-less, index 84) and confirm the video marker
  reports 1280x720 and playback reaches Ready; intentionally test a mismatched
  manifest/payload pair to confirm the `payload verification failed` diagnostic
  and no video upload/marker playing state.
- If the final release chooses action policy instead of uniform720, the staged
  action payloads must match the action manifest; run the CLI verifier against
  those payloads (not available on this RDP) before enabling the package.

