// Fam runtime manifest parser + data model helpers (task g04).
//
// The compact manifest (analysis/gameplay/fam_runtime_manifest.json) is
// produced deterministically from b11's fam_animations.json by
// tools/gameplay/build_fam_runtime_manifest.py. Parsing uses the existing
// dg::text::parse_json reader (strict JSON, UTF-8, duplicate-key rejection).
#include "gameplay/fam_runtime.h"

#include <algorithm>
#include <cmath>
#include <fstream>
#include <limits>
#include <map>
#include <set>
#include <utility>

#include "text/json_lite.h"

namespace dg::gameplay::fam {
namespace {

using dg::text::JsonValue;

std::string child(const std::string& base, const std::string& key) {
  if (base.empty()) {
    return key;
  }
  return base + "." + key;
}

[[noreturn]] void fail(const std::string& src, const std::string& path,
                       const std::string& message) {
  throw FamManifestError(src + ": " + path + ": " + message);
}

const JsonValue& expect_object(const JsonValue& v, const std::string& src,
                               const std::string& path) {
  if (!v.is_object()) {
    fail(src, path, "expected object");
  }
  return v;
}

const JsonValue& expect_array(const JsonValue& v, const std::string& src,
                              const std::string& path) {
  if (!v.is_array()) {
    fail(src, path, "expected array");
  }
  return v;
}

std::string read_string(const JsonValue& v, const std::string& src,
                        const std::string& path) {
  if (!v.is_string()) {
    fail(src, path, "expected string");
  }
  return v.string_value;
}

double read_number(const JsonValue& v, const std::string& src,
                   const std::string& path) {
  if (!v.is_number()) {
    fail(src, path, "expected number");
  }
  if (!std::isfinite(v.number_value)) {
    fail(src, path, "number must be finite");
  }
  return v.number_value;
}

bool read_bool(const JsonValue& v, const std::string& src,
               const std::string& path) {
  if (!v.is_bool()) {
    fail(src, path, "expected bool");
  }
  return v.bool_value;
}

std::int64_t read_int(const JsonValue& v, const std::string& src,
                      const std::string& path) {
  const double n = read_number(v, src, path);
  if (std::floor(n) != n) {
    fail(src, path, "expected integer");
  }
  if (n < static_cast<double>(std::numeric_limits<std::int64_t>::min()) ||
      n > static_cast<double>(std::numeric_limits<std::int64_t>::max())) {
    fail(src, path, "integer out of range");
  }
  return static_cast<std::int64_t>(n);
}

std::uint32_t read_u32(const JsonValue& v, const std::string& src,
                       const std::string& path) {
  const std::int64_t n = read_int(v, src, path);
  if (n < 0 ||
      static_cast<std::uint64_t>(n) > std::numeric_limits<std::uint32_t>::max()) {
    fail(src, path, "expected unsigned 32-bit integer");
  }
  return static_cast<std::uint32_t>(n);
}

const JsonValue* find_member(const JsonValue& obj, const char* key,
                             const std::string& src,
                             const std::string& path) {
  if (!obj.is_object()) {
    fail(src, path, "expected object");
  }
  return obj.find(key);
}

std::string member_string(const JsonValue& obj, const char* key,
                          const std::string& src, const std::string& path,
                          bool required, const std::string& def = {}) {
  const JsonValue* v = find_member(obj, key, src, path);
  if (v == nullptr || v->is_null()) {
    if (required) {
      fail(src, child(path, key), "missing required string");
    }
    return def;
  }
  return read_string(*v, src, child(path, key));
}

double member_number(const JsonValue& obj, const char* key,
                     const std::string& src, const std::string& path,
                     bool required, double def = 0.0) {
  const JsonValue* v = find_member(obj, key, src, path);
  if (v == nullptr || v->is_null()) {
    if (required) {
      fail(src, child(path, key), "missing required number");
    }
    return def;
  }
  return read_number(*v, src, child(path, key));
}

bool member_bool(const JsonValue& obj, const char* key, const std::string& src,
                 const std::string& path, bool required, bool def = false) {
  const JsonValue* v = find_member(obj, key, src, path);
  if (v == nullptr || v->is_null()) {
    if (required) {
      fail(src, child(path, key), "missing required bool");
    }
    return def;
  }
  return read_bool(*v, src, child(path, key));
}

std::optional<bool> member_nullable_bool(const JsonValue& obj, const char* key,
                                         const std::string& src,
                                         const std::string& path,
                                         bool required) {
  const JsonValue* v = find_member(obj, key, src, path);
  if (v == nullptr) {
    if (required) {
      fail(src, child(path, key), "missing required bool/null");
    }
    return std::nullopt;
  }
  if (v->is_null()) {
    return std::nullopt;
  }
  return read_bool(*v, src, child(path, key));
}

std::uint32_t member_u32(const JsonValue& obj, const char* key,
                         const std::string& src, const std::string& path,
                         bool required, std::uint32_t def = 0) {
  const JsonValue* v = find_member(obj, key, src, path);
  if (v == nullptr || v->is_null()) {
    if (required) {
      fail(src, child(path, key), "missing required integer");
    }
    return def;
  }
  return read_u32(*v, src, child(path, key));
}

std::int64_t member_int(const JsonValue& obj, const char* key,
                        const std::string& src, const std::string& path,
                        bool required, std::int64_t def = 0) {
  const JsonValue* v = find_member(obj, key, src, path);
  if (v == nullptr || v->is_null()) {
    if (required) {
      fail(src, child(path, key), "missing required integer");
    }
    return def;
  }
  return read_int(*v, src, child(path, key));
}

const JsonValue& member_object(const JsonValue& obj, const char* key,
                               const std::string& src,
                               const std::string& path) {
  const JsonValue* v = find_member(obj, key, src, path);
  if (v == nullptr || v->is_null()) {
    fail(src, child(path, key), "missing required object");
  }
  return expect_object(*v, src, child(path, key));
}

const JsonValue* optional_object_member(const JsonValue& obj, const char* key,
                                        const std::string& src,
                                        const std::string& path) {
  const JsonValue* v = find_member(obj, key, src, path);
  if (v == nullptr || v->is_null()) {
    return nullptr;
  }
  return &expect_object(*v, src, child(path, key));
}

const JsonValue& member_array(const JsonValue& obj, const char* key,
                              const std::string& src, const std::string& path,
                              bool required) {
  const JsonValue* v = find_member(obj, key, src, path);
  if (v == nullptr || v->is_null()) {
    if (required) {
      fail(src, child(path, key), "missing required array");
    }
    static const JsonValue empty_array = [] {
      JsonValue value;
      value.type = dg::text::JsonType::Array;
      return value;
    }();
    return empty_array;
  }
  return expect_array(*v, src, child(path, key));
}

// loop_raw is a JSON string for media backends ("Enabled"/"Disabled"/
// "UseMediaPlayerSetting") and a JSON bool for flipbook backends.
std::string member_loop_raw(const JsonValue& obj, const char* key,
                            const std::string& src, const std::string& path) {
  const JsonValue* v = find_member(obj, key, src, path);
  if (v == nullptr || v->is_null()) {
    return {};
  }
  if (v->is_string()) {
    return v->string_value;
  }
  if (v->is_bool()) {
    return v->bool_value ? "true" : "false";
  }
  fail(src, child(path, key), "expected string, bool or null");
}

std::vector<std::string> read_string_array(const JsonValue& arr,
                                           const std::string& src,
                                           const std::string& path) {
  expect_array(arr, src, path);
  std::vector<std::string> out;
  out.reserve(arr.array_items.size());
  for (std::size_t i = 0; i < arr.array_items.size(); ++i) {
    out.push_back(read_string(arr.array_items[i], src,
                              path + "[" + std::to_string(i) + "]"));
  }
  return out;
}

std::vector<int> read_int_array(const JsonValue& arr, const std::string& src,
                                const std::string& path) {
  expect_array(arr, src, path);
  std::vector<int> out;
  out.reserve(arr.array_items.size());
  for (std::size_t i = 0; i < arr.array_items.size(); ++i) {
    out.push_back(static_cast<int>(read_int(
        arr.array_items[i], src, path + "[" + std::to_string(i) + "]")));
  }
  return out;
}

Backend parse_backend(const std::string& raw, const std::string& src,
                      const std::string& path) {
  if (raw == "media") {
    return Backend::Media;
  }
  if (raw == "flipbook") {
    return Backend::Flipbook;
  }
  fail(src, path, "unknown backend '" + raw + "' (expected media or flipbook)");
}

LoopSource parse_loop_source(const std::string& raw) {
  if (raw == "media_da_enabled") {
    return LoopSource::MediaDaEnabled;
  }
  if (raw == "media_da_disabled") {
    return LoopSource::MediaDaDisabled;
  }
  if (raw == "media_player_setting_unresolved") {
    return LoopSource::MediaPlayerSettingUnresolved;
  }
  if (raw == "flipbook_b_looping") {
    return LoopSource::FlipbookLooping;
  }
  return LoopSource::Unknown;
}

ModifierKind parse_modifier_kind(const std::string& class_name) {
  if (class_name == "BP_FamAnim_Offset_C") {
    return ModifierKind::Offset;
  }
  if (class_name == "BP_FamAnim_Timeline_C") {
    return ModifierKind::Timeline;
  }
  if (class_name == "BCS_FamAnimationObject_DisplayTransform") {
    return ModifierKind::DisplayTransform;
  }
  if (class_name == "BP_FamAnim_RunEventScript_C") {
    return ModifierKind::RunEventScript;
  }
  if (class_name == "BP_FamAnim_DrinkStrong_C_C") {
    return ModifierKind::DrinkStrong;
  }
  return ModifierKind::Unknown;
}

FamModifier parse_modifier(const JsonValue& value, const std::string& src,
                           const std::string& path) {
  expect_object(value, src, path);
  FamModifier mod;
  mod.class_name = member_string(value, "class", src, path, true);
  mod.kind = parse_modifier_kind(mod.class_name);
  switch (mod.kind) {
    case ModifierKind::Offset:
      mod.offset_x = member_number(value, "offset_x", src, path, false, 0.0);
      mod.offset_y = member_number(value, "offset_y", src, path, false, 0.0);
      mod.offset_z = member_number(value, "offset_z", src, path, false, 0.0);
      break;
    case ModifierKind::Timeline:
      mod.curve_vector = member_string(value, "curve_vector", src, path, false);
      mod.timeline_loop = member_bool(value, "loop", src, path, false, false);
      mod.keep_alive =
          member_bool(value, "keep_alive", src, path, false, false);
      break;
    case ModifierKind::DisplayTransform:
      mod.start_time = member_number(value, "start_time", src, path, false, 0.0);
      mod.blend_in_time =
          member_number(value, "blend_in_time", src, path, false, 0.0);
      mod.scale_multiplier =
          member_number(value, "scale_multiplier", src, path, false, 1.0);
      mod.offset_x = member_number(value, "offset_x", src, path, false, 0.0);
      mod.offset_y = member_number(value, "offset_y", src, path, false, 0.0);
      mod.offset_z = member_number(value, "offset_z", src, path, false, 0.0);
      mod.bring_to_front =
          member_bool(value, "bring_to_front", src, path, false, false);
      mod.keep_alive =
          member_bool(value, "keep_alive", src, path, false, false);
      break;
    case ModifierKind::RunEventScript:
      mod.event_script = member_string(value, "event_script", src, path, false);
      break;
    case ModifierKind::DrinkStrong:
    case ModifierKind::Unknown:
      break;
  }
  return mod;
}

FamAnimation parse_animation(const JsonValue& value, const std::string& src,
                             const std::string& path) {
  expect_object(value, src, path);
  FamAnimation anim;
  anim.name = member_string(value, "name", src, path, true);
  anim.package_path = member_string(value, "package_path", src, path, false);
  anim.phase = member_string(value, "phase", src, path, false);
  anim.phase_key = member_string(value, "phase_key", src, path, false);
  anim.variant = member_string(value, "variant", src, path, false);
  anim.character_type = member_string(value, "character_type", src, path, false);
  anim.suffix = member_string(value, "suffix", src, path, false);
  anim.sequence_index = member_u32(value, "sequence_index", src, path, false, 0);
  const std::string backend_raw =
      member_string(value, "backend", src, path, true);
  anim.backend = parse_backend(backend_raw, src, child(path, "backend"));
  anim.media_source = member_string(value, "media_source", src, path, false);
  if (const JsonValue* fb = optional_object_member(value, "flipbook", src, path)) {
    anim.has_flipbook = true;
    const std::string fb_path = child(path, "flipbook");
    anim.flipbook.front = member_string(*fb, "front", src, fb_path, true);
    anim.flipbook.back = member_string(*fb, "back", src, fb_path, false);
    anim.flipbook.loop = member_bool(*fb, "loop", src, fb_path, false, false);
    anim.flipbook.keep_loaded =
        member_bool(*fb, "keep_loaded", src, fb_path, false, false);
    anim.flipbook.front_frames =
        member_u32(*fb, "front_frames", src, fb_path, false, 0);
    anim.flipbook.back_frames =
        member_u32(*fb, "back_frames", src, fb_path, false, 0);
    anim.flipbook.front_duration_seconds =
        member_number(*fb, "front_duration_seconds", src, fb_path, false, 0.0);
    anim.flipbook.back_duration_seconds =
        member_number(*fb, "back_duration_seconds", src, fb_path, false, 0.0);
  }
  anim.loop = member_bool(value, "loop", src, path, true);
  anim.loop_source = parse_loop_source(
      member_string(value, "loop_source", src, path, false));
  anim.loop_raw = member_loop_raw(value, "loop_raw", src, path);
  const std::optional<bool> reopen =
      member_nullable_bool(value, "reopen_on_replay", src, path, false);
  if (reopen.has_value()) {
    anim.has_reopen_on_replay = true;
    anim.reopen_on_replay = *reopen;
  }
  anim.duration_seconds =
      member_number(value, "duration_seconds", src, path, false, 0.0);
  if (anim.duration_seconds < 0.0) {
    fail(src, child(path, "duration_seconds"), "duration must be >= 0");
  }
  if (const JsonValue* script = optional_object_member(value, "script", src, path)) {
    anim.has_script = true;
    const std::string script_path = child(path, "script");
    anim.script_name = member_string(*script, "name", src, script_path, true);
    anim.script_package_path =
        member_string(*script, "package_path", src, script_path, false);
  }
  anim.referenced_by_script_path =
      member_bool(value, "referenced_by_script_path", src, path, false, false);
  const JsonValue& mods = member_array(value, "modifiers", src, path, false);
  for (std::size_t i = 0; i < mods.array_items.size(); ++i) {
    anim.modifiers.push_back(parse_modifier(
        mods.array_items[i], src, child(path, "modifiers") + "[" +
                                       std::to_string(i) + "]"));
  }
  return anim;
}

FamMediaSource parse_media_source(const JsonValue& value,
                                  const std::string& src,
                                  const std::string& path) {
  expect_object(value, src, path);
  FamMediaSource media;
  media.name = member_string(value, "name", src, path, true);
  media.file_path = member_string(value, "file_path", src, path, false);
  media.mp4_filename = member_string(value, "mp4_filename", src, path, false);
  media.width = member_u32(value, "width", src, path, false, 0);
  media.height = member_u32(value, "height", src, path, false, 0);
  media.fps = member_number(value, "fps", src, path, false, 0.0);
  media.fps_fraction = member_string(value, "fps_fraction", src, path, false);
  media.frame_count = member_u32(value, "frame_count", src, path, false, 0);
  media.duration_seconds =
      member_number(value, "duration_seconds", src, path, false, 0.0);
  media.profile_level =
      member_string(value, "profile_level", src, path, false);
  media.pixel_format = member_string(value, "pixel_format", src, path, false);
  const std::int64_t bytes = member_int(value, "bytes", src, path, false, 0);
  media.bytes = bytes < 0 ? 0 : static_cast<std::uint64_t>(bytes);
  media.sha256 = member_string(value, "sha256", src, path, false);
  media.has_audio = member_bool(value, "has_audio", src, path, false, false);
  media.audio_streams = member_u32(value, "audio_streams", src, path, false, 0);
  media.faststart = member_bool(value, "faststart", src, path, false, false);
  media.ps4_action = member_string(value, "ps4_action", src, path, false);
  media.filename_mismatch =
      member_bool(value, "filename_mismatch", src, path, false, false);
  return media;
}

FamFlipbook parse_flipbook(const JsonValue& value, const std::string& src,
                           const std::string& path) {
  expect_object(value, src, path);
  FamFlipbook fb;
  fb.name = member_string(value, "name", src, path, true);
  fb.area = member_string(value, "area", src, path, false);
  fb.fps = member_number(value, "fps", src, path, false, 24.0);
  fb.fps_serialized = member_bool(value, "fps_serialized", src, path, false, false);
  fb.fps_default_used =
      member_bool(value, "fps_default_used", src, path, false, false);
  fb.num_frames = member_u32(value, "num_frames", src, path, false, 0);
  fb.duration_seconds =
      member_number(value, "duration_seconds", src, path, false, 0.0);
  fb.unique_sprite_count =
      member_u32(value, "unique_sprite_count", src, path, false, 0);
  const JsonValue& runs = member_array(value, "runs", src, path, true);
  for (std::size_t i = 0; i < runs.array_items.size(); ++i) {
    const std::string run_path =
        child(path, "runs") + "[" + std::to_string(i) + "]";
    const JsonValue& run_value = runs.array_items[i];
    expect_object(run_value, src, run_path);
    FamFlipbookRun run;
    run.sprite = member_string(run_value, "sprite", src, run_path, true);
    run.texture = member_string(run_value, "texture", src, run_path, true);
    run.frames = member_u32(run_value, "frames", src, run_path, true, 0);
    fb.runs.push_back(std::move(run));
  }
  return fb;
}

FamTrickCutInEntry parse_cutin(const JsonValue& value, const std::string& src,
                               const std::string& path) {
  expect_object(value, src, path);
  FamTrickCutInEntry entry;
  entry.enum_key = member_string(value, "enum_key", src, path, true);
  entry.enum_key_raw = member_string(value, "enum_key_raw", src, path, false);
  entry.flipbook = member_string(value, "flipbook", src, path, true);
  entry.flipbook_path = member_string(value, "flipbook_path", src, path, false);
  entry.is_double = member_bool(value, "is_double", src, path, false, false);
  entry.num_frames = member_u32(value, "num_frames", src, path, false, 0);
  entry.fps = member_number(value, "fps", src, path, false, 24.0);
  entry.duration_seconds =
      member_number(value, "duration_seconds", src, path, false, 0.0);
  entry.unique_sprite_count =
      member_u32(value, "unique_sprite_count", src, path, false, 0);
  entry.resolves = member_bool(value, "resolves", src, path, false, true);
  return entry;
}

FamSkillItem parse_skill_item(const JsonValue& value, const std::string& src,
                              const std::string& path) {
  expect_object(value, src, path);
  FamSkillItem item;
  item.id = static_cast<int>(member_int(value, "id", src, path, true));
  item.name = member_string(value, "name", src, path, false);
  item.cutin_category =
      member_string(value, "cutin_category", src, path, false);
  item.cutin_category_raw =
      member_string(value, "cutin_category_raw", src, path, false);
  // Recovered Fam skill fields (p08/p16): explicit manifest members win;
  // otherwise inherit the recovered cooked-data catalog values for this id.
  const RecoveredFamSkillItem* recovered =
      find_recovered_fam_skill_item(item.id);
  const int derived_category =
      item.cutin_category.empty()
          ? (recovered != nullptr ? recovered->cutin_category : 0)
          : fam_cutin_category_from_string(item.cutin_category);
  item.cutin_category_value = static_cast<int>(member_int(
      value, "cutin_category_value", src, path, false, derived_category));
  item.enabled = member_bool(
      value, "enabled", src, path, false,
      recovered != nullptr ? recovered->enabled : true);
  item.required_unlocked_special_drink_count = static_cast<int>(member_int(
      value, "required_unlocked_special_drink_count", src, path, false,
      recovered != nullptr ? recovered->required_unlocked_special_drink_count
                           : 0));
  const JsonValue* required_drinks =
      find_member(value, "required_unlocked_drink_ids", src, path);
  if (required_drinks != nullptr && !required_drinks->is_null()) {
    item.required_unlocked_drink_ids = read_int_array(
        expect_array(*required_drinks, src,
                     child(path, "required_unlocked_drink_ids")),
        src, child(path, "required_unlocked_drink_ids"));
  } else if (recovered != nullptr) {
    item.required_unlocked_drink_ids = recovered->required_unlocked_drink_ids;
  }
  item.required_fam_alcohol_percent = static_cast<int>(member_int(
      value, "required_fam_alcohol_percent", src, path, false,
      recovered != nullptr ? recovered->required_fam_alcohol_percent : 0));
  item.item_name_key = member_string(
      value, "item_name_key", src, path, false,
      recovered != nullptr ? recovered->item_name_key : std::string());
  const JsonValue& effects = member_array(value, "effects", src, path, false);
  for (std::size_t i = 0; i < effects.array_items.size(); ++i) {
    const std::string eff_path =
        child(path, "effects") + "[" + std::to_string(i) + "]";
    const JsonValue& eff_value = effects.array_items[i];
    expect_object(eff_value, src, eff_path);
    FamSkillEffect eff;
    eff.ability_class =
        member_string(eff_value, "ability_class", src, eff_path, false);
    eff.magnitude =
        member_number(eff_value, "magnitude", src, eff_path, false, 0.0);
    eff.resolves = member_bool(eff_value, "resolves", src, eff_path, false, true);
    item.effects.push_back(std::move(eff));
  }
  return item;
}

FamVec3 parse_vec3(const JsonValue& value, const std::string& src,
                   const std::string& path) {
  expect_object(value, src, path);
  FamVec3 out;
  out.x = member_number(value, "x", src, path, false, 0.0);
  out.y = member_number(value, "y", src, path, false, 0.0);
  out.z = member_number(value, "z", src, path, false, 0.0);
  return out;
}

FamCharacterRig parse_characters(const JsonValue& value, const std::string& src,
                                 const std::string& path) {
  expect_object(value, src, path);
  FamCharacterRig rig;
  rig.rig_asset = member_string(value, "rig_asset", src, path, false);
  rig.character_types =
      read_string_array(member_array(value, "character_types", src, path, false),
                        src, child(path, "character_types"));
  if (const JsonValue* loc =
          optional_object_member(value, "root_relative_location", src, path)) {
    rig.root_relative_location = parse_vec3(*loc, src, child(path, "root_relative_location"));
  }
  if (const JsonValue* scale =
          optional_object_member(value, "root_relative_scale", src, path)) {
    rig.root_relative_scale = parse_vec3(*scale, src, child(path, "root_relative_scale"));
  }
  rig.flipbook_front_rotation_yaw = member_number(
      value, "flipbook_front_rotation_yaw", src, path, false, 0.0);
  rig.flipbook_back_rotation_yaw = member_number(
      value, "flipbook_back_rotation_yaw", src, path, false, 0.0);
  if (const JsonValue* loc = optional_object_member(
          value, "movie_plane_relative_location", src, path)) {
    rig.movie_plane_relative_location =
        parse_vec3(*loc, src, child(path, "movie_plane_relative_location"));
  }
  if (const JsonValue* rot = optional_object_member(
          value, "movie_plane_relative_rotation", src, path)) {
    const std::string rot_path = child(path, "movie_plane_relative_rotation");
    rig.movie_plane_relative_rotation.pitch =
        member_number(*rot, "pitch", src, rot_path, false, 0.0);
    rig.movie_plane_relative_rotation.yaw =
        member_number(*rot, "yaw", src, rot_path, false, 0.0);
    rig.movie_plane_relative_rotation.roll =
        member_number(*rot, "roll", src, rot_path, false, 0.0);
  }
  if (const JsonValue* scale = optional_object_member(
          value, "movie_plane_relative_scale", src, path)) {
    rig.movie_plane_relative_scale =
        parse_vec3(*scale, src, child(path, "movie_plane_relative_scale"));
  }
  rig.lip_sync_mouth_table =
      member_string(value, "lip_sync_mouth_table", src, path, false);
  rig.mouth_clip_count =
      member_u32(value, "mouth_clip_count", src, path, false, 0);
  rig.mouth_clip_names =
      read_string_array(member_array(value, "mouth_clip_names", src, path, false),
                        src, child(path, "mouth_clip_names"));
  rig.alcohol_max =
      static_cast<int>(member_int(value, "alcohol_max", src, path, false, 0));
  rig.level_up_threshold = static_cast<int>(
      member_int(value, "level_up_threshold", src, path, false, 0));
  rig.level_up_threshold_offset_max = static_cast<int>(
      member_int(value, "level_up_threshold_offset_max", src, path, false, 0));
  rig.media_players =
      read_string_array(member_array(value, "media_players", src, path, false),
                        src, child(path, "media_players"));
  return rig;
}

FamTrickFlow parse_trick(const JsonValue& value, const std::string& src,
                         const std::string& path) {
  expect_object(value, src, path);
  FamTrickFlow flow;
  flow.flow_script = member_string(value, "flow_script", src, path, false);
  flow.cutin_da = member_string(value, "cutin_da", src, path, false);
  flow.entry_wait_seconds =
      member_number(value, "entry_wait_seconds", src, path, false, 0.33);
  flow.fullscreen_movie =
      member_string(value, "fullscreen_movie", src, path, false);
  flow.fullscreen_chroma_key =
      member_bool(value, "fullscreen_chroma_key", src, path, false, true);
  flow.fullscreen_wait =
      member_bool(value, "fullscreen_wait", src, path, false, false);
  if (const JsonValue* sounds =
          optional_object_member(value, "single_sounds", src, path)) {
    for (const auto& kv : sounds->object_items) {
      flow.single_sounds[kv.first] =
          read_string(kv.second, src, child(path, "single_sounds") + "." + kv.first);
    }
  }
  flow.combo_threshold = static_cast<int>(
      member_int(value, "combo_threshold", src, path, false, 4));
  flow.combo_threshold_op =
      member_string(value, "combo_threshold_op", src, path, false);
  flow.combo_then_sound =
      member_string(value, "combo_then_sound", src, path, false);
  flow.combo_else_sound =
      member_string(value, "combo_else_sound", src, path, false);
  flow.trailing_level_value = static_cast<int>(
      member_int(value, "trailing_level_value", src, path, false, 4));
  flow.trailing_op_present =
      member_bool(value, "trailing_op_present", src, path, false, false);
  flow.trailing_animation =
      member_string(value, "trailing_animation", src, path, false);
  const JsonValue& cutins = member_array(value, "cutins", src, path, true);
  for (std::size_t i = 0; i < cutins.array_items.size(); ++i) {
    flow.cutins.push_back(parse_cutin(
        cutins.array_items[i], src,
        child(path, "cutins") + "[" + std::to_string(i) + "]"));
  }
  const JsonValue& items = member_array(value, "skill_items", src, path, false);
  for (std::size_t i = 0; i < items.array_items.size(); ++i) {
    flow.skill_items.push_back(parse_skill_item(
        items.array_items[i], src,
        child(path, "skill_items") + "[" + std::to_string(i) + "]"));
  }
  if (const JsonValue* deck = optional_object_member(value, "deck", src, path)) {
    const std::string deck_path = child(path, "deck");
    flow.deck_name = member_string(*deck, "name", src, deck_path, false);
    flow.deck_slot_count =
        static_cast<int>(member_int(*deck, "slot_count", src, deck_path, false, 0));
    flow.deck_populated_slot_count = static_cast<int>(
        member_int(*deck, "populated_slot_count", src, deck_path, false, 0));
  }
  return flow;
}

FamChooser parse_chooser(const JsonValue& value, const std::string& src,
                         const std::string& path) {
  expect_object(value, src, path);
  FamChooser chooser;
  chooser.table = member_string(value, "table", src, path, false);
  chooser.fallback_animation =
      member_string(value, "fallback_animation", src, path, false);
  if (const JsonValue* phases =
          optional_object_member(value, "phase_mapping", src, path)) {
    for (const auto& kv : phases->object_items) {
      const std::string phase_path =
          child(path, "phase_mapping") + "." + kv.first;
      expect_object(kv.second, src, phase_path);
      FamPhaseTable table;
      table.row_count =
          member_u32(kv.second, "row_count", src, phase_path, false, 0);
      table.results = read_string_array(
          member_array(kv.second, "results", src, phase_path, false), src,
          child(phase_path, "results"));
      table.result_type_sequence = read_string_array(
          member_array(kv.second, "result_type_sequence", src, phase_path, false),
          src, child(phase_path, "result_type_sequence"));
      chooser.phase_mapping[kv.first] = std::move(table);
    }
  }
  return chooser;
}

void add_issue(FamManifest& manifest, std::string message) {
  manifest.validation_issues.push_back(std::move(message));
}

void validate_manifest(FamManifest& manifest, const std::string& src) {
  std::map<std::string, const FamAnimation*> anim_by_name;
  for (const FamAnimation& anim : manifest.animations) {
    if (!anim_by_name.emplace(anim.name, &anim).second) {
      fail(src, "animations", "duplicate animation name '" + anim.name + "'");
    }
  }
  std::map<std::string, const FamMediaSource*> media_by_name;
  for (const FamMediaSource& media : manifest.media_sources) {
    if (!media_by_name.emplace(media.name, &media).second) {
      fail(src, "media_sources",
           "duplicate media source name '" + media.name + "'");
    }
  }
  std::map<std::string, const FamFlipbook*> flipbook_by_name;
  for (const FamFlipbook& fb : manifest.flipbooks) {
    if (!flipbook_by_name.emplace(fb.name, &fb).second) {
      fail(src, "flipbooks", "duplicate flipbook name '" + fb.name + "'");
    }
    if (!(fb.fps > 0.0) || !std::isfinite(fb.fps)) {
      add_issue(manifest, "flipbook " + fb.name + " has invalid fps");
    }
    std::uint64_t sum = 0;
    for (const FamFlipbookRun& run : fb.runs) {
      if (run.frames == 0) {
        add_issue(manifest, "flipbook " + fb.name +
                                " has a zero-frame run (" + run.sprite + ")");
      }
      sum += run.frames;
    }
    if (sum != fb.num_frames) {
      add_issue(manifest, "flipbook " + fb.name + " run frames sum " +
                              std::to_string(sum) + " != num_frames " +
                              std::to_string(fb.num_frames));
    }
    if (fb.runs.empty() || fb.num_frames == 0) {
      add_issue(manifest, "flipbook " + fb.name + " has no frames");
    }
  }

  for (const FamAnimation& anim : manifest.animations) {
    if (anim.backend == Backend::Media) {
      if (anim.media_source.empty()) {
        add_issue(manifest, "media animation " + anim.name +
                                " has empty media_source");
      } else if (media_by_name.find(anim.media_source) == media_by_name.end()) {
        add_issue(manifest, "animation " + anim.name +
                                " references missing media source " +
                                anim.media_source);
      }
      if (anim.has_flipbook) {
        add_issue(manifest, "media animation " + anim.name +
                                " also carries flipbook data");
      }
    } else {
      if (!anim.has_flipbook) {
        add_issue(manifest, "flipbook animation " + anim.name +
                                " has no flipbook object");
      } else {
        if (flipbook_by_name.find(anim.flipbook.front) == flipbook_by_name.end()) {
          add_issue(manifest, "animation " + anim.name +
                                  " references missing front flipbook " +
                                  anim.flipbook.front);
        }
        if (!anim.flipbook.back.empty() &&
            flipbook_by_name.find(anim.flipbook.back) == flipbook_by_name.end()) {
          add_issue(manifest, "animation " + anim.name +
                                  " references missing back flipbook " +
                                  anim.flipbook.back);
        }
      }
    }
    if (anim.loop_source == LoopSource::Unknown) {
      add_issue(manifest, "animation " + anim.name + " has unknown loop_source");
    }
  }

  const FamTrickFlow& trick = manifest.trick;
  std::set<std::string> cutin_keys;
  for (const FamTrickCutInEntry& entry : trick.cutins) {
    if (!cutin_keys.insert(entry.enum_key).second) {
      fail(src, "trick.cutins",
           "duplicate cut-in enum key '" + entry.enum_key + "'");
    }
    const auto it = flipbook_by_name.find(entry.flipbook);
    if (it == flipbook_by_name.end()) {
      add_issue(manifest, "cut-in " + entry.enum_key +
                              " references missing flipbook " + entry.flipbook);
    } else if (entry.num_frames != 0 &&
               it->second->num_frames != entry.num_frames) {
      add_issue(manifest, "cut-in " + entry.enum_key + " num_frames " +
                              std::to_string(entry.num_frames) +
                              " != flipbook " + entry.flipbook + " num_frames " +
                              std::to_string(it->second->num_frames));
    }
  }
  if (!trick.trailing_animation.empty() &&
      anim_by_name.find(trick.trailing_animation) == anim_by_name.end()) {
    add_issue(manifest, "trick trailing animation " + trick.trailing_animation +
                            " is not in animations");
  }
  std::set<int> item_ids;
  for (const FamSkillItem& item : trick.skill_items) {
    if (!item_ids.insert(item.id).second) {
      fail(src, "trick.skill_items",
           "duplicate skill item id " + std::to_string(item.id));
    }
  }

  for (const auto& kv : manifest.chooser.phase_mapping) {
    const FamPhaseTable& table = kv.second;
    if (table.row_count != table.results.size()) {
      add_issue(manifest, "chooser phase " + kv.first + " row_count " +
                              std::to_string(table.row_count) +
                              " != results size " +
                              std::to_string(table.results.size()));
    }
    if (!table.result_type_sequence.empty() &&
        table.result_type_sequence.size() != table.results.size()) {
      add_issue(manifest, "chooser phase " + kv.first +
                              " result_type_sequence size mismatch");
    }
    for (const std::string& result : table.results) {
      if (anim_by_name.find(result) == anim_by_name.end()) {
        add_issue(manifest, "chooser phase " + kv.first +
                                " result " + result + " is not in animations");
      }
    }
  }
  if (!manifest.chooser.fallback_animation.empty() &&
      anim_by_name.find(manifest.chooser.fallback_animation) == anim_by_name.end()) {
    add_issue(manifest, "chooser fallback " + manifest.chooser.fallback_animation +
                            " is not in animations");
  }
}

}  // namespace

// ---------------------------------------------------------------------------
// Data model helpers
// ---------------------------------------------------------------------------

const char* to_string(Backend backend) noexcept {
  return backend == Backend::Flipbook ? "flipbook" : "media";
}

const char* to_string(LoopSource source) noexcept {
  switch (source) {
    case LoopSource::MediaDaEnabled:
      return "media_da_enabled";
    case LoopSource::MediaDaDisabled:
      return "media_da_disabled";
    case LoopSource::MediaPlayerSettingUnresolved:
      return "media_player_setting_unresolved";
    case LoopSource::FlipbookLooping:
      return "flipbook_b_looping";
    case LoopSource::Unknown:
      break;
  }
  return "unknown";
}

const char* to_string(ModifierKind kind) noexcept {
  switch (kind) {
    case ModifierKind::Offset:
      return "offset";
    case ModifierKind::Timeline:
      return "timeline";
    case ModifierKind::DisplayTransform:
      return "display_transform";
    case ModifierKind::RunEventScript:
      return "run_event_script";
    case ModifierKind::DrinkStrong:
      return "drink_strong";
    case ModifierKind::Unknown:
      break;
  }
  return "unknown";
}

const char* to_string(FamPlaybackState state) noexcept {
  switch (state) {
    case FamPlaybackState::Idle:
      return "idle";
    case FamPlaybackState::Playing:
      return "playing";
    case FamPlaybackState::Paused:
      return "paused";
    case FamPlaybackState::Completed:
      return "completed";
    case FamPlaybackState::Failed:
      return "failed";
  }
  return "unknown";
}

const char* to_string(FamStepKind kind) noexcept {
  switch (kind) {
    case FamStepKind::Wait:
      return "wait";
    case FamStepKind::PlayAnimation:
      return "play_animation";
    case FamStepKind::PlayFlipbook:
      return "play_flipbook";
    case FamStepKind::PlayCutIn:
      return "play_cutin";
    case FamStepKind::PlaySound:
      return "play_sound";
    case FamStepKind::FullscreenMovie:
      return "fullscreen_movie";
  }
  return "unknown";
}

const char* to_string(FamSequenceState state) noexcept {
  switch (state) {
    case FamSequenceState::Idle:
      return "idle";
    case FamSequenceState::Running:
      return "running";
    case FamSequenceState::Paused:
      return "paused";
    case FamSequenceState::Completed:
      return "completed";
    case FamSequenceState::Interrupted:
      return "interrupted";
  }
  return "unknown";
}

const char* to_string(FamEventType type) noexcept {
  switch (type) {
    case FamEventType::AnimationStarted:
      return "AnimationStarted";
    case FamEventType::AnimationReplayed:
      return "AnimationReplayed";
    case FamEventType::AnimationCompleted:
      return "AnimationCompleted";
    case FamEventType::AnimationInterrupted:
      return "AnimationInterrupted";
    case FamEventType::AnimationStopped:
      return "AnimationStopped";
    case FamEventType::AnimationPaused:
      return "AnimationPaused";
    case FamEventType::AnimationResumed:
      return "AnimationResumed";
    case FamEventType::AnimationLooped:
      return "AnimationLooped";
    case FamEventType::FrameChanged:
      return "FrameChanged";
    case FamEventType::VideoFramePresented:
      return "VideoFramePresented";
    case FamEventType::MediaOpened:
      return "MediaOpened";
    case FamEventType::MediaClosed:
      return "MediaClosed";
    case FamEventType::MediaUploadFailed:
      return "MediaUploadFailed";
    case FamEventType::PlaybackFailed:
      return "PlaybackFailed";
    case FamEventType::SequenceStarted:
      return "SequenceStarted";
    case FamEventType::StepStarted:
      return "StepStarted";
    case FamEventType::StepCompleted:
      return "StepCompleted";
    case FamEventType::SequenceCompleted:
      return "SequenceCompleted";
    case FamEventType::SequenceLooped:
      return "SequenceLooped";
    case FamEventType::SequenceInterrupted:
      return "SequenceInterrupted";
    case FamEventType::SoundRequested:
      return "SoundRequested";
    case FamEventType::FullscreenMovieRequested:
      return "FullscreenMovieRequested";
    case FamEventType::CutInStarted:
      return "CutInStarted";
    case FamEventType::CutInCompleted:
      return "CutInCompleted";
    case FamEventType::CutInInterrupted:
      return "CutInInterrupted";
  }
  return "Unknown";
}

std::uint32_t FamFlipbook::run_frame_count() const {
  std::uint64_t total = 0;
  for (const FamFlipbookRun& run : runs) {
    total += run.frames;
  }
  return total > std::numeric_limits<std::uint32_t>::max()
             ? std::numeric_limits<std::uint32_t>::max()
             : static_cast<std::uint32_t>(total);
}

const FamFlipbookRun* FamFlipbook::run_for_frame(std::uint32_t frame) const {
  std::uint64_t cursor = 0;
  for (const FamFlipbookRun& run : runs) {
    cursor += run.frames;
    if (frame < cursor) {
      return &run;
    }
  }
  return nullptr;
}

bool FamAnimation::has_modifier(ModifierKind kind) const {
  return find_modifier(kind) != nullptr;
}

const FamModifier* FamAnimation::find_modifier(ModifierKind kind) const {
  for (const FamModifier& mod : modifiers) {
    if (mod.kind == kind) {
      return &mod;
    }
  }
  return nullptr;
}

const FamTrickCutInEntry* FamTrickFlow::find_cutin(std::string_view key) const {
  for (const FamTrickCutInEntry& entry : cutins) {
    if (entry.enum_key == key) {
      return &entry;
    }
  }
  return nullptr;
}

const FamSkillItem* FamTrickFlow::find_skill_item(int id) const {
  for (const FamSkillItem& item : skill_items) {
    if (item.id == id) {
      return &item;
    }
  }
  return nullptr;
}

std::string FamTrickFlow::select_sound(std::string_view cutin_key,
                                       int table_level) const {
  const auto it = single_sounds.find(std::string(cutin_key));
  if (it != single_sounds.end()) {
    return it->second;
  }
  return table_level >= combo_threshold ? combo_then_sound : combo_else_sound;
}

std::string FamTrickFlow::select_cutin_flipbook(std::string_view cutin_key) const {
  const FamTrickCutInEntry* entry = find_cutin(cutin_key);
  return entry != nullptr ? entry->flipbook : std::string();
}

bool skill_item_triggers_cutin(const FamSkillItem& item) {
  return !item.cutin_category.empty() && item.cutin_category != "None";
}

FamSkillEligibility skill_item_eligibility(const FamSkillItem& item) {
  FamSkillEligibility eligibility;
  eligibility.required_unlocked_special_drink_count =
      item.required_unlocked_special_drink_count;
  eligibility.required_unlocked_drink_ids = item.required_unlocked_drink_ids;
  eligibility.required_fam_alcohol_percent =
      item.required_fam_alcohol_percent;
  return eligibility;
}

bool skill_item_eligible(const FamSkillItem& item,
                         const std::vector<FamUnlockedDrink>& unlocked_drinks,
                         int fam_alcohol, int fam_alcohol_max,
                         bool ignore_alcohol_condition) {
  return fam_skill_item_eligible(skill_item_eligibility(item),
                                 unlocked_drinks, fam_alcohol, fam_alcohol_max,
                                 ignore_alcohol_condition);
}

int FamTrickFlow::combined_cutin_category(
    const std::vector<int>& active_skill_item_ids) const {
  std::vector<std::optional<int>> categories;
  categories.reserve(active_skill_item_ids.size());
  for (int id : active_skill_item_ids) {
    if (id <= 0) {
      categories.push_back(std::nullopt);  // empty active slot
      continue;
    }
    const FamSkillItem* item = find_skill_item(id);
    if (item != nullptr) {
      const int value =
          item->cutin_category_value != 0
              ? item->cutin_category_value
              : fam_cutin_category_from_string(item->cutin_category);
      categories.push_back(value);
      continue;
    }
    const RecoveredFamSkillItem* recovered =
        find_recovered_fam_skill_item(id);
    categories.push_back(recovered != nullptr ? recovered->cutin_category : 0);
  }
  return combine_cutin_categories(categories);
}

std::string FamTrickFlow::combined_cutin_key(
    const std::vector<int>& active_skill_item_ids) const {
  return fam_cutin_key_for_category(
      combined_cutin_category(active_skill_item_ids));
}

const FamPhaseTable* FamChooser::find_phase(std::string_view phase_key) const {
  const auto it = phase_mapping.find(std::string(phase_key));
  return it == phase_mapping.end() ? nullptr : &it->second;
}

std::string FamChooser::resolve(std::string_view phase_key,
                                std::uint32_t row_index) const {
  const FamPhaseTable* phase_table = find_phase(phase_key);
  if (phase_table == nullptr || row_index >= phase_table->results.size()) {
    return fallback_animation;
  }
  return phase_table->results[row_index];
}

const FamAnimation* FamManifest::find_animation(std::string_view name) const {
  for (const FamAnimation& anim : animations) {
    if (anim.name == name) {
      return &anim;
    }
  }
  return nullptr;
}

const FamMediaSource* FamManifest::find_media_source(std::string_view name) const {
  for (const FamMediaSource& media : media_sources) {
    if (media.name == name) {
      return &media;
    }
  }
  return nullptr;
}

const FamFlipbook* FamManifest::find_flipbook(std::string_view name) const {
  for (const FamFlipbook& fb : flipbooks) {
    if (fb.name == name) {
      return &fb;
    }
  }
  return nullptr;
}

std::vector<const FamAnimation*> FamManifest::animations_in_phase(
    std::string_view phase_key) const {
  std::vector<const FamAnimation*> out;
  for (const FamAnimation& anim : animations) {
    if (anim.phase_key == phase_key) {
      out.push_back(&anim);
    }
  }
  return out;
}

// ---------------------------------------------------------------------------
// Parsing / loading
// ---------------------------------------------------------------------------

FamManifest parse_fam_manifest(std::string_view json_text,
                               const std::string& source_name) {
  dg::text::JsonValue root;
  try {
    root = dg::text::parse_json(json_text, source_name);
  } catch (const dg::text::JsonParseError& error) {
    throw FamManifestError(source_name + ": JSON parse error: " + error.what());
  }
  expect_object(root, source_name, "$");

  FamManifest manifest;
  manifest.schema = member_string(root, "schema", source_name, "$", true);
  if (manifest.schema != kFamManifestSchema) {
    fail(source_name, "schema",
         "unsupported schema '" + manifest.schema + "' (expected '" +
             std::string(kFamManifestSchema) + "')");
  }
  manifest.generator = member_string(root, "generator", source_name, "$", false);
  manifest.generator_version =
      member_string(root, "generator_version", source_name, "$", false);
  manifest.source_schema =
      member_string(root, "source_schema", source_name, "$", false);
  if (const JsonValue* source =
          optional_object_member(root, "source", source_name, "$")) {
    manifest.source_path =
        member_string(*source, "path", source_name, "source", false);
    manifest.source_sha256 =
        member_string(*source, "sha256", source_name, "source", false);
    manifest.source_bytes =
        member_int(*source, "bytes", source_name, "source", false, 0);
  }

  if (const JsonValue* chars =
          optional_object_member(root, "characters", source_name, "$")) {
    manifest.characters = parse_characters(*chars, source_name, "characters");
  }

  const JsonValue& animations =
      member_array(root, "animations", source_name, "$", true);
  manifest.animations.reserve(animations.array_items.size());
  for (std::size_t i = 0; i < animations.array_items.size(); ++i) {
    manifest.animations.push_back(parse_animation(
        animations.array_items[i], source_name,
        "animations[" + std::to_string(i) + "]"));
  }

  const JsonValue& media_sources =
      member_array(root, "media_sources", source_name, "$", true);
  manifest.media_sources.reserve(media_sources.array_items.size());
  for (std::size_t i = 0; i < media_sources.array_items.size(); ++i) {
    manifest.media_sources.push_back(parse_media_source(
        media_sources.array_items[i], source_name,
        "media_sources[" + std::to_string(i) + "]"));
  }

  const JsonValue& flipbooks =
      member_array(root, "flipbooks", source_name, "$", true);
  manifest.flipbooks.reserve(flipbooks.array_items.size());
  for (std::size_t i = 0; i < flipbooks.array_items.size(); ++i) {
    manifest.flipbooks.push_back(parse_flipbook(
        flipbooks.array_items[i], source_name,
        "flipbooks[" + std::to_string(i) + "]"));
  }

  manifest.trick =
      parse_trick(member_object(root, "trick", source_name, "$"), source_name,
                  "trick");
  manifest.chooser = parse_chooser(
      member_object(root, "chooser", source_name, "$"), source_name, "chooser");
  manifest.gaps =
      read_string_array(member_array(root, "gaps", source_name, "$", false),
                        source_name, "gaps");

  validate_manifest(manifest, source_name);
  return manifest;
}

FamManifest load_fam_manifest_file(const std::string& path) {
  std::ifstream in(path, std::ios::binary);
  if (!in) {
    throw FamManifestError("failed to open Fam runtime manifest '" + path + "'");
  }
  std::string text((std::istreambuf_iterator<char>(in)),
                   std::istreambuf_iterator<char>());
  if (!in.good() && !in.eof()) {
    throw FamManifestError("failed to read Fam runtime manifest '" + path + "'");
  }
  return parse_fam_manifest(text, path);
}

}  // namespace dg::gameplay::fam
