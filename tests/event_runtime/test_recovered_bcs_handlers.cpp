// Agent-39 helper tests for p17: recovered BCS wait/dialogue/external command
// family. Cross-checks the compiled C++ tables against the generated artifacts
// and the p09 recovered contract, then replays every wait/handler vector and
// re-validates family coverage across all 126 decoded EventScripts.
#include <cmath>
#include <cstdint>
#include <fstream>
#include <map>
#include <sstream>
#include <string>
#include <vector>

#include "dg/save/json.hpp"
#include "dg/story/recovered_bcs_handlers.hpp"
#include "test_framework.h"

#ifndef DG_EVENT_RUNTIME_SOURCE_DIR
#define DG_EVENT_RUNTIME_SOURCE_DIR "."
#endif

namespace {

using dg::save::Json;
using dg::save::parse_json;
using namespace dg::story::recovered;

bool load_json(const std::string& rel, const dg::test::CheckContext&, Json& out) {
  const std::string path = std::string(DG_EVENT_RUNTIME_SOURCE_DIR) + "/" + rel;
  std::ifstream in(path, std::ios::binary);
  if (!in) return false;
  std::ostringstream ss;
  ss << in.rdbuf();
  auto parsed = parse_json(ss.str());
  if (!parsed.ok()) return false;
  out = parsed.take();
  return true;
}

std::string str_or(const Json& obj, const char* key, const char* fallback = "") {
  const Json* v = obj.find(key);
  return v != nullptr && v->is_string() ? v->as_string() : std::string(fallback);
}

bool bool_or(const Json& obj, const char* key, bool fallback = false) {
  const Json* v = obj.find(key);
  return v != nullptr && v->is_bool() ? v->as_bool() : fallback;
}

int64_t int_or(const Json& obj, const char* key, int64_t fallback = 0) {
  const Json* v = obj.find(key);
  return v != nullptr ? v->as_int(fallback) : fallback;
}

// Integer-or-hex-string field: generated metadata stores 64-bit VAs as
// canonical "0x..." strings while sizes/counts are JSON integers.
uint64_t hex_or(const Json& obj, const char* key) {
  const Json* v = obj.find(key);
  if (v == nullptr) return 0;
  if (v->is_string()) {
    const std::string s = v->as_string();
    if (s.empty()) return 0;
    return static_cast<uint64_t>(std::stoull(s, nullptr, 0));
  }
  return static_cast<uint64_t>(v->as_int());
}

double double_or(const Json& obj, const char* key, double fallback = 0.0) {
  const Json* v = obj.find(key);
  return v != nullptr ? v->as_double(fallback) : fallback;
}

std::string join(const std::vector<std::string>& items) {
  std::string out;
  for (std::size_t i = 0; i < items.size(); ++i) {
    if (i != 0) out += ",";
    out += items[i];
  }
  return out;
}

std::string wait_to_text(const BcsWaitState& w) {
  return std::string("armed=") + (w.timer_armed ? "1" : "0") +
         " seconds=" + std::to_string(w.timer_seconds) +
         " world=" + (w.world_bound ? "1" : "0") +
         " flag=" + (w.completion_flag ? "1" : "0") +
         " notified=" + (w.completion_notified ? "1" : "0");
}

void apply_state(const Json& obj, BcsCommandState& s) {
#define DG_STATE_BOOL(name) if (const Json* v = obj.find(#name)) s.name = v->as_bool(s.name)
#define DG_STATE_U32(name) if (const Json* v = obj.find(#name)) s.name = static_cast<uint32_t>(v->as_int())
#define DG_STATE_I32(name) if (const Json* v = obj.find(#name)) s.name = static_cast<int32_t>(v->as_int())
#define DG_STATE_I64(name) if (const Json* v = obj.find(#name)) s.name = v->as_int()
#define DG_STATE_FLT(name) if (const Json* v = obj.find(#name)) s.name = static_cast<float>(v->as_double())
#define DG_STATE_DBL(name) if (const Json* v = obj.find(#name)) s.name = v->as_double()
  DG_STATE_FLT(seconds);
  DG_STATE_DBL(world_time_seconds);
  DG_STATE_FLT(context_time_seconds);
  DG_STATE_I64(movie_elapsed_ticks);
  DG_STATE_FLT(max_wait_seconds);
  DG_STATE_FLT(hold_first_frame);
  DG_STATE_BOOL(event_payload_ready);
  DG_STATE_BOOL(has_tag);
  DG_STATE_BOOL(event_received);
  DG_STATE_U32(movie_id);
  DG_STATE_U32(choices_count);
  DG_STATE_BOOL(choices_selected);
  DG_STATE_BOOL(choice_canceled);
  DG_STATE_BOOL(wait_timer_fired);
  DG_STATE_I32(cancel_reason);
  DG_STATE_BOOL(widget_call_true);
  DG_STATE_U32(items_count);
  DG_STATE_BOOL(pick_animation_active);
  DG_STATE_BOOL(pick_item_active);
  DG_STATE_U32(resolved_item_count);
  DG_STATE_BOOL(candidate_glasses_present);
  DG_STATE_BOOL(active_glass_match);
  DG_STATE_BOOL(selection_rejected);
  DG_STATE_BOOL(placement_handler_present);
  DG_STATE_BOOL(placement_class_valid);
  DG_STATE_BOOL(glass_input_owner_active);
  DG_STATE_BOOL(confirm_success);
  DG_STATE_BOOL(confirm_cancel);
  DG_STATE_I32(confirm_cancel_reason);
  DG_STATE_BOOL(confirm_pending);
  DG_STATE_BOOL(sound_resolved);
  DG_STATE_BOOL(sound_is_playing);
  DG_STATE_FLT(volume);
  DG_STATE_BOOL(has_name);
  DG_STATE_BOOL(loop);
  DG_STATE_FLT(fade_in_time);
  DG_STATE_BOOL(keep_after_script_end);
  DG_STATE_FLT(fade_out_time);
  DG_STATE_FLT(bgm_fade_in_time);
  DG_STATE_FLT(bgm_fade_out_time);
  DG_STATE_BOOL(bgm_keep_after_script_end);
  DG_STATE_FLT(duration);
  DG_STATE_U32(color);
  DG_STATE_BOOL(has_color);
  DG_STATE_BOOL(wait);
  DG_STATE_BOOL(auto_advance);
  DG_STATE_U32(style);
  DG_STATE_BOOL(anim_resolved);
  DG_STATE_BOOL(anim_type_special);
  DG_STATE_BOOL(anim_handle_valid);
  DG_STATE_BOOL(event_scene);
  DG_STATE_BOOL(win_flag);
#undef DG_STATE_BOOL
#undef DG_STATE_U32
#undef DG_STATE_I32
#undef DG_STATE_I64
#undef DG_STATE_FLT
#undef DG_STATE_DBL
}

void apply_context(const Json& obj, BcsHostContext& c) {
#define DG_CTX(name) if (const Json* v = obj.find(#name)) c.name = v->as_bool(c.name)
  DG_CTX(context_present);
  DG_CTX(skip_requested);
  DG_CTX(world_present);
  DG_CTX(widget_context_present);
  DG_CTX(widget_present);
  DG_CTX(widget_class_valid);
  DG_CTX(widget_delegate_bind_ok);
  DG_CTX(choice_optional_owner_present);
  DG_CTX(audio_present);
  DG_CTX(audio_handle_ok);
  DG_CTX(viewport_present);
  DG_CTX(viewport_fade_layer_enabled);
  DG_CTX(viewport_fade_active);
  DG_CTX(viewport_proximity_fade);
  DG_CTX(fade_object_present);
  DG_CTX(fade_object_valid);
  DG_CTX(movie_object_present);
  DG_CTX(movie_player_present);
  DG_CTX(movie_ticking);
  DG_CTX(fullscreen_movie_object_present);
  DG_CTX(event_object_present);
  DG_CTX(dialogue_context_present);
  DG_CTX(dialogue_widget_context_present);
  DG_CTX(dialogue_text_object_present);
  DG_CTX(dialogue_global_active);
  DG_CTX(dialogue_existing_active);
  DG_CTX(dialogue_target_present);
  DG_CTX(dialogue_target_rejected);
  DG_CTX(dialogue_callbacks_bind_ok);
  DG_CTX(active_dialogue_widget_present);
  DG_CTX(active_dialogue_class_valid);
  DG_CTX(confirm_world_bind_ok);
  DG_CTX(confirm_optional_owner_present);
  DG_CTX(anim_context_present);
  DG_CTX(selection_subsystem_present);
  DG_CTX(main_game_subsystem_present);
  DG_CTX(search_subsystem_present);
  DG_CTX(search_anim_subsystem_present);
  DG_CTX(timer_callback_registered);
#undef DG_CTX
}

std::string expect_str(const Json& obj, const char* key) {
  const Json* v = obj.find(key);
  return v != nullptr && v->is_string() ? v->as_string() : std::string();
}

std::vector<std::string> expect_strings(const Json& obj, const char* key) {
  std::vector<std::string> out;
  const Json* v = obj.find(key);
  if (v != nullptr && v->is_array()) {
    for (const Json& item : v->as_array()) out.push_back(item.as_string());
  }
  return out;
}

TEST_CASE("event_bcs_recovered_metadata_matches_p09_contract") {
  Json p09;
  Json meta;
  REQUIRE(load_json("analysis/gameplay/eventscript_vm_recovered.json", dg_ctx, p09));
  REQUIRE(load_json("analysis/gameplay/bcs_family_recovered.json", dg_ctx, meta));
  CHECK_EQ(str_or(meta, "schema"), std::string("dgps4.bcs_family_recovered/1"));
  CHECK_EQ(str_or(meta, "task"), std::string("p17"));

  const auto& specs = bcs_handler_specs();
  REQUIRE(specs.size() == 29);
  const Json* handlers = meta.find("handlers");
  REQUIRE(handlers != nullptr && handlers->is_array());
  REQUIRE(handlers->as_array().size() == 29);
  const Json* commands = p09.find("commands");
  REQUIRE(commands != nullptr && commands->is_object());

  int schema_fields_total = 0;
  int conflicts_total = 0;
  int reversed_true = 0;
  int wait_count = 0;
  int dialogue_count = 0;
  int external_count = 0;
  const char* expected_order[29] = {
      "WaitNext", "WaitConfirm", "WaitChoice", "WaitChoiceWithHelp", "WaitEvent",
      "WaitScriptTime", "WaitMovieTime", "WaitPickKeyItems", "WaitSelectGlass",
      "WaitCameraFade", "WaitFullscreenMovie", "Dialogue", "DialogueNoVoice",
      "VoiceSyncDialogue", "ChoiceDialogue", "AcceptDialogue", "PlaySE", "StopSE",
      "PlayBGM", "StopBGM", "SetBGMVolume", "PlayFamAnim", "PlayFamAnimNoVoice",
      "PlayFamAnimKeepCamera", "PlaySearchFamAnim", "FadeIn", "FadeOut",
      "StartMainGame", "StartSearchMode"};
  for (std::size_t i = 0; i < specs.size(); ++i) {
    const BcsHandlerSpec& spec = specs[i];
    const Json& h = handlers->as_array()[i];
    CHECK_EQ(spec.short_name, std::string(expected_order[i]));
    CHECK_EQ(spec.short_name, expect_str(h, "short_name"));
    CHECK_EQ(spec.class_name, expect_str(h, "class_name"));
    CHECK_EQ(spec.parent_class, expect_str(h, "parent_class"));
    CHECK_EQ(std::string(to_string(spec.group)), expect_str(h, "group"));
    CHECK_EQ(spec.category, expect_str(h, "category"));
    CHECK_EQ(spec.event_kind, expect_str(h, "event_kind"));
    CHECK_EQ(std::string(to_string(spec.return_contract)), expect_str(h, "return_contract"));
    CHECK_EQ(spec.in_schema, bool_or(h, "in_schema"));
    CHECK_EQ(spec.fully_reversed, bool_or(h, "fully_reversed"));
    CHECK_EQ(spec.vtable_va, hex_or(h, "vtable_va"));
    CHECK_EQ(spec.slot84_va, hex_or(h, "slot84_va"));
    CHECK_EQ(spec.execute_va, hex_or(h, "execute_va"));
    CHECK_EQ(spec.ctor_va, hex_or(h, "ctor_va"));
    CHECK_EQ(spec.slot84_offset, static_cast<uint32_t>(hex_or(h, "slot84_offset")));
    CHECK_EQ(spec.execute_size, static_cast<uint32_t>(int_or(h, "execute_size")));
    CHECK_EQ(spec.class_size, static_cast<uint32_t>(int_or(h, "class_size")));
    CHECK_EQ(spec.decoded_exports, static_cast<uint32_t>(int_or(h, "decoded_exports")));
    CHECK_EQ(spec.shared_handler_group, expect_str(h, "shared_handler_group"));
    CHECK_EQ(join(spec.callbacks), join(expect_strings(h, "callbacks")));
    CHECK_EQ(spec.handler_note, expect_str(h, "handler_note"));
    CHECK_EQ(spec.evidence, expect_str(h, "evidence"));

    const Json* cmd = commands->find(spec.class_name);
    REQUIRE(cmd != nullptr);
    const Json* handler = cmd->find("handler");
    REQUIRE(handler != nullptr);
    CHECK_EQ(spec.vtable_va, hex_or(*handler, "vtable"));
    CHECK_EQ(spec.slot84_va, hex_or(*handler, "slot84_va"));
    CHECK_EQ(spec.execute_va, hex_or(*handler, "execute_va"));
    CHECK_EQ(spec.ctor_va, hex_or(*handler, "ctor_va"));
    CHECK_EQ(spec.slot84_offset, static_cast<uint32_t>(hex_or(*handler, "slot84_offset")));
    CHECK_EQ(spec.execute_size, static_cast<uint32_t>(int_or(*handler, "execute_size")));
    CHECK_EQ(spec.class_size, static_cast<uint32_t>(int_or(*handler, "class_size")));
    CHECK_EQ(spec.decoded_exports, static_cast<uint32_t>(int_or(*cmd, "decoded_exports")));
    CHECK_EQ(spec.parent_class, str_or(*cmd, "parent"));
    CHECK_EQ(spec.category, str_or(*cmd, "category"));
    CHECK_EQ(spec.event_kind, str_or(*cmd, "event_kind"));
    CHECK_EQ(spec.in_schema, bool_or(*handler, "in_schema"));
    CHECK_EQ(spec.shared_handler_group.empty() ? spec.short_name : spec.shared_handler_group,
             spec.shared_handler_group.empty() ? std::string(expected_order[i])
                                               : spec.shared_handler_group);

    const Json* schema = cmd->find("schema");
    const Json* props = schema != nullptr ? schema->find("properties") : nullptr;
    REQUIRE(props != nullptr && props->is_array());
    CHECK_EQ(spec.schema_fields.size(), props->as_array().size());
    const Json* meta_fields = h.find("schema_fields");
    REQUIRE(meta_fields != nullptr && meta_fields->is_array());
    CHECK_EQ(spec.schema_fields.size(), meta_fields->as_array().size());
    for (std::size_t f = 0; f < spec.schema_fields.size(); ++f) {
      const BcsSchemaField& sf = spec.schema_fields[f];
      const Json& pf = props->as_array()[f];
      const Json& mf = meta_fields->as_array()[f];
      CHECK_EQ(sf.name, str_or(pf, "name"));
      CHECK_EQ(sf.schema_offset, str_or(pf, "offset"));
      CHECK_EQ(sf.inherited, bool_or(pf, "inherited"));
      CHECK_EQ(sf.name, str_or(mf, "name"));
      CHECK_EQ(sf.schema_offset, str_or(mf, "schema_offset"));
      CHECK_EQ(sf.native_offset, str_or(mf, "native_offset"));
      CHECK_EQ(sf.offset_conflict, bool_or(mf, "offset_conflict"));
      CHECK_EQ(sf.inherited, bool_or(mf, "inherited"));
      CHECK_EQ(sf.note, str_or(mf, "note"));
      schema_fields_total += 1;
      if (sf.offset_conflict) conflicts_total += 1;
    }
    if (spec.fully_reversed) reversed_true += 1;
    if (spec.group == BcsGroup::Wait) wait_count += 1;
    if (spec.group == BcsGroup::Dialogue) dialogue_count += 1;
    if (spec.group == BcsGroup::External) external_count += 1;
    CHECK(find_bcs_handler(spec.short_name) == &spec);
    CHECK(find_bcs_handler_by_class(spec.class_name) == &spec);
  }
  CHECK_EQ(schema_fields_total, 236);
  CHECK_EQ(conflicts_total, 11);
  CHECK_EQ(reversed_true, 21);
  CHECK_EQ(wait_count, 11);
  CHECK_EQ(dialogue_count, 5);
  CHECK_EQ(external_count, 13);
  CHECK(find_bcs_handler("NoSuchHandler") == nullptr);
  CHECK(find_bcs_handler_by_class("BCS_ChobiCommand_NoSuch") == nullptr);

  const Json* conflicts = meta.find("schema_native_conflicts");
  REQUIRE(conflicts != nullptr && conflicts->is_array());
  CHECK_EQ(conflicts->as_array().size(), std::size_t{11});
  const Json* evidence = meta.find("evidence_refs");
  REQUIRE(evidence != nullptr && evidence->is_array());
  CHECK_EQ(bcs_evidence_refs().size(), evidence->as_array().size());
  for (std::size_t i = 0; i < bcs_evidence_refs().size(); ++i) {
    const Json& e = evidence->as_array()[i];
    CHECK_EQ(bcs_evidence_refs()[i].va,
             static_cast<uint64_t>(std::stoull(str_or(e, "va"), nullptr, 0)));
    CHECK_EQ(bcs_evidence_refs()[i].name, str_or(e, "name"));
    CHECK_EQ(bcs_evidence_refs()[i].summary, str_or(e, "summary"));
  }
  const Json* limitations = meta.find("limitations");
  REQUIRE(limitations != nullptr && limitations->is_array());
  CHECK_EQ(limitations->as_array().size(), std::size_t{8});
}

TEST_CASE("event_bcs_recovered_ctor_defaults") {
  Json meta;
  REQUIRE(load_json("analysis/gameplay/bcs_family_recovered.json", dg_ctx, meta));
  const Json* ctors = meta.find("ctor_defaults");
  REQUIRE(ctors != nullptr && ctors->is_array());
  const auto& parsed = bcs_ctor_defaults();
  REQUIRE(parsed.size() == 29);
  REQUIRE(ctors->as_array().size() == 29);
  int p09_classes = 0;
  int disasm_classes = 0;
  int field_total = 0;
  for (std::size_t i = 0; i < parsed.size(); ++i) {
    const BcsCtorDefaults& c = parsed[i];
    const Json& m = ctors->as_array()[i];
    CHECK_EQ(c.class_name, str_or(m, "class_name"));
    CHECK_EQ(c.ctor_va, str_or(m, "ctor_va"));
    CHECK_EQ(c.provenance, str_or(m, "provenance"));
    CHECK_EQ(c.evidence, str_or(m, "evidence"));
    if (c.provenance == "p09") p09_classes += 1;
    if (c.provenance == "agent39_disasm") disasm_classes += 1;
    const Json* fields = m.find("fields");
    REQUIRE(fields != nullptr && fields->is_array());
    CHECK_EQ(c.fields.size(), fields->as_array().size());
    for (std::size_t f = 0; f < c.fields.size(); ++f) {
      const Json& mf = fields->as_array()[f];
      CHECK_EQ(c.fields[f].property, str_or(mf, "property"));
      CHECK_EQ(c.fields[f].offset, str_or(mf, "offset"));
      CHECK_EQ(c.fields[f].encoding, str_or(mf, "encoding"));
      CHECK_EQ(c.fields[f].value, str_or(mf, "value"));
      field_total += 1;
    }
    CHECK(find_bcs_ctor_defaults(c.class_name) == &c);
  }
  CHECK_EQ(p09_classes, 3);
  CHECK_EQ(disasm_classes, 26);
  CHECK_EQ(field_total, 77);
  CHECK(find_bcs_ctor_defaults("CBS_Command_Wait") == nullptr);

  const BcsCtorDefaults* fade_out = find_bcs_ctor_defaults("BCS_ChobiCommand_FadeOut");
  REQUIRE(fade_out != nullptr);
  CHECK_EQ(fade_out->provenance, std::string("p09"));
  REQUIRE(fade_out->fields.size() == 3);
  CHECK_EQ(fade_out->fields[0].property, std::string("Duration"));
  CHECK_EQ(fade_out->fields[0].value, std::string("1.0"));
  CHECK_EQ(fade_out->fields[1].value, std::string("4278190080"));
  CHECK_EQ(fade_out->fields[2].value, std::string("true"));

  const BcsCtorDefaults* wait_movie = find_bcs_ctor_defaults("BCS_ChobiCommand_WaitMovieTime");
  REQUIRE(wait_movie != nullptr && wait_movie->fields.size() == 2);
  CHECK_EQ(wait_movie->fields[1].property, std::string("MaxWaitSeconds"));
  CHECK_EQ(wait_movie->fields[1].value, std::string("10.0"));

  const BcsCtorDefaults* play_fam = find_bcs_ctor_defaults("BCS_ChobiCommand_PlayFamAnim");
  REQUIRE(play_fam != nullptr && play_fam->fields.size() == 5);
  CHECK_EQ(play_fam->fields[1].property, std::string("Wait"));
  CHECK_EQ(play_fam->fields[1].value, std::string("true"));
  CHECK_EQ(play_fam->fields[2].value, std::string("30.0"));

  const BcsCtorDefaults* play_se = find_bcs_ctor_defaults("BCS_ChobiCommand_PlaySE");
  REQUIRE(play_se != nullptr && play_se->fields.size() == 6);
  CHECK_EQ(play_se->fields[1].property, std::string("Volume"));
  CHECK_EQ(play_se->fields[1].value, std::string("1.0"));
  CHECK_EQ(play_se->fields[2].offset, std::string("0xac"));
  CHECK_EQ(play_se->fields[5].offset, std::string("0xbc"));

  const BcsCtorDefaults* key_items = find_bcs_ctor_defaults("BCS_ChobiCommand_WaitPickKeyItems");
  REQUIRE(key_items != nullptr && key_items->fields.size() == 15);
  CHECK_EQ(key_items->fields[0].property, std::string("Items"));
  CHECK_EQ(key_items->fields[0].value, std::string("[]"));
  CHECK_EQ(key_items->fields[1].property, std::string("MoveTime"));
  CHECK_EQ(key_items->fields[1].value, std::string("0.35"));
  CHECK_EQ(key_items->fields[14].property, std::string("ShowInfo"));
  CHECK_EQ(key_items->fields[14].offset, std::string("0x138"));
  CHECK_EQ(key_items->fields[14].value, std::string("true"));
}

TEST_CASE("event_bcs_recovered_wait_helper_vectors") {
  Json vectors;
  REQUIRE(load_json("tests/vectors/bcs_handler_vectors.json", dg_ctx, vectors));
  CHECK_EQ(str_or(vectors, "schema"), std::string("dgps4.bcs_handler_vectors/1"));
  const Json* ops = vectors.find("wait_operations");
  REQUIRE(ops != nullptr && ops->is_array());
  CHECK_EQ(ops->as_array().size(), std::size_t{9});
  for (const Json& v : ops->as_array()) {
    BcsWaitState state;
    const Json* list = v.find("ops");
    REQUIRE(list != nullptr && list->is_array());
    for (const Json& op : list->as_array()) {
      const std::string kind = str_or(op, "op");
      if (kind == "arm") {
        bcs_arm_wait_timer(state, static_cast<float>(double_or(op, "seconds")),
                           bool_or(op, "world_valid"));
      } else if (kind == "cancel") {
        bcs_cancel_wait_timer(state);
      } else if (kind == "complete") {
        (void)bcs_complete_wait(state);
      } else {
        CHECK_EQ(kind, std::string("arm|cancel|complete"));
      }
    }
    const Json* exp = v.find("expected");
    REQUIRE(exp != nullptr);
    BcsWaitState want;
    want.timer_armed = bool_or(*exp, "timer_armed");
    want.timer_seconds = static_cast<float>(double_or(*exp, "timer_seconds"));
    want.world_bound = bool_or(*exp, "world_bound");
    want.completion_flag = bool_or(*exp, "completion_flag");
    want.completion_notified = bool_or(*exp, "completion_notified");
    CHECK_EQ(wait_to_text(state), wait_to_text(want));
  }
  // One-shot completion semantics of 0x144d56700.
  BcsWaitState one;
  bcs_arm_wait_timer(one, 5.0f, true);
  CHECK(bcs_complete_wait(one));
  CHECK(!bcs_complete_wait(one));
  CHECK(one.completion_flag);
  CHECK(one.completion_notified);
  CHECK(!one.timer_armed);
  CHECK(!one.world_bound);

  const Json* skips = vectors.find("wait_skip");
  REQUIRE(skips != nullptr && skips->is_array());
  CHECK_EQ(skips->as_array().size(), std::size_t{4});
  BcsHostContext defaults;
  CHECK(!bcs_wait_skip_requested(defaults));
  for (const Json& v : skips->as_array()) {
    BcsHostContext ctx;
    const Json* c = v.find("context");
    REQUIRE(c != nullptr);
    apply_context(*c, ctx);
    CHECK_EQ(bcs_wait_skip_requested(ctx), bool_or(v, "expected"));
  }
}

TEST_CASE("event_bcs_recovered_handler_vectors") {
  Json vectors;
  REQUIRE(load_json("tests/vectors/bcs_handler_vectors.json", dg_ctx, vectors));
  const Json* list = vectors.find("handler_vectors");
  REQUIRE(list != nullptr && list->is_array());
  CHECK_EQ(list->as_array().size(), std::size_t{135});
  int evaluated = 0;
  for (const Json& v : list->as_array()) {
    const std::string handler = str_or(v, "handler");
    const BcsHandlerSpec* spec = find_bcs_handler(handler);
    CHECK(spec != nullptr);
    if (spec == nullptr) continue;
    BcsCommandState state;
    BcsHostContext ctx;
    BcsHostHooks hooks;
    const Json* s = v.find("state");
    if (s != nullptr && s->is_object()) apply_state(*s, state);
    const Json* c = v.find("context");
    if (c != nullptr && c->is_object()) apply_context(*c, ctx);
    const BcsEvalResult result = eval_bcs_handler(*spec, state, ctx, hooks);
    const Json* exp = v.find("expected");
    REQUIRE(exp != nullptr);
    CHECK_EQ(result.return_value, bool_or(*exp, "return_value"));
    CHECK_EQ(result.path, str_or(*exp, "path"));
    CHECK_EQ(result.decision, str_or(*exp, "decision"));
    const Json* ew = exp->find("wait");
    REQUIRE(ew != nullptr);
    BcsWaitState want;
    want.timer_armed = bool_or(*ew, "timer_armed");
    want.timer_seconds = static_cast<float>(double_or(*ew, "timer_seconds"));
    want.world_bound = bool_or(*ew, "world_bound");
    want.completion_flag = bool_or(*ew, "completion_flag");
    want.completion_notified = bool_or(*ew, "completion_notified");
    if (wait_to_text(result.wait) != wait_to_text(want)) {
      dg_ctx.fail(__FILE__, __LINE__,
                  handler + "/" + str_or(v, "name") + " wait " +
                      wait_to_text(result.wait) + " != " + wait_to_text(want));
    }
    const std::string calls = join(hooks.calls);
    const std::string want_calls = join(expect_strings(*exp, "calls"));
    if (calls != want_calls) {
      dg_ctx.fail(__FILE__, __LINE__,
                  handler + "/" + str_or(v, "name") + " calls [" + calls +
                      "] != [" + want_calls + "]");
    }
    CHECK_EQ(join(hooks.callbacks), join(expect_strings(*exp, "callbacks")));
    CHECK_EQ(hooks.widget_event_subscribed, bool_or(*exp, "widget_event_subscribed"));

    BcsHostHooks hooks2;
    const BcsEvalResult r2 = eval_bcs_handler(handler, state, ctx, hooks2);
    CHECK_EQ(r2.return_value, result.return_value);
    CHECK_EQ(r2.path, result.path);
    CHECK_EQ(r2.decision, result.decision);
    CHECK_EQ(wait_to_text(r2.wait), wait_to_text(result.wait));
    CHECK_EQ(join(hooks2.calls), calls);
    evaluated += 1;
  }
  CHECK_EQ(evaluated, 135);
  BcsHostHooks hooks;
  const BcsEvalResult unknown = eval_bcs_handler("Nope", BcsCommandState{}, BcsHostContext{}, hooks);
  CHECK_EQ(unknown.decision, std::string("unknown_handler"));
  CHECK(!unknown.return_value);
}

TEST_CASE("event_bcs_recovered_126_script_regression") {
  Json decoded;
  Json meta;
  Json p09;
  REQUIRE(load_json("analysis/gameplay/event_scripts_decoded.json", dg_ctx, decoded));
  REQUIRE(load_json("analysis/gameplay/bcs_family_recovered.json", dg_ctx, meta));
  REQUIRE(load_json("analysis/gameplay/eventscript_vm_recovered.json", dg_ctx, p09));
  const Json* assets = decoded.find("assets");
  REQUIRE(assets != nullptr && assets->is_array());
  CHECK_EQ(assets->as_array().size(), std::size_t{126});

  int exports_total = 0;
  int command_exports = 0;
  int condition_exports = 0;
  int family_exports = 0;
  int scripts_with_family = 0;
  std::map<std::string, int> family_exports_by_class;
  std::map<std::string, int> family_scripts_by_class;
  for (const Json& asset : assets->as_array()) {
    const Json* exports = asset.find("exports");
    REQUIRE(exports != nullptr && exports->is_array());
    bool has_family = false;
    std::vector<std::string> seen;
    for (const Json& exp : exports->as_array()) {
      const std::string cls = str_or(exp, "class_name");
      exports_total += 1;
      if (cls.rfind("BCS_ChobiCommand_", 0) == 0 || cls.rfind("CBS_Command_", 0) == 0 ||
          cls.rfind("BP_ChobiCommand_", 0) == 0) {
        command_exports += 1;
      }
      if (cls.rfind("BCS_ChobiCondition_", 0) == 0 ||
          cls.rfind("CBS_Condition_", 0) == 0) {
        condition_exports += 1;
      }
      if (find_bcs_handler_by_class(cls) != nullptr) {
        family_exports += 1;
        family_exports_by_class[cls] += 1;
        has_family = true;
        bool already = false;
        for (const std::string& s : seen) {
          if (s == cls) already = true;
        }
        if (!already) {
          seen.push_back(cls);
          family_scripts_by_class[cls] += 1;
        }
      }
    }
    if (has_family) scripts_with_family += 1;
  }
  CHECK_EQ(exports_total, 6547);
  CHECK_EQ(command_exports, 6054);
  CHECK_EQ(condition_exports, 367);
  CHECK_EQ(family_exports, 2130);
  CHECK(scripts_with_family > 0);
  CHECK(scripts_with_family <= 126);

  const Json* p09_counts = p09.find("validation_126_scripts");
  REQUIRE(p09_counts != nullptr);
  const Json* pc = p09_counts->find("counts");
  REQUIRE(pc != nullptr);
  CHECK_EQ(int_or(*pc, "scripts"), 126);
  CHECK_EQ(int_or(*pc, "exports_total"), 6547);
  CHECK_EQ(int_or(*pc, "command_exports"), 6054);
  CHECK_EQ(int_or(*pc, "condition_exports"), 367);
  CHECK_EQ(int_or(*pc, "properties_total"), 6541);

  const Json* validation = meta.find("validation_126_scripts");
  REQUIRE(validation != nullptr);
  CHECK(bool_or(*validation, "all_checks_passed"));
  CHECK_EQ(int_or(*validation, "family_exports_total"), 2130);
  CHECK_EQ(int_or(*validation, "scripts_with_family_commands"), scripts_with_family);
  const Json* usage = validation->find("per_class_usage");
  REQUIRE(usage != nullptr && usage->is_object());
  for (const BcsHandlerSpec& spec : bcs_handler_specs()) {
    const Json* u = usage->find(spec.class_name);
    REQUIRE(u != nullptr);
    CHECK_EQ(int_or(*u, "decoded_exports"), static_cast<int>(spec.decoded_exports));
    CHECK_EQ(int_or(*u, "decoded_exports"), family_exports_by_class[spec.class_name]);
    CHECK_EQ(int_or(*u, "scripts"), family_scripts_by_class[spec.class_name]);
  }
  int per_class_total = 0;
  for (const BcsHandlerSpec& spec : bcs_handler_specs()) {
    per_class_total += static_cast<int>(spec.decoded_exports);
  }
  CHECK_EQ(per_class_total, 2130);

  const Json* summary = meta.find("summary");
  REQUIRE(summary != nullptr);
  CHECK_EQ(int_or(*summary, "classes"), 29);
  CHECK_EQ(int_or(*summary, "decoded_exports_total"), 2130);
  CHECK_EQ(int_or(*summary, "fully_reversed_true"), 21);
  CHECK_EQ(int_or(*summary, "fully_reversed_false"), 8);
  CHECK_EQ(int_or(*summary, "schema_native_offset_conflicts"), 11);
  CHECK_EQ(int_or(*summary, "ctor_default_fields"), 77);
  CHECK_EQ(int_or(*summary, "handler_vectors"), 135);
  CHECK_EQ(int_or(*summary, "wait_op_vectors"), 9);
  CHECK_EQ(int_or(*summary, "wait_skip_vectors"), 4);
}

}  // namespace
