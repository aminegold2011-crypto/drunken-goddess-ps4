#include "runtime/parity_trace.h"

#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <iomanip>
#include <locale>
#include <map>
#include <sstream>
#include <string>
#include <utility>
#include <variant>
#include <vector>

#include "input/actions.hpp"
#include "runtime/input_script.h"

namespace dg::app {
namespace {

using JsonValue = ParityJsonValue;
using JsonArray = ParityJsonArray;
using JsonObject = ParityJsonObject;

std::string format_number(double value) {
  if (!std::isfinite(value)) {
    return "0";
  }
  std::ostringstream os;
  os.imbue(std::locale::classic());
  os << std::fixed << std::setprecision(6) << value;
  std::string text = os.str();
  const std::size_t dot = text.find('.');
  if (dot != std::string::npos) {
    std::size_t end = text.size();
    while (end > dot + 1 && text[end - 1] == '0') {
      --end;
    }
    if (end == dot + 1) {
      --end;
    }
    text.resize(end);
  }
  if (text == "-0") {
    text = "0";
  }
  return text;
}

std::string escape_string(const std::string& text) {
  std::string out;
  out.reserve(text.size() + 2);
  out.push_back('"');
  for (const unsigned char c : text) {
    switch (c) {
      case '"': out += "\\\""; break;
      case '\\': out += "\\\\"; break;
      case '\b': out += "\\b"; break;
      case '\f': out += "\\f"; break;
      case '\n': out += "\\n"; break;
      case '\r': out += "\\r"; break;
      case '\t': out += "\\t"; break;
      default:
        if (c < 0x20) {
          char buf[7];
          std::snprintf(buf, sizeof(buf), "\\u%04x", static_cast<unsigned>(c));
          out += buf;
        } else {
          out.push_back(static_cast<char>(c));
        }
        break;
    }
  }
  out.push_back('"');
  return out;
}

void serialize_value(const JsonValue& value, std::string& out) {
  if (std::holds_alternative<std::nullptr_t>(value.value)) {
    out += "null";
  } else if (const auto* b = std::get_if<bool>(&value.value)) {
    out += *b ? "true" : "false";
  } else if (const auto* i = std::get_if<std::int64_t>(&value.value)) {
    out += std::to_string(*i);
  } else if (const auto* u = std::get_if<std::uint64_t>(&value.value)) {
    out += std::to_string(*u);
  } else if (const auto* d = std::get_if<double>(&value.value)) {
    out += format_number(*d);
  } else if (const auto* s = std::get_if<std::string>(&value.value)) {
    out += escape_string(*s);
  } else if (const auto* arr = std::get_if<JsonArray>(&value.value)) {
    out.push_back('[');
    for (std::size_t i = 0; i < arr->size(); ++i) {
      if (i != 0) {
        out.push_back(',');
      }
      serialize_value((*arr)[i], out);
    }
    out.push_back(']');
  } else if (const auto* obj = std::get_if<JsonObject>(&value.value)) {
    out.push_back('{');
    bool first = true;
    for (const auto& entry : *obj) {
      if (!first) {
        out.push_back(',');
      }
      first = false;
      out += escape_string(entry.first);
      out.push_back(':');
      serialize_value(entry.second, out);
    }
    out.push_back('}');
  }
}

std::string serialize_object(const JsonObject& obj) {
  std::string out;
  serialize_value(JsonValue(obj), out);
  return out;
}

JsonArray string_array(const std::vector<std::string>& items) {
  JsonArray arr;
  arr.reserve(items.size());
  for (const std::string& item : items) {
    arr.emplace_back(item);
  }
  return arr;
}

JsonArray stick_array(float x, float y) {
  return JsonArray{JsonValue(static_cast<double>(x)), JsonValue(static_cast<double>(y))};
}

JsonArray stick_magnitude_array(const dg::input::ActionState& state) {
  return JsonArray{JsonValue(static_cast<double>(state.x)),
                   JsonValue(static_cast<double>(state.y)),
                   JsonValue(static_cast<double>(state.magnitude))};
}

std::string transition_kind_name(dg::core::TransitionKind kind) {
  switch (kind) {
    case dg::core::TransitionKind::Push: return "push";
    case dg::core::TransitionKind::Pop: return "pop";
    case dg::core::TransitionKind::Replace: return "replace";
    case dg::core::TransitionKind::Clear: return "clear";
  }
  return "unknown";
}

std::string parse_detail_token(const std::string& detail, const std::string& key) {
  const std::string needle = key + "=";
  std::size_t start = 0;
  while (start < detail.size()) {
    std::size_t end = detail.find(' ', start);
    if (end == std::string::npos) {
      end = detail.size();
    }
    const std::string token = detail.substr(start, end - start);
    if (token.rfind(needle, 0) == 0) {
      return token.substr(needle.size());
    }
    start = end + 1;
  }
  return std::string();
}

}  // namespace

ParityTraceEmitter::ParityTraceEmitter(ParityTraceHeader header) {
  JsonObject obj;
  obj["backend"] = header.backend;
  obj["fixed_dt"] = header.fixed_dt;
  obj["height"] = header.height;
  obj["input_script_frames"] = header.input_script_frames;
  obj["input_script_sha256"] = header.input_script_sha256;
  obj["producer"] = header.producer;
  obj["scenario"] = header.scenario;
  obj["seed"] = header.seed;
  obj["source"] = header.source;
  obj["synthetic"] = header.synthetic;
  obj["ticks_requested"] = header.ticks_requested;
  obj["width"] = header.width;
  const std::string line = serialize_object(
      [&]() {
        JsonObject record;
        record["schema"] = schema_;
        record["seq"] = seq_;
        record["tick"] = std::uint64_t{0};
        record["type"] = std::string("header");
        for (auto& entry : obj) {
          record[entry.first] = std::move(entry.second);
        }
        return record;
      }());
  document_ = line;
  document_.push_back('\n');
  ++seq_;
  ++counts_["header"];
  last_top_ = "\x01unset";
}

void ParityTraceEmitter::emit(const std::string& type, std::uint64_t tick,
                              JsonObject fields) {
  fields["schema"] = schema_;
  fields["seq"] = seq_;
  fields["tick"] = tick;
  fields["type"] = type;
  document_ += serialize_object(fields);
  document_.push_back('\n');
  ++seq_;
  ++counts_[type];
}

void ParityTraceEmitter::on_transition(dg::core::StateMachine& sm,
                                       dg::core::TransitionKind kind,
                                       const dg::core::State* subject,
                                       const dg::core::State* replaced,
                                       std::size_t depth_before,
                                       std::size_t depth_after, bool rejected) {
  const std::uint64_t tick = sm.tick_index();
  const std::string state = subject != nullptr ? std::string(subject->name()) : "-";
  const std::string replaced_name =
      replaced != nullptr ? std::string(replaced->name()) : "-";
  const std::string top = sm.top_name().empty() ? "-" : std::string(sm.top_name());

  JsonObject record;
  record["depth_after"] = static_cast<std::uint64_t>(depth_after);
  record["depth_before"] = static_cast<std::uint64_t>(depth_before);
  record["kind"] = transition_kind_name(kind);
  record["rejected"] = rejected;
  record["replaced"] = replaced_name;
  record["stack"] = string_array(sm.stack_names());
  record["state"] = state;
  record["top"] = top;
  emit("state_transition", tick, std::move(record));

  if (!rejected && top != last_top_) {
    last_top_ = top;
    JsonObject screen;
    screen["screen"] = top;
    screen["stack"] = string_array(sm.stack_names());
    screen["top"] = top;
    emit("screen", tick, std::move(screen));
    last_screen_state_seq_ = seq_ - 1;
  }
}

void ParityTraceEmitter::record_input(std::uint64_t tick,
                                      const dg::input::RawInputFrame& raw,
                                      const dg::input::FrameState& state) {
  std::vector<std::string> keys;
  for (std::size_t i = 0; i < static_cast<std::size_t>(dg::input::Key::Count); ++i) {
    const auto key = static_cast<dg::input::Key>(i);
    if (raw.keyboard.is_down(key)) {
      keys.emplace_back(script_key_name(key));
    }
  }
  const std::vector<std::string> pad_buttons = raw_pad_button_ids(raw.gamepad);

  const bool keyboard_active = raw.keyboard.bits != 0;
  const bool pad_active = raw.gamepad.connected || raw.gamepad.has_any_input();
  std::string source = "none";
  if (keyboard_active && pad_active) {
    source = "keyboard+gamepad";
  } else if (keyboard_active) {
    source = "keyboard";
  } else if (pad_active) {
    source = "gamepad";
  }

  std::vector<std::string> held;
  std::vector<std::string> just_pressed;
  std::vector<std::string> just_released;
  std::vector<std::string> repeated;
  for (const dg::input::LogicalAction action : dg::input::kAllLogicalActions) {
    const dg::input::ActionState& action_state = state.action(action);
    const std::string name = dg::input::logical_action_name(action);
    if (action_state.held) {
      held.push_back(name);
    }
    if (action_state.just_pressed) {
      just_pressed.push_back(name);
    }
    if (action_state.just_released) {
      just_released.push_back(name);
    }
    if (action_state.repeated) {
      repeated.push_back(name);
    }
  }

  JsonObject record;
  record["action_set"] = std::string(dg::input::action_set_name(state.action_set));
  record["camera_stick"] =
      stick_magnitude_array(state.action(dg::input::LogicalAction::CameraStick));
  record["connected"] = raw.gamepad.connected;
  record["frame_index"] = state.frame_index;
  record["held"] = string_array(held);
  record["just_pressed"] = string_array(just_pressed);
  record["just_released"] = string_array(just_released);
  record["keys"] = string_array(keys);
  record["left_stick"] = stick_array(raw.gamepad.left_stick.x, raw.gamepad.left_stick.y);
  record["move_stick"] =
      stick_magnitude_array(state.action(dg::input::LogicalAction::MoveStick));
  record["pad_buttons"] = string_array(pad_buttons);
  record["repeated"] = string_array(repeated);
  record["right_stick"] = stick_array(raw.gamepad.right_stick.x, raw.gamepad.right_stick.y);
  record["source"] = source;
  record["triggers"] =
      JsonArray{JsonValue(static_cast<double>(raw.gamepad.left_trigger)),
                JsonValue(static_cast<double>(raw.gamepad.right_trigger))};
  emit("input", tick, std::move(record));
}

void ParityTraceEmitter::record_audio_cue(std::uint64_t tick, const std::string& cue,
                                          const std::string& channel) {
  JsonObject record;
  record["channel"] = channel;
  record["cue"] = cue;
  emit("audio_cue", tick, std::move(record));
}

void ParityTraceEmitter::record_score(std::uint64_t tick, std::uint64_t value,
                                      std::int64_t delta) {
  JsonObject record;
  record["delta"] = delta;
  record["value"] = value;
  emit("score", tick, std::move(record));
}

void ParityTraceEmitter::record_rng_draw(std::uint64_t tick, const std::string& stream,
                                         std::uint64_t draw_index,
                                         std::uint64_t value) {
  JsonObject record;
  record["draw"] = draw_index;
  record["stream"] = stream;
  record["value"] = std::to_string(value);
  emit("rng", tick, std::move(record));
}

void ParityTraceEmitter::record_video_cue(std::uint64_t tick, const std::string& action,
                                          const std::string& uri,
                                          const std::string& variant,
                                          const std::string& state,
                                          const std::string& detail,
                                          std::uint64_t boot_seq) {
  JsonObject record;
  record["action"] = action;
  record["boot_seq"] = boot_seq;
  record["detail"] = detail;
  record["state"] = state;
  record["uri"] = uri;
  record["variant"] = variant;
  emit("video_cue", tick, std::move(record));
}

void ParityTraceEmitter::record_save_event(std::uint64_t tick, const std::string& scope,
                                           const std::string& slot,
                                           const std::string& state,
                                           const std::string& detail,
                                           std::uint64_t save_writes,
                                           std::uint64_t boot_seq) {
  JsonObject record;
  record["boot_seq"] = boot_seq;
  record["detail"] = detail;
  record["save_writes"] = save_writes;
  record["scope"] = scope;
  record["slot"] = slot;
  record["state"] = state;
  emit("save_event", tick, std::move(record));
}

std::size_t ParityTraceEmitter::record_boot_entries(
    const std::vector<dg::gameplay::boot::BootTraceEntry>& entries,
    std::size_t start_index, std::uint64_t save_writes) {
  std::size_t index = start_index;
  for (; index < entries.size(); ++index) {
    const dg::gameplay::boot::BootTraceEntry& entry = entries[index];
    if (entry.action == "play_notice_media") {
      notice_video_uri_ = parse_detail_token(entry.detail, "uri");
      notice_video_active_ = true;
      record_video_cue(entry.tick, "play", notice_video_uri_, "FAM",
                       entry.state, entry.detail, entry.sequence);
    } else if (entry.action == "notice_media_finished") {
      if (notice_video_active_) {
        record_video_cue(entry.tick, "complete", notice_video_uri_, "FAM",
                         entry.state, entry.detail, entry.sequence);
        notice_video_active_ = false;
      }
    } else if (entry.action == "notice_media_failed") {
      if (notice_video_active_) {
        record_video_cue(entry.tick, "stop", notice_video_uri_, "FAM",
                         entry.state, entry.detail, entry.sequence);
        notice_video_active_ = false;
      }
    } else if (entry.action == "skip" && entry.state == "boot_notice") {
      if (notice_video_active_) {
        record_video_cue(entry.tick, "stop", notice_video_uri_, "FAM",
                         entry.state, entry.detail, entry.sequence);
        notice_video_active_ = false;
      }
    } else if (entry.action == "play_media") {
      last_video_uri_ = parse_detail_token(entry.detail, "uri");
      last_video_variant_ = parse_detail_token(entry.detail, "variant");
      record_video_cue(entry.tick, "play", last_video_uri_, last_video_variant_,
                       entry.state, entry.detail, entry.sequence);
    } else if (entry.action == "logo_finished") {
      record_video_cue(entry.tick, "complete", last_video_uri_, last_video_variant_,
                       entry.state, entry.detail, entry.sequence);
    } else if (entry.action == "skip" && entry.state == "boot_logo") {
      record_video_cue(entry.tick, "stop", last_video_uri_, last_video_variant_,
                       entry.state, entry.detail, entry.sequence);
    } else if (entry.action == "save") {
      record_save_event(entry.tick, "boot_system", "system", entry.state, entry.detail,
                        save_writes, entry.sequence);
    }
  }
  return index;
}

std::string ParityTraceEmitter::finish(const ParityTraceSummary& summary) {
  JsonObject audio;
  audio["blocks"] = summary.audio_blocks;
  audio["frames"] = summary.audio_frames;
  audio["nonzero_blocks"] = summary.audio_nonzero_blocks;
  audio["one_shots"] = summary.audio_one_shots;
  audio["peak"] = summary.audio_peak;
  audio["voices_finished"] = summary.audio_voices_finished;
  audio["voices_started"] = summary.audio_voices_started;

  JsonObject boot;
  boot["active_language"] = summary.boot_active_language;
  boot["error_code"] = summary.boot_error_code;
  boot["error_detail"] = summary.boot_error_detail;
  boot["flow_persisted"] = summary.boot_flow_persisted;
  boot["phase"] = summary.boot_phase;
  boot["save_writes"] = summary.boot_save_writes;
  boot["title_reached"] = summary.boot_title_reached;
  boot["trace_entries"] = summary.boot_trace_entries;
  boot["trace_hash"] = summary.boot_trace_hash;

  JsonObject counts;
  counts["confirms"] = summary.confirms;
  counts["cancels"] = summary.cancels;
  counts["gameplay_ticks"] = summary.gameplay_ticks;
  counts["pause_opens"] = summary.pause_opens;
  counts["settings_opens"] = summary.settings_opens;
  counts["title_actions"] = summary.title_actions;

  JsonObject hashes;
  hashes["boot_trace_hash"] = summary.boot_trace_hash;
  hashes["framebuffer_sha256"] = summary.framebuffer_sha256;
  hashes["trace_text_sha256"] = summary.trace_text_sha256;

  JsonObject render;
  render["backend"] = summary.backend;
  render["draw_calls"] = summary.render_draw_calls;
  render["framebuffer_height"] = summary.framebuffer_height;
  render["framebuffer_sha256"] = summary.framebuffer_sha256;
  render["framebuffer_width"] = summary.framebuffer_width;
  render["frames"] = summary.render_frames;
  render["height"] = summary.height;
  render["scene_frames"] = summary.scene_frames;
  render["triangles"] = summary.render_triangles;
  render["width"] = summary.width;

  JsonObject save;
  save["kind"] = summary.persistence_disk ? "disk" : "memory";
  save["last_detail"] = summary.last_save_detail;
  save["loads"] = summary.save_store_loads;
  save["saves"] = summary.save_store_saves;

  JsonObject video;
  video["manifest_checked"] = summary.video_manifest_checked;
  video["manifest_ok"] = summary.video_manifest_ok;
  video["manifest_sha256"] = summary.video_manifest_sha256;
  video["videos"] = summary.video_manifest_videos;

  JsonObject record_counts;
  std::uint64_t recorded = 0;
  for (const auto& entry : counts_) {
    record_counts[entry.first] = entry.second;
    recorded += entry.second;
  }
  record_counts["summary"] = std::uint64_t{1};

  JsonObject record;
  record["audio"] = audio;
  record["boot"] = boot;
  record["counts"] = counts;
  record["entered_gameplay"] = summary.entered_gameplay;
  record["final_stack"] = summary.final_stack;
  record["final_state"] = summary.final_state;
  record["hashes"] = hashes;
  record["last_title_action"] = summary.last_title_action;
  record["last_ui_event"] = summary.last_ui_event;
  record["opened_pause"] = summary.opened_pause;
  record["opened_settings"] = summary.opened_settings;
  record["quit"] = summary.quit_requested;
  record["record_counts"] = record_counts;
  record["records_total"] = recorded + 1;
  record["render"] = render;
  record["rng_draws"] = summary.rng_draws;
  record["save"] = save;
  record["score"] = summary.score;
  record["ticks_requested"] = summary.ticks_requested;
  record["ticks_run"] = summary.ticks_run;
  record["video"] = video;
  emit("summary", summary.ticks_run, std::move(record));
  return document_;
}

}  // namespace dg::app
