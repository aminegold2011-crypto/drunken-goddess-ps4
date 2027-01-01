// Drunken Goddess Reflux PS4 port - r01 integrated vertical slice.
//
// Deterministic host/headless runtime flow wiring every core library together:
//   d02 platform init/paths/timer
//   d03 dgpack asset read (synthetic fixture texture/audio/video/text/config)
//   d04 renderer (software framebuffer or null backend) + PPM screenshot
//   d06 audio mixer rendered offline through WavFileBackend
//   d07 InputManager + ScriptedInputBackend -> d08 menu events
//   d08 StateMachine/GameLoop + placeholder boot -> title -> gameplay states
//   d09 SettingsStore load -> mutate -> save -> reload + hash
//   d11 DGFV synthetic frame sequence -> VideoPlayer -> MemoryFrameUploader -> texture
//
// Every artifact and hash is deterministic for a fixed SliceOptions (no wall
// clock, no absolute paths, no locale-dependent formatting in the trace).
#pragma once

#include <cstddef>
#include <cstdint>
#include <string>
#include <vector>

#include "render/renderer.h"

namespace dg::slice {

enum class AudioSinkKind : std::uint8_t {
  Wav = 0,  // WavFileBackend -> <output_dir>/audio_mix.wav (host offline sink)
  Null = 1, // Mixer::renderFloat into a scratch buffer (no audio file)
};

struct SliceOptions {
  // dgpack bundle to read (required).
  std::string pack_path;
  // Artifact directory for frame_final.ppm / audio_mix.wav / trace.txt /
  // state_trace.txt. Created when missing.
  std::string output_dir = "slice_output";
  // Explicit d02 app path overrides; empty => <output_dir>/save and
  // <output_dir>/cache.
  std::string save_dir;
  std::string cache_dir;
  // Number of deterministic fixed 60 Hz frames to run (must be > 0).
  std::uint64_t frames = 120;
  std::uint32_t width = 320;
  std::uint32_t height = 180;
  render::BackendKind backend = render::BackendKind::Software;
  AudioSinkKind audio_sink = AudioSinkKind::Wav;
  // d08 placeholder timing.
  double boot_duration_seconds = 0.25;
  double score_per_tick = 1.0;
  // Scripted d07 input timeline (1-based tick indices; 0 disables an input).
  std::uint64_t confirm_tick = 30;
  std::uint64_t pause_tick = 60;
  std::uint64_t resume_tick = 70;
  std::uint64_t cancel_tick = 90;
  std::string app_name = "DrunkenGoddessReflux";
};

struct SliceResult {
  bool ok = false;
  std::string error;

  std::string platform_name;
  std::string backend_name;
  std::string pack_path;
  std::string output_dir;
  std::string save_dir;
  std::string cache_dir;
  std::string settings_path;
  std::string ppm_path;
  std::string wav_path;
  std::string trace_path;
  std::string state_trace_path;
  std::string dgfv_path;

  // Frame / state counts.
  std::uint64_t frames_requested = 0;
  std::uint64_t frames_run = 0;
  std::uint64_t ticks = 0;
  double simulated_time = 0.0;
  std::size_t final_stack_depth = 0;
  std::string final_stack;
  std::uint64_t gameplay_ticks = 0;
  double placeholder_score = 0.0;
  bool quit_requested = false;
  bool stack_empty = false;

  // d03 assets.
  std::size_t pack_entries = 0;
  std::uint64_t asset_hash = 0;

  // d08 / trace.
  std::uint64_t trace_hash = 0;
  std::uint64_t trace_bytes = 0;
  std::uint64_t trace_lines = 0;
  std::uint64_t state_trace_hash = 0;
  std::uint64_t state_trace_entries = 0;

  // d04 render outputs (zero when the backend does not support capture).
  std::uint64_t ppm_hash = 0;
  std::uint64_t ppm_bytes = 0;
  std::uint64_t rgba_hash = 0;
  std::uint64_t rgba_bytes = 0;
  std::uint64_t render_draw_calls = 0;
  std::uint64_t render_triangles = 0;
  std::uint64_t render_fragments = 0;

  // d06 audio outputs.
  std::uint64_t wav_hash = 0;
  std::uint64_t wav_bytes = 0;
  std::uint64_t wav_frames = 0;
  std::uint64_t wav_nonzero_samples = 0;
  std::uint64_t mixer_voices_started = 0;
  std::uint64_t mixer_voices_finished = 0;
  std::uint64_t mixer_peak_active_voices = 0;
  std::uint64_t mixer_frames_rendered = 0;

  // d09 settings outputs.
  std::string initial_load_status;
  std::string final_load_status;
  bool settings_saved = false;
  bool settings_roundtrip_equal = false;
  std::uint64_t settings_file_hash = 0;
  std::uint64_t settings_file_bytes = 0;

  // d11 video outputs.
  bool video_opened = false;
  std::uint64_t video_sequence_hash = 0;
  std::uint64_t video_uploads = 0;
  std::uint32_t video_last_frame = 0;

  // d07 input / d02 metrics.
  std::uint64_t input_frames_consumed = 0;
  std::uint64_t events_dispatched = 0;
  std::uint64_t transitions_applied = 0;
  std::uint64_t frame_timer_frames = 0;
  std::uint64_t wall_ms = 0;
};

// Runs the full deterministic vertical slice. Never throws; on failure returns
// ok == false with a diagnostic in `error`.
SliceResult run_vertical_slice(const SliceOptions& options);

// 16 lowercase hex digits (FNV-1a 64-bit formatting used across artifacts).
std::string hash_hex(std::uint64_t value);

}  // namespace dg::slice
