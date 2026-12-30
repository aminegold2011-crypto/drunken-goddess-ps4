// Agent-39 helper slice for p17: recovered BCS wait/dialogue/external command
// family metadata, native constructor defaults, wait-helper state machine and
// host-testable handler evaluation.
//
// Evidence source: original shipping exe
//   PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe (Win64, image base 0x140000000)
// plus p09 recovered contract analysis/gameplay/eventscript_vm_recovered.json.
// No clean-room guesses: every table entry carries its VA/offset evidence and
// handlers that were only recovered at the top-level decision-tree level are
// marked fully_reversed == false with an explicit limitation note.
#pragma once

#include <cstdint>
#include <string>
#include <string_view>
#include <vector>

namespace dg::story::recovered {

enum class BcsGroup { Wait, Dialogue, External };

enum class BcsReturnContract {
  VoidOrUnspecified,
  ReturnsTrueAndFalse,
  ReturnsFalseOrDynamic,
  ReturnsFalse,
};

std::string_view to_string(BcsGroup group);
std::string_view to_string(BcsReturnContract contract);

// One schema property plus the native offset observed in exe disassembly when
// the cooked schema layout disagrees with the shipping native layout.
struct BcsSchemaField {
  std::string name;
  std::string type;
  std::string schema_offset;  // empty when omitted from the p09 schema layout
  std::string native_offset;  // disassembly-observed offset (may equal schema)
  bool offset_conflict = false;
  bool inherited = false;
  std::string note;
};

struct BcsHandlerSpec {
  std::string short_name;      // e.g. "WaitChoice"
  std::string class_name;      // e.g. "BCS_ChobiCommand_WaitChoice"
  std::string parent_class;
  BcsGroup group = BcsGroup::External;
  std::string category;        // p09 category: wait/dialogue/audio/animation/fade/flow
  std::string event_kind;      // p09 event_kind
  BcsReturnContract return_contract = BcsReturnContract::VoidOrUnspecified;
  bool in_schema = true;
  bool fully_reversed = false;
  uint64_t vtable_va = 0;
  uint64_t slot84_va = 0;
  uint64_t execute_va = 0;
  uint64_t ctor_va = 0;
  uint32_t slot84_offset = 0x2a0;  // Execute vtable slot from class header
  uint32_t execute_size = 0;
  uint32_t class_size = 0;
  uint32_t decoded_exports = 0;
  std::string shared_handler_group;  // canonical short_name of the shared Execute body
  std::vector<std::string> shared_with;
  std::vector<std::string> callbacks;  // named delegate callbacks bound by the handler
  std::vector<BcsSchemaField> schema_fields;
  std::string handler_note;
  std::string evidence;
};

const std::vector<BcsHandlerSpec>& bcs_handler_specs();
const BcsHandlerSpec* find_bcs_handler(std::string_view short_name);
const BcsHandlerSpec* find_bcs_handler_by_class(std::string_view class_name);

// Native constructor defaults. 3 entries (FadeIn, FadeOut, PlayBGM) come
// verbatim from the p09 recovered contract (provenance "p09"); the remaining
// 26 family entries come from agent-39 capstone disassembly of the shipping
// constructors (provenance "agent39_disasm").
struct BcsCtorFieldDefault {
  std::string property;
  std::string offset;
  std::string encoding;
  std::string value;  // canonical text of the encoded value
};

struct BcsCtorDefaults {
  std::string class_name;
  std::string ctor_va;
  std::string provenance;  // "p09" | "agent39_disasm"
  std::string evidence;
  std::vector<BcsCtorFieldDefault> fields;
};

const std::vector<BcsCtorDefaults>& bcs_ctor_defaults();
const BcsCtorDefaults* find_bcs_ctor_defaults(std::string_view class_name);

// Named helper/evidence references used by the recovered family.
struct BcsEvidenceRef {
  uint64_t va;
  std::string name;
  std::string summary;
};

const std::vector<BcsEvidenceRef>& bcs_evidence_refs();

// ---------------------------------------------------------------------------
// Shared wait-helper state machine
//   0x144d563d0(cmd, maxWaitSeconds) : clear +0x90, cancel old timer, arm timer
//   0x144d56560(cmd)                : cancel timer handle, clear weak world/ptr
//   0x144d56700(cmd)                : first call sets +0x90, cancels timer,
//                                     notifies owner; later calls only cancel
//   0x144d56750(cmd)                : context != null && byte[ctx+0x135] != 0
// ---------------------------------------------------------------------------
struct BcsWaitState {
  bool timer_armed = false;
  float timer_seconds = 0.0f;
  bool world_bound = false;
  bool completion_flag = false;       // byte [cmd+0x90]
  bool completion_notified = false;   // 0x144486980(cmd) was tail-called once
};

struct BcsHostContext;

// Mirrors 0x144d563d0.
void bcs_arm_wait_timer(BcsWaitState& state, float max_wait_seconds, bool world_valid);
// Mirrors 0x144d56560.
void bcs_cancel_wait_timer(BcsWaitState& state);
// Mirrors 0x144d56700; returns true only when the one-shot completion
// notification fired on this call.
bool bcs_complete_wait(BcsWaitState& state);
// Mirrors 0x144d56750.
bool bcs_wait_skip_requested(const BcsHostContext& ctx);

// ---------------------------------------------------------------------------
// Host context (presence/state of engine subsystems the handlers query) and
// command state (serialized/command fields interpreted semantically).
// ---------------------------------------------------------------------------
struct BcsHostContext {
  bool context_present = false;                 // 0x144d56740(cmd) != null
  bool skip_requested = false;                  // byte [ctx+0x135] != 0 (0x144d56750)
  bool world_present = false;                   // vtable[0x170](cmd) != null
  bool widget_context_present = false;          // 0x144d56c90(ctx) != null
  bool widget_present = false;                  // resolved widget object non-null
  bool widget_class_valid = false;              // widget class check passed
  bool widget_delegate_bind_ok = true;          // 0x144d5c070 / delegate bind result
  bool choice_optional_owner_present = false;   // WaitChoice 0x144d55f90(cmd) optional owner
  bool audio_present = false;                   // 0x144d4dc20() != null
  bool audio_handle_ok = true;                  // keep=false -> 0x1414f4400 non-null
  bool viewport_present = false;                // 0x142884850(cmd, 0) != null
  bool viewport_fade_layer_enabled = false;     // byte [vp+0x28e8] & 8
  bool viewport_fade_active = false;            // float[vp+0x2e4] > 0 || float[vp+0x288c] > 0
  bool viewport_proximity_fade = false;         // FadeOut opacity branch (vp flags & 8)
  bool fade_object_present = false;             // 0x144d66130/0x144ce5480-derived fade object
  bool fade_object_valid = false;               // 0x144d5d1f0(fadeObj) != 0 ([fadeObj+0x48] != 0)
  bool movie_object_present = false;            // WaitMovieTime 0x144d55c10(ctx,"W") valid
  bool movie_player_present = false;            // [movieObj+0x28] != null
  bool movie_ticking = false;                   // 0x143c2dd20 || 0x143c2dd10
  bool fullscreen_movie_object_present = false; // WaitFullscreenMovie world+0x9e8 resolved object
  bool event_object_present = false;            // vtable[0x2e8](cmd) != null
  bool dialogue_context_present = false;        // 0x144d616a0(cmd) != null
  bool dialogue_widget_context_present = false; // 0x144d56c90(dialogue ctx) != null
  bool dialogue_text_object_present = false;    // 0x142f07690(...) != null
  bool dialogue_global_active = false;          // 0x141205d30() != 0
  bool dialogue_existing_active = false;        // byte [existingDialogue+0x148] != 0
  bool dialogue_target_present = false;         // 0x144d616a0 -> +0x80 weak target class-valid
  bool dialogue_target_rejected = false;        // 0x141205d60(obj) != 0
  bool dialogue_callbacks_bind_ok = true;       // 0x144c9b3c0 delegate bind result
  bool active_dialogue_widget_present = false;  // WaitConfirm ActiveDialog (+0xb8) resolved
  bool active_dialogue_class_valid = true;      // [rbx+0x38]/[rbx+0x30] class-table check
  bool confirm_world_bind_ok = true;            // 0x144d61d40 returned null (success)
  bool confirm_optional_owner_present = false;  // 0x144d55f90(cmd) returned a widget
  bool anim_context_present = false;            // 0x144d56c10(ctx) != null
  bool selection_subsystem_present = false;     // 0x144cc1bf0 / 0x144d6ddc0-derived object valid
  bool main_game_subsystem_present = false;     // 0x144d56ca0(ctx) != null
  bool search_subsystem_present = false;        // 0x144d56dc0(ctx) != null
  bool search_anim_subsystem_present = false;   // 0x144d573c0(ctx) != 0
  bool timer_callback_registered = true;        // timer delegate registration ok
};

struct BcsCommandState {
  // Timing / WaitScriptTime / WaitMovieTime
  float seconds = 0.0f;                 // Seconds @0x98
  double world_time_seconds = 0.0;      // (world + 0x858) double
  float context_time_seconds = 0.0f;    // (ctx + 0x12c) float
  int64_t movie_elapsed_ticks = 0;      // raw ticks before * 1e-7 (0x1469262f8)
  float max_wait_seconds = 0.0f;
  float hold_first_frame = 0.0f;
  // WaitNext / WaitEvent
  bool event_payload_ready = false;     // WaitNext 32-byte copy field at +0xa8 != 0
  bool has_tag = false;                 // WaitEvent Tag first qword @0x98 != 0
  bool event_received = false;          // WaitEvent dword +0xb8 != 0 after subscribe
  // WaitFullscreenMovie
  uint32_t movie_id = 0;                // [obj+0xc4] when [obj+0xc8] != 0
  // WaitChoice / WaitChoiceWithHelp / WaitConfirm / WaitPickKeyItems / WaitSelectGlass
  uint32_t choices_count = 0;           // Choices array count @0xa0
  bool choices_selected = false;        // byte [cmd+0xdd]
  bool choice_canceled = false;         // byte [cmd+0xdc]
  bool wait_timer_fired = false;        // cmd+0x90 set externally by timer callback
  int32_t cancel_reason = 0;            // dword [cmd+0xe0]
  bool widget_call_true = false;        // AL returned by virtual 0x2f8
  uint32_t items_count = 0;             // WaitPickKeyItems Items array count @0xa0
  bool pick_animation_active = false;   // WaitPickKeyItems byte +0xe0 == 1
  bool pick_item_active = false;        // some entry has byte [entry+0x19c] != 0
  uint32_t resolved_item_count = 0;     // [cmd+0x180]
  bool candidate_glasses_present = false;  // WaitSelectGlass CandidateGlasses count @0xc0 > 0
  bool active_glass_match = false;      // selection object [sel+0xb8] matches a candidate
  bool selection_rejected = false;      // 0x144d6f3d0 returned true
  bool placement_handler_present = true;  // [subsystem+0x1e8] != 0
  bool placement_class_valid = true;    // class check on placement handler passed
  bool glass_input_owner_active = false;  // 0x144d56dc0 +0x2e8(vtable) true
  bool confirm_success = false;         // WaitConfirm byte +0xed result true
  bool confirm_cancel = false;          // WaitConfirm byte +0xec cancel result
  int32_t confirm_cancel_reason = 0;    // WaitConfirm dword +0xf4
  bool confirm_pending = false;         // WaitConfirm wait still active
  // Audio / Fade / Animation / Dialogue / Flow fields
  bool sound_resolved = false;          // 0x144484390 / 0x142e45f70 resolved sound
  bool sound_is_playing = false;
  float volume = 0.0f;
  bool has_name = false;
  bool loop = false;
  float fade_in_time = 0.0f;
  bool keep_after_script_end = false;
  float fade_out_time = 0.0f;
  float bgm_fade_in_time = 0.0f;
  float bgm_fade_out_time = 0.0f;
  bool bgm_keep_after_script_end = false;
  float duration = 0.0f;
  uint32_t color = 0;
  bool has_color = false;
  bool wait = false;
  bool auto_advance = false;
  uint32_t style = 0;
  bool anim_resolved = false;           // Anim InstancedStruct struct+data pointers valid
  bool anim_type_special = false;       // Anim struct class == 0x14447cc20(0) branch
  bool anim_handle_valid = true;        // 0x144daf560/0x144daf620 handle non-null
  bool event_scene = false;
  bool win_flag = false;
};

struct BcsHostHooks {
  std::vector<std::string> calls;
  std::vector<std::string> callbacks;
  bool widget_event_subscribed = false;
  void record(std::string call);
  void callback(std::string name);
};

struct BcsEvalResult {
  bool return_value = false;
  std::string path;
  std::string decision;
  BcsWaitState wait;
};

BcsEvalResult eval_bcs_handler(const BcsHandlerSpec& spec,
                               const BcsCommandState& state,
                               const BcsHostContext& ctx,
                               BcsHostHooks& hooks);
BcsEvalResult eval_bcs_handler(std::string_view short_name,
                               const BcsCommandState& state,
                               const BcsHostContext& ctx,
                               BcsHostHooks& hooks);

// Recovered constants.
constexpr double kMovieTickToSeconds = 1e-7;  // [0x1469262f8] f64 1e-7

}  // namespace dg::story::recovered
