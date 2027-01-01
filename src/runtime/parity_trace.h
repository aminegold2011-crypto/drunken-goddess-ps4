// Parity JSONL trace emitter (dg-parity-trace-v1).
//
// Emits one deterministic compact JSON object per line. Every object contains
// schema, seq (monotonic from 0), tick (1-based runtime tick; 0 on header /
// pre-roll records, ticks_run on summary) and type. Object keys are sorted
// lexicographically so byte output is stable across C++ and Python tooling.
// See docs/parity/trace_schema.md and schemas/parity/dg-parity-trace-v1.schema.json.
#pragma once

#include <cstddef>
#include <cstdint>
#include <map>
#include <string>
#include <type_traits>
#include <variant>
#include <vector>

#include "core/state_machine.h"
#include "gameplay/boot_sequence.h"
#include "input/input_manager.hpp"
#include "input/raw_input.hpp"

namespace dg::app {

// Minimal deterministic JSON value used by the parity trace emitter. Objects
// use std::map so object keys are emitted in lexicographic order.
struct ParityJsonValue;
using ParityJsonArray = std::vector<ParityJsonValue>;
using ParityJsonObject = std::map<std::string, ParityJsonValue>;

struct ParityJsonValue {
  using Storage = std::variant<std::nullptr_t, bool, std::int64_t, std::uint64_t,
                               double, std::string, ParityJsonArray, ParityJsonObject>;
  Storage value;
  ParityJsonValue() : value(nullptr) {}
  ParityJsonValue(std::nullptr_t) : value(nullptr) {}
  ParityJsonValue(bool v) : value(v) {}
  template <typename T,
            std::enable_if_t<std::is_integral_v<T> &&
                                 !std::is_same_v<std::decay_t<T>, bool>,
                             int> = 0>
  ParityJsonValue(T v) {
    if constexpr (std::is_signed_v<T>) {
      value = static_cast<std::int64_t>(v);
    } else {
      value = static_cast<std::uint64_t>(v);
    }
  }
  ParityJsonValue(double v) : value(v) {}
  ParityJsonValue(const char* v) : value(std::string(v)) {}
  ParityJsonValue(std::string v) : value(std::move(v)) {}
  ParityJsonValue(ParityJsonArray v) : value(std::move(v)) {}
  ParityJsonValue(ParityJsonObject v) : value(std::move(v)) {}
};

struct ParityTraceHeader {
  std::string scenario = "adhoc";
  std::string producer = "dg_runtime/parity-trace-v1";
  std::string source = "host";
  bool synthetic = true;
  std::uint64_t seed = 0;
  double fixed_dt = 1.0 / 60.0;
  std::uint64_t ticks_requested = 0;
  std::uint32_t width = 0;
  std::uint32_t height = 0;
  std::string backend = "software";
  std::string input_script_sha256 = "-";
  std::uint64_t input_script_frames = 0;
};

struct ParityTraceSummary {
  std::uint64_t ticks_run = 0;
  std::uint64_t ticks_requested = 0;
  bool quit_requested = false;
  std::string final_state = "-";
  std::string final_stack = "-";

  std::uint64_t score = 0;
  std::uint64_t confirms = 0;
  std::uint64_t cancels = 0;
  std::uint64_t gameplay_ticks = 0;
  std::uint64_t pause_opens = 0;
  std::uint64_t settings_opens = 0;
  std::uint64_t title_actions = 0;
  std::string last_title_action = "none";
  bool entered_gameplay = false;
  bool opened_pause = false;
  bool opened_settings = false;
  std::string last_ui_event = "-";

  std::string boot_phase = "None";
  bool boot_title_reached = false;
  bool boot_flow_persisted = false;
  std::uint64_t boot_save_writes = 0;
  std::uint64_t boot_trace_entries = 0;
  std::string boot_trace_hash = "-";
  std::string boot_error_code = "None";
  std::string boot_error_detail;
  std::string boot_active_language;

  std::uint64_t audio_blocks = 0;
  std::uint64_t audio_nonzero_blocks = 0;
  std::uint64_t audio_frames = 0;
  std::uint64_t audio_one_shots = 0;
  std::uint64_t audio_voices_started = 0;
  std::uint64_t audio_voices_finished = 0;
  double audio_peak = 0.0;

  std::string backend = "software";
  std::uint32_t width = 0;
  std::uint32_t height = 0;
  std::uint64_t render_frames = 0;
  std::uint64_t render_draw_calls = 0;
  std::uint64_t render_triangles = 0;
  std::uint64_t scene_frames = 0;
  std::string framebuffer_sha256 = "-";
  std::uint32_t framebuffer_width = 0;
  std::uint32_t framebuffer_height = 0;

  bool persistence_disk = false;
  std::uint64_t save_store_loads = 0;
  std::uint64_t save_store_saves = 0;
  std::string last_save_detail;

  bool video_manifest_checked = false;
  bool video_manifest_ok = false;
  std::uint64_t video_manifest_videos = 0;
  std::string video_manifest_sha256 = "-";

  std::uint64_t rng_draws = 0;
  std::string trace_text_sha256 = "-";
};

class ParityTraceEmitter final : public dg::core::StateObserver {
 public:
  explicit ParityTraceEmitter(ParityTraceHeader header);

  const std::string& schema() const { return schema_; }
  std::uint64_t record_count() const { return seq_; }

  // StateObserver hooks. on_transition emits state_transition and, when the
  // top state changed, a screen record. on_event / on_render are intentionally
  // not traced in v1.
  void on_transition(dg::core::StateMachine& sm, dg::core::TransitionKind kind,
                     const dg::core::State* subject,
                     const dg::core::State* replaced,
                     std::size_t depth_before, std::size_t depth_after,
                     bool rejected) override;

  void record_input(std::uint64_t tick, const dg::input::RawInputFrame& raw,
                    const dg::input::FrameState& state);
  void record_audio_cue(std::uint64_t tick, const std::string& cue,
                        const std::string& channel = "ui");
  void record_score(std::uint64_t tick, std::uint64_t value, std::int64_t delta);
  void record_rng_draw(std::uint64_t tick, const std::string& stream,
                       std::uint64_t draw_index, std::uint64_t value);
  void record_video_cue(std::uint64_t tick, const std::string& action,
                        const std::string& uri, const std::string& variant,
                        const std::string& state, const std::string& detail,
                        std::uint64_t boot_seq = 0);
  void record_save_event(std::uint64_t tick, const std::string& scope,
                         const std::string& slot, const std::string& state,
                         const std::string& detail, std::uint64_t save_writes,
                         std::uint64_t boot_seq = 0);
  // Consumes BootFlow trace entries starting at start_index, emitting
  // video_cue for the notice Fam clip (play_notice_media /
  // notice_media_finished / notice_media_failed / skipped notice), for the
  // localized logo (play_media / logo_finished / skipped logo) and save_event
  // for BootFlow save entries. Returns the new consumed cursor.
  std::size_t record_boot_entries(
      const std::vector<dg::gameplay::boot::BootTraceEntry>& entries,
      std::size_t start_index, std::uint64_t save_writes);

  // Appends the final summary record (tick = ticks_run) and returns the whole
  // JSONL document. May be called once.
  std::string finish(const ParityTraceSummary& summary);

 private:
  void emit(const std::string& type, std::uint64_t tick, ParityJsonObject fields);

  std::string schema_ = "dg-parity-trace-v1";
  std::uint64_t seq_ = 0;
  std::uint64_t last_screen_state_seq_ = 0;
  std::string last_top_;
  std::string last_video_uri_;
  std::string last_video_variant_;
  std::string notice_video_uri_;
  bool notice_video_active_ = false;
  std::map<std::string, std::uint64_t> counts_;
  std::string document_;
};

}  // namespace dg::app
