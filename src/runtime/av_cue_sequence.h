// AV cue sequence runtime (task p19 helper slice, agent-33).
//
// Loads the compact AV cue table distilled from the p13 recovered analysis
// (tools/gameplay/gen_av_cue_table.py -> data/av/av_cue_table.json) and
// evaluates the recovered per-command cue-selection rules
// (tools/gameplay/av_cue_rules.py) 1:1 for every EventScript cue event.
//
// What this module provides
//  - AvCueTable: strict loader/validator for the 126 scripts, 1782 cue events,
//    830 deduplicated asset references and 42 recovered command semantics.
//    Rejects malformed JSON, bad schema, count mismatches and out-of-range
//    asset indices with an error string (no silent fallbacks).
//  - Rule selectors (namespace dg::runtime) mirroring
//    tools/gameplay/av_cue_rules.py: PlayBGM, PlaySE, StopBGM, StopSE,
//    SetBGMVolume, PlayFullscreenMovie, WaitFullscreenMovie,
//    HideFullscreenMovie, PreloadMovie, WaitMovieTime (+ tick callback),
//    PauseMovie, HideDeathCall, HideEnding, PlayFamAnim
//    (+ NoVoice/KeepCamera/PlaySearchFamAnim share Execute 0x144d6a3b0) and
//    dialogue voice routing.
//  - evaluateCueEvent(): maps an event's recovered effective properties onto
//    those selectors using a caller-supplied AvCueContext (skip flag, script
//    owner, audio director, active movie/handle/playback state, UI lookup
//    state, Fam handle state).  The 20 commands whose Execute control flow is
//    not recovered in av_cue_rules.py are returned as recorded_only
//    (modelled=false) with their recovered confidence; no Execute behaviour is
//    invented for them.
//  - runAvCueSequence(): deterministic ordered evaluation of one script's
//    recovered cue events with aggregate counts, a canonical trace text and
//    its SHA-256 digest.
//
// Honest limitations
//  - The p13 cue list is a flattened traversal of all cue exports in the
//    script; branch_trail/branch_key metadata is preserved on each event but
//    branch selection itself is EventScript VM logic (owned elsewhere).  The
//    caller supplies context flags; the module does not guess branch outcomes.
//  - Auto voice routing from a StringTable text key to
//    /Game/Bacchus/Audio/Voice/<key> is the p13 hypothesis
//    (hypothesis_name_convention), explicitly labelled on every such decision.
//  - 19 handlers recovered only to ctor defaults plus PlayFamTrickCutIn etc.
//    remain recorded-only; see summary().recordedOnlyCommands.
#pragma once

#include <cstddef>
#include <cstdint>
#include <map>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

namespace dg::runtime {

inline constexpr const char* kAvCueTableSchema = "dgps4.av-cue-table/v1";
inline constexpr const char* kConfirmedExe = "confirmed_exe";
inline constexpr const char* kHypothesisNameConvention =
    "hypothesis_name_convention";

// JSON-compatible value used for recovered effective properties and rule
// decision fields.  Objects keep their member order; map-backed property
// containers are sorted by key for deterministic serialization.
class AvValue {
 public:
  enum class Type { Null, Bool, Number, String, Array, Object };

  AvValue() = default;

  static AvValue null() { return AvValue(); }
  static AvValue boolean(bool value);
  static AvValue number(double value);
  static AvValue string(std::string value);
  static AvValue array(std::vector<AvValue> items = {});
  static AvValue object(
      std::vector<std::pair<std::string, AvValue>> members = {});

  Type type() const noexcept { return type_; }
  bool isNull() const noexcept { return type_ == Type::Null; }
  bool isBool() const noexcept { return type_ == Type::Bool; }
  bool isNumber() const noexcept { return type_ == Type::Number; }
  bool isString() const noexcept { return type_ == Type::String; }
  bool isArray() const noexcept { return type_ == Type::Array; }
  bool isObject() const noexcept { return type_ == Type::Object; }

  // Typed accessors return the supplied fallback on type mismatch.
  bool asBool(bool fallback = false) const noexcept;
  double asNumber(double fallback = 0.0) const noexcept;
  const std::string& asString() const noexcept;
  const std::vector<AvValue>& arrayItems() const noexcept;
  const std::vector<std::pair<std::string, AvValue>>& objectMembers()
      const noexcept;
  const AvValue* find(std::string_view key) const noexcept;

  // Deterministic compact JSON serialization (canonical for trace digests).
  std::string toJson() const;

 private:
  Type type_ = Type::Null;
  bool bool_ = false;
  double number_ = 0.0;
  std::string string_;
  std::vector<AvValue> array_;
  std::vector<std::pair<std::string, AvValue>> object_;
};

using AvPropertyMap = std::map<std::string, AvValue>;
using AvDecisionFields = std::map<std::string, AvValue>;

struct AvBranchStep {
  int exportIndex = -1;
  std::string branchKey;
  std::string className;
};

// One deduplicated asset reference from the compact table.  `fields` keeps
// every compact metadata field (logical_path, status, sha256, loop, prepared,
// members, voice_link, ...) with typed convenience accessors below.
struct AvAsset {
  int id = 0;
  std::string kind;
  std::string status;
  std::string confidence;
  std::string logicalPath;
  std::string role;
  AvPropertyMap fields;

  const AvValue* find(std::string_view key) const;
  bool has(std::string_view key) const;
  std::string stringField(std::string_view key,
                          const std::string& fallback = {}) const;
  bool boolField(std::string_view key, bool fallback = false) const;
  double numberField(std::string_view key, double fallback = 0.0) const;
  // Convenience: members array of an audio_sound_cue (nullptr if absent).
  const std::vector<AvValue>* members() const;
};

struct AvCueEvent {
  std::string nodeId;
  std::string command;
  std::string handlerConfidence;
  std::string category;
  std::string class_name;
  std::string name;
  int exportIndex = 0;
  int topLevelExportIndex = 0;
  int topLevelOrderIndex = 0;
  int occurrenceIndex = 0;
  std::vector<int> pathExportIndices;
  std::vector<AvBranchStep> branchTrail;
  AvPropertyMap properties;  // recovered effective_properties
  std::vector<int> assetRefs;  // indices into AvCueTable::assets()
  std::vector<std::string> blockers;

  const AvValue* findProperty(std::string_view key) const;
  bool hasProperty(std::string_view key) const;
};

struct AvCueScript {
  std::string scriptId;
  std::string basename;
  std::string category;
  std::string relativePath;
  std::string assetPath;
  std::string sha256;
  int exportCount = 0;
  int rootExportIndex = 0;
  std::vector<int> executionOrderExportIndices;
  int firstEvent = 0;
  int cueEventCount = 0;
  std::vector<std::string> channels;
  std::map<std::string, int> cueCountsByCommand;
  std::map<std::string, int> cueCountsByKind;
  bool hasAudioCues = false;
  bool hasFamCues = false;
  bool hasVideoCues = false;
  bool hasTextOnlyDialogue = false;
  int unresolvedRefCount = 0;
  int contextDependentRefCount = 0;
  std::vector<AvCueEvent> events;
};

struct AvCommandSemantics {
  std::string name;
  std::string avKind;
  std::string action;
  std::string confidence;
  std::vector<std::string> channels;
  std::string ctor;
  std::string execute;
  AvPropertyMap defaults;
  std::vector<std::string> rules;
  bool modelled = false;
};

struct AvSourceInfo {
  std::string schema;
  std::string task;
  std::string sha256;
  std::string canonicalSha256;
  std::int64_t bytes = 0;
  std::int64_t canonicalBytes = 0;
  std::string generator;
  std::string generatorVersion;
  std::string label;
  std::string voiceLinkHypothesisNote;
};

struct AvSummary {
  int scriptsTotal = 0;
  int scriptsWithCueEvents = 0;
  int scriptsWithoutCueEvents = 0;
  int cueEventsTotal = 0;
  int commandsTotal = 0;
  int commandsModelled = 0;
  int commandsRecordedOnly = 0;
  std::vector<std::string> modelledCommands;
  std::vector<std::string> recordedOnlyCommands;
  int assetEntries = 0;
  int assetRefsTotal = 0;
  int branchTrailStepsTotal = 0;
  std::map<std::string, int> countsByCommand;
  std::map<std::string, int> countsByAction;
  std::map<std::string, int> countsByAvKind;
  std::map<std::string, int> assetRefsByKind;
  std::map<std::string, int> assetRefsByStatus;
};

class AvCueTable {
 public:
  static bool loadFromFile(const std::string& path, AvCueTable* out,
                           std::string* error = nullptr);
  static bool parseFromJson(std::string_view json,
                            const std::string& sourceName, AvCueTable* out,
                            std::string* error = nullptr);

  const std::string& schema() const noexcept { return schema_; }
  const std::string& description() const noexcept { return description_; }
  const std::string& generator() const noexcept { return generator_; }
  const AvSourceInfo& source() const noexcept { return source_; }
  const AvSummary& summary() const noexcept { return summary_; }
  const std::map<std::string, AvCommandSemantics>& commands() const noexcept {
    return commands_;
  }
  const std::vector<AvAsset>& assets() const noexcept { return assets_; }
  const std::vector<AvCueScript>& scripts() const noexcept { return scripts_; }

  const AvCommandSemantics* findCommand(std::string_view name) const;
  const AvAsset* findAsset(int id) const;
  const AvCueScript* findScript(std::string_view scriptIdOrBasename) const;
  const AvCueEvent* findEvent(std::string_view nodeId) const;

 private:
  std::string schema_;
  std::string description_;
  std::string generator_;
  AvSourceInfo source_;
  AvSummary summary_;
  std::map<std::string, AvCommandSemantics> commands_;
  std::vector<AvAsset> assets_;
  std::vector<AvCueScript> scripts_;
};

// ---------------------------------------------------------------------------
// Recovered selection rules (1:1 with tools/gameplay/av_cue_rules.py)
// ---------------------------------------------------------------------------

struct AvCueDecision {
  bool modelled = false;
  bool recordedOnly = false;
  std::string command;
  AvDecisionFields fields;

  const AvValue* find(std::string_view key) const;
  bool has(std::string_view key) const;
  std::string stringField(std::string_view key,
                          const std::string& fallback = {}) const;
  bool boolField(std::string_view key, bool fallback = false) const;
  double numberField(std::string_view key, double fallback = 0.0) const;
  // Result keys common to most modelled commands ("" when absent/null).
  std::string outcome() const;
  std::string reason() const;
  std::string confidence() const;
};

struct PlayBgmArgs {
  bool keepAfterScriptEnd = false;
  double fadeInTime = 1.0;
  double fadeOutTime = 1.0;
  bool skip = false;
  bool ownerPresent = true;
};

AvCueDecision selectPlayBgm(const PlayBgmArgs& args = {});

struct PlaySeArgs {
  bool loop = false;
  bool soundCueLoop = false;
  std::string name;
  bool keepAfterScriptEnd = false;
  double fadeInTime = 0.0;
  double volume = 1.0;
  bool skip = false;
  bool ownerPresent = true;
};

AvCueDecision selectPlaySe(const PlaySeArgs& args = {});

struct StopBgmArgs {
  double fadeOutTime = 1.0;
  bool directorPresent = true;
};

AvCueDecision selectStopBgm(const StopBgmArgs& args = {});

struct StopSeArgs {
  std::string name;
  double fadeOutTime = 0.5;
};

AvCueDecision selectStopSe(const StopSeArgs& args = {});

struct SetBgmVolumeArgs {
  double volume = 1.0;
  double duration = 0.5;
  bool wait = false;
  bool skip = false;
};

AvCueDecision selectSetBgmVolume(const SetBgmVolumeArgs& args = {});

struct PlayFullscreenMovieArgs {
  bool wait = true;
  bool keepOnEnd = false;
  bool chromaKey = false;
  double maxWaitSeconds = 15.0;
  bool anotherMovieActive = false;
};

AvCueDecision selectPlayFullscreenMovie(
    const PlayFullscreenMovieArgs& args = {});

struct WaitFullscreenMovieArgs {
  bool active = false;
  int handleId = 0;
  double maxWaitSeconds = 15.0;
};

AvCueDecision selectWaitFullscreenMovie(
    const WaitFullscreenMovieArgs& args = {});

struct HideFullscreenMovieArgs {
  bool active = false;
  bool hidden = false;
};

AvCueDecision selectHideFullscreenMovie(
    const HideFullscreenMovieArgs& args = {});

struct PreloadMovieArgs {
  bool wait = false;
  bool alreadyOpenFinished = false;
  double maxWaitSeconds = 10.0;
};

AvCueDecision selectPreloadMovie(const PreloadMovieArgs& args = {});

// Media time conversion from 0x143c2cbd0: 100-ns ticks * 1e-7.
double movieTimeSeconds(std::int64_t ticks100ns);

struct WaitMovieTimeArgs {
  bool skip = false;
  bool playing = false;
  bool paused = false;
  double currentSeconds = 0.0;
  double seconds = 0.0;
  double maxWaitSeconds = 10.0;
};

AvCueDecision selectWaitMovieTime(const WaitMovieTimeArgs& args = {});

struct WaitMovieTimeTickArgs {
  bool active = false;
  bool skip = false;
  double currentSeconds = 0.0;
  double seconds = 0.0;
  bool playing = false;
  bool paused = false;
};

// Tick callback 0x144d8ec40 completion condition.
bool waitMovieTimeTickDone(const WaitMovieTimeTickArgs& args);

struct PauseMovieArgs {
  bool playing = false;
};

AvCueDecision selectPauseMovie(const PauseMovieArgs& args = {});

struct HideDeathCallArgs {
  bool worldPresent = true;
  bool entryFound = true;
  bool handlePresent = true;
  bool skip = false;
  double fadeSeconds = 1.0;
  bool wait = true;
};

AvCueDecision selectHideDeathCall(const HideDeathCallArgs& args = {});

struct HideEndingArgs {
  bool targetFound = true;
  bool objectFound = true;
  bool wait = true;
  bool alreadyHiding = false;
  double fadeSeconds = 0.0;
  double keepBackSeconds = 0.0;
};

AvCueDecision selectHideEnding(const HideEndingArgs& args = {});

// Timer formula in PlayFamAnim Execute 0x144d6a3b0.
double famAnimWaitTimerSeconds(bool wait = true, double maxWaitSeconds = 30.0,
                               double holdFirstFrame = 0.0);

struct PlayFamAnimArgs {
  bool hasAnimData = true;
  bool tagInstancedStruct = false;
  bool wait = true;
  double maxWaitSeconds = 30.0;
  double holdFirstFrame = 0.0;
  bool handleCreated = true;
};

AvCueDecision selectPlayFamAnim(const PlayFamAnimArgs& args = {});

struct DialogueVoiceArgs {
  bool noVoiceFlag = false;
  bool outerSkip = false;
  bool activeInstanceValid = true;
  bool explicitVoice = false;
  std::string textKey;
};

AvCueDecision selectDialogueVoice(const DialogueVoiceArgs& args = {});

// ---------------------------------------------------------------------------
// Event evaluation + per-script sequence trace
// ---------------------------------------------------------------------------

// Caller-supplied runtime context.  Defaults match the Python rule vectors
// (script owner and directors present, no movie active, UI targets found,
// Fam handle created, no skip flag).
struct AvCueContext {
  bool skip = false;
  bool ownerPresent = true;
  bool directorPresent = true;
  bool anotherMovieActive = false;
  bool movieActive = false;
  bool movieHidden = false;
  int movieHandleId = 0;
  bool moviePlaying = false;
  bool moviePaused = false;
  double movieCurrentSeconds = 0.0;
  bool movieOpenFinished = false;
  bool deathCallWorldPresent = true;
  bool deathCallHandlePresent = true;
  bool deathCallEntryFound = true;
  bool endingTargetFound = true;
  bool endingObjectFound = true;
  bool endingAlreadyHiding = false;
  bool famHasAnimData = true;
  bool famHandleCreated = true;
  bool dialogueActiveInstanceValid = true;
  // -1: derive Sound vtable+0x300 loop flag from event audio_wave refs;
  // 0/1: explicit override.
  int soundCueLoopOverride = -1;
};

// Evaluates one recovered cue event.  Modelled commands dispatch to the same
// selectors above; recorded-only commands return modelled=false,
// recordedOnly=true with outcome "recorded_only", reason "handler_not_modelled"
// and their recovered handler confidence.
AvCueDecision evaluateCueEvent(const AvCueTable& table,
                               const AvCueEvent& event,
                               const AvCueContext& context = {});

struct AvCueSequenceStep {
  std::string nodeId;
  std::string command;
  AvCueDecision decision;
};

struct AvCueSequenceTrace {
  std::string scriptId;
  std::size_t eventCount = 0;
  std::size_t modelledCount = 0;
  std::size_t recordedOnlyCount = 0;
  std::size_t blockingCount = 0;
  std::vector<AvCueSequenceStep> steps;
  std::string canonical;  // one canonical line per evaluated cue event
  std::string digest;     // sha256(canonical), lowercase hex
};

AvCueSequenceTrace runAvCueSequence(const AvCueTable& table,
                                    const AvCueScript& script,
                                    const AvCueContext& context = {});

}  // namespace dg::runtime
