// Host workload driver for the p81 performance harness (dg_perf_harness).
//
// Workloads:
//   render-2d-batch  Real dg::render::Renderer (software rasterizer or null
//                    command tracker) with 8 procedural 128x128 RGBA8 textures,
//                    2 pipelines and 96 batched quad draws per frame across 8
//                    texture/pipeline batches. Exercises the real renderer
//                    validation, batching and draw-counter path.
//   audio-mix        Real dg::audio::Mixer at 48 kHz with synthetic procedural
//                    clips (explicitly synthetic PCM, not game audio), mixing
//                    1024-frame stereo blocks with ~32 active voices.
//   asset-load       Real file reads of every committed file under data/ plus
//                    the committed analysis manifests, followed by 64 KiB
//                    chunked streaming reads of analysis/bundle/manifest.json
//                    checked against the 1.0 ms average / 3.0 ms spike budget.
//   all              Runs the three workloads in order, writing a single
//                    telemetry log consumed by tools/ps4/perf/perf_report.py.
//
// All records go through dg::core::Telemetry as category "perf".
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <memory>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "dg/audio/audio_clip.hpp"
#include "dg/audio/mixer.hpp"
#include "dg/perf/perf_harness.hpp"
#include "render/renderer.h"

#ifndef DG_PERF_REPO_ROOT
#define DG_PERF_REPO_ROOT ""
#endif

namespace {

namespace fs = std::filesystem;
using dg::core::MemoryCategory;
using dg::core::Telemetry;
using dg::core::TelemetryConfig;

struct Options {
  std::string workload = "all";
  std::string telemetry_file = "perf_harness_telemetry.log";
  std::string repo_root;
  std::string backend = "software";
  std::uint32_t width = 640;
  std::uint32_t height = 360;
  std::uint64_t frames = 240;
  std::uint64_t blocks = 240;
  bool emit_frame_lines = true;
};

void print_usage(std::ostream& os) {
  os << "usage: dg_perf_harness [--workload all|render-2d-batch|audio-mix|"
        "asset-load]\n"
        "       [--telemetry-file PATH] [--repo-root DIR] "
        "[--backend software|null]\n"
        "       [--width N] [--height N] [--frames N] [--blocks N] "
        "[--no-frame-lines]\n";
}

bool parse_u64(const std::string& text, std::uint64_t* out) {
  if (text.empty()) {
    return false;
  }
  std::uint64_t value = 0;
  for (const char ch : text) {
    if (ch < '0' || ch > '9') {
      return false;
    }
    value = value * 10 + static_cast<std::uint64_t>(ch - '0');
  }
  *out = value;
  return true;
}

bool parse_options(int argc, char** argv, Options* out, std::string* error) {
  for (int i = 1; i < argc; ++i) {
    const std::string arg = argv[i];
    auto next = [&](std::string* value) -> bool {
      if (i + 1 >= argc) {
        *error = "missing value for " + arg;
        return false;
      }
      *value = argv[++i];
      return true;
    };
    if (arg == "--help" || arg == "-h") {
      print_usage(std::cout);
      std::exit(0);
    } else if (arg == "--workload") {
      if (!next(&out->workload)) return false;
    } else if (arg == "--telemetry-file") {
      if (!next(&out->telemetry_file)) return false;
    } else if (arg == "--repo-root") {
      if (!next(&out->repo_root)) return false;
    } else if (arg == "--backend") {
      if (!next(&out->backend)) return false;
    } else if (arg == "--width" || arg == "--height") {
      std::string value;
      if (!next(&value)) return false;
      std::uint64_t parsed = 0;
      if (!parse_u64(value, &parsed) || parsed == 0 || parsed > 16384) {
        *error = "invalid dimension for " + arg + ": " + value;
        return false;
      }
      if (arg == "--width") {
        out->width = static_cast<std::uint32_t>(parsed);
      } else {
        out->height = static_cast<std::uint32_t>(parsed);
      }
    } else if (arg == "--frames" || arg == "--blocks") {
      std::string value;
      if (!next(&value)) return false;
      std::uint64_t parsed = 0;
      if (!parse_u64(value, &parsed) || parsed == 0) {
        *error = "invalid count for " + arg + ": " + value;
        return false;
      }
      if (arg == "--frames") {
        out->frames = parsed;
      } else {
        out->blocks = parsed;
      }
    } else if (arg == "--no-frame-lines") {
      out->emit_frame_lines = false;
    } else {
      *error = "unknown option: " + arg;
      return false;
    }
  }
  if (out->workload != "all" && out->workload != "render-2d-batch" &&
      out->workload != "audio-mix" && out->workload != "asset-load") {
    *error = "unknown workload: " + out->workload;
    return false;
  }
  if (out->backend != "software" && out->backend != "null") {
    *error = "unknown backend: " + out->backend;
    return false;
  }
  return true;
}

bool file_exists(const fs::path& path) {
  std::error_code ec;
  return fs::is_regular_file(path, ec);
}

std::string resolve_repo_root(const Options& options) {
  if (!options.repo_root.empty()) {
    return options.repo_root;
  }
  std::error_code ec;
  const fs::path cwd = fs::current_path(ec);
  if (!ec && file_exists(cwd / "data" / "localization" / "index.json")) {
    return cwd.string();
  }
  return std::string(DG_PERF_REPO_ROOT);
}

std::uint64_t fnv1a64(std::uint64_t hash, const void* data, std::size_t size) {
  const auto* bytes = static_cast<const unsigned char*>(data);
  for (std::size_t i = 0; i < size; ++i) {
    hash ^= static_cast<std::uint64_t>(bytes[i]);
    hash *= 1099511628211ull;
  }
  return hash;
}

bool read_file_all(const fs::path& path, std::vector<char>* out) {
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
  out->resize(static_cast<std::size_t>(size));
  if (size > 0) {
    in.read(out->data(), size);
    if (!in) {
      return false;
    }
  }
  return true;
}

// Counts logical texture/pipeline binds performed by the fixed command stream
// below: a bind is emitted whenever the texture or pipeline changes (including
// the first draw of the frame).
struct CommandStreamCounters {
  std::uint64_t texture_binds = 0;
  std::uint64_t texture_switches = 0;
  std::uint64_t pipeline_switches = 0;
  std::uint64_t render_target_switches = 0;
  std::uint64_t draw_calls = 0;
  std::uint64_t triangles = 0;
  std::uint64_t vertices = 0;
  dg::render::TextureId last_texture = dg::render::kInvalidTexture;
  dg::render::PipelineId last_pipeline = dg::render::kInvalidPipeline;
  bool has_texture = false;
  bool has_pipeline = false;
};

int run_render_2d_batch(Telemetry& telemetry, const Options& options,
                        const std::string& /*repo_root*/) {
  const dg::render::BackendKind backend =
      options.backend == "null" ? dg::render::BackendKind::Null
                                : dg::render::BackendKind::Software;
  const char* backend_name =
      backend == dg::render::BackendKind::Null ? "null" : "software";

  dg::perf::PerfHarnessConfig config;
  config.workload = "render-2d-batch";
  config.target = "host";
  config.backend = backend_name;
  config.width = options.width;
  config.height = options.height;
  config.emit_frames = options.emit_frame_lines;
  dg::perf::PerfHarness harness(telemetry, config);

  dg::render::Renderer renderer;
  dg::render::RendererConfig renderer_config;
  renderer_config.backend = backend;
  renderer_config.width = options.width;
  renderer_config.height = options.height;
  renderer_config.title = "dg_perf_harness render-2d-batch";
  std::string error;
  if (!renderer.initialize(renderer_config, &error)) {
    std::cerr << "error: renderer initialize failed: " << error << '\n';
    return 1;
  }

  constexpr std::uint32_t kTextureDim = 128;
  constexpr std::uint32_t kTextureCount = 8;
  constexpr std::uint32_t kBatchCount = 8;
  constexpr std::uint32_t kDrawsPerBatch = 12;
  const std::size_t texture_bytes =
      static_cast<std::size_t>(kTextureDim) * kTextureDim * 4;

  std::vector<std::vector<std::uint8_t>> texture_data(kTextureCount);
  std::vector<dg::render::TextureId> textures;
  textures.reserve(kTextureCount);
  for (std::uint32_t i = 0; i < kTextureCount; ++i) {
    // Deterministic procedural checker/gradient pattern per texture.
    std::vector<std::uint8_t>& pixels = texture_data[i];
    pixels.resize(texture_bytes);
    for (std::uint32_t y = 0; y < kTextureDim; ++y) {
      for (std::uint32_t x = 0; x < kTextureDim; ++x) {
        const std::size_t offset =
            (static_cast<std::size_t>(y) * kTextureDim + x) * 4;
        const bool checker = ((x / 16) + (y / 16)) % 2 == 0;
        pixels[offset + 0] = static_cast<std::uint8_t>(
            (x * 2 + i * 29 + (checker ? 96 : 0)) & 0xff);
        pixels[offset + 1] = static_cast<std::uint8_t>(
            (y * 2 + i * 47 + (checker ? 32 : 0)) & 0xff);
        pixels[offset + 2] = static_cast<std::uint8_t>(
            (i * 53 + (checker ? 160 : 16)) & 0xff);
        pixels[offset + 3] = 255;
      }
    }
    dg::render::TextureDesc desc;
    desc.width = kTextureDim;
    desc.height = kTextureDim;
    desc.format = dg::render::TextureFormat::RGBA8;
    desc.pixels = pixels.data();
    desc.pixels_size = pixels.size();
    const dg::render::TextureId id = renderer.createTexture(desc, &error);
    if (id == dg::render::kInvalidTexture) {
      std::cerr << "error: createTexture failed: " << error << '\n';
      return 1;
    }
    textures.push_back(id);
  }

  std::vector<dg::render::PipelineId> pipelines;
  {
    dg::render::PipelineDesc desc;
    desc.blend = dg::render::BlendMode::Alpha;
    desc.filter = dg::render::FilterMode::Nearest;
    desc.wrap = dg::render::WrapMode::Clamp;
    const dg::render::PipelineId id = renderer.createPipeline(desc, &error);
    if (id == dg::render::kInvalidPipeline) {
      std::cerr << "error: createPipeline failed: " << error << '\n';
      return 1;
    }
    pipelines.push_back(id);
    desc.filter = dg::render::FilterMode::Linear;
    const dg::render::PipelineId id2 = renderer.createPipeline(desc, &error);
    if (id2 == dg::render::kInvalidPipeline) {
      std::cerr << "error: createPipeline failed: " << error << '\n';
      return 1;
    }
    pipelines.push_back(id2);
  }

  const std::uint64_t texture_pool_bytes =
      static_cast<std::uint64_t>(texture_bytes) * kTextureCount;
  const std::uint64_t rt_bytes =
      static_cast<std::uint64_t>(options.width) * options.height * 4;
  for (std::uint32_t i = 0; i < kTextureCount; ++i) {
    harness.resources().set(dg::perf::ResourceKind::Texture,
                            "procedural_tex_" + std::to_string(i),
                            static_cast<std::uint64_t>(texture_bytes));
  }
  harness.resources().set(dg::perf::ResourceKind::RenderTarget, "backbuffer",
                          rt_bytes);
  harness.memory().set(MemoryCategory::Textures, texture_pool_bytes);
  harness.memory().set(MemoryCategory::RenderTargets, rt_bytes);

  harness.emit_begin();

  bool failed = false;
  std::uint64_t draw_failures = 0;
  std::uint64_t commands_checked = 0;
  for (std::uint64_t frame = 0; frame < options.frames; ++frame) {
    harness.frames().begin_frame();
    const dg::render::RenderStats before = renderer.stats();

    CommandStreamCounters stream;
    {
      auto scope =
          harness.frames().time_stage(dg::perf::FrameStage::RenderRecord);
      if (!renderer.beginFrame(dg::render::Color(10, 12, 20), &error)) {
        std::cerr << "error: beginFrame failed: " << error << '\n';
        failed = true;
        break;
      }
      stream.render_target_switches = 1;
      for (std::uint32_t batch = 0; batch < kBatchCount; ++batch) {
        const dg::render::TextureId texture =
            textures[(batch + 3) % kTextureCount];
        const dg::render::PipelineId pipeline =
            pipelines[batch % pipelines.size()];
        if (!stream.has_texture || texture != stream.last_texture) {
          ++stream.texture_binds;
          ++stream.texture_switches;
          stream.last_texture = texture;
        }
        if (!stream.has_pipeline || pipeline != stream.last_pipeline) {
          ++stream.pipeline_switches;
          stream.last_pipeline = pipeline;
        }
        stream.has_texture = true;
        stream.has_pipeline = true;
        for (std::uint32_t d = 0; d < kDrawsPerBatch; ++d) {
          const std::uint32_t cell = batch * kDrawsPerBatch + d;
          const float gx = static_cast<float>(cell % 16) * 16.0f;
          const float gy = static_cast<float>((cell / 16) % 8) * 16.0f;
          dg::render::Rect rect{gx, gy, 24.0f, 24.0f};
          const dg::render::Color tint(
              static_cast<std::uint8_t>(64 + (cell * 13) % 192),
              static_cast<std::uint8_t>(64 + (cell * 29) % 192),
              static_cast<std::uint8_t>(64 + (cell * 47) % 192), 255);
          if (!renderer.drawRect(pipeline, texture, rect, tint)) {
            ++draw_failures;
          }
          ++stream.draw_calls;
          ++stream.triangles;
          ++stream.triangles;  // drawRect = 2 triangles
          stream.vertices += 6;
        }
      }
      if (!renderer.endFrame(&error)) {
        std::cerr << "error: endFrame failed: " << error << '\n';
        failed = true;
        break;
      }
    }

    const dg::render::RenderStats after = renderer.stats();
    dg::perf::DrawCounters draws;
    draws.draw_calls = after.draw_calls - before.draw_calls;
    draws.triangles = after.triangles - before.triangles;
    draws.vertices = after.vertices - before.vertices;
    draws.texture_binds = stream.texture_binds;
    draws.texture_switches = stream.texture_switches;
    draws.pipeline_switches = stream.pipeline_switches;
    draws.render_target_switches = stream.render_target_switches;

    // Cross-check the command stream counters against the real backend stats.
    if (draws.draw_calls != stream.draw_calls ||
        draws.triangles != stream.triangles ||
        draws.vertices != stream.vertices || draw_failures != 0) {
      std::cerr << "error: draw counter mismatch at frame " << (frame + 1)
                << " backend_draws=" << draws.draw_calls
                << " expected_draws=" << stream.draw_calls
                << " backend_tris=" << draws.triangles
                << " expected_tris=" << stream.triangles
                << " backend_verts=" << draws.vertices
                << " expected_verts=" << stream.vertices << '\n';
      failed = true;
      break;
    }
    commands_checked += draws.draw_calls;
    harness.frames().set_current_draws(draws);
    harness.end_frame();
  }

  if (!failed) {
    harness.emit_summary();
  }
  const dg::render::RenderStats final_stats = renderer.stats();
  renderer.shutdown();
  if (failed) {
    return 1;
  }
  std::cout << "dg_perf_harness: workload=render-2d-batch backend=" << backend_name
            << " size=" << options.width << "x" << options.height
            << " frames=" << harness.frames().frame_count()
            << " draws_total=" << commands_checked
            << " draws_per_frame=" << (kBatchCount * kDrawsPerBatch)
            << " live_textures=" << final_stats.live_textures
            << " live_pipelines=" << final_stats.live_pipelines
            << " rejected_commands=" << final_stats.rejected_commands << '\n';
  return final_stats.rejected_commands == 0 ? 0 : 1;
}

int run_audio_mix(Telemetry& telemetry, const Options& options,
                  const std::string& /*repo_root*/) {
  dg::perf::PerfHarnessConfig config;
  config.workload = "audio-mix";
  config.target = "host";
  config.backend = "software-mixer";
  config.width = 0;
  config.height = 0;
  config.emit_frames = options.emit_frame_lines;
  dg::perf::PerfHarness harness(telemetry, config);

  constexpr std::uint32_t kSampleRate = 48000;
  constexpr std::size_t kBlockFrames = 1024;
  constexpr std::size_t kClipFrames = 24000;  // 0.5 s
  constexpr std::uint32_t kClipCount = 8;
  constexpr std::uint32_t kTargetActiveVoices = 32;

  dg::audio::Mixer mixer(kSampleRate, 64);
  mixer.setBusVolume(dg::audio::BusId::Master, 0.85f);
  mixer.setBusVolume(dg::audio::BusId::BGM, 0.6f);
  mixer.setBusVolume(dg::audio::BusId::SFX, 0.8f);
  mixer.setBusVolume(dg::audio::BusId::Voice, 0.9f);
  mixer.setBusVolume(dg::audio::BusId::UI, 0.7f);

  // Deterministic synthetic test tones (not game audio): decaying stereo sine
  // mixtures built in memory so the workload exercises the real mixer without
  // depending on the original game cache.
  std::vector<std::shared_ptr<const dg::audio::AudioClip>> clips;
  clips.reserve(kClipCount);
  std::uint64_t clip_bytes_total = 0;
  for (std::uint32_t c = 0; c < kClipCount; ++c) {
    std::vector<float> samples(kClipFrames * 2);
    const double freq = 220.0 + 55.0 * static_cast<double>(c);
    for (std::size_t f = 0; f < kClipFrames; ++f) {
      const double t = static_cast<double>(f) / static_cast<double>(kSampleRate);
      const double env =
          std::exp(-3.0 * static_cast<double>(f) /
                   static_cast<double>(kClipFrames));
      const double l = env * 0.35 *
                       std::sin(2.0 * 3.14159265358979323846 * freq * t);
      const double r = env * 0.35 *
                       std::sin(2.0 * 3.14159265358979323846 * freq * 1.5 * t +
                                0.5 * static_cast<double>(c));
      samples[f * 2 + 0] = static_cast<float>(l);
      samples[f * 2 + 1] = static_cast<float>(r);
    }
    clip_bytes_total +=
        static_cast<std::uint64_t>(samples.size() * sizeof(float));
    clips.push_back(std::make_shared<dg::audio::AudioClip>(
        std::move(samples), kSampleRate, 2));
    harness.resources().set(dg::perf::ResourceKind::AudioClip,
                            "synthetic_tone_" + std::to_string(c),
                            static_cast<std::uint64_t>(kClipFrames * 2 *
                                                       sizeof(float)));
  }
  const std::uint64_t mix_buffer_bytes =
      static_cast<std::uint64_t>(kBlockFrames * 2 * sizeof(float));
  harness.memory().set(MemoryCategory::Audio, clip_bytes_total + mix_buffer_bytes);
  harness.resources().set(dg::perf::ResourceKind::AudioStream, "mix_buffer",
                          mix_buffer_bytes);

  harness.emit_begin();

  std::vector<float> out(kBlockFrames * 2, 0.0f);
  std::uint64_t voices_added = 0;
  std::uint64_t nonzero_blocks = 0;
  double checksum = 0.0;
  std::uint32_t next_clip = 0;
  const dg::audio::BusId buses[] = {
      dg::audio::BusId::BGM, dg::audio::BusId::SFX,
      dg::audio::BusId::Voice, dg::audio::BusId::UI};
  bool failed = false;
  for (std::uint64_t block = 0; block < options.blocks; ++block) {
    harness.frames().begin_frame();
    // Replenish voices outside the timed mixing stage so steady-state load is
    // roughly kTargetActiveVoices concurrent one-shots.
    int added_this_block = 0;
    while (mixer.activeVoiceCount() < kTargetActiveVoices &&
           added_this_block < 2) {
      dg::audio::VoiceParams params;
      params.bus = buses[voices_added % 4];
      params.volume = 0.5f + 0.1f * static_cast<float>(voices_added % 4);
      params.pan = -0.75f + 0.5f * static_cast<float>(voices_added % 4);
      params.loop = false;
      const dg::audio::VoiceHandle handle =
          mixer.addOneShot(clips[next_clip % clips.size()], params);
      next_clip = (next_clip + 1) % kClipCount;
      if (handle != dg::audio::kInvalidVoiceHandle) {
        ++voices_added;
        ++added_this_block;
      } else {
        break;
      }
    }
    {
      auto scope = harness.frames().time_stage(dg::perf::FrameStage::Audio);
      mixer.renderFloat(out.data(), kBlockFrames);
    }
    bool nonzero = false;
    for (const float sample : out) {
      if (!std::isfinite(sample)) {
        std::cerr << "error: non-finite mixer output at block " << block << '\n';
        failed = true;
        break;
      }
      if (sample != 0.0f) {
        nonzero = true;
        checksum += std::fabs(static_cast<double>(sample));
      }
    }
    if (failed) {
      break;
    }
    if (nonzero) {
      ++nonzero_blocks;
    }
    harness.end_frame();
  }

  if (!failed) {
    harness.emit_summary();
  }
  const dg::audio::MixerStats stats = mixer.stats();
  mixer.stopAllVoices();
  if (failed) {
    return 1;
  }
  std::cout << "dg_perf_harness: workload=audio-mix blocks="
            << harness.frames().frame_count() << " block_frames=" << kBlockFrames
            << " sample_rate=" << kSampleRate << " voices_added=" << voices_added
            << " peak_active_voices=" << stats.peakActiveVoices
            << " nonzero_blocks=" << nonzero_blocks
            << " frames_rendered=" << stats.framesRendered
            << " max_abs_sum=" << std::fixed << std::setprecision(3) << checksum
            << '\n';
  return stats.framesRendered == options.blocks * kBlockFrames ? 0 : 1;
}

int run_asset_load(Telemetry& telemetry, const Options& options,
                   const std::string& repo_root) {
  dg::perf::PerfHarnessConfig config;
  config.workload = "asset-load";
  config.target = "host";
  config.backend = "stdio";
  config.emit_frames = options.emit_frame_lines;
  config.record_telemetry_frames = false;
  dg::perf::PerfHarness harness(telemetry, config);

  const fs::path root(repo_root);
  if (root.empty() || !fs::is_directory(root / "data")) {
    std::cerr << "error: repo root with data/ not found (use --repo-root): "
              << repo_root << '\n';
    return 1;
  }

  std::vector<fs::path> data_files;
  std::error_code ec;
  for (fs::recursive_directory_iterator it(root / "data", ec), end;
       !ec && it != end; it.increment(ec)) {
    if (it->is_regular_file(ec)) {
      data_files.push_back(it->path());
    }
  }
  std::sort(data_files.begin(), data_files.end());

  const char* kAnalysisManifests[] = {
      "analysis/bundle/manifest.json",
      "analysis/bundle/budget_report.json",
      "analysis/fonts/font_atlas_manifest.json",
      "analysis/audio/extracted_manifest.json",
      "analysis/video/prepared_movies_manifest.json",
      "analysis/models/model_inventory.json",
  };

  harness.emit_begin();

  std::vector<char> buffer;
  std::uint64_t content_hash = 1469598103934665603ull;
  std::uint64_t data_bytes = 0;
  std::uint64_t manifest_bytes = 0;
  bool failed = false;

  auto read_timed = [&](const fs::path& path, const std::string& name,
                        const std::string& kind) -> bool {
    std::error_code size_ec;
    const std::uint64_t size = fs::file_size(path, size_ec);
    if (size_ec) {
      std::cerr << "error: cannot stat " << path.string() << '\n';
      return false;
    }
    auto scope = harness.loads().time(name, kind, size, 0.0, 0.0);
    std::vector<char> local;
    if (!read_file_all(path, &local)) {
      std::cerr << "error: cannot read " << path.string() << '\n';
      return false;
    }
    const dg::perf::LoadProfiler::Sample& sample = scope.finish();
    harness.emit_load(sample);
    content_hash = fnv1a64(content_hash, local.data(), local.size());
    return true;
  };

  for (const fs::path& path : data_files) {
    const std::string rel =
        fs::relative(path, root, ec).generic_string();
    if (!read_timed(path, rel, "data_file")) {
      failed = true;
      break;
    }
    data_bytes += fs::file_size(path, ec);
    harness.resources().set(dg::perf::ResourceKind::Data, rel,
                            fs::file_size(path, ec));
  }

  if (!failed) {
    for (const char* rel_c : kAnalysisManifests) {
      const fs::path path = root / rel_c;
      if (!file_exists(path)) {
        continue;
      }
      if (!read_timed(path, rel_c, "manifest")) {
        failed = true;
        break;
      }
      manifest_bytes += fs::file_size(path, ec);
      harness.resources().set(dg::perf::ResourceKind::Other, rel_c,
                              fs::file_size(path, ec));
    }
  }

  // 64 KiB chunked streaming pass over the bundle manifest, checked against
  // runtime_constraints.md section 5.1 streaming worker budget (1.0 ms average,
  // 3.0 ms spike).
  std::uint64_t stream_chunks = 0;
  std::uint64_t stream_bytes = 0;
  const fs::path stream_path = root / "analysis" / "bundle" / "manifest.json";
  constexpr std::size_t kChunkBytes = 65536;
  if (!failed && file_exists(stream_path)) {
    std::ifstream in(stream_path, std::ios::binary);
    if (!in) {
      std::cerr << "error: cannot open " << stream_path.string() << '\n';
      failed = true;
    } else {
      std::vector<char> chunk(kChunkBytes);
      const auto& budget = harness.profile().streaming_read_budget;
      const std::uint64_t stream_size = fs::file_size(stream_path, ec);
      std::uint64_t offset = 0;
      while (offset < stream_size) {
        const std::size_t want = static_cast<std::size_t>(
            std::min<std::uint64_t>(kChunkBytes, stream_size - offset));
        auto scope = harness.loads().time(
            "manifest_chunk_" + std::to_string(stream_chunks), "stream", want,
            budget.target_ms, budget.hard_cap_ms);
        in.read(chunk.data(), static_cast<std::streamsize>(want));
        const std::streamsize got = in.gcount();
        if (got != static_cast<std::streamsize>(want)) {
          std::cerr << "error: short stream read at offset " << offset << '\n';
          failed = true;
          break;
        }
        const dg::perf::LoadProfiler::Sample& sample = scope.finish();
        harness.emit_load(sample);
        content_hash = fnv1a64(content_hash, chunk.data(), want);
        stream_bytes += static_cast<std::uint64_t>(got);
        offset += static_cast<std::uint64_t>(got);
        ++stream_chunks;
      }
    }
  }

  if (!failed) {
    harness.memory().set(MemoryCategory::Gameplay, data_bytes);
    harness.memory().set(MemoryCategory::Streaming, kChunkBytes);
    harness.emit_summary();
  }
  if (failed) {
    return 1;
  }
  std::cout << "dg_perf_harness: workload=asset-load files="
            << data_files.size() << " data_bytes=" << data_bytes
            << " manifests=" << manifest_bytes
            << " stream_chunks=" << stream_chunks
            << " stream_bytes=" << stream_bytes
            << " fnv1a64=" << std::hex << content_hash << std::dec << '\n';
  return 0;
}

}  // namespace

int main(int argc, char** argv) {
  Options options;
  std::string error;
  if (!parse_options(argc, argv, &options, &error)) {
    std::cerr << "error: " << error << '\n';
    print_usage(std::cerr);
    return 2;
  }
  const std::string repo_root = resolve_repo_root(options);

  TelemetryConfig config;
  config.log_file_path = options.telemetry_file;
  config.create_log_directory = true;
  config.ring_capacity = 4096;
  dg::core::Telemetry telemetry(config);
  if (!telemetry.log_file_open()) {
    std::cerr << "error: cannot open telemetry file: " << options.telemetry_file
              << ": " << telemetry.last_file_error() << '\n';
    return 1;
  }

  int rc = 0;
  if (options.workload == "all" || options.workload == "render-2d-batch") {
    rc = run_render_2d_batch(telemetry, options, repo_root);
  }
  if (rc == 0 && (options.workload == "all" || options.workload == "audio-mix")) {
    rc = run_audio_mix(telemetry, options, repo_root);
  }
  if (rc == 0 && (options.workload == "all" || options.workload == "asset-load")) {
    rc = run_asset_load(telemetry, options, repo_root);
  }
  telemetry.flush();
  telemetry.close_log_file();
  return rc;
}
