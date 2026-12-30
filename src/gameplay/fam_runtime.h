// Drunken Goddess Reflux PS4 port - Fam character animation and trick
// sequence runtime (task g04; Fam skill/cut-in rules recovered in p08 and
// integrated in p16 via gameplay/fam_skill_runtime.h).
//
// Evidence base: analysis/gameplay/fam_animations.json (task b11) distilled
// into the compact runtime manifest analysis/gameplay/fam_runtime_manifest.json
// by tools/gameplay/build_fam_runtime_manifest.py. The runtime itself never
// reads original game assets; media frames come from d11 VideoSource
// instances supplied by a FamMediaSourceResolver and flipbook pixels come
// from caller-supplied decoded textures (identified by texture name here).
//
// Layers:
//   1. Data model + manifest loader (FamManifest) on top of dg::text::parse_json.
//   2. FamFlipbookTimeline: deterministic ordered-RLE frame timeline for the
//      30 extracted PaperFlipbooks (24 fps serialized, 15 fps fallback).
//   3. FamCharacterRuntime: plays one Fam animation DataAsset at a time.
//      Media-backed DAs are driven through d11 dg::video::VideoPlayer using
//      any dg::video::VideoFrameUploader (dg::avsync::RendererVideoUploader
//      implements d04 renderer texture upload). Flipbook-backed DAs are
//      driven by front/back FamFlipbookTimelines.
//   4. FamSequencePlayer: fixed-step ordered timeline/sequence player with
//      Wait, PlayAnimation, PlayFlipbook, PlayCutIn, PlaySound and
//      FullscreenMovie steps, looping, interruption, queued events and state
//      callbacks.
//   5. Trick cut-in flow reconstruction from CS_Battle_FamRule_CutIn:
//      build_trick_cutin_sequence() turns a FamTrickCutInRequest into a
//      FamSequence following the serialized manifest parameters.
//
// Determinism: all timing is driven by explicit tick(dt) calls from a fixed
// step loop (1/60 s in tests); no wall clock, threads or platform APIs are
// used. Discrete transitions happen on tick boundaries without sub-tick
// carry-over; completion comparisons use kFamTimeEpsilon.
//
// Documented unknowns / assumptions (also listed in manifest "gaps"):
//   * Blueprint bytecode is not decoded. Animation playback semantics
//     (replay/interrupt/loop priority) are a deterministic reconstruction.
//   * Loop=UseMediaPlayerSetting DAs (23 of 62 media DAs): MP_MainGame_Fam_00/01
//     serialize no Loop property, so the manifest default is loop=false with
//     loop_source=media_player_setting_unresolved and can be overridden per
//     play request (FamPlayRequest::loop_override).
//   * The entry If condition BCS_ChobiCondition_FamTrickCutIn serializes no
//     properties; p08 recovered its native defaults (Op=Equal, Value=None ->
//     computed category == 0) and the active-skill category combiner
//     (0x144dce340). Set FamTrickCutInRequest::use_recovered_conditions and
//     computed_cutin_category to evaluate
//     fam_trick_cutin_evaluate(computed_cutin_category, op, rhs), routing
//     category 0 to PlayFullscreenMovie T_FAM_RULE_CUTIN and categories 1..9
//     to the sound switch + PlayFamTrickCutIn flipbook. Legacy requests can
//     still set cutin_movie_branch explicitly.
//   * The trailing root If on BCS_ChobiCondition_FamTableLevel serializes
//     Value=4 without Op; p08 confirmed the evaluator
//     (fam_table_level_evaluate, 0x144d91720) and default table_level == 4.
//     Recovered-condition requests evaluate the configured op/rhs unless
//     FamTrickCutInRequest::trailing_level_predicate overrides it.
//   * The trailing idle animation DA_FamAnim_Idle_C_06_Loop is played on the
//     attached FamCharacterRuntime (wait=false). The trick sequence itself
//     never renders; it only requests sounds, movies, cut-in frames and the
//     idle animation.
//   * Sound cues and the fullscreen cut-in movie are emitted as requests
//     (SoundRequested / FullscreenMovieRequested); audio payloads and
//     fullscreen movie layer playback are outside this module (the movie is
//     available as a normal media source through d11 via play_media_source()).
#pragma once

#include <cstddef>
#include <cstdint>
#include <functional>
#include <map>
#include <memory>
#include <optional>
#include <stdexcept>
#include <string>
#include <string_view>
#include <vector>

#include "gameplay/fam_skill_runtime.h"
#include "video/video_source.h"
#include "video/video_uploader.h"

namespace dg::video {
class VideoPlayer;
}

namespace dg::gameplay::fam {

inline constexpr const char* kFamManifestSchema = "dgps4.fam-runtime.v1";
inline constexpr std::uint32_t kNoFrame = 0xFFFFFFFFu;
inline constexpr std::size_t kNoStep = static_cast<std::size_t>(-1);
// Tolerance used when comparing accumulated fixed-step time against exact
// frame/clip durations (e.g. 105 ticks of 1/60 s == 1.75 s == 42 frames @24).
inline constexpr double kFamTimeEpsilon = 1e-9;

// ---------------------------------------------------------------------------
// Manifest data model
// ---------------------------------------------------------------------------

class FamManifestError : public std::runtime_error {
 public:
  using std::runtime_error::runtime_error;
};

enum class Backend : std::uint8_t {
  Media = 0,     // played through d11 VideoPlayer
  Flipbook = 1,  // played from front/back PaperFlipbook timelines
};

enum class LoopSource : std::uint8_t {
  Unknown = 0,
  MediaDaEnabled,             // media DataAsset Loop=Enabled
  MediaDaDisabled,            // media DataAsset Loop=Disabled
  MediaPlayerSettingUnresolved,  // media DataAsset Loop=UseMediaPlayerSetting
  FlipbookLooping,            // PaperFlipbook bLooping
};

enum class ModifierKind : std::uint8_t {
  Offset = 0,
  Timeline,
  DisplayTransform,
  RunEventScript,
  DrinkStrong,
  Unknown,
};

struct FamModifier {
  ModifierKind kind = ModifierKind::Unknown;
  std::string class_name;
  // BP_FamAnim_Offset_C / BCS_FamAnimationObject_DisplayTransform
  double offset_x = 0.0;
  double offset_y = 0.0;
  double offset_z = 0.0;
  // BP_FamAnim_Timeline_C
  std::string curve_vector;
  bool timeline_loop = false;
  bool keep_alive = false;
  // BCS_FamAnimationObject_DisplayTransform
  double start_time = 0.0;
  double blend_in_time = 0.0;
  double scale_multiplier = 1.0;
  bool bring_to_front = false;
  // BP_FamAnim_RunEventScript_C
  std::string event_script;
};

struct FamFlipbookRun {
  std::string sprite;
  std::string texture;
  std::uint32_t frames = 0;
};

struct FamFlipbook {
  std::string name;
  std::string area;  // "character", "trick", "event_010"
  double fps = 24.0;
  bool fps_serialized = false;
  bool fps_default_used = false;
  std::uint32_t num_frames = 0;
  double duration_seconds = 0.0;  // manifest value (rounded); timeline computes frame_count/fps
  std::uint32_t unique_sprite_count = 0;
  std::vector<FamFlipbookRun> runs;
  std::uint32_t run_frame_count() const;
  const FamFlipbookRun* run_for_frame(std::uint32_t frame) const;
};

struct FamMediaSource {
  std::string name;
  std::string file_path;
  std::string mp4_filename;
  std::uint32_t width = 0;
  std::uint32_t height = 0;
  double fps = 0.0;
  std::string fps_fraction;
  std::uint32_t frame_count = 0;
  double duration_seconds = 0.0;
  std::string profile_level;
  std::string pixel_format;
  std::uint64_t bytes = 0;
  std::string sha256;
  bool has_audio = false;
  std::uint32_t audio_streams = 0;
  bool faststart = false;
  std::string ps4_action;
  bool filename_mismatch = false;
};

struct FamAnimationFlipbookRef {
  std::string front;
  std::string back;
  bool loop = false;
  bool keep_loaded = false;
  std::uint32_t front_frames = 0;
  std::uint32_t back_frames = 0;
  double front_duration_seconds = 0.0;
  double back_duration_seconds = 0.0;
};

struct FamAnimation {
  std::string name;
  std::string package_path;
  std::string phase;
  std::string phase_key;
  std::string variant;
  std::string character_type;
  std::string suffix;
  std::uint32_t sequence_index = 0;
  Backend backend = Backend::Media;
  std::string media_source;  // Backend::Media
  bool has_flipbook = false;
  FamAnimationFlipbookRef flipbook;  // Backend::Flipbook
  bool loop = false;                 // effective default loop policy (see loop_source)
  LoopSource loop_source = LoopSource::Unknown;
  std::string loop_raw;  // "Enabled"/"Disabled"/"UseMediaPlayerSetting"/"true"/"false"
  bool reopen_on_replay = false;
  bool has_reopen_on_replay = false;
  double duration_seconds = 0.0;  // manifest clip duration
  bool has_script = false;
  std::string script_name;
  std::string script_package_path;
  bool referenced_by_script_path = false;
  std::vector<FamModifier> modifiers;

  bool has_modifier(ModifierKind kind) const;
  const FamModifier* find_modifier(ModifierKind kind) const;
};

struct FamVec3 {
  double x = 0.0;
  double y = 0.0;
  double z = 0.0;
};

struct FamEuler {
  double pitch = 0.0;
  double yaw = 0.0;
  double roll = 0.0;
};

struct FamCharacterRig {
  std::string rig_asset;  // BP_BT0000
  std::vector<std::string> character_types;  // A, B, C
  FamVec3 root_relative_location;
  FamVec3 root_relative_scale;
  double flipbook_front_rotation_yaw = 0.0;
  double flipbook_back_rotation_yaw = 0.0;
  FamVec3 movie_plane_relative_location;
  FamEuler movie_plane_relative_rotation;
  FamVec3 movie_plane_relative_scale;
  std::string lip_sync_mouth_table;  // DA_FamMouthTable
  std::uint32_t mouth_clip_count = 0;
  std::vector<std::string> mouth_clip_names;
  int alcohol_max = 0;
  int level_up_threshold = 0;
  int level_up_threshold_offset_max = 0;
  std::vector<std::string> media_players;
};

struct FamTrickCutInEntry {
  std::string enum_key;      // Bottle, Rule, Card, BottleBottle, ...
  std::string enum_key_raw;  // EBCS_FamTrickCutIn::Rule
  std::string flipbook;      // PF_FAM_TRICK_TYPE-*
  std::string flipbook_path;
  bool is_double = false;
  std::uint32_t num_frames = 0;
  double fps = 24.0;
  double duration_seconds = 0.0;
  std::uint32_t unique_sprite_count = 0;
  bool resolves = true;
};

struct FamSkillEffect {
  std::string ability_class;
  double magnitude = 0.0;
  bool resolves = true;
};

struct FamSkillItem {
  int id = 0;
  std::string name;
  std::string cutin_category;  // Bottle/Rule/Card/None
  std::string cutin_category_raw;
  std::vector<FamSkillEffect> effects;

  // Recovered Fam skill data (p08; see gameplay/fam_skill_runtime.h). These
  // fields are optional in the manifest; when absent parse_fam_manifest falls
  // back to the recovered cooked-data catalog for the matching id.
  int cutin_category_value = 0;  // 0 None, 1 Bottle, 2 Rule, 3 Card
  bool enabled = true;           // bIsEnabled +0x30 (false for ids 5/10/16)
  int required_unlocked_special_drink_count = 0;
  std::vector<int> required_unlocked_drink_ids;
  int required_fam_alcohol_percent = 0;
  std::string item_name_key;
};

// Recovered eligibility inputs for a manifest skill item.
FamSkillEligibility skill_item_eligibility(const FamSkillItem& item);
// Runs the recovered eligibility check (0x144dcda50 outer / 0x144dce0f0
// inner). The caller is responsible for the separate bIsEnabled selector gate.
bool skill_item_eligible(const FamSkillItem& item,
                         const std::vector<FamUnlockedDrink>& unlocked_drinks,
                         int fam_alcohol, int fam_alcohol_max,
                         bool ignore_alcohol_condition = false);

struct FamTrickFlow {
  std::string flow_script;      // CS_Battle_FamRule_CutIn
  std::string cutin_da;         // DA_FamTrickCutIn
  double entry_wait_seconds = 0.33;
  std::string fullscreen_movie;  // T_FAM_RULE_CUTIN
  bool fullscreen_chroma_key = true;
  bool fullscreen_wait = false;
  std::map<std::string, std::string> single_sounds;  // Bottle/Rule/Card -> cue
  int combo_threshold = 4;
  std::string combo_threshold_op;
  std::string combo_then_sound;
  std::string combo_else_sound;
  int trailing_level_value = 4;
  bool trailing_op_present = false;
  std::string trailing_animation;  // DA_FamAnim_Idle_C_06_Loop
  std::vector<FamTrickCutInEntry> cutins;
  std::vector<FamSkillItem> skill_items;
  std::string deck_name;
  int deck_slot_count = 0;
  int deck_populated_slot_count = 0;

  const FamTrickCutInEntry* find_cutin(std::string_view key) const;
  const FamSkillItem* find_skill_item(int id) const;
  // Mirrors the serialized switch: Bottle/Rule/Card -> single cue; every
  // other cut-in key (doubles / default) -> Combo2 when table_level >=
  // combo_threshold, else Combo1.
  std::string select_sound(std::string_view cutin_key, int table_level) const;
  std::string select_cutin_flipbook(std::string_view cutin_key) const;
  // Recovered active-skill CutInCategory combiner (0x144dce340). Ids <= 0 are
  // empty slots; each non-empty id resolves to its numeric CutInCategory
  // (manifest cutin_category_value, or the recovered catalog category when the
  // manifest omits the id). Returns the combined value 0..9.
  int combined_cutin_category(const std::vector<int>& active_skill_item_ids) const;
  // Combined category 0..9 -> manifest FamTrickCutIn enum key (Bottle,
  // BottleRule, ...); returns "" when the category is 0 (movie branch).
  std::string combined_cutin_key(
      const std::vector<int>& active_skill_item_ids) const;
};

// True when the skill item's CutInCategory is Bottle/Rule/Card (items with
// CutInCategory None -- ids 5, 10, 18 -- do not trigger a trick cut-in).
bool skill_item_triggers_cutin(const FamSkillItem& item);

struct FamPhaseTable {
  std::uint32_t row_count = 0;
  std::vector<std::string> results;              // DA_FamAnim_* per row
  std::vector<std::string> result_type_sequence;  // character type A/B/C per row
};

struct FamChooser {
  std::string table;  // CT_MovieSource_Fam_V3
  std::string fallback_animation;
  std::map<std::string, FamPhaseTable> phase_mapping;

  const FamPhaseTable* find_phase(std::string_view phase_key) const;
  // Returned DA name for phase_key + row_index, or fallback_animation when
  // the phase or row is unknown (b17 documents/evaluates chooser row
  // conditions in tools/gameplay/fam_chooser_eval.py; the C++ sequence
  // runtime still takes row selection as an explicit input).
  std::string resolve(std::string_view phase_key, std::uint32_t row_index) const;
};

struct FamManifest {
  std::string schema;
  std::string generator;
  std::string generator_version;
  std::string source_schema;
  std::string source_path;
  std::string source_sha256;
  std::int64_t source_bytes = 0;

  FamCharacterRig characters;
  std::vector<FamAnimation> animations;
  std::vector<FamMediaSource> media_sources;
  std::vector<FamFlipbook> flipbooks;
  FamTrickFlow trick;
  FamChooser chooser;
  std::vector<std::string> gaps;

  // Structural consistency findings collected at load time (dangling media /
  // flipbook references, RLE run sums, chooser results, cut-in flipbooks).
  // Empty for the shipped g04 manifest.
  std::vector<std::string> validation_issues;

  const FamAnimation* find_animation(std::string_view name) const;
  const FamMediaSource* find_media_source(std::string_view name) const;
  const FamFlipbook* find_flipbook(std::string_view name) const;
  std::vector<const FamAnimation*> animations_in_phase(std::string_view phase_key) const;
};

// Loads and validates the compact runtime manifest. Throws FamManifestError
// on I/O failure, JSON syntax errors, schema mismatches or malformed entries.
FamManifest load_fam_manifest_file(const std::string& path);
FamManifest parse_fam_manifest(std::string_view json_text,
                               const std::string& source_name = "<fam_manifest>");

const char* to_string(Backend backend) noexcept;
const char* to_string(LoopSource source) noexcept;
const char* to_string(ModifierKind kind) noexcept;

// ---------------------------------------------------------------------------
// Flipbook timeline
// ---------------------------------------------------------------------------

// Expands the ordered RLE runs of a PaperFlipbook into a frame-indexable
// timeline. frame_at(seconds) = floor(seconds * fps + eps) clamped to
// [0, frame_count - 1]; run_for_frame(frame) maps the frame to its sprite and
// texture name.
class FamFlipbookTimeline {
 public:
  FamFlipbookTimeline() = default;
  explicit FamFlipbookTimeline(const FamFlipbook& flipbook);

  bool valid() const noexcept { return frame_count_ > 0 && fps_ > 0.0; }
  const std::string& flipbook_name() const noexcept { return name_; }
  std::uint32_t frame_count() const noexcept { return frame_count_; }
  double fps() const noexcept { return fps_; }
  double duration_seconds() const noexcept { return duration_; }

  std::uint32_t frame_at(double seconds) const noexcept;
  // Index into runs() for frame, or runs().size() when out of range.
  std::size_t run_index_at(std::uint32_t frame) const noexcept;
  const FamFlipbookRun* run_at(std::uint32_t frame) const noexcept;
  std::string sprite_at(std::uint32_t frame) const;
  std::string texture_at(std::uint32_t frame) const;
  const std::vector<FamFlipbookRun>& runs() const noexcept { return runs_; }

 private:
  std::string name_;
  double fps_ = 24.0;
  std::uint32_t frame_count_ = 0;
  double duration_ = 0.0;
  std::vector<FamFlipbookRun> runs_;
  std::vector<std::uint32_t> run_frame_ends_;  // exclusive cumulative end per run
};

// ---------------------------------------------------------------------------
// Events
// ---------------------------------------------------------------------------

enum class FamEventType : std::uint8_t {
  // FamCharacterRuntime
  AnimationStarted = 0,
  AnimationReplayed,
  AnimationCompleted,
  AnimationInterrupted,
  AnimationStopped,
  AnimationPaused,
  AnimationResumed,
  AnimationLooped,
  FrameChanged,            // flipbook frame (layer = front/back/cutin/flipbook)
  VideoFramePresented,     // d11 frame uploaded to the VideoFrameUploader
  MediaOpened,
  MediaClosed,
  MediaUploadFailed,
  PlaybackFailed,
  // FamSequencePlayer
  SequenceStarted,
  StepStarted,
  StepCompleted,
  SequenceCompleted,
  SequenceLooped,
  SequenceInterrupted,
  SoundRequested,
  FullscreenMovieRequested,
  CutInStarted,
  CutInCompleted,
  CutInInterrupted,
};

const char* to_string(FamEventType type) noexcept;

struct FamEvent {
  FamEventType type = FamEventType::PlaybackFailed;
  // Active animation DA (character events) or sequence name (sequence events).
  std::string animation;
  // Flipbook name, media source, sound cue, movie name or step label.
  std::string asset;
  // FrameChanged layer: "front", "back", "cutin" or "flipbook".
  std::string layer;
  // Texture name (FrameChanged), reason (interrupted/stopped), error text,
  // FullscreenMovie "chroma_key=0/1", or step label for SoundRequested.
  std::string detail;
  std::uint32_t frame_index = kNoFrame;
  // 1-based lap index for AnimationLooped/SequenceLooped; completed lap count
  // (0 for the first lap) for AnimationCompleted/SequenceCompleted.
  std::uint32_t loop_index = 0;
  double time_seconds = 0.0;  // animation timeline or sequence timeline seconds
  std::size_t step_index = kNoStep;  // sequence step index for step events
};

// ---------------------------------------------------------------------------
// Character runtime (single Fam character, flipbook + d11 media playback)
// ---------------------------------------------------------------------------

// Return type matches dg::video::VideoPlayer::open(). Implementations create
// a fresh source for the given manifest media source (host tests can use
// dg::video::openDgfvFileSource / openHostDirectorySource; PS4 builds plug
// their decoder here). Returning nullptr with *error set fails the play
// request without interrupting the currently playing animation.
using FamMediaSourceResolver = std::function<std::unique_ptr<dg::video::VideoSource>(
    const FamMediaSource& media, std::string* error)>;

// Convenience resolver: looks for <directory>/<mp4_filename> (DGFV file) or
// <directory>/<name> (directory frame source) and opens it through
// dg::video::openHostSource with the manifest video geometry as hints.
FamMediaSourceResolver make_host_media_resolver(std::string directory);

enum class FamPlaybackState : std::uint8_t {
  Idle = 0,
  Playing,
  Paused,
  Completed,  // non-looping clip reached its end (media stays open for replay)
  Failed,     // media open or upload failure (see last_error())
};

const char* to_string(FamPlaybackState state) noexcept;

struct FamPlayRequest {
  // Overrides the manifest loop policy (media: loopCount -1 vs 0; flipbook:
  // wrap vs clamp+complete). nullopt uses FamAnimation::loop.
  std::optional<bool> loop_override;
  // For media replays: force close + reopen even when reopen_on_replay=false.
  bool force_restart = false;
  // Carried metadata for the extracted command variants; no behaviour is
  // invented for them (see gaps).
  bool no_voice = false;
  bool keep_camera = false;
  std::string tag;
  // Playback rate multiplier (> 0, finite). Non-positive values fall back to 1.
  double playback_rate = 1.0;
};

struct FamPlayResult {
  bool ok = false;
  // True when an AnimationStarted event was emitted: a fresh DA (different
  // DA / Idle / Failed) or the same DA restarted from Completed.
  bool started_new = false;
  // True when the requested DA was already current and was restarted
  // (emits AnimationReplayed while active, AnimationStarted from Completed).
  bool replayed = false;
  bool interrupted_previous = false;  // an active previous DA was interrupted
  bool reopened_media = false;        // d11 source was closed and reopened
  std::string animation;
  std::string error;
};

struct FamCharacterConfig {
  FamMediaSourceResolver media_resolver;
  dg::video::VideoFrameUploader* video_uploader = nullptr;
  double media_stall_timeout_seconds = 0.5;
};

struct FamCharacterCallbacks {
  std::function<void(const FamAnimation&)> on_animation_started;
  std::function<void(const FamAnimation&, const std::string& reason)> on_animation_interrupted;
  std::function<void(const FamAnimation&, const std::string& reason)> on_animation_stopped;
  std::function<void(const FamAnimation&, std::uint32_t loop_index)> on_animation_looped;
  std::function<void(const FamAnimation&)> on_animation_completed;
  std::function<void(FamPlaybackState old_state, FamPlaybackState new_state)> on_state_changed;
  std::function<void(const FamEvent& event)> on_event;
};

class FamCharacterRuntime {
 public:
  // `manifest` must outlive the runtime. `uploader` (config.video_uploader)
  // must outlive the runtime; it typically is a
  // dg::avsync::RendererVideoUploader bound to a dg::render::Renderer.
  explicit FamCharacterRuntime(const FamManifest& manifest,
                               FamCharacterConfig config = {});
  ~FamCharacterRuntime();

  FamCharacterRuntime(const FamCharacterRuntime&) = delete;
  FamCharacterRuntime& operator=(const FamCharacterRuntime&) = delete;

  const FamManifest& manifest() const noexcept { return *manifest_; }

  void set_media_resolver(FamMediaSourceResolver resolver);
  void set_video_uploader(dg::video::VideoFrameUploader* uploader);
  void set_callbacks(FamCharacterCallbacks callbacks);
  void set_event_listener(std::function<void(const FamEvent&)> listener);

  // Starts or replays an animation DataAsset by manifest name.
  //  - Same DA currently Playing/Paused: restarts without emitting
  //    AnimationInterrupted. Media with reopen_on_replay (or
  //    request.force_restart) closes and reopens the d11 source; otherwise the
  //    open source is seeked to 0. Flipbooks reset elapsed/frame state.
  //    Emits AnimationReplayed (or AnimationStarted when the previous state
  //    was Completed/Failed/Idle).
  //  - Different DA: validates the new animation and resolves its media source
  //    first (validation/resolver failure keeps the current animation
  //    untouched), then emits AnimationInterrupted for an active previous DA,
  //    closes its media, and starts the new one. A failure inside
  //    VideoPlayer::open or the first frame upload after that point moves the
  //    runtime to Failed (PlaybackFailed / MediaUploadFailed).
  //  - Unknown DA / missing resolver, uploader or manifest media source: emits
  //    PlaybackFailed and returns ok=false without changing the current DA.
  FamPlayResult play(std::string_view animation_name,
                     const FamPlayRequest& request = {});

  // PlaySearchFamAnim helper: resolves the chooser table entry for
  // phase_key/row_index (fallback DA_FamAnim_Idle_A_00) and plays it.
  FamPlayResult play_search(std::string_view phase_key, std::uint32_t row_index,
                            const FamPlayRequest& request = {});

  // Stops the current animation (emits AnimationStopped unless already Idle),
  // releases any open media texture and returns to Idle.
  void stop(std::string reason = "stopped");

  bool pause();
  bool resume();

  // Advances the active animation by dt seconds (ignored when Paused/Idle/
  // Completed/Failed or dt <= 0/non-finite). Call once per fixed tick.
  void tick(double dt);

  // Opens a media DA paused and uploads frame 0 so a following play() does
  // not pay the open cost. Flipbook DAs validate and return true (no GPU
  // resource is needed here). Does not emit events.
  bool preload(std::string_view animation_name, std::string* error = nullptr);
  void clear_preload();
  const std::string& preloaded_animation() const noexcept { return preloaded_name_; }

  // Opens a media source by manifest name played as a one-shot media player
  // without touching the current character animation (used for the
  // fullscreen cut-in movie T_FAM_RULE_CUTIN). The caller owns the returned
  // player, uploader and source lifetime. Returns nullptr and fills *error on
  // failure.
  std::unique_ptr<dg::video::VideoPlayer> open_media_player(
      std::string_view media_source_name, bool loop = false,
      double playback_rate = 1.0, std::string* error = nullptr) const;

  const FamAnimation* current_animation() const noexcept { return current_; }
  FamPlaybackState state() const noexcept { return state_; }
  bool is_playing() const noexcept { return state_ == FamPlaybackState::Playing; }
  bool is_paused() const noexcept { return state_ == FamPlaybackState::Paused; }
  bool is_active() const noexcept {
    return state_ == FamPlaybackState::Playing || state_ == FamPlaybackState::Paused;
  }
  double elapsed_seconds() const noexcept { return elapsed_; }
  double duration_seconds() const noexcept { return duration_; }
  bool loop_enabled() const noexcept { return loop_effective_; }
  std::uint32_t loops_completed() const noexcept { return loops_completed_; }
  std::uint32_t current_frame() const noexcept { return front_frame_; }
  std::uint32_t back_frame() const noexcept { return back_frame_; }
  std::string current_sprite() const;
  std::string current_texture() const;
  const FamFlipbookTimeline* front_timeline() const noexcept { return front_timeline_.get(); }
  const FamFlipbookTimeline* back_timeline() const noexcept { return back_timeline_.get(); }
  const dg::video::VideoPlayer* video_player() const noexcept { return video_.get(); }
  double current_media_time() const noexcept;
  std::uint32_t current_media_frame() const noexcept;
  const std::string& last_error() const noexcept { return last_error_; }

  std::vector<FamEvent> take_events();
  const std::vector<FamEvent>& pending_events() const noexcept { return events_; }
  void clear_events() { events_.clear(); }

 private:
  void emit(FamEvent event);
  void transition_state(FamPlaybackState next);
  void close_video(bool emit_closed_event);
  void clear_flipbook();
  void emit_flipbook_frames();
  bool can_reuse_preloaded(const std::string& animation_name) const noexcept;
  // Opens (or consumes the preloaded) d11 player for `anim`; the previously
  // active video must already have been closed.
  bool open_media_for(const FamAnimation& anim, const FamMediaSource& media,
                      bool loop, double rate, bool use_preload,
                      std::unique_ptr<dg::video::VideoSource> source,
                      std::string* error);
  // Calls video_->play() + update(0) and emits VideoFramePresented (or
  // MediaUploadFailed on failure).
  bool start_and_present_video(std::string* error);

  const FamManifest* manifest_ = nullptr;
  FamCharacterConfig config_;
  FamCharacterCallbacks callbacks_;
  std::function<void(const FamEvent&)> event_listener_;
  std::vector<FamEvent> events_;

  const FamAnimation* current_ = nullptr;
  FamPlaybackState state_ = FamPlaybackState::Idle;
  FamPlayRequest current_request_;
  bool loop_effective_ = false;
  double playback_rate_ = 1.0;
  double elapsed_ = 0.0;
  double duration_ = 0.0;
  std::uint32_t loops_completed_ = 0;
  std::uint32_t front_frame_ = kNoFrame;
  std::uint32_t back_frame_ = kNoFrame;
  std::unique_ptr<FamFlipbookTimeline> front_timeline_;
  std::unique_ptr<FamFlipbookTimeline> back_timeline_;
  std::unique_ptr<dg::video::VideoPlayer> video_;
  std::string last_error_;

  std::unique_ptr<dg::video::VideoPlayer> preloaded_video_;
  std::string preloaded_name_;
};

// ---------------------------------------------------------------------------
// Sequence player (timelines, trick cut-in reconstruction)
// ---------------------------------------------------------------------------

enum class FamStepKind : std::uint8_t {
  Wait = 0,         // wait duration_seconds
  PlayAnimation,    // request step.animation on the attached character runtime
  PlayFlipbook,     // play step.flipbook timeline (layer "flipbook"), blocking
  PlayCutIn,        // play step.flipbook in-scene cut-in (layer "cutin"), blocking
  PlaySound,        // emit SoundRequested(asset = cue)
  FullscreenMovie,  // emit FullscreenMovieRequested(asset = movie name)
};

const char* to_string(FamStepKind kind) noexcept;

struct FamSequenceStep {
  FamStepKind kind = FamStepKind::Wait;
  std::string label;  // event asset + callback label (e.g. "entry_wait")
  // Wait duration. For PlayFlipbook/PlayCutIn: optional override of the
  // natural flipbook duration (0 = use timeline duration). For FullscreenMovie
  // with wait=true: optional override of the movie duration (0 = use the
  // manifest media source duration, or 0 when unknown).
  double duration_seconds = 0.0;
  std::string animation;  // PlayAnimation DA name
  std::string flipbook;   // PlayFlipbook / PlayCutIn flipbook name
  std::string asset;      // PlaySound cue / FullscreenMovie movie name
  // PlayAnimation: true = block until the animation completes or is replaced
  // (or, without an attached character runtime, for its manifest duration).
  // Playing a looping animation on a character runtime with wait=true blocks
  // until that animation is interrupted/stopped. FullscreenMovie: true =
  // block for the movie duration; false = fire-and-forget request.
  bool wait = true;
  bool chroma_key = false;
  FamPlayRequest play_request;  // PlayAnimation request flags
};

struct FamSequence {
  std::string name;  // e.g. CS_Battle_FamRule_CutIn
  std::vector<FamSequenceStep> steps;
  bool loop_forever = false;
  // Extra whole-sequence laps after the first when loop_forever is false
  // (0 = single play, N = N+1 laps total).
  std::uint32_t extra_loops = 0;
  // Set by builders. start() refuses invalid sequences without touching the
  // currently running sequence.
  bool valid = true;
  std::string error;
};

enum class FamSequenceState : std::uint8_t {
  Idle = 0,
  Running,
  Paused,
  Completed,    // all steps/laps completed normally
  Interrupted,  // cancel() or a failed step
};

const char* to_string(FamSequenceState state) noexcept;

struct FamSequenceCallbacks {
  std::function<void(const FamSequence&)> on_started;
  std::function<void(const FamSequence&, std::size_t step_index, const FamSequenceStep&)>
      on_step_started;
  std::function<void(const FamSequence&, std::size_t step_index, const FamSequenceStep&)>
      on_step_completed;
  std::function<void(const FamSequence&, std::uint32_t loop_index)> on_looped;
  std::function<void(const FamSequence&)> on_completed;
  std::function<void(const FamSequence&, const std::string& reason)> on_interrupted;
  std::function<void(FamSequenceState old_state, FamSequenceState new_state)> on_state_changed;
  std::function<void(const FamEvent& event)> on_event;
};

class FamSequencePlayer {
 public:
  explicit FamSequencePlayer(const FamManifest* manifest = nullptr);
  ~FamSequencePlayer();

  FamSequencePlayer(const FamSequencePlayer&) = delete;
  FamSequencePlayer& operator=(const FamSequencePlayer&) = delete;

  void set_manifest(const FamManifest* manifest) noexcept { manifest_ = manifest; }
  // Optional character runtime used by PlayAnimation steps. Must outlive the
  // player. Recommended tick order: character.tick(dt) then sequence.tick(dt)
  // so PlayAnimation wait steps observe completion on the same tick.
  void set_character(FamCharacterRuntime* character) noexcept { character_ = character; }
  void set_callbacks(FamSequenceCallbacks callbacks);
  void set_event_listener(std::function<void(const FamEvent&)> listener);

  // Validates `sequence`, interrupts any running sequence (reason "replaced")
  // and starts the new one. Invalid sequences return false and leave the
  // current sequence untouched.
  bool start(FamSequence sequence, std::string* error = nullptr);

  // Interrupts a Running/Paused sequence: emits CutInInterrupted when a cut-in
  // flipbook is active, then SequenceInterrupted and enters Interrupted. The
  // character runtime is not modified.
  bool cancel(std::string reason = "cancelled");
  bool pause();
  bool resume();

  // Advances the active sequence by dt. Instantaneous steps reached on this
  // tick execute immediately in order; timed steps complete on the tick where
  // step_elapsed + eps >= wait duration (no sub-tick carry-over).
  void tick(double dt);

  FamSequenceState state() const noexcept { return state_; }
  bool has_sequence() const noexcept { return has_sequence_; }
  const FamSequence* sequence() const noexcept { return has_sequence_ ? &sequence_ : nullptr; }
  std::size_t current_step_index() const noexcept;
  const FamSequenceStep* current_step() const noexcept;
  double sequence_elapsed_seconds() const noexcept { return sequence_elapsed_; }
  double step_elapsed_seconds() const noexcept { return step_elapsed_; }
  std::uint32_t loop_index() const noexcept { return laps_completed_; }
  std::uint32_t laps_completed() const noexcept { return laps_completed_; }
  const FamFlipbookTimeline* active_flipbook() const noexcept {
    return flipbook_active_ ? flipbook_timeline_.get() : nullptr;
  }
  std::uint32_t active_flipbook_frame() const noexcept {
    return flipbook_active_ ? flipbook_frame_ : kNoFrame;
  }
  const std::string& last_error() const noexcept { return last_error_; }

  std::vector<FamEvent> take_events();
  const std::vector<FamEvent>& pending_events() const noexcept { return events_; }
  void clear_events() { events_.clear(); }

 private:
  void emit(FamEvent event);
  void transition_state(FamSequenceState next);
  bool validate_step(const FamSequenceStep& step, std::string* error) const;
  bool finish_lap();
  void pump();
  void start_current_step();
  void finish_step_inline();
  bool complete_flipbook_step_if_due();
  void interrupt_current(const std::string& reason, bool emit_interrupt_events);
  double natural_animation_duration(const FamAnimation& anim) const;

  const FamManifest* manifest_ = nullptr;
  FamCharacterRuntime* character_ = nullptr;
  FamSequenceCallbacks callbacks_;
  std::function<void(const FamEvent&)> event_listener_;
  std::vector<FamEvent> events_;

  FamSequence sequence_;
  bool has_sequence_ = false;
  FamSequenceState state_ = FamSequenceState::Idle;
  std::size_t step_index_ = 0;
  bool step_started_ = false;
  bool step_blocking_ = false;
  bool step_timed_ = false;
  bool step_waits_animation_ = false;
  double step_elapsed_ = 0.0;
  double step_wait_seconds_ = 0.0;
  double sequence_elapsed_ = 0.0;
  std::uint32_t laps_completed_ = 0;
  std::string waiting_animation_;
  std::string last_error_;

  std::unique_ptr<FamFlipbookTimeline> flipbook_timeline_;
  bool flipbook_active_ = false;
  bool flipbook_is_cutin_ = false;
  double flipbook_elapsed_ = 0.0;
  double flipbook_wait_seconds_ = 0.0;
  std::uint32_t flipbook_frame_ = kNoFrame;
  std::string flipbook_name_;
};

// ---------------------------------------------------------------------------
// Trick cut-in flow builder (CS_Battle_FamRule_CutIn)
// ---------------------------------------------------------------------------

struct FamTrickCutInRequest {
  // EBCS_FamTrickCutIn enum key from manifest.trick.cutins. Required for
  // legacy requests; recovered-condition requests derive it from
  // computed_cutin_category when empty (and skip it on the movie branch /
  // category 0, which has no in-scene cut-in).
  std::string cutin_key;
  // BCS_ChobiCondition_FamTableLevel input (default switch case: Combo2 when
  // >= combo_threshold (4), else Combo1; trailing root If: default predicate
  // table_level == trailing_level_value (4)).
  int table_level = 0;
  // Explicit branch selector for the entry If (BCS_ChobiCondition_FamTrickCutIn
  // serializes no Value): true = serialized ThenCommands branch -> non-waiting
  // fullscreen movie T_FAM_RULE_CUTIN (chroma key); false = serialized
  // ElseCommands branch -> in-scene DA_FamTrickCutIn flipbook cut-in.
  bool cutin_movie_branch = false;
  // Optional override for the trailing FamTableLevel predicate. When empty the
  // runtime uses `table_level == manifest.trick.trailing_level_value`.
  std::function<bool(int)> trailing_level_predicate;

  // Recovered condition routing (p08). When true:
  //   * the entry branch is selected by
  //     fam_trick_cutin_evaluate(computed_cutin_category, cutin_condition_op,
  //     cutin_condition_rhs) instead of cutin_movie_branch (serialized default
  //     Op=Equal(0), Value=None(0) => true iff computed_cutin_category == 0);
  //     the true (movie) branch emits Wait -> FullscreenMovie only, while the
  //     false branch emits Wait -> PlaySound -> PlayCutIn (script-exact);
  //   * unless trailing_level_predicate is set, the trailing idle predicate is
  //     fam_table_level_evaluate(table_level, trailing_level_op,
  //     trailing_level_rhs), where a negative trailing_level_rhs (default -1)
  //     uses manifest.trick.trailing_level_value (4).
  // With use_recovered_conditions == false the legacy explicit
  // cutin_movie_branch / equality behavior is preserved unchanged.
  bool use_recovered_conditions = false;
  int computed_cutin_category = 0;
  int cutin_condition_op = 0;   // ECBS_CompareOp, Equal = 0
  int cutin_condition_rhs = 0;  // FamTrickCategory::None = 0
  int trailing_level_op = 0;    // ECBS_CompareOp, Equal = 0
  int trailing_level_rhs = -1;  // < 0 -> manifest trailing_level_value
};

// Builds the deterministic cut-in sequence from manifest.trick:
//   Wait(entry_wait_seconds) ->
//   branch (BCS_ChobiCondition_FamTrickCutIn):
//     true  -> FullscreenMovie(fullscreen_movie, chroma_key, wait=false)
//     false -> PlaySound(selected cue) -> PlayCutIn(cutin flipbook,
//              blocking for 42f/24fps = 1.75 s) ->
//   [if trailing predicate true] PlayAnimation(trailing_animation, wait=false)
// The then-branch is serialized ThenCommands (movie); the else-branch is
// ElseCommands (sound switch + trick cut-in). Legacy requests keep the older
// behavior of also emitting the sound step on the movie branch.
// Invalid cutin_key / missing manifest entries return sequence.valid=false
// with sequence.error set.
FamSequence build_trick_cutin_sequence(const FamManifest& manifest,
                                       const FamTrickCutInRequest& request);

}  // namespace dg::gameplay::fam
