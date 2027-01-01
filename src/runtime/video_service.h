// Runtime video service for the clean-room Drunken Goddess Reflux PS4 port
// (task r21).
//
// Integrates:
//   * e10 prepared movie pack + manifest (analysis/video/prepared_movies_manifest.json)
//     with lookup by index / original filename / logical UE package ID /
//     app0 package path / output relpath / source pak relpath / category;
//   * prepared payload path resolution (/app0/movies/movie_XX.mp4 ->
//     <app0Root>/movies/movie_XX.mp4);
//   * d11 VideoPlayer + DGFV/host frame sources;
//   * s05 PS4 decode hook (Ps4VideoDecodeSource) and host/PS4 backend selection;
//   * d04/avsync RendererVideoUploader (or an injected VideoFrameUploader such
//     as MemoryFrameUploader / Ps4VideoOutUploader);
//   * audio clock sync hooks: r09 AudioMasterClock + VideoAudioClockBridge,
//     HostAudioClock, Ps4AudioOutClock, or an external AudioClock;
//   * preload / play / pause / stop / fade-in / fade-out / seek / loop
//     transitions driven deterministically by update(deltaSeconds).
//
// No threads are created here and no original game media is stored in the
// repository. Headless tests generate synthetic DGFV clips in temp directories.
#pragma once

#include <cstddef>
#include <cstdint>
#include <functional>
#include <map>
#include <memory>
#include <string>
#include <string_view>
#include <vector>

#include "avsync/audio_master_clock.h"
#include "avsync/platform_timer.h"
#include "avsync/renderer_video_uploader.h"
#include "avsync/video_clock_bridge.h"
#include "render/renderer.h"
#include "runtime/movie_audio_playback.h"
#include "video/audio_clock.h"
#include "video/host_sources.h"
#include "video/ps4_audio_clock.h"
#include "video/ps4_decode_hook.h"
#include "video/video_player.h"
#include "video/video_source.h"
#include "video/video_types.h"
#include "video/video_uploader.h"

namespace dg::runtime {

inline constexpr std::string_view kPreparedMoviesSchema =
    "dgps4.prepared-movies.v1";

// ---------------------------------------------------------------------------
// Prepared movie manifest model (schema dgps4.prepared-movies.v1)
// ---------------------------------------------------------------------------
struct PreparedStreamInfo {
  uint64_t bytes = 0;
  std::string sha256;
  uint32_t width = 0;
  uint32_t height = 0;
  std::string videoCodec;
  std::string profile;
  uint32_t level = 0;
  std::string pixFmt;
  std::string fpsRational;  // e.g. "24/1"
  double fps = 0.0;         // decoded from fpsRational
  uint32_t fpsNumerator = 0;
  uint32_t fpsDenominator = 0;
  uint32_t nbFrames = 0;
  double durationSeconds = 0.0;
  uint64_t videoBitRate = 0;
  bool faststart = false;
  bool hasAudio = false;
  // Output-only ISO-BMFF verification metadata.
  bool hasCtts = false;
  uint32_t syncSamples = 0;
  std::vector<std::string> topLevelBoxes;
  // Present only when hasAudio is true.
  std::string audioCodec;
  std::string audioProfile;
  uint32_t audioSampleRate = 0;
  uint32_t audioChannels = 0;
  double audioDurationSeconds = 0.0;
  uint64_t audioBitRate = 0;

  double frameDurationSeconds() const noexcept {
    return nbFrames == 0 ? 0.0 : durationSeconds / nbFrames;
  }
};

struct PreparedVerifyInfo {
  bool probe = false;
  bool decode = false;
  bool faststart = false;
  // no_ctts is true for ctts-free transcodes, false if unexpected ctts was
  // found, and null (-1) where preserved copies/remuxes are allowed B-frames.
  bool hasNoCttsField = false;
  int noCtts = -1;  // -1 = null/unknown, 0 = false, 1 = true
  bool frames = false;
  bool fps = false;
  bool duration = false;
  bool audio = false;
  double durationDeltaMs = 0.0;
  std::vector<std::string> decodeErrors;
  std::vector<std::string> errors;
};

struct PreparedMovieInfo {
  uint32_t index = 0;
  std::string filename;       // original movie filename, e.g. T_EVENT_010_090.mp4
  std::string category;       // Event / Fam / Logo / Player
  std::string logicalId;      // /Game/Bacchus/Movie/... (from source_relpath)
  std::string sourceRelpath;  // pak-relative source path
  std::string outputRelpath;  // movies/movie_XX.mp4
  std::string app0Path;       // /app0/movies/movie_XX.mp4
  std::string e04Action;
  std::string action;  // copy | remux_faststart | transcode
  std::vector<std::string> e04Reasons;
  PreparedStreamInfo input;
  PreparedStreamInfo output;
  PreparedVerifyInfo verify;
  bool hasFfmpegArgs = false;
  std::vector<std::string> ffmpegArgs;
  bool ok = false;
  std::vector<std::string> errors;
};

struct PreparedSourceManifestRef {
  std::string schema;
  std::string path;
  std::string sha256;
  uint32_t videos = 0;
};

struct PreparedManifestOutput {
  std::string outDir;
  std::string moviesSubdir;
  std::string namePattern;
  std::string app0Prefix;
  std::string indexRange;
  bool payloadCommitted = false;
};

struct PreparedManifestSummary {
  uint32_t inputs = 0;
  uint32_t outputs = 0;
  uint32_t passed = 0;
  uint32_t failed = 0;
  uint32_t escalated = 0;
  uint32_t inputAudioTracks = 0;
  uint64_t inputBytes = 0;
  uint64_t outputBytes = 0;
  double outputRatio = 0.0;
  double inputDurationSeconds = 0.0;
  double outputDurationSeconds = 0.0;
  double wallSeconds = 0.0;
  std::map<std::string, uint32_t> actions;
  std::map<std::string, uint32_t> outputResolutions;
  std::map<std::string, uint32_t> outputVideoProfiles;
  std::map<std::string, uint32_t> checks;
  std::string packDigestSha256;
  std::string packDigestRecipe;
};

struct PreparedManifest {
  std::string schema;
  std::string task;
  std::string generatedUtc;
  std::string generator;
  std::string policy;
  PreparedSourceManifestRef sourceManifest;
  PreparedManifestOutput output;
  PreparedManifestSummary summary;
  std::vector<PreparedMovieInfo> videos;
};

struct PreparedManifestValidationOptions {
  // 85 for the committed e10 pack; 0 disables the exact-count check (used for
  // compact synthetic manifests in tests).
  size_t expectedVideoCount = 85;
  bool computePackDigest = true;
  bool requireAllVerified = true;
};

struct ManifestValidationReport {
  bool ok = false;
  // Total error count; errors[] is truncated to kMaxReportedErrors entries.
  size_t totalErrors = 0;
  std::vector<std::string> errors;
  std::vector<std::string> warnings;
  size_t videosChecked = 0;
  size_t copyCount = 0;
  size_t remuxFaststartCount = 0;
  size_t transcodeCount = 0;
  size_t audioTrackCount = 0;
  std::map<std::string, size_t> categoryCounts;
  std::map<std::string, size_t> resolutionCounts;
  std::map<std::string, size_t> actionCounts;
  uint64_t totalInputBytes = 0;
  uint64_t totalOutputBytes = 0;
  double totalInputDurationSeconds = 0.0;
  double totalOutputDurationSeconds = 0.0;
  std::string computedPackDigest;
  std::string declaredPackDigest;
  bool packDigestChecked = false;
  bool packDigestMatched = false;
  std::string manifestSha256;
  size_t manifestBytes = 0;

  static constexpr size_t kMaxReportedErrors = 100;
};

// Computes the e10 pack digest:
//   SHA-256 over ASCII lines
//   "index\taction\tinput_sha256\toutput_sha256\toutput_bytes\n"
// for the videos in manifest order.
bool computePreparedPackDigest(const PreparedManifest& manifest,
                               std::string* outHex,
                               std::string* error = nullptr);

// Validates schema, index contiguity, lookup-key uniqueness, metadata
// consistency, verification flags, summary totals and the pack digest.
bool validatePreparedMovieManifest(
    const PreparedManifest& manifest,
    const PreparedManifestValidationOptions& options,
    ManifestValidationReport* report,
    std::string* error = nullptr);

// Parses a manifest JSON document with dg::text::parse_json (strict JSON:
// duplicate keys, trailing commas and comments are rejected) and validates it.
// `*out` is best-effort filled even when validation fails; the function
// returns true only when parsing and validation both succeed.
bool parsePreparedMovieManifest(
    const std::string& jsonText, const std::string& sourceName,
    PreparedManifest* out, ManifestValidationReport* report,
    const PreparedManifestValidationOptions& options = {},
    std::string* error = nullptr);

// Loads a manifest file from disk, records manifest bytes/SHA-256 in `report`
// and validates it.
bool loadPreparedMovieManifest(
    const std::string& manifestPath, PreparedManifest* out,
    ManifestValidationReport* report,
    const PreparedManifestValidationOptions& options = {},
    std::string* error = nullptr);

std::string formatManifestValidationReport(
    const ManifestValidationReport& report);

// ---------------------------------------------------------------------------
// Movie catalog: lookup by index, filename, logical ID, paths and category
// ---------------------------------------------------------------------------
class MovieCatalog {
 public:
  MovieCatalog() = default;

  // Builds lookup tables. Fails on empty manifests, duplicate indices or
  // duplicate lookup keys. On success `*out` replaces the catalog.
  static bool build(PreparedManifest manifest, MovieCatalog* out,
                    std::string* error = nullptr);

  bool empty() const noexcept { return manifest_.videos.empty(); }
  size_t size() const noexcept { return manifest_.videos.size(); }
  const PreparedManifest& manifest() const noexcept { return manifest_; }
  const std::vector<PreparedMovieInfo>& movies() const noexcept {
    return manifest_.videos;
  }

  const PreparedMovieInfo* byIndex(uint32_t index) const noexcept;
  const PreparedMovieInfo* byFilename(std::string_view filename) const;
  const PreparedMovieInfo* byLogicalId(std::string_view logicalId) const;
  const PreparedMovieInfo* byApp0Path(std::string_view app0Path) const;
  const PreparedMovieInfo* byOutputRelpath(std::string_view relpath) const;
  const PreparedMovieInfo* bySourceRelpath(std::string_view relpath) const;

  // Auto-detects the lookup key form:
  //   "0".."84"                       -> index
  //   "/Game/..."                     -> logical ID (also accepts .uasset,
  //                                      .mp4 and UE Name.Name object forms)
  //   "/app0/..."                     -> app0 package path
  //   "movies/movie_XX.mp4"           -> output relpath
  //   "PUKEY_.../Content/..."         -> source pak relpath
  //   "T_EVENT_010_090.mp4" or path   -> original filename / basename fallback
  // Filename and category matching is case-insensitive with exact match first.
  const PreparedMovieInfo* find(std::string_view key) const;

  // Category queries in manifest index order (case-insensitive).
  std::vector<const PreparedMovieInfo*> byCategory(
      std::string_view category) const;
  std::vector<std::string> categories() const;
  std::map<std::string, size_t> categoryCounts() const;

 private:
  PreparedManifest manifest_;
  std::map<uint32_t, size_t> byIndex_;
  std::map<std::string, size_t> byFilename_;
  std::map<std::string, size_t> byFilenameLower_;
  std::map<std::string, size_t> byLogicalId_;
  std::map<std::string, size_t> byLogicalIdLower_;
  std::map<std::string, size_t> byApp0Path_;
  std::map<std::string, size_t> byOutputRelpath_;
  std::map<std::string, size_t> bySourceRelpath_;
  std::map<std::string, size_t> bySourceRelpathLower_;
  std::map<std::string, std::vector<size_t>> byCategoryLower_;
  std::map<std::string, std::string> categoryDisplay_;
  std::vector<std::string> categoryOrder_;
};

// ---------------------------------------------------------------------------
// Prepared payload path resolution
// ---------------------------------------------------------------------------
struct VideoPathConfig {
  // Host/target directory corresponding to the /app0 mount. On a host this is
  // e.g. "C:/dgps4-cache/analysis/video_prepared"; on PS4 it is "/app0".
  // Leave empty to disable payload resolution.
  std::string app0Root;
  // Mount prefix of app0Root inside the package. Manifest app0 paths must be
  // "<app0Mount>/<output_relpath>".
  std::string app0Mount = "/app0";
};

struct ResolvedMoviePath {
  bool ok = false;
  std::string app0Path;        // e.g. /app0/movies/movie_00.mp4
  std::string relativePath;    // e.g. movies/movie_00.mp4
  std::string filesystemPath;  // e.g. C:/.../video_prepared/movies/movie_00.mp4
  bool exists = false;         // std::filesystem::is_regular_file(filesystemPath)
  std::string error;
};

// Resolves a catalog entry to its host/target filesystem path. Rejects an
// unconfigured/empty root, path traversal/absolute relpaths, and mismatches
// between app0Path and app0Mount/outputRelpath.
ResolvedMoviePath resolvePreparedMoviePath(const PreparedMovieInfo& movie,
                                           const VideoPathConfig& config);

// ---------------------------------------------------------------------------
// VideoService
// ---------------------------------------------------------------------------
enum class VideoServiceState {
  Idle = 0,     // no movie loaded (initial state / after stop)
  Ready = 1,    // preloaded: source open, frame 0 uploaded, opacity 0, paused t=0
  Playing = 2,  // playing at opacity 1
  FadingIn = 3, // playing, opacity ramps 0 -> 1 linearly over fadeDuration
  Paused = 4,   // paused, frame visible at opacity 1
  FadingOut = 5, // opacity ramps fadeFrom -> 0 linearly; playback continues as-is
  Ended = 6,    // reached end; last frame held at opacity 1
  Error = 7,    // last preload/operation failed; no active player
};

const char* videoServiceStateName(VideoServiceState state) noexcept;

enum class VideoBackendKind {
  Auto = 0,       // host build: HostSource; PS4 build: Ps4Decode
  HostSource = 1, // openHostSource (DGFV file detected by magic, or directory)
  HostDgfv = 2,   // openDgfvFileSource
  HostDirectory = 3, // openHostDirectorySource (config.hostHints used when no manifest)
  Ps4Decode = 4,  // createPs4VideoDecodeSource(hook, ps4Decoder)
  Custom = 5,     // config.sourceFactory
};

const char* videoBackendKindName(VideoBackendKind kind) noexcept;

enum class AudioSyncMode {
  None = 0,            // wall clock only; VideoPlayer gets nullptr AudioClock
  AudioMaster = 1,     // r09 AudioMasterClock + VideoAudioClockBridge
  HostAudioClock = 2,  // d11 HostAudioClock advanced by caller
  Ps4AudioOutClock = 3, // s05 Ps4AudioOutClock anchored/played by service
  External = 4,        // config.externalAudioClock (caller owned)
};

const char* audioSyncModeName(AudioSyncMode mode) noexcept;

struct VideoServiceStats {
  uint64_t preloads = 0;
  uint64_t preloadFailures = 0;
  uint64_t playCalls = 0;
  uint64_t pauseCalls = 0;
  uint64_t stopCalls = 0;
  uint64_t fadeInStarts = 0;
  uint64_t fadeInCompletes = 0;
  uint64_t fadeOutStarts = 0;
  uint64_t fadeOutCompletes = 0;
  uint64_t stoppedAfterFadeOuts = 0;
  uint64_t updates = 0;              // public update() calls
  uint64_t activeUpdates = 0;        // update() calls with a loaded video
  uint64_t framesPresented = 0;      // includes the preload frame-0 upload
  uint64_t framesDropped = 0;
  uint64_t loops = 0;
  uint64_t ends = 0;
  uint64_t seeks = 0;
  uint64_t uploadFailures = 0;
  uint64_t audioMasterUpdates = 0;   // AudioMaster mode clock.update() calls
  uint64_t audioDrivenUpdates = 0;   // player reported ClockSource::Audio
  uint64_t wallDrivenUpdates = 0;    // player reported ClockSource::Wall
  uint64_t audioFallbackUpdates = 0; // player reported ClockSource::None while playing
  uint32_t lastFrameIndex = dg::video::VideoPlayer::kInvalidFrame;
};

struct VideoServiceUpdateResult {
  bool active = false;  // a movie was loaded during this update
  dg::video::UpdateResult player{};
  bool framePresented = false;
  bool stateChanged = false;
  VideoServiceState previousState = VideoServiceState::Idle;
  VideoServiceState state = VideoServiceState::Idle;
  double opacity = 0.0;
  double positionSeconds = 0.0;
  double durationSeconds = 0.0;
  bool fadeInCompleted = false;
  bool fadeOutCompleted = false;
  bool stoppedAfterFadeOut = false;
  bool ended = false;  // reached end this update (transition into Ended/Idle)
  uint32_t frameIndex = dg::video::VideoPlayer::kInvalidFrame;
  // Service-owned RendererVideoUploader texture snapshot; kInvalidTexture when
  // an injected uploader is used.
  dg::render::TextureId textureId = dg::render::kInvalidTexture;
};

struct VideoServiceConfig {
  VideoPathConfig paths;
  VideoBackendKind backend = VideoBackendKind::Auto;

  // PS4 decode backend configuration.
  dg::video::Ps4DecoderConfig ps4Decoder;
  // Optional hook factory override (tests / custom decoder selection); empty
  // uses createPs4VideoDecodeHook().
  std::function<std::unique_ptr<dg::video::Ps4VideoDecodeHook>()>
      ps4HookFactory;
  // Host directory-frame hints (only used when no sequence.dgseq exists).
  dg::video::DirectoryFrameHints hostHints;
  // Custom backend factory when backend == Custom (or set): receives the
  // catalog movie and resolved path; returns a null unique_ptr + *error on
  // failure.
  std::function<std::unique_ptr<dg::video::VideoSource>(
      const PreparedMovieInfo& movie, const ResolvedMoviePath& resolved,
      std::string* error)>
      sourceFactory;

  // Frame sink: an injected uploader wins; otherwise the service owns a
  // RendererVideoUploader on `renderer` (which must outlive the service).
  // Preload fails if neither is configured.
  dg::render::Renderer* renderer = nullptr;
  dg::video::VideoFrameUploader* uploader = nullptr;

  // Audio clock synchronization hooks.
  AudioSyncMode audioSync = AudioSyncMode::AudioMaster;
  dg::avsync::AudioMasterClockConfig audioMasterConfig{};
  // Optional platform timer for AudioMaster mode (tests pass a
  // ManualPlatformTimer and advance it by dt before update(dt)); null uses the
  // clock-owned SystemPlatformTimer.
  dg::avsync::PlatformTimer* audioMasterTimer = nullptr;
  dg::video::Ps4AudioOutClockConfig ps4AudioConfig{};
  // Caller-owned clock for AudioSyncMode::External.
  dg::video::AudioClock* externalAudioClock = nullptr;
  // fix05 agent-43: decode the prepared movie's AAC-LC track through
  // MovieAudioPlayback (Mp4MovieAudioPcmSource + MovieAudioGrainFeeder) and
  // drive it from the VideoService lifecycle. Requires
  // AudioSyncMode::Ps4AudioOutClock (the feeder submits grains to the
  // service's Ps4AudioOutClock). Default false keeps existing behaviour and
  // tests unchanged; the PS4 runtime enables it and renders the decoded PCM
  // from its audio callback via movieAudio().renderFloat().
  bool movieAudioEnabled = false;
  // When true (default), update(dt) calls audioMasterClock().update() before
  // player.update() in AudioSyncMode::AudioMaster. Disable if another owner
  // (e.g. r09 PresentationScheduler) already calls clock.update().
  bool advanceAudioMasterInUpdate = true;

  dg::video::PlaybackOptions defaultPlayback{};
  // Fade-in used by play() when fadeInSeconds == -1.
  double defaultFadeInSeconds = 0.0;

  // fix05 agent-1: fail-closed verification of the resolved payload against
  // the manifest output record before it is opened (byte size, SHA-256, real
  // ISO-BMFF parse: dimensions, frame count, fps, duration, H.264 profile/level,
  // sync samples, audio presence/format/duration). Default false keeps
  // synthetic DGFV host fixtures unchanged; the PS4 runtime enables it.
  // Appended at the end of the struct so existing aggregate/positional
  // initialisation remains source-compatible.
  bool verifyPayload = false;
  bool verifyPayloadSha256 = true;
  // Reject non-ISO-BMFF payloads (synthetic DGFV) instead of accepting them
  // after the byte-level checks. The PS4 runtime ships MP4 manifests only.
  bool verifyPayloadRequireIsoBmff = false;
  double verifyPayloadFpsTolerance = 0.01;
  double verifyPayloadDurationToleranceSeconds = 0.01;
};

class VideoService {
 public:
  explicit VideoService(VideoServiceConfig config = {});
  ~VideoService();

  VideoService(const VideoService&) = delete;
  VideoService& operator=(const VideoService&) = delete;

  // --- Catalog / manifest ---------------------------------------------------
  // Validates + loads the manifest and replaces the catalog on success.
  bool loadManifest(const std::string& manifestPath,
                    ManifestValidationReport* report = nullptr,
                    std::string* error = nullptr);
  void setCatalog(MovieCatalog catalog);
  const MovieCatalog& catalog() const noexcept { return catalog_; }
  bool hasCatalog() const noexcept { return !catalog_.empty(); }

  const VideoServiceConfig& config() const noexcept { return config_; }
  void setPathConfig(VideoPathConfig paths);

  // --- Lifecycle ------------------------------------------------------------
  // Opens the resolved movie on the d11 VideoPlayer (paused at t=0), uploads
  // frame 0 to the uploader and enters Ready with opacity 0. Any previously
  // loaded movie is closed first (releasing its texture). On failure the
  // service enters Error (or stays/re-enters Error) with lastError() set.
  bool preload(std::string_view movieKey,
               const dg::video::PlaybackOptions& options,
               std::string* error = nullptr);
  bool preload(std::string_view movieKey, std::string* error = nullptr);

  // Starts/resumes playback. fadeInSeconds < 0 uses config.defaultFadeInSeconds;
  // 0 starts Playing immediately at opacity 1; > 0 enters FadingIn from
  // opacity 0. From Ended, restarts at t=0 with a fresh loop allowance. From
  // FadingOut, cancels the fade-out (and starts the player if it was paused).
  // Returns false when Idle/Error or when fadeInSeconds is invalid (NaN/<-1).
  bool play(double fadeInSeconds = -1.0);
  // Pauses playback, pauses the audio clock hook, cancels any active fade and
  // shows the current frame at opacity 1. No-op (true) when already Paused;
  // false when Idle/Error/Ready/Ended.
  bool pause();
  // Immediately closes the player (onVideoClosed releases the texture), stops
  // the audio clock hook and returns to Idle/opacity 0. False when already
  // Idle/Error.
  bool stop();
  // Fades the current opacity to 0 linearly over `seconds`. Playback (and the
  // audio clock) continues while fading if it was playing; a paused/Ready
  // video stays paused. On completion: if stopAfter, stops the video (texture
  // released, state Idle); otherwise keeps the video at opacity 0 (state
  // Playing/Paused/Ended according to the player). Valid from Ready, Playing,
  // FadingIn, Paused and FadingOut (retargets); false from Idle/Error/Ended.
  bool fadeOut(double seconds, bool stopAfter = true);

  // Seeks the d11 player (clamped to [0, duration]) and forwards onSeek to the
  // active audio clock. The target frame is uploaded on the next update()
  // (even while paused, per d11). Seeking from Ended returns to Paused.
  bool seek(double seconds);
  bool setLooping(bool enabled);
  bool setLoopCount(int loopCount);
  bool setPlaybackRate(double rate);
  // Enables/disables audio-master availability at runtime (falls back to the
  // player's wall clock while unavailable). Re-anchors Ps4AudioOutClock when
  // re-enabled on a movie with audio.
  bool setAudioAvailable(bool available);

  // Advances the service by deltaSeconds (non-finite treated as 0, negative
  // clamped to 0). Order per call:
  //   1. AudioMaster mode: audioMasterClock().update() (if enabled).
  //   2. d11 player.update(dt) with dt for playing states and 0 otherwise
  //      (paused updates still upload seek-pending frames).
  //   3. Fade envelope update (linear opacity; completion transitions).
  //   4. End-of-stream detection -> Ended (+ audio clock paused).
  VideoServiceUpdateResult update(double deltaSeconds);

  // --- State / accessors ----------------------------------------------------
  VideoServiceState state() const noexcept { return state_; }
  bool isActive() const noexcept;
  bool isPlaying() const noexcept;
  bool isFading() const noexcept;
  bool isPreloaded() const noexcept { return state_ == VideoServiceState::Ready; }
  double opacity() const noexcept { return opacity_; }
  double positionSeconds() const noexcept;
  double durationSeconds() const noexcept;
  uint32_t currentFrameIndex() const noexcept;
  bool hasAudioTrack() const noexcept { return currentHasAudio_; }
  const dg::video::VideoInfo& videoInfo() const noexcept;
  const dg::video::PlaybackStats& playbackStats() const noexcept;
  const dg::video::PlaybackOptions& playbackOptions() const noexcept;
  const PreparedMovieInfo* currentMovie() const noexcept {
    return currentMovie_;
  }
  // Last movie successfully preloaded by this service. Unlike currentMovie()
  // this stays valid after stop()/end so device markers and diagnostics can
  // report the real movie dimensions/counts of a playback that already ended
  // (for example the synchronous boot logo). Points into the service-owned
  // catalog; reset when the catalog is replaced.
  const PreparedMovieInfo* lastMovie() const noexcept { return lastMovie_; }
  const ResolvedMoviePath& currentPath() const noexcept { return currentPath_; }
  const std::string& currentKey() const noexcept { return currentKey_; }
  const std::string& currentUri() const noexcept;
  const dg::video::VideoPlayer& player() const noexcept { return player_; }
  dg::video::VideoPlayer& player() noexcept { return player_; }

  // Service-owned renderer texture; kInvalidTexture when no uploader texture
  // exists or an injected uploader is used.
  dg::render::TextureId textureId() const noexcept;
  dg::avsync::RendererVideoUploader* rendererUploader() noexcept {
    return ownedUploader_.get();
  }
  dg::video::VideoFrameUploader* activeUploader() noexcept {
    return activeUploader_;
  }
  dg::video::AudioClock* activeAudioClock() noexcept {
    return activeClock_;
  }
  dg::avsync::AudioMasterClock& audioMasterClock() noexcept {
    return *audioMasterClock_;
  }
  const dg::avsync::AudioMasterClock& audioMasterClock() const noexcept {
    return *audioMasterClock_;
  }
  dg::avsync::VideoAudioClockBridge& audioBridge() noexcept {
    return audioBridge_;
  }
  dg::video::HostAudioClock& hostAudioClock() noexcept {
    return hostAudioClock_;
  }
  dg::video::Ps4AudioOutClock& ps4AudioClock() noexcept {
    return ps4AudioClock_;
  }
  // Production movie audio playback chain (fix05 agent-43). Prepared during
  // preload when config().movieAudioEnabled is true and the movie has audio;
  // the audio callback renders it through renderFloat() using the service's
  // Ps4AudioOutClock. When disabled/no source is attached renderFloat()
  // produces silence.
  MovieAudioPlayback& movieAudio() noexcept { return movieAudio_; }
  const MovieAudioPlayback& movieAudio() const noexcept { return movieAudio_; }

  const VideoServiceStats& stats() const noexcept { return stats_; }
  const std::string& lastError() const noexcept { return lastError_; }

  // Deterministic text report (state, movie identity, timing, audio clock,
  // texture and counters) used by tests and the committed timing report.
  std::string makeReport() const;

 private:
  std::unique_ptr<dg::video::VideoSource> createSource(
      const PreparedMovieInfo& movie, const ResolvedMoviePath& resolved,
      std::string* error);
  bool preloadImpl(std::string_view movieKey,
                   const dg::video::PlaybackOptions& options,
                   std::string* error);
  void configureAudioForPreload(bool hasAudio,
                                const dg::video::PlaybackOptions& options);
  void startAudioClock();
  void pauseAudioClock();
  void closePlayerAndAudio();
  void enterError(const std::string& message, std::string* error);
  bool stopInternal(bool explicitCall);
  void finishFadeIn();
  bool finishFadeOut(bool& stopped);

  VideoServiceConfig config_;
  MovieCatalog catalog_;
  std::unique_ptr<dg::avsync::RendererVideoUploader> ownedUploader_;
  dg::video::VideoFrameUploader* activeUploader_ = nullptr;

  std::unique_ptr<dg::avsync::AudioMasterClock> audioMasterClock_;
  dg::avsync::VideoAudioClockBridge audioBridge_;
  dg::video::HostAudioClock hostAudioClock_;
  dg::video::Ps4AudioOutClock ps4AudioClock_;
  std::string ps4AudioConfigError_;
  dg::video::AudioClock* activeClock_ = nullptr;

  dg::video::VideoPlayer player_;
  MovieAudioPlayback movieAudio_;
  VideoServiceState state_ = VideoServiceState::Idle;
  double opacity_ = 0.0;
  double fadeFromOpacity_ = 0.0;
  double fadeElapsedSeconds_ = 0.0;
  double fadeDurationSeconds_ = 0.0;
  bool fadeStopAfter_ = true;
  bool currentHasAudio_ = false;
  bool audioAvailable_ = true;
  bool endReported_ = false;

  const PreparedMovieInfo* currentMovie_ = nullptr;
  const PreparedMovieInfo* lastMovie_ = nullptr;
  ResolvedMoviePath currentPath_;
  std::string currentKey_;
  std::string lastError_;
  VideoServiceStats stats_;
};

}  // namespace dg::runtime
