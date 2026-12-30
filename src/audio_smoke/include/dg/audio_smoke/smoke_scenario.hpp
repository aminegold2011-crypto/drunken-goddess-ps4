#pragma once

// Shared PS4 AudioOut smoke scenario (task p64).
//
// One deterministic cue setup is used by:
//   - the host real-asset run (FakePs4AudioOutDevice blocking output, consumer
//     thread capturing the exact S16 stereo bytes submitted to the device),
//   - the PS4 real-time run (OpenOrbis libSceAudioOut on the MAIN port), and
//   - a reference pass (CueController::renderFloat + convertFloatToPcm16 over
//     the same fixed hash window) used to prove the runtime output path is
//     bit-identical to the direct controller render.
//
// Scenario (pre-start, control thread, before the audio thread exists):
//   BGM  bgm/bgm150_2                     ForceLoop  volume 0.8  fade-in 50 ms  fade-out 100 ms  slot A
//   SE   se/ClickButton (loop probe)      ForceLoop  volume 0.7
//   SE   se/TextNext (one-shot)           Once       volume 0.9
//   Voice voice/BATTLE_B-CONFIRM_PHASE000_000 Once  volume 1.0  (primary)
//   Voice voice/EVE_000_020               Once       volume 1.0  (queued -> promoted)
//
// Hash window: the first 140 blocks of 1024 frames (143,360 frames = 2.9867 s
// at 48 kHz), during which no commands are enqueued. The window covers BGM
// fade-in, SE one-shot playback/finish, SE loop wrap (0.24 s loop), voice
// primary playback/finish, queued-voice promotion, voice-active BGM ducking
// attack/release and BGM continuing after the voice finishes.

#include "dg/audio/cue_manifest.hpp"
#include "dg/audio/ps4_audio_runtime.hpp"
#include "dg/audio_smoke/wav_asset_provider.hpp"

#include <atomic>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <string>

namespace dg::audio::smoke {

inline constexpr size_t kSmokeBlockFrames = 1024;
inline constexpr uint32_t kSmokeSampleRate = 48000;
inline constexpr uint16_t kSmokeChannels = 2;
inline constexpr uint64_t kHashWindowBlocks = 140;
inline constexpr uint64_t kHashWindowFrames = kHashWindowBlocks * kSmokeBlockFrames;
inline constexpr uint64_t kExpectedSmokeAssetCount = 5;
inline constexpr uint64_t kExpectedValidatedFrames = 3051964;  // sum of the 5 staged WAVs

inline constexpr const char* kSmokeBgmAsset = "bgm/bgm150_2";
inline constexpr const char* kSmokeSeLoopAsset = "se/ClickButton";
inline constexpr const char* kSmokeSeOneShotAsset = "se/TextNext";
inline constexpr const char* kSmokeVoicePrimaryAsset = "voice/BATTLE_B-CONFIRM_PHASE000_000";
inline constexpr const char* kSmokeVoiceQueuedAsset = "voice/EVE_000_020";

// Cue manifest references checked at startup (real g05 manifest relationships
// for the five staged assets).
inline constexpr const char* kSmokeCueBgmReference = "CS_Battle_Lose";
inline constexpr const char* kSmokeCueVoicePrimaryReference = "CS_Battle_Bottle_Confirm";
inline constexpr const char* kSmokeCueVoiceQueuedReference = "CS_EVENT_000_00";

struct SmokePaths {
  std::string manifestPath;  // audio_cue_manifest.json
  std::string assetsDir;     // contains audio_smoke_assets.tsv and wav/
};

// Frame counts reported by the audio-thread clock observer
// (Ps4AudioRuntime::setClockObserver). On PS4 this is the hook an A/V layer
// wires to AudioMasterClock::onSamplesRendered().
struct SmokeClockProbe {
  std::atomic<uint64_t> frames{0};
  std::atomic<uint64_t> blocks{0};
  std::atomic<uint32_t> lastSampleRate{0};
  std::atomic<uint64_t> firstBlockFrames{0};

  void reset() noexcept;
  static void bridge(void* user, uint32_t sampleRate, uint64_t framesThisBlock) noexcept;
};

// FNV-1a 64-bit over the raw little-endian S16 stereo bytes submitted to the
// device (low byte of each int16 sample first), matching what the host
// consumer reads back from the fake AudioOut ring.
class Fnv1a64 {
public:
  static constexpr uint64_t kOffsetBasis = 14695981039346656037ULL;
  static constexpr uint64_t kPrime = 1099511628211ULL;

  void update(const void* data, size_t bytes) noexcept;
  void updateS16Stereo(const int16_t* samples, size_t sampleCount) noexcept;
  uint64_t value() const noexcept { return hash_; }

private:
  uint64_t hash_ = kOffsetBasis;
};

struct ScenarioSetup {
  uint64_t bgmPlaybackId = 0;
  uint64_t seLoopPlaybackId = 0;
  uint64_t seOneShotPlaybackId = 0;
  uint64_t voicePrimaryPlaybackId = 0;
  uint64_t voiceQueuedPlaybackId = 0;
  bool bgmStarted = false;
  bool seLoopStarted = false;
  bool seOneShotStarted = false;
  bool voicePrimaryStarted = false;
  bool voiceQueuedStarted = false;
};

// Validates the committed g05 cue manifest shape and the five asset/cue
// relationships used by the smoke. Returns false with a semicolon-separated
// mismatch list in *error.
bool checkSmokeManifest(const CueManifest& manifest, std::string* error);

// Validates the staged TSV table against the committed
// data/audio/audio_smoke_assets.json records (five exact asset IDs, WAV paths,
// frame counts, rates, channels, byte sizes and sha256 digests).
bool checkSmokeAssetTable(const SmokeAssetTable& table, std::string* error);

// Issues the deterministic pre-start playback calls on a 48 kHz stereo
// CueController. Must be called before the runtime audio thread starts.
bool setupCueScenario(CueController& controller, ScenarioSetup* out, std::string* error);

// Fresh session (real staged WAV provider unless synthetic == true), same
// cue setup, renders kHashWindowBlocks * kSmokeBlockFrames through
// CueController::renderFloat + convertFloatToPcm16 and hashes the S16 stereo
// bytes. This is the bit-exact reference for the runtime's captured output.
bool computeReferencePcmHash(const SmokePaths& paths, bool synthetic, uint64_t* outHash,
                             uint64_t* outFrames, std::string* error);

// True when <assetsDir>/audio_smoke_assets.tsv parses and all listed staged
// WAVs exist with the expected byte size. *detail explains the first issue.
bool smokeRealAssetsAvailable(const SmokePaths& paths, std::string* detail);

#if !defined(__ORBIS__)

struct HostSmokeOptions {
  SmokePaths paths;
  bool synthetic = false;  // deterministic sine provider instead of real WAVs
  // --selftest metadata-only path: when synthetic and a staged
  // audio_smoke_assets.tsv exists, validate it (load + contract) even though
  // the real WAVs are absent; prints assets_mode=metadata-only.
  bool checkTableIfPresent = false;
  std::string outDir;      // optional: write audio_smoke_summary.txt + capture WAV
};

struct HostSmokeResult {
  bool ok = false;
  bool realAssets = false;
  int checksPassed = 0;
  int checksFailed = 0;
  uint64_t pcmHash = 0;
  uint64_t referenceHash = 0;
  uint64_t capturedFrames = 0;
  std::string failure;
};

// Runs the full host smoke through Ps4AudioRuntime (audio thread + blocking
// fake device + consumer thread) and prints deterministic markers/checks.
HostSmokeResult runHostSmoke(const HostSmokeOptions& options, std::FILE* log);

#else

// PS4 real-time smoke through the OpenOrbis libSceAudioOut backend. Prints
// audio_smoke: markers, returns true when every non-console-observable check
// passes. *checksPassed/*checksFailed report the check counts.
bool runPs4Smoke(const SmokePaths& paths, std::FILE* log, int* checksPassed,
                 int* checksFailed);

#endif

}  // namespace dg::audio::smoke
