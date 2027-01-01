// Runner for the host tests of the PS4 video playback backend pieces.
#include <iostream>

#include "ps4_video_test_support.h"

void testPs4Timing();
void testPs4FramePacer30Fps();
void testPs4FramePacer24FpsCadence();
void testPs4FramePacerDropsAndLate();
void testPs4FramePacerSeekPauseAndConfig();
void testPs4AudioClockConfigAndBasics();
void testPs4AudioClockUnderrunRepayment();

void testPs4VideoOutLayoutPacking();
void testPs4VideoOutBasicAndHold();
void testPs4VideoOutValidation();
void testPs4VideoOutOpenValidationAndCleanup();
void testPs4VideoOutFailClosed();
void testPs4VideoOutQueueBoundAndPolling();

void testPs4AacDecoderContract();
void testPs4AacEdgeContracts();
void testPs4AacCorruptResync();
void testPs4AacOriginalMovies();

void testPs4DecoderSelectionPolicy();
void testPs4DecodeHookSelectionAndFallback();
void testPs4FfmpegHookConfigContract();
void testPs4OpenH264RealMovies();
void testPs4OpenH264OriginalMovies();
void testPs4HeapAllocator();
void testPs4VideoOutOpenOrbisAbiMirror();
void testPs4VideoOutUploaderLifecycle();
void testPs4VideoOutUploaderFailClosedAndOptions();
void testPs4VideoConvertLayoutAndValidation();
void testPs4VideoConvertColorAndStride();

int main() {
  using dg::video::test::g_checks;
  using dg::video::test::g_failures;
  using dg::video::test::runTest;

  runTest("ps4_timing", testPs4Timing);
  runTest("ps4_frame_pacer_30fps", testPs4FramePacer30Fps);
  runTest("ps4_frame_pacer_24fps_cadence", testPs4FramePacer24FpsCadence);
  runTest("ps4_frame_pacer_drops_and_late", testPs4FramePacerDropsAndLate);
  runTest("ps4_frame_pacer_seek_pause_config",
          testPs4FramePacerSeekPauseAndConfig);
  runTest("ps4_audio_clock_config_basics", testPs4AudioClockConfigAndBasics);
  runTest("ps4_audio_clock_underrun_repayment",
          testPs4AudioClockUnderrunRepayment);

  runTest("ps4_videoout_layout_packing", testPs4VideoOutLayoutPacking);
  runTest("ps4_videoout_basic_and_hold", testPs4VideoOutBasicAndHold);
  runTest("ps4_videoout_validation", testPs4VideoOutValidation);
  runTest("ps4_videoout_open_validation_cleanup",
          testPs4VideoOutOpenValidationAndCleanup);
  runTest("ps4_videoout_fail_closed", testPs4VideoOutFailClosed);
  runTest("ps4_videoout_queue_bound_polling",
          testPs4VideoOutQueueBoundAndPolling);

  runTest("ps4_aac_decoder_contract", testPs4AacDecoderContract);
  runTest("ps4_aac_edge_contracts", testPs4AacEdgeContracts);
  runTest("ps4_aac_corrupt_resync", testPs4AacCorruptResync);
  runTest("ps4_aac_original_movies", testPs4AacOriginalMovies);

  runTest("ps4_decoder_selection_policy", testPs4DecoderSelectionPolicy);
  runTest("ps4_decode_hook_selection_fallback",
          testPs4DecodeHookSelectionAndFallback);
  runTest("ps4_ffmpeg_hook_config_contract", testPs4FfmpegHookConfigContract);
  runTest("ps4_openh264_real_movies", testPs4OpenH264RealMovies);
  runTest("ps4_openh264_original_movies", testPs4OpenH264OriginalMovies);
  runTest("ps4_heap_allocator", testPs4HeapAllocator);
  runTest("ps4_videoout_openorbis_abi_mirror",
          testPs4VideoOutOpenOrbisAbiMirror);
  runTest("ps4_videoout_uploader_lifecycle",
          testPs4VideoOutUploaderLifecycle);
  runTest("ps4_videoout_uploader_fail_closed_options",
          testPs4VideoOutUploaderFailClosedAndOptions);
  runTest("ps4_video_convert_layout_validation",
          testPs4VideoConvertLayoutAndValidation);
  runTest("ps4_video_convert_color_stride",
          testPs4VideoConvertColorAndStride);

  std::cout << (g_failures == 0 ? "PASS " : "FAIL ") << g_checks
            << " checks";
  if (g_failures != 0) {
    std::cout << ", " << g_failures << " failure(s)";
  }
  std::cout << "\n";
  return g_failures == 0 ? 0 : 1;
}
