fix05 helper agent-26 — round 2 (localized boot logos + late audio callback)
==========================================================================
Date: 2027-01-01
Branch: agent-26/help-fix05 (continues from delivered d6706ea8; same merged
candidate 58eb89f8 + a43 a676018f + a33 d78ed761; no production source
changes in round 2, only the agent-26 integration test)

Motivation
  Round 1 proved the merged A/V path with the EN boot logo only. The fix05
  brief covers the localized boot logo movie (EN/JP/SC), and the real PS4
  audio device callback (sceAudioOut output thread) is asynchronous with the
  boot video tick. Round 2 extends tests/ps4_app/test_boot_logo_av_integration.cpp
  (480 -> 772 checks) to cover:
    1. RuntimeEngine::start() with system_language="ja" -> JP logo
       (catalog key T_PRERENDER_OP_JP.mp4 -> /app0/movies/movie_69.mp4) and
       system_language="zh-Hans" -> SC logo (T_PRERENDER_OP_SC.mp4 ->
       movie_70.mp4), selected by the recovered
       logo_variant_for_language() switch in boot_sequence.cpp; EN stays on
       system_language="en" -> movie_68.mp4. Each must run the full merged
       A/V chain: 973/973 presented, 0 dropped, 2433/2433 audio-driven ticks,
       0 wall/fallback updates, 0 audio stall fallbacks, max drift
       1.01608e-12 s, live PCM bit-exact vs FDK reference
       sha256 ca3949c3314757d852d583cf57f9c8bd7276e61bba0c37920c0420dfcc2b7ecc,
       mid-frame 480 surface 2304/2304 non-black, final frame 972 all black.
       Mid-logo presenter surface sha256 (64x36 RGBA, frame 480):
         EN        9df956f5f9d55c93ef76d5381e54bae13b8b6dca55c58470ec263da454692acc
         JP        cc0bcce3f1559dee84b8330ab4732db76c16dbd66ad9afd4dae32f486f170f0f
         SC        c0866ac2395fa43d8d2919d13c70cd62cdee1ac2114936ef6bce16fc4fd99428
       The test asserts the three hashes are pairwise distinct, proving each
       localization's decoded pixels (not just its catalog key) reach the
       presenter.
    2. Jittered audio callback: every 5th tick runs presentation.tick() before
       that tick's 800-frame renderFloat() device render (audio thread late).
       The audio clock then lags wall time by exactly 1/60 s on those ticks
       and catches up the next tick: max drift 0.0166667 s (asserted near
       1/60 within 1e-8), 0 audio stall fallbacks (0.5 s timeout far away),
       0 wall/fallback updates, 973/973 presented, 0 dropped, 2433 ticks,
       same PCM bit-exactness and surface hashes (EN-jitter mid surface hash
       equals EN 9df956f5...).

Original localized logo files (from C:\dgps4-cache\original, extracted to
work/fix05_media/originals via tools/video/extract_videos.py; never committed)
  T_PRERENDER_OP_EN.mp4  83,715,183 B
    sha256 3fa300817f7a11313616ba2a15ac6532c5d9fb3531c2098c23875c90f2882423
  T_PRERENDER_OP_JP.mp4  83,685,215 B
    sha256 d71372d4e483d77fd1582645b803f3b211ab374acb88a4b33c1e3f9bb267ca57
  T_PRERENDER_OP_SC.mp4  53,918,832 B
    sha256 a9d4badb1d4dcdb2698e224b5076de2b89723ca939bb36353a4e62d1b98f8d0a
  Prepared manifest (analysis/video/prepared_movies_manifest.json) entries:
    index 68 T_PRERENDER_OP_EN.mp4 -> movies/movie_68.mp4 (copy)
    index 69 T_PRERENDER_OP_JP.mp4 -> movies/movie_69.mp4 (copy)
    index 70 T_PRERENDER_OP_SC.mp4 -> movies/movie_70.mp4 (copy)
    all 1920x1080 24fps 973 frames 40.541667 s AAC-LC 48 kHz stereo.
  Agent-33 independent FFmpeg reference (reports/evidence/fix05/agent33/
  original_parity.json) has identical PCM sha 4a828b2f... for EN/JP/SC,
  consistent with the identical FDK PCM sha ca3949c3... observed here for all
  three localized files.

Commands and observed output
  Build (incremental, target only):
    cmake --build work/build-fix05-a26 --target dg_boot_logo_av_integration_tests -j 4
  Run:
    $env:DG_VIDEO_ORIGINAL_DIR='C:\dgps4-a26\work\fix05_media\originals'
    $env:DG_FIX05_LOGO_MP4='C:\dgps4-a26\work\fix05_media\originals\PUKEY_GODDESS_SHOT_TRICK\Content\Bacchus\Movie\Logo\T_PRERENDER_OP_EN.mp4'
    work\build-fix05-a26\bin\dg_boot_logo_av_integration_tests.exe
    -> dg_boot_logo_av_integration_tests: PASS checks=772, exit 0, 171.8 s
       (full output in dg_boot_logo_av_integration_tests_localized_jitter.log)
  Full root ctest (same env):
    cd work/build-fix05-a26; ctest -j 4 --output-on-failure
    -> 100% tests passed, 0 tests failed out of 206,
       Total Test time (real) = 218.67 sec (ctest_all_206.log)
       dg_boot_logo_av_integration_tests 218.63 s PASS,
       dg_ps4_boot_logo_video_tests 75.83 s PASS,
       dg_ps4_boot_logo_present_tests 76.16 s PASS,
       dg_video_ps4_tests 113.99 s PASS.

Residual (unchanged, console-PENDING): Orbis compile/link of merged
ps4_runtime_ports.cpp and on-console GNM present / sceAudioOut callback timing
cannot be run on this host RDP; see reports/helpers/fix05-agent-26.md.
