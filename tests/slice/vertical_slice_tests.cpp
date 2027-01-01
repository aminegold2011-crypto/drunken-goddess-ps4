// End-to-end host tests for the r01 integrated vertical slice.
//
// Usage:
//   dg_vertical_slice_tests <sample.dgpack> <golden_hashes.txt> <output_root>
#include <cstdint>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <iterator>
#include <string>
#include <vector>

#include "dg/audio/wav_io.hpp"
#include "dg/save/settings_store.hpp"
#include "dg/save/store.hpp"
#include "slice/golden.h"
#include "slice/vertical_slice.h"

namespace fs = std::filesystem;
using namespace dg::slice;

namespace {

int g_checks = 0;
int g_failures = 0;

void check(bool condition, const char* expr, const char* file, int line) {
  ++g_checks;
  if (!condition) {
    ++g_failures;
    std::cerr << "FAIL " << file << ":" << line << ": " << expr << "\n";
  }
}

void checkU64(std::uint64_t actual, std::uint64_t expected, const char* expr, const char* file,
              int line) {
  ++g_checks;
  if (actual != expected) {
    ++g_failures;
    std::cerr << "FAIL " << file << ":" << line << ": " << expr << " got " << actual
              << " expected " << expected << "\n";
  }
}

void checkStr(const std::string& actual, const std::string& expected, const char* expr,
              const char* file, int line) {
  ++g_checks;
  if (actual != expected) {
    ++g_failures;
    std::cerr << "FAIL " << file << ":" << line << ": " << expr << " got '" << actual
              << "' expected '" << expected << "'\n";
  }
}

#define CHECK(expr) check((expr), #expr, __FILE__, __LINE__)
#define CHECK_U64(actual, expected) checkU64((actual), (expected), #actual, __FILE__, __LINE__)
#define CHECK_STR(actual, expected) checkStr((actual), (expected), #actual, __FILE__, __LINE__)

std::uint64_t fnv1a64(const std::vector<std::uint8_t>& bytes) {
  std::uint64_t hash = 14695981039346656037ull;
  for (std::uint8_t byte : bytes) {
    hash ^= static_cast<std::uint64_t>(byte);
    hash *= 1099511628211ull;
  }
  return hash;
}

bool readBinary(const fs::path& path, std::vector<std::uint8_t>& out) {
  std::ifstream in(path, std::ios::binary);
  if (!in) {
    return false;
  }
  in.seekg(0, std::ios::end);
  const std::streamoff size = in.tellg();
  if (size < 0) {
    return false;
  }
  in.seekg(0, std::ios::beg);
  out.resize(static_cast<std::size_t>(size));
  if (size != 0) {
    in.read(reinterpret_cast<char*>(out.data()), static_cast<std::streamsize>(size));
  }
  return in.good();
}

bool writeText(const fs::path& path, const std::string& text) {
  std::ofstream out(path, std::ios::binary | std::ios::trunc);
  if (!out) {
    return false;
  }
  out.write(text.data(), static_cast<std::streamsize>(text.size()));
  return out.good();
}

std::vector<std::string> splitLines(const std::string& text) {
  std::vector<std::string> lines;
  std::size_t start = 0;
  while (start < text.size()) {
    const std::size_t pos = text.find('\n', start);
    if (pos == std::string::npos) {
      lines.push_back(text.substr(start));
      break;
    }
    lines.push_back(text.substr(start, pos - start));
    start = pos + 1;
  }
  return lines;
}

bool contains(const std::string& haystack, const std::string& needle) {
  return haystack.find(needle) != std::string::npos;
}

}  // namespace

int main(int argc, char** argv) {
  if (argc < 4) {
    std::cerr << "usage: dg_vertical_slice_tests <sample.dgpack> <golden.txt> <output_root>\n";
    return 2;
  }
  const std::string pack_path = argv[1];
  const std::string golden_path = argv[2];
  const fs::path out_root = argv[3];
  std::error_code ec;
  fs::remove_all(out_root, ec);
  fs::create_directories(out_root, ec);

  // -------------------------------------------------------------------------
  // 1) Default software + WAV run into a fresh output directory.
  // -------------------------------------------------------------------------
  SliceOptions options;
  options.pack_path = pack_path;
  options.output_dir = (out_root / "software_wav").generic_string();

  const SliceResult r = run_vertical_slice(options);
  CHECK(r.ok);
  if (!r.ok) {
    std::cerr << "run_vertical_slice failed: " << r.error << "\n";
    return 1;
  }
  CHECK_STR(r.error, "");
  CHECK_STR(r.backend_name, "software");
  CHECK(!r.platform_name.empty());
  CHECK_U64(r.frames_requested, 120);
  CHECK_U64(r.frames_run, 120);
  CHECK_U64(r.ticks, 120);
  CHECK_U64(r.final_stack_depth, 1);
  CHECK_STR(r.final_stack, "title");
  CHECK(!r.stack_empty);
  CHECK(!r.quit_requested);
  CHECK_U64(r.gameplay_ticks, 50);
  CHECK(r.placeholder_score == 50.0);
  CHECK(r.simulated_time > 1.999 && r.simulated_time < 2.001);
  CHECK_U64(r.events_dispatched, 4);
  CHECK_U64(r.transitions_applied, 6);
  CHECK_U64(r.input_frames_consumed, 120);
  CHECK_U64(r.frame_timer_frames, 120);
  CHECK_U64(r.pack_entries, 13);
  CHECK(r.asset_hash != 0);
  CHECK(r.initial_load_status == "DefaultsFileMissing");
  CHECK(r.final_load_status == "Loaded");
  CHECK(r.settings_saved);
  CHECK(r.settings_roundtrip_equal);
  CHECK(r.video_opened);
  CHECK(r.video_uploads > 0);
  CHECK(r.video_last_frame < 8);
  CHECK(r.video_sequence_hash != 0);
  CHECK(r.wav_frames == 96000);
  CHECK(r.wav_bytes == 44u + 96000u * 4u);
  CHECK(r.wav_nonzero_samples > 0);
  CHECK(r.mixer_voices_started == 6);
  CHECK(r.mixer_voices_finished == 6);
  CHECK(r.mixer_peak_active_voices >= 1);
  CHECK(r.mixer_frames_rendered == 96000);
  CHECK(r.ppm_bytes == 320u * 180u * 3u + 15u);
  CHECK(r.rgba_bytes == 320u * 180u * 4u);
  CHECK(r.render_draw_calls > 0);
  CHECK(r.render_triangles == r.render_draw_calls * 2u);
  CHECK(r.render_fragments > 0);
  CHECK(r.trace_lines == 120);
  CHECK(r.trace_bytes > 0);
  CHECK(r.state_trace_entries == 11);
  CHECK(r.state_trace_hash != 0);

  const fs::path sw_dir = r.output_dir;
  std::vector<std::uint8_t> trace_bytes;
  CHECK(readBinary(sw_dir / "trace.txt", trace_bytes));
  CHECK_U64(trace_bytes.size(), r.trace_bytes);
  CHECK_U64(fnv1a64(trace_bytes), r.trace_hash);
  const std::string trace_text(trace_bytes.begin(), trace_bytes.end());
  const std::vector<std::string> trace_lines = splitLines(trace_text);
  CHECK_U64(trace_lines.size(), 120);
  if (trace_lines.size() == 120) {
    CHECK(contains(trace_lines[0], "state=boot stack=boot"));
    CHECK(contains(trace_lines[14], "tick=15 state=title stack=title"));
    CHECK(contains(trace_lines[15], "master=1.00 se=0.80"));
    CHECK(contains(trace_lines[29], "tick=30 state=gameplay stack=gameplay events=1"));
    CHECK(contains(trace_lines[29], "score=1.00"));
    CHECK(contains(trace_lines[29], "master=0.90 se=0.65"));
    CHECK(contains(trace_lines[59], "tick=60 state=pause stack=gameplay,pause events=2"));
    CHECK(contains(trace_lines[59], "score=30.00"));
    CHECK(contains(trace_lines[69], "tick=70 state=gameplay stack=gameplay events=3"));
    CHECK(contains(trace_lines[69], "score=31.00"));
    CHECK(contains(trace_lines[89], "tick=90 state=title stack=title events=4"));
    CHECK(contains(trace_lines[119], "tick=120 state=title stack=title events=4"));
    CHECK(contains(trace_lines[119], "score=50.00"));
  }

  std::vector<std::uint8_t> state_trace_bytes;
  CHECK(readBinary(sw_dir / "state_trace.txt", state_trace_bytes));
  CHECK_U64(fnv1a64(state_trace_bytes), r.state_trace_hash);
  const std::string state_trace(state_trace_bytes.begin(), state_trace_bytes.end());
  const std::string expected_state_trace =
      "tick=1 action=enter state=boot\n"
      "tick=15 action=exit state=boot\n"
      "tick=15 action=enter state=title\n"
      "tick=30 action=exit state=title\n"
      "tick=30 action=enter state=gameplay\n"
      "tick=60 action=pause state=gameplay\n"
      "tick=60 action=enter state=pause\n"
      "tick=70 action=exit state=pause\n"
      "tick=70 action=resume state=gameplay\n"
      "tick=90 action=exit state=gameplay\n"
      "tick=90 action=enter state=title\n";
  CHECK_STR(state_trace, expected_state_trace);

  // PPM artifact + pixel variety check.
  std::vector<std::uint8_t> ppm_bytes;
  CHECK(readBinary(sw_dir / "frame_final.ppm", ppm_bytes));
  CHECK_U64(ppm_bytes.size(), r.ppm_bytes);
  CHECK_U64(fnv1a64(ppm_bytes), r.ppm_hash);
  const std::string ppm_header =
      ppm_bytes.size() >= 15 ? std::string(ppm_bytes.begin(), ppm_bytes.begin() + 15) : std::string();
  CHECK_STR(ppm_header, "P6\n320 180\n255\n");
  {
    const std::size_t header_len = 15;
    std::vector<std::uint32_t> seen_colors;
    for (std::size_t i = header_len; i + 2 < ppm_bytes.size(); i += 3) {
      const std::uint32_t color = (static_cast<std::uint32_t>(ppm_bytes[i]) << 16) |
                                  (static_cast<std::uint32_t>(ppm_bytes[i + 1]) << 8) |
                                  static_cast<std::uint32_t>(ppm_bytes[i + 2]);
      bool known = false;
      for (std::uint32_t c : seen_colors) {
        if (c == color) {
          known = true;
          break;
        }
      }
      if (!known) {
        seen_colors.push_back(color);
      }
    }
    CHECK(seen_colors.size() >= 32);
  }

  // WAV artifact: hash + independent decode via dg_audio.
  std::vector<std::uint8_t> wav_bytes;
  CHECK(readBinary(sw_dir / "audio_mix.wav", wav_bytes));
  CHECK_U64(wav_bytes.size(), r.wav_bytes);
  CHECK_U64(fnv1a64(wav_bytes), r.wav_hash);
  {
    dg::audio::WavData wav_data;
    std::string wav_error;
    CHECK(dg::audio::readWavFile((sw_dir / "audio_mix.wav").string(), wav_data, &wav_error));
    CHECK_U64(wav_data.sampleRate, 48000);
    CHECK_U64(wav_data.channels, 2);
    CHECK_U64(wav_data.frameCount, 96000);
    CHECK(wav_data.sourceFormat == dg::audio::SampleFormat::Int16);
    CHECK_U64(wav_data.samples.size(), 96000u * 2u);
    std::uint64_t nonzero = 0;
    for (float sample : wav_data.samples) {
      if (sample != 0.0f) {
        ++nonzero;
      }
    }
    CHECK_U64(nonzero, r.wav_nonzero_samples);
  }

  // Settings: file hash + fresh-store reload + mutated values persisted.
  {
    std::vector<std::uint8_t> settings_bytes;
    CHECK(readBinary(r.settings_path, settings_bytes));
    CHECK_U64(settings_bytes.size(), r.settings_file_bytes);
    CHECK_U64(fnv1a64(settings_bytes), r.settings_file_hash);
    dg::save::SettingsStore reload_store(r.settings_path);
    const dg::save::SettingsLoadOutcome reloaded = reload_store.load();
    CHECK(reloaded.status == dg::save::LoadStatus::Loaded);
    CHECK(!reloaded.used_defaults);
    CHECK(reloaded.settings.audio.master_volume == 0.9);
    CHECK(reloaded.settings.audio.se_volume == 0.65);
    CHECK(reloaded.settings.audio.bgm_volume == 0.8);
    CHECK(reloaded.settings.audio.voice_volume == 0.9);
    CHECK(reloaded.settings.audio.muted == false);
    CHECK(reloaded.settings.display.ui_scale == 1.25);
    CHECK(reloaded.settings.display.width == 1920);
    CHECK(reloaded.settings.display.height == 1080);
    CHECK(reloaded.settings.display.fullscreen == true);
    CHECK(reloaded.settings.language.subtitles == false);
    CHECK(reloaded.settings.language.language == "en");
  }

  // DGFV cache artifact (d11): generated into <output_dir>/cache.
  {
    const fs::path dgfv_path = fs::path(r.cache_dir) / "intro_rgb24.dgfv";
    CHECK(r.dgfv_path == dgfv_path.generic_string());
    std::vector<std::uint8_t> dgfv;
    CHECK(readBinary(dgfv_path, dgfv));
    CHECK_U64(dgfv.size(), 48u + 8u * 16u * 16u * 4u);
    CHECK(dgfv.size() >= 4 && std::memcmp(dgfv.data(), "DGFV", 4) == 0);
  }

  // Golden manifest verification.
  {
    const GoldenVerifyResult verified = verify_against_golden(r, golden_path);
    CHECK(verified.ok);
    CHECK_STR(verified.error, "");
    CHECK(verified.mismatches.empty());
    CHECK(verified.checked >= 46);

    // Tampered manifest: single mismatching key is reported.
    std::ifstream golden_in(golden_path, std::ios::binary);
    std::string golden_text((std::istreambuf_iterator<char>(golden_in)),
                            std::istreambuf_iterator<char>());
    CHECK(!golden_text.empty());
    const std::string correct_line = "trace_hash=" + hash_hex(r.trace_hash);
    CHECK(contains(golden_text, correct_line));
    std::string tampered = golden_text;
    const std::size_t pos = tampered.find(correct_line);
    if (pos != std::string::npos) {
      tampered.replace(pos, correct_line.size(), "trace_hash=0000000000000000");
    }
    const fs::path tampered_path = out_root / "tampered_golden.txt";
    CHECK(writeText(tampered_path, tampered));
    const GoldenVerifyResult bad = verify_against_golden(r, tampered_path.string());
    CHECK(!bad.ok);
    CHECK(bad.error.empty());
    CHECK_U64(bad.mismatches.size(), 1);

    // Unknown key and missing key are structural errors.
    const fs::path unknown_path = out_root / "unknown_golden.txt";
    CHECK(writeText(unknown_path, golden_text + "bogus_key=1\n"));
    const GoldenVerifyResult unknown = verify_against_golden(r, unknown_path.string());
    CHECK(!unknown.ok);
    CHECK(contains(unknown.error, "unknown golden key"));

    const fs::path missing_path = out_root / "missing_golden.txt";
    CHECK(writeText(missing_path, "format=vertical-slice-golden-v1\n"));
    const GoldenVerifyResult missing = verify_against_golden(r, missing_path.string());
    CHECK(!missing.ok);
    CHECK(contains(missing.error, "missing golden key"));

    const GoldenVerifyResult absent =
        verify_against_golden(r, (out_root / "does_not_exist.txt").string());
    CHECK(!absent.ok);
    CHECK(contains(absent.error, "cannot open golden manifest"));
  }

  // -------------------------------------------------------------------------
  // 2) Determinism: a second fresh run produces identical artifacts/hashes.
  // -------------------------------------------------------------------------
  SliceOptions repeat_options = options;
  repeat_options.output_dir = (out_root / "software_wav_repeat").generic_string();
  const SliceResult r2 = run_vertical_slice(repeat_options);
  CHECK(r2.ok);
  if (r2.ok) {
    CHECK_U64(r2.asset_hash, r.asset_hash);
    CHECK_U64(r2.trace_hash, r.trace_hash);
    CHECK_U64(r2.trace_bytes, r.trace_bytes);
    CHECK_U64(r2.state_trace_hash, r.state_trace_hash);
    CHECK_U64(r2.ppm_hash, r.ppm_hash);
    CHECK_U64(r2.ppm_bytes, r.ppm_bytes);
    CHECK_U64(r2.rgba_hash, r.rgba_hash);
    CHECK_U64(r2.rgba_bytes, r.rgba_bytes);
    CHECK_U64(r2.wav_hash, r.wav_hash);
    CHECK_U64(r2.wav_bytes, r.wav_bytes);
    CHECK_U64(r2.wav_nonzero_samples, r.wav_nonzero_samples);
    CHECK_U64(r2.settings_file_hash, r.settings_file_hash);
    CHECK_U64(r2.settings_file_bytes, r.settings_file_bytes);
    CHECK_U64(r2.video_uploads, r.video_uploads);
    CHECK_U64(r2.video_sequence_hash, r.video_sequence_hash);
    CHECK_U64(r2.video_last_frame, r.video_last_frame);
    CHECK_U64(r2.render_draw_calls, r.render_draw_calls);
    CHECK_U64(r2.render_fragments, r.render_fragments);
    CHECK_U64(r2.mixer_voices_started, r.mixer_voices_started);
    CHECK_U64(r2.mixer_voices_finished, r.mixer_voices_finished);
    CHECK_U64(r2.mixer_peak_active_voices, r.mixer_peak_active_voices);
    CHECK(verify_against_golden(r2, golden_path).ok);
  }

  // -------------------------------------------------------------------------
  // 3) Null renderer backend: no pixels/PPM, identical headless state/audio.
  // -------------------------------------------------------------------------
  SliceOptions null_options = options;
  null_options.backend = dg::render::BackendKind::Null;
  null_options.output_dir = (out_root / "null_renderer").generic_string();
  const SliceResult rn = run_vertical_slice(null_options);
  CHECK(rn.ok);
  if (rn.ok) {
    CHECK_STR(rn.backend_name, "null");
    CHECK(rn.ppm_path.empty());
    CHECK(contains(rn.wav_path, "null_renderer"));
    CHECK(contains(rn.wav_path, "audio_mix.wav"));
    CHECK_U64(rn.ppm_hash, 0);
    CHECK_U64(rn.ppm_bytes, 0);
    CHECK_U64(rn.rgba_hash, 0);
    CHECK_U64(rn.rgba_bytes, 0);
    CHECK(!fs::exists(fs::path(rn.output_dir) / "frame_final.ppm"));
    CHECK(rn.render_draw_calls > 0);
    CHECK_U64(rn.render_fragments, 0);
    CHECK_U64(rn.trace_hash, r.trace_hash);
    CHECK_U64(rn.state_trace_hash, r.state_trace_hash);
    CHECK_U64(rn.wav_hash, r.wav_hash);
    CHECK_U64(rn.wav_bytes, r.wav_bytes);
    CHECK_U64(rn.settings_file_hash, r.settings_file_hash);
    CHECK_U64(rn.video_uploads, r.video_uploads);
    CHECK_U64(rn.video_sequence_hash, r.video_sequence_hash);
    CHECK(verify_against_golden(rn, golden_path).ok == false);
  }

  // -------------------------------------------------------------------------
  // 4) Software renderer + null audio sink: no WAV, identical pixels/trace.
  // -------------------------------------------------------------------------
  SliceOptions null_audio_options = options;
  null_audio_options.audio_sink = AudioSinkKind::Null;
  null_audio_options.output_dir = (out_root / "software_null_audio").generic_string();
  const SliceResult ra = run_vertical_slice(null_audio_options);
  CHECK(ra.ok);
  if (ra.ok) {
    CHECK(ra.wav_path.empty());
    CHECK_U64(ra.wav_hash, 0);
    CHECK_U64(ra.wav_bytes, 0);
    CHECK_U64(ra.wav_frames, 0);
    CHECK_U64(ra.wav_nonzero_samples, 0);
    CHECK(!fs::exists(fs::path(ra.output_dir) / "audio_mix.wav"));
    CHECK_U64(ra.ppm_hash, r.ppm_hash);
    CHECK_U64(ra.rgba_hash, r.rgba_hash);
    CHECK_U64(ra.trace_hash, r.trace_hash);
    CHECK_U64(ra.state_trace_hash, r.state_trace_hash);
    CHECK_U64(ra.video_sequence_hash, r.video_sequence_hash);
    CHECK_U64(ra.mixer_voices_started, r.mixer_voices_started);
    CHECK_U64(ra.mixer_voices_finished, r.mixer_voices_finished);
    CHECK_U64(ra.mixer_peak_active_voices, r.mixer_peak_active_voices);
    CHECK_U64(ra.mixer_frames_rendered, r.mixer_frames_rendered);
    CHECK_U64(ra.settings_file_hash, r.settings_file_hash);
  }

  // -------------------------------------------------------------------------
  // 5) Re-running into an existing output directory loads the saved settings,
  //    proving the load path feeds the runtime (and golden is for fresh dirs).
  // -------------------------------------------------------------------------
  {
    SliceOptions reuse_options = options;
    const SliceResult rr = run_vertical_slice(reuse_options);
    CHECK(rr.ok);
    if (rr.ok) {
      CHECK_STR(rr.initial_load_status, "Loaded");
      CHECK_STR(rr.final_load_status, "Loaded");
      CHECK(rr.settings_roundtrip_equal);
      CHECK_U64(rr.settings_file_hash, r.settings_file_hash);
      CHECK(rr.trace_hash != r.trace_hash);
      CHECK(rr.wav_hash != r.wav_hash);
      CHECK(!verify_against_golden(rr, golden_path).ok);
      std::vector<std::uint8_t> reused_trace;
      CHECK(readBinary(fs::path(rr.output_dir) / "trace.txt", reused_trace));
      const std::string reused_text(reused_trace.begin(), reused_trace.end());
      CHECK(contains(reused_text, "master=0.90 se=0.65"));
    }
  }

  // -------------------------------------------------------------------------
  // 6) Error handling for invalid options/bundles.
  // -------------------------------------------------------------------------
  {
    SliceOptions bad = options;
    bad.pack_path = (out_root / "missing.dgpack").string();
    bad.output_dir = (out_root / "bad_pack").generic_string();
    const SliceResult bad_pack = run_vertical_slice(bad);
    CHECK(!bad_pack.ok);
    CHECK(contains(bad_pack.error, "dgpack open failed"));

    SliceOptions no_frames = options;
    no_frames.pack_path = pack_path;
    no_frames.frames = 0;
    const SliceResult zero_frames = run_vertical_slice(no_frames);
    CHECK(!zero_frames.ok);
    CHECK(contains(zero_frames.error, "frames"));

    SliceOptions bad_backend = options;
    bad_backend.pack_path = pack_path;
    bad_backend.backend = dg::render::BackendKind::Ps4Gcm;
    const SliceResult unsupported = run_vertical_slice(bad_backend);
    CHECK(!unsupported.ok);
    CHECK(contains(unsupported.error, "unsupported render backend"));
  }

  std::cout << "dg_vertical_slice_tests: checks=" << g_checks << " failures=" << g_failures << "\n";
  std::cout << "golden trace_hash=" << hash_hex(r.trace_hash)
            << " state_trace_hash=" << hash_hex(r.state_trace_hash)
            << " ppm_hash=" << hash_hex(r.ppm_hash) << " wav_hash=" << hash_hex(r.wav_hash)
            << " video_sequence_hash=" << hash_hex(r.video_sequence_hash)
            << " settings_file_hash=" << hash_hex(r.settings_file_hash) << "\n";
  return g_failures == 0 ? 0 : 1;
}
