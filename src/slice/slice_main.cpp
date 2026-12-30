// dg_vertical_slice - host/headless CLI for the r01 integrated vertical slice.
#include <cerrno>
#include <cstdint>
#include <cstdlib>
#include <filesystem>
#include <iostream>
#include <string>
#include <system_error>

#include "slice/golden.h"
#include "slice/vertical_slice.h"

namespace {

void printUsage(std::ostream& os) {
  os << "usage: dg_vertical_slice --pack <bundle.dgpack> [options]\n"
     << "\n"
     << "Deterministic host vertical slice: d02 platform -> d08 placeholder boot/title/\n"
     << "gameplay/pause states with d07 scripted input, d03 dgpack texture/audio/video,\n"
     << "d04 software/null renderer, d06 mixer -> WAV/null sink, d09 settings load/save,\n"
     << "and d11 DGFV video playback.\n"
     << "\n"
     << "options:\n"
     << "  --pack <path>          dgpack bundle (required; e.g. tests/fixtures/dgpack/sample.dgpack)\n"
     << "  --output-dir <dir>     artifact directory (default: slice_output)\n"
     << "  --save-dir <dir>       override save dir (default: <output-dir>/save)\n"
     << "  --cache-dir <dir>      override cache dir (default: <output-dir>/cache)\n"
     << "  --frames <n>           fixed 60 Hz frames to run (default: 120)\n"
     << "  --width <w>            framebuffer width (default: 320)\n"
     << "  --height <h>           framebuffer height (default: 180)\n"
     << "  --backend <kind>       software | null (default: software)\n"
     << "  --audio-sink <kind>    wav | null (default: wav)\n"
     << "  --fresh                remove <output-dir> before running\n"
     << "  --emit-golden <file>   write the canonical golden hash manifest\n"
     << "  --golden <file>        verify the run against a golden hash manifest\n"
     << "  -h, --help             show this help\n";
}

bool parseU64(const std::string& text, std::uint64_t& out) {
  if (text.empty()) {
    return false;
  }
  char* end = nullptr;
  errno = 0;
  const unsigned long long value = std::strtoull(text.c_str(), &end, 10);
  if (end == text.c_str() || end == nullptr || *end != '\0' || errno != 0) {
    return false;
  }
  out = static_cast<std::uint64_t>(value);
  return true;
}

bool isUnsafeToRemove(const std::string& dir) {
  if (dir.empty()) {
    return true;
  }
  std::string cleaned;
  for (char c : dir) {
    if (c == '\\') {
      c = '/';
    }
    if (c != '/') {
      cleaned.push_back(c);
    }
  }
  if (cleaned.empty() || cleaned == "." || cleaned == "..") {
    return true;
  }
  if (cleaned.size() == 2 && cleaned[1] == ':') {
    return true;  // drive root like "C:"
  }
  return false;
}

}  // namespace

int main(int argc, char** argv) {
  dg::slice::SliceOptions options;
  std::string golden_path;
  std::string emit_golden_path;
  bool fresh = false;
  bool arg_error = false;

  for (int i = 1; i < argc; ++i) {
    const std::string arg = argv[i];
    auto value = [&](const char* name) -> std::string {
      if (i + 1 >= argc) {
        std::cerr << "error: missing value for " << name << "\n";
        arg_error = true;
        return std::string();
      }
      return std::string(argv[++i]);
    };

    if (arg == "--help" || arg == "-h") {
      printUsage(std::cout);
      return 0;
    } else if (arg == "--pack") {
      options.pack_path = value("--pack");
    } else if (arg == "--output-dir") {
      options.output_dir = value("--output-dir");
    } else if (arg == "--save-dir") {
      options.save_dir = value("--save-dir");
    } else if (arg == "--cache-dir") {
      options.cache_dir = value("--cache-dir");
    } else if (arg == "--frames") {
      const std::string v = value("--frames");
      if (!arg_error && !parseU64(v, options.frames)) {
        std::cerr << "error: invalid --frames value '" << v << "'\n";
        return 3;
      }
    } else if (arg == "--width" || arg == "--height") {
      const std::string v = value(arg.c_str());
      std::uint64_t parsed = 0;
      if (!arg_error && (!parseU64(v, parsed) || parsed == 0 || parsed > 0xFFFFFFFFull)) {
        std::cerr << "error: invalid " << arg << " value '" << v << "'\n";
        return 3;
      }
      if (arg == "--width") {
        options.width = static_cast<std::uint32_t>(parsed);
      } else {
        options.height = static_cast<std::uint32_t>(parsed);
      }
    } else if (arg == "--backend") {
      const std::string v = value("--backend");
      if (!arg_error) {
        if (v == "software") {
          options.backend = dg::render::BackendKind::Software;
        } else if (v == "null") {
          options.backend = dg::render::BackendKind::Null;
        } else {
          std::cerr << "error: --backend must be 'software' or 'null'\n";
          return 3;
        }
      }
    } else if (arg == "--audio-sink") {
      const std::string v = value("--audio-sink");
      if (!arg_error) {
        if (v == "wav") {
          options.audio_sink = dg::slice::AudioSinkKind::Wav;
        } else if (v == "null") {
          options.audio_sink = dg::slice::AudioSinkKind::Null;
        } else {
          std::cerr << "error: --audio-sink must be 'wav' or 'null'\n";
          return 3;
        }
      }
    } else if (arg == "--fresh") {
      fresh = true;
    } else if (arg == "--golden") {
      golden_path = value("--golden");
    } else if (arg == "--emit-golden") {
      emit_golden_path = value("--emit-golden");
    } else {
      std::cerr << "error: unknown option '" << arg << "'\n";
      printUsage(std::cerr);
      return 3;
    }
    if (arg_error) {
      return 3;
    }
  }

  if (options.pack_path.empty()) {
    std::cerr << "error: --pack <bundle.dgpack> is required\n";
    printUsage(std::cerr);
    return 3;
  }

  if (fresh) {
    if (isUnsafeToRemove(options.output_dir)) {
      std::cerr << "error: refusing to remove unsafe --output-dir '" << options.output_dir
                << "'\n";
      return 3;
    }
    std::error_code ec;
    std::filesystem::remove_all(options.output_dir, ec);
    if (ec) {
      std::cerr << "error: --fresh failed to remove '" << options.output_dir
                << "': " << ec.message() << "\n";
      return 1;
    }
  }

  const dg::slice::SliceResult result = dg::slice::run_vertical_slice(options);
  if (!result.ok) {
    std::cerr << "vertical-slice failed: " << result.error << "\n";
    return 1;
  }

  using dg::slice::hash_hex;
  std::cout << "vertical-slice ok backend=" << result.backend_name
            << " platform=" << result.platform_name << " frames=" << result.frames_run << "/"
            << result.frames_requested << " ticks=" << result.ticks
            << " final_stack=" << (result.final_stack.empty() ? "<empty>" : result.final_stack)
            << " depth=" << result.final_stack_depth << "\n";
  std::cout << "  output_dir=" << result.output_dir << " save_dir=" << result.save_dir
            << " cache_dir=" << result.cache_dir << "\n";
  std::cout << "  assets: pack_entries=" << result.pack_entries
            << " asset_hash=" << hash_hex(result.asset_hash) << "\n";
  std::cout << "  state: gameplay_ticks=" << result.gameplay_ticks
            << " score=" << result.placeholder_score
            << " events_dispatched=" << result.events_dispatched
            << " transitions_applied=" << result.transitions_applied
            << " input_frames_consumed=" << result.input_frames_consumed << "\n";
  std::cout << "  trace: lines=" << result.trace_lines << " bytes=" << result.trace_bytes
            << " hash=" << hash_hex(result.trace_hash)
            << " state_entries=" << result.state_trace_entries
            << " state_hash=" << hash_hex(result.state_trace_hash) << "\n";
  std::cout << "  render: draw_calls=" << result.render_draw_calls
            << " triangles=" << result.render_triangles
            << " fragments=" << result.render_fragments << " rgba_hash="
            << hash_hex(result.rgba_hash) << " rgba_bytes=" << result.rgba_bytes
            << " ppm_hash=" << hash_hex(result.ppm_hash) << " ppm_bytes=" << result.ppm_bytes
            << "\n";
  std::cout << "  audio: wav_hash=" << hash_hex(result.wav_hash)
            << " wav_bytes=" << result.wav_bytes << " wav_frames=" << result.wav_frames
            << " nonzero_samples=" << result.wav_nonzero_samples
            << " voices_started=" << result.mixer_voices_started
            << " voices_finished=" << result.mixer_voices_finished
            << " peak_voices=" << result.mixer_peak_active_voices
            << " mixer_frames=" << result.mixer_frames_rendered << "\n";
  std::cout << "  settings: initial=" << result.initial_load_status
            << " final=" << result.final_load_status
            << " saved=" << (result.settings_saved ? "true" : "false")
            << " roundtrip_equal=" << (result.settings_roundtrip_equal ? "true" : "false")
            << " file_hash=" << hash_hex(result.settings_file_hash)
            << " file_bytes=" << result.settings_file_bytes << "\n";
  std::cout << "  video: opened=" << (result.video_opened ? "true" : "false")
            << " uploads=" << result.video_uploads
            << " last_frame=" << result.video_last_frame
            << " sequence_hash=" << hash_hex(result.video_sequence_hash) << "\n";
  std::cout << "  paths: ppm=" << (result.ppm_path.empty() ? "<none>" : result.ppm_path)
            << " wav=" << (result.wav_path.empty() ? "<none>" : result.wav_path)
            << " trace=" << result.trace_path << " state_trace=" << result.state_trace_path
            << " settings=" << result.settings_path
            << " dgfv=" << (result.dgfv_path.empty() ? "<none>" : result.dgfv_path) << "\n";

  if (!emit_golden_path.empty()) {
    std::string error;
    if (!dg::slice::write_golden_manifest(result, emit_golden_path, &error)) {
      std::cerr << "emit-golden failed: " << error << "\n";
      return 1;
    }
    std::cout << "  golden_manifest_written=" << emit_golden_path << "\n";
  }

  if (!golden_path.empty()) {
    const dg::slice::GoldenVerifyResult verified =
        dg::slice::verify_against_golden(result, golden_path);
    if (!verified.ok) {
      std::cerr << "golden verification FAILED";
      if (!verified.error.empty()) {
        std::cerr << ": " << verified.error;
      }
      for (const std::string& mismatch : verified.mismatches) {
        std::cerr << "\n  mismatch: " << mismatch;
      }
      std::cerr << "\n";
      return 2;
    }
    std::cout << "  golden_verified=" << verified.checked << " keys from " << golden_path
              << "\n";
  }

  return 0;
}
