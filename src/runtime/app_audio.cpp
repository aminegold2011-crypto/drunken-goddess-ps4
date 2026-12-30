#include "runtime/app_audio.h"

#include <algorithm>
#include <cmath>
#include <filesystem>
#include <string>
#include <system_error>
#include <utility>

#include "dg/audio/wav_io.hpp"

namespace dg::app {
namespace {

int clamp_volume_percent(int value) {
  if (value < 0) return 0;
  if (value > 100) return 100;
  return value;
}

float volume_to_gain(int value) {
  return static_cast<float>(clamp_volume_percent(value)) / 100.0f;
}

}  // namespace

WavCueAssetProvider::WavCueAssetProvider(std::string assets_root)
    : root_(std::move(assets_root)) {}

std::string WavCueAssetProvider::pathForAsset(const std::string& asset_id) const {
  if (root_.empty() || asset_id.empty()) return std::string();
  if (asset_id.find("..") != std::string::npos) return std::string();
  return (std::filesystem::path(root_) / (asset_id + ".wav")).generic_string();
}

std::shared_ptr<const dg::audio::AudioClip> WavCueAssetProvider::loadClip(
    const std::string& asset_id) {
  const auto cached = clip_cache_.find(asset_id);
  if (cached != clip_cache_.end()) {
    return cached->second;
  }
  const std::string path = pathForAsset(asset_id);
  std::error_code ec;
  if (path.empty() || !std::filesystem::is_regular_file(path, ec)) {
    ++missing_requests_;
    return nullptr;
  }
  dg::audio::WavData wav;
  std::string read_error;
  if (!dg::audio::readWavFile(path, wav, &read_error)) {
    ++missing_requests_;
    ++decode_errors_;
    last_error_ = asset_id + ": " + read_error;
    return nullptr;
  }
  if (wav.samples.empty() || wav.sampleRate == 0 ||
      (wav.channels != 1 && wav.channels != 2)) {
    ++missing_requests_;
    ++decode_errors_;
    last_error_ = asset_id + ": empty/unsupported WAV";
    return nullptr;
  }
  try {
    auto clip = std::make_shared<const dg::audio::AudioClip>(
        std::move(wav.samples), wav.sampleRate, wav.channels);
    clip_cache_[asset_id] = clip;
    ++clips_loaded_;
    return clip;
  } catch (const std::exception& ex) {
    ++missing_requests_;
    ++decode_errors_;
    last_error_ = asset_id + ": " + ex.what();
    return nullptr;
  }
}

std::shared_ptr<dg::audio::AudioStream> WavCueAssetProvider::openStream(
    const std::string& asset_id) {
  std::shared_ptr<const dg::audio::AudioClip> clip = loadClip(asset_id);
  if (clip == nullptr) {
    return nullptr;
  }
  ++streams_opened_;
  return std::make_shared<dg::audio::MemoryAudioStream>(std::move(clip));
}

AppAudio::AppAudio() {}

AppAudio::AppAudio(const std::string& manifest_path,
                   const std::string& assets_root)
    : provider_(assets_root) {
  (void)loadManifestFile(manifest_path, assets_root);
}

bool AppAudio::loadManifestFile(const std::string& manifest_path,
                                const std::string& assets_root) {
  ready_ = false;
  manifest_path_ = manifest_path;
  error_.clear();
  provider_.setRoot(assets_root);
  manifest_ = dg::audio::CueManifest{};
  if (manifest_path.empty()) {
    error_ = "audio cue manifest path is empty";
    return false;
  }
  std::string manifest_error;
  if (!manifest_.loadFromFile(manifest_path, &manifest_error)) {
    error_ = manifest_error.empty() ? "failed to load audio cue manifest"
                                    : manifest_error;
    return false;
  }
  if (!controller_.init(manifest_, &provider_, &manifest_error)) {
    error_ = manifest_error.empty() ? "CueController init failed" : manifest_error;
    return false;
  }
  sample_rate_ = controller_.sampleRate();
  ready_ = true;
  return true;
}

void AppAudio::applyBcsVolumes(const dg::save::BcsGameUserSettings& settings) {
  const int master = clamp_volume_percent(settings.sound_volume_master);
  const int bgm = clamp_volume_percent(settings.sound_volume_bgm);
  const int se = clamp_volume_percent(settings.sound_volume_se);
  const int voice = clamp_volume_percent(settings.sound_volume_voice);
  bus_volume_percent_[static_cast<int>(dg::audio::BusId::Master)] = master;
  bus_volume_percent_[static_cast<int>(dg::audio::BusId::BGM)] = bgm;
  bus_volume_percent_[static_cast<int>(dg::audio::BusId::SFX)] = se;
  bus_volume_percent_[static_cast<int>(dg::audio::BusId::Voice)] = voice;
  controller_.setBusGain(dg::audio::BusId::Master, volume_to_gain(master));
  controller_.setBusGain(dg::audio::BusId::BGM, volume_to_gain(bgm));
  controller_.setBusGain(dg::audio::BusId::SFX, volume_to_gain(se));
  controller_.setBusGain(dg::audio::BusId::Voice, volume_to_gain(voice));
}

int AppAudio::volumePercent(const std::string& bus) const {
  if (bus == "Master") return bus_volume_percent_[0];
  if (bus == "BGM") return bus_volume_percent_[1];
  if (bus == "SFX") return bus_volume_percent_[2];
  if (bus == "Voice") return bus_volume_percent_[3];
  if (bus == "UI") return bus_volume_percent_[4];
  return 100;
}

dg::audio::PlayResult AppAudio::recordRequest(
    std::string requested, const dg::audio::PlayResult& result) {
  ++cue_requests_;
  last_cue_name_ = std::move(requested);
  last_cue_status_ = dg::audio::cueStatusName(result.status);
  return result;
}

dg::audio::PlayResult AppAudio::playUiConfirm() {
  return playSe("se/ClickButton");
}

dg::audio::PlayResult AppAudio::playUiCancel() {
  return playSe("se/CancelSelected");
}

dg::audio::PlayResult AppAudio::playSe(const std::string& cue_or_asset,
                                       const dg::audio::PlayOptions& options) {
  if (!ready_) {
    dg::audio::PlayResult result;
    result.status = dg::audio::CueStatus::ManifestNotLoaded;
    result.resolvedAssetId = cue_or_asset;
    return recordRequest(cue_or_asset, result);
  }
  return recordRequest(cue_or_asset, controller_.playSe(cue_or_asset, options));
}

dg::audio::PlayResult AppAudio::playBgm(const std::string& cue_or_asset,
                                        const dg::audio::PlayOptions& options) {
  if (!ready_) {
    dg::audio::PlayResult result;
    result.status = dg::audio::CueStatus::ManifestNotLoaded;
    result.resolvedAssetId = cue_or_asset;
    return recordRequest(cue_or_asset, result);
  }
  return recordRequest(cue_or_asset, controller_.playBgm(cue_or_asset, options));
}

dg::audio::PlayResult AppAudio::playVoice(const std::string& cue_or_asset,
                                          const dg::audio::PlayOptions& options) {
  if (!ready_) {
    dg::audio::PlayResult result;
    result.status = dg::audio::CueStatus::ManifestNotLoaded;
    result.resolvedAssetId = cue_or_asset;
    return recordRequest(cue_or_asset, result);
  }
  return recordRequest(cue_or_asset, controller_.playVoice(cue_or_asset, options));
}

AudioTickResult AppAudio::renderTick(double dt) {
  AudioTickResult result;
  if (!(dt > 0.0) || !std::isfinite(dt)) {
    return result;
  }
  elapsed_seconds_ += dt;
  const double target_exact =
      elapsed_seconds_ * static_cast<double>(sample_rate_) + 1e-9;
  const std::uint64_t target_frames =
      target_exact <= 0.0 ? 0u : static_cast<std::uint64_t>(std::floor(target_exact));
  if (target_frames <= total_frames_) {
    return result;
  }
  std::uint64_t frames = target_frames - total_frames_;
  // Keep a single tick bounded (10 simulated seconds) so absurd dt values
  // cannot request unbounded scratch memory.
  const std::uint64_t max_frames = static_cast<std::uint64_t>(sample_rate_) * 10ull;
  if (frames > max_frames) {
    frames = max_frames;
  }

  scratch_.assign(static_cast<std::size_t>(frames) * 2u, 0.0f);
  if (ready_) {
    controller_.renderFloat(scratch_.data(), static_cast<std::size_t>(frames));
  }

  float peak = 0.0f;
  bool nonzero = false;
  for (float sample : scratch_) {
    const float magnitude = std::fabs(sample);
    if (magnitude > 0.0f) {
      nonzero = true;
      if (magnitude > peak) {
        peak = magnitude;
      }
    }
  }

  total_frames_ += frames;
  ++blocks_rendered_;
  if (nonzero) {
    ++nonzero_blocks_;
  }
  if (peak > peak_abs_) {
    peak_abs_ = peak;
  }

  result.frames = frames;
  result.nonzero = nonzero;
  result.peak = peak;
  return result;
}

void AppAudio::shutdown() {
  if (ready_) {
    controller_.stopAllBgm(0.0f);
    controller_.stopAllSe();
    controller_.stopAllVoices();
  }
}

}  // namespace dg::app
