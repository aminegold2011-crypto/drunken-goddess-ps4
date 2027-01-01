// Wave-5 runtime shell audio seam over the recovered audio cue system
// (task p13 / g05): CueManifest + CueController. The earlier r11 synthetic
// tone generator (880/440 Hz "UI beeps") is removed.
//
// Converted wave PCM is supplied at runtime by a CueAssetProvider. The host
// provider looks for real converted WAV files laid out by manifest asset ID
// under --audio-assets (<root>/<asset_id>.wav, e.g. se/ClickButton.wav,
// bgm/bgm010.wav). Until task e03's conversion output is present every cue
// reports CueStatus::AssetUnavailable and is counted as a missing asset; no
// placeholder audio is synthesized.
#pragma once

#include <cstddef>
#include <cstdint>
#include <map>
#include <memory>
#include <string>
#include <vector>

#include "dg/audio/audio_clip.hpp"
#include "dg/audio/audio_stream.hpp"
#include "dg/audio/cue_controller.hpp"
#include "dg/audio/cue_manifest.hpp"
#include "dg/save/bcs_save.hpp"

namespace dg::app {

struct AudioTickResult {
  std::uint64_t frames = 0;
  bool nonzero = false;
  float peak = 0.0f;
};

// Loads converted WAV clips from <root>/<asset_id>.wav through dg_audio's
// readWavFile(). Missing files are truthful misses (nullptr -> controller
// reports AssetUnavailable); corrupt WAVs are counted separately.
class WavCueAssetProvider final : public dg::audio::CueAssetProvider {
 public:
  explicit WavCueAssetProvider(std::string assets_root = {});

  void setRoot(std::string assets_root) {
    root_ = std::move(assets_root);
    clip_cache_.clear();
  }
  const std::string& root() const { return root_; }
  std::string pathForAsset(const std::string& asset_id) const;

  std::shared_ptr<const dg::audio::AudioClip> loadClip(
      const std::string& asset_id) override;
  std::shared_ptr<dg::audio::AudioStream> openStream(
      const std::string& asset_id) override;

  std::size_t missingRequests() const { return missing_requests_; }
  std::size_t clipsLoaded() const { return clips_loaded_; }
  std::size_t streamsOpened() const { return streams_opened_; }
  std::size_t decodeErrors() const { return decode_errors_; }
  const std::string& lastError() const { return last_error_; }

 private:
  std::string root_;
  std::map<std::string, std::shared_ptr<const dg::audio::AudioClip>> clip_cache_;
  std::size_t missing_requests_ = 0;
  std::size_t clips_loaded_ = 0;
  std::size_t streams_opened_ = 0;
  std::size_t decode_errors_ = 0;
  std::string last_error_;
};

class AppAudio {
 public:
  AppAudio();
  AppAudio(const std::string& manifest_path, const std::string& assets_root);

  // Loads the compact cue manifest from disk and initialises CueController.
  // Returns false and fills error() when the manifest is missing/invalid.
  bool loadManifestFile(const std::string& manifest_path,
                        const std::string& assets_root = {});

  bool ready() const { return ready_; }
  const std::string& manifestPath() const { return manifest_path_; }
  const std::string& error() const { return error_; }
  WavCueAssetProvider& provider() { return provider_; }
  const WavCueAssetProvider& provider() const { return provider_; }
  dg::audio::CueController& controller() { return controller_; }
  const dg::audio::CueController& controller() const { return controller_; }

  // Applies recovered BCS_GameUserSettings volume sliders (0..100 linear
  // percentages) to the CueController buses: Master, BGM, SFX (SE + UI), Voice.
  void applyBcsVolumes(const dg::save::BcsGameUserSettings& settings);
  int volumePercent(const std::string& bus) const;

  // Recovered UI cue assets from the manifest (fam=ui, prio=P0):
  //   Confirm -> se/ClickButton, Cancel -> se/CancelSelected.
  // BLK-AV-01: the exact EventScript UI trigger semantics are not recovered;
  // this mapping uses the manifest's UI-family assets and is labelled as host
  // wiring policy in the report. Playback returns AssetUnavailable until the
  // converted WAV is present.
  dg::audio::PlayResult playUiConfirm();
  dg::audio::PlayResult playUiCancel();

  // Generic cue playback entry points (each increments cueRequests()).
  dg::audio::PlayResult playSe(const std::string& cue_or_asset,
                               const dg::audio::PlayOptions& options = {});
  dg::audio::PlayResult playBgm(const std::string& cue_or_asset,
                                const dg::audio::PlayOptions& options = {});
  dg::audio::PlayResult playVoice(const std::string& cue_or_asset,
                                  const dg::audio::PlayOptions& options = {});

  // Renders exactly the frames needed to reach elapsed*rate after adding dt.
  AudioTickResult renderTick(double dt);

  void shutdown();

  std::uint32_t sampleRate() const { return sample_rate_; }
  std::uint64_t totalFrames() const { return total_frames_; }
  std::uint64_t blocksRendered() const { return blocks_rendered_; }
  std::uint64_t nonzeroBlocks() const { return nonzero_blocks_; }
  // Number of cue one-shots actually started (CueController seStarted).
  std::uint64_t oneShotsTriggered() const {
    return controller_.stats().seStarted;
  }
  std::uint64_t cueRequests() const { return cue_requests_; }
  std::uint64_t missingAssets() const {
    return controller_.stats().missingAssets;
  }
  std::uint64_t seStarted() const { return controller_.stats().seStarted; }
  std::uint64_t bgmStarted() const { return controller_.stats().bgmStarted; }
  std::uint64_t voiceStarted() const { return controller_.stats().voiceStarted; }
  std::uint64_t voicesFinished() const {
    const auto& s = controller_.stats();
    return s.seFinished + s.bgmFinished + s.voiceFinished;
  }
  std::uint64_t voicesStarted() const {
    const auto& s = controller_.stats();
    return s.seStarted + s.bgmStarted + s.voiceStarted;
  }
  float peakAmplitude() const { return peak_abs_; }
  bool sawNonSilence() const { return peak_abs_ > 0.0f; }
  std::vector<dg::audio::CueEvent> takeCueEvents() {
    return controller_.takeEvents();
  }
  // Last requested cue name/status (for deterministic trace diagnostics).
  const std::string& lastCueName() const { return last_cue_name_; }
  const std::string& lastCueStatus() const { return last_cue_status_; }

 private:
  dg::audio::PlayResult recordRequest(std::string requested,
                                      const dg::audio::PlayResult& result);

  std::string manifest_path_;
  std::string error_;
  bool ready_ = false;
  std::uint32_t sample_rate_ = 48000;
  dg::audio::CueManifest manifest_;
  WavCueAssetProvider provider_;
  dg::audio::CueController controller_;
  std::vector<float> scratch_;
  double elapsed_seconds_ = 0.0;
  std::uint64_t total_frames_ = 0;
  std::uint64_t blocks_rendered_ = 0;
  std::uint64_t nonzero_blocks_ = 0;
  std::uint64_t cue_requests_ = 0;
  float peak_abs_ = 0.0f;
  std::string last_cue_name_ = "-";
  std::string last_cue_status_ = "-";
  int bus_volume_percent_[5] = {100, 100, 100, 100, 100};
};

}  // namespace dg::app
