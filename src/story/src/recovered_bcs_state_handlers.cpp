#include "dg/story/recovered_bcs_state_handlers.hpp"

#include <cstring>
#include <utility>

namespace dg {
namespace story {
namespace recovered_bcs_state {

namespace {

// Shipping-exe function VAs used by the modeled Execute bodies.  All targets
// were confirmed by disassembling the Windows x64 shipping binary.
constexpr uint64_t kFnRoot = 0x144d56740;          // root/context resolver
constexpr uint64_t kFnSave = 0x144d56d30;          // root+0x1f8 weakptr resolve
constexpr uint64_t kFnUi = 0x144d56dc0;            // root+0x1e8 weakptr resolve
constexpr uint64_t kFnBoardCtx = 0x144d56ca0;      // root+0x1e0 weakptr resolve
constexpr uint64_t kFnPlayer = 0x144d56ae0;        // player actor resolver
constexpr uint64_t kFnSearchFam = 0x144d56c10;     // search-fam object resolve
constexpr uint64_t kFnSearchFamGate = 0x144d573c0; // search-fam mode gate
constexpr uint64_t kFnMakeFName = 0x141304720;     // FName(&temp, UTF-16 literal)
constexpr uint64_t kFnWorldToTarget = 0x142884850; // GetTarget(world, 0)
constexpr uint64_t kFnWeakCandidate = 0x144cfbcb0; // null weak candidate
constexpr uint64_t kFnArmTimer = 0x144d563d0;      // arm wait timer from cmd

float f32_from_bits(uint32_t bits) {
  float value = 0.0f;
  static_assert(sizeof(value) == sizeof(bits), "IEEE-754 float32 expected");
  std::memcpy(&value, &bits, sizeof(value));
  return value;
}

uint32_t f32_to_bits(float value) {
  uint32_t bits = 0;
  std::memcpy(&bits, &value, sizeof(bits));
  return bits;
}

// Inline weak-object gate shared by fade handlers and SetCameraFOV:
//   world  = cmd->vtable[0x170]()
//   target = GetTarget(world, 0)                    // 0x142884850
//   cand   = GetNullWeakCandidate(0)                // 0x144cfbcb0
//   alive  = candidate's weak-object array slot equals cand (inline)
Handle resolve_gate_target(const CommandBytes& cmd, Host& host) {
  const Handle world =
      host.virtual_call_on_command(cmd, 0x170).as_handle();
  const Handle target =
      host.call(kFnWorldToTarget, {Arg::handle(world), Arg::u32(0)})
          .as_handle();
  if (target == kNull) {
    return kNull;
  }
  const Handle candidate =
      host.call(kFnWeakCandidate, {Arg::u32(0)}).as_handle();
  if (!host.weak_object_matches(target, candidate)) {
    return kNull;
  }
  return target;
}

const HandlerInfo* find_handler_impl(std::string_view class_name) {
  for (const HandlerInfo& info : handlers()) {
    if (class_name == info.class_name) {
      return &info;
    }
  }
  return nullptr;
}

}  // namespace

// ---------------------------------------------------------------------------
// CommandBytes
// ---------------------------------------------------------------------------

uint8_t CommandBytes::u8(std::size_t offset) const {
  return offset < kSize ? bytes[offset] : uint8_t{0};
}

uint32_t CommandBytes::u32(std::size_t offset) const {
  if (offset + 4 > kSize) {
    return 0;
  }
  return static_cast<uint32_t>(bytes[offset]) |
         (static_cast<uint32_t>(bytes[offset + 1]) << 8) |
         (static_cast<uint32_t>(bytes[offset + 2]) << 16) |
         (static_cast<uint32_t>(bytes[offset + 3]) << 24);
}

int32_t CommandBytes::i32(std::size_t offset) const {
  return static_cast<int32_t>(u32(offset));
}

uint64_t CommandBytes::u64(std::size_t offset) const {
  if (offset + 8 > kSize) {
    return 0;
  }
  return static_cast<uint64_t>(u32(offset)) |
         (static_cast<uint64_t>(u32(offset + 4)) << 32);
}

float CommandBytes::f32(std::size_t offset) const {
  return f32_from_bits(u32(offset));
}

void CommandBytes::set_u8(std::size_t offset, uint8_t value) {
  if (offset < kSize) {
    bytes[offset] = value;
  }
}

void CommandBytes::set_u32(std::size_t offset, uint32_t value) {
  if (offset + 4 > kSize) {
    return;
  }
  bytes[offset] = static_cast<uint8_t>(value & 0xFFu);
  bytes[offset + 1] = static_cast<uint8_t>((value >> 8) & 0xFFu);
  bytes[offset + 2] = static_cast<uint8_t>((value >> 16) & 0xFFu);
  bytes[offset + 3] = static_cast<uint8_t>((value >> 24) & 0xFFu);
}

void CommandBytes::set_i32(std::size_t offset, int32_t value) {
  set_u32(offset, static_cast<uint32_t>(value));
}

void CommandBytes::set_u64(std::size_t offset, uint64_t value) {
  if (offset + 8 > kSize) {
    return;
  }
  set_u32(offset, static_cast<uint32_t>(value & 0xFFFFFFFFu));
  set_u32(offset + 4, static_cast<uint32_t>(value >> 32));
}

void CommandBytes::set_f32(std::size_t offset, float value) {
  set_u32(offset, f32_to_bits(value));
}

void CommandBytes::write_zero(std::size_t offset, std::size_t count) {
  for (std::size_t i = 0; i < count && offset + i < kSize; ++i) {
    bytes[offset + i] = 0;
  }
}

// ---------------------------------------------------------------------------
// Arg
// ---------------------------------------------------------------------------

Arg Arg::handle(Handle value) {
  Arg a;
  a.kind = ArgKind::Handle;
  a.u = value;
  return a;
}

Arg Arg::command() {
  Arg a;
  a.kind = ArgKind::Command;
  return a;
}

Arg Arg::cmd_ptr(uint32_t offset) {
  Arg a;
  a.kind = ArgKind::CmdPtr;
  a.aux = offset;
  return a;
}

Arg Arg::local_ptr(uint32_t offset) {
  Arg a;
  a.kind = ArgKind::LocalPtr;
  a.aux = offset;
  return a;
}

Arg Arg::u8(uint8_t value) {
  Arg a;
  a.kind = ArgKind::U8;
  a.u = value;
  return a;
}

Arg Arg::u32(uint32_t value) {
  Arg a;
  a.kind = ArgKind::U32;
  a.u = value;
  return a;
}

Arg Arg::i32(int32_t value) {
  Arg a;
  a.kind = ArgKind::I32;
  a.u = static_cast<uint32_t>(value);
  return a;
}

Arg Arg::u64(uint64_t value) {
  Arg a;
  a.kind = ArgKind::U64;
  a.u = value;
  return a;
}

Arg Arg::f32(float value) {
  Arg a;
  a.kind = ArgKind::F32;
  a.u = f32_to_bits(value);
  return a;
}

Arg Arg::fname(uint64_t value) {
  Arg a;
  a.kind = ArgKind::FName;
  a.u = value;
  return a;
}

Arg Arg::string_literal(uint64_t va, std::string_view value) {
  Arg a;
  a.kind = ArgKind::StringLiteral;
  a.u = va;
  a.text.assign(value.data(), value.size());
  return a;
}

// ---------------------------------------------------------------------------
// Handler table (sorted by class name; matches the generated manifest)
// ---------------------------------------------------------------------------

const std::vector<HandlerInfo>& handlers() {
  static const std::vector<HandlerInfo> kHandlers = {
      {"BCS_ChobiCommand_AddCoin", "AddCoin", "add_coin_saturating",
       0x144d724e0ULL, 90, 0x144d724b0ULL, ReturnContract::ConstantFalse},
      {"BCS_ChobiCommand_AdvanceChallengeRounds", "AdvanceChallengeRounds",
       "advance_challenge_rounds", 0x144d72570ULL, 90, 0x144d72540ULL,
       ReturnContract::ConstantFalse},
      {"BCS_ChobiCommand_ApplyBattleStartBonus", "ApplyBattleStartBonus",
       "apply_battle_start_bonus", 0x144d72600ULL, 42, 0x144d725d0ULL,
       ReturnContract::ConstantFalse},
      {"BCS_ChobiCommand_BoardEndFaceToCamera", "BoardEndFaceToCamera",
       "board_face_to_camera", 0x144d72b10ULL, 45, 0x144d72710ULL,
       ReturnContract::ConstantFalse},
      {"BCS_ChobiCommand_BoardFaceToCamera", "BoardFaceToCamera",
       "board_face_to_camera", 0x144d72b40ULL, 45, 0x144d72740ULL,
       ReturnContract::ConstantFalse},
      {"BCS_ChobiCommand_ClearFamRoomMorningTalk", "ClearFamRoomMorningTalk",
       "clear_fam_room_morning_talk", 0x144d72ba0ULL, 68, 0x144d72b70ULL,
       ReturnContract::ConstantFalse},
      {"BCS_ChobiCommand_EndBoardDrinkPreview", "EndBoardDrinkPreview",
       "board_drink_preview", 0x144d709d0ULL, 42, 0x144d709a0ULL,
       ReturnContract::ConstantFalse},
      {"BCS_ChobiCommand_EndMainGame", "EndMainGame",
       "end_or_restart_main_game", 0x144d72f20ULL, 56, 0x144d72ef0ULL,
       ReturnContract::ConstantFalse},
      {"BCS_ChobiCommand_HideSearchFam", "HideSearchFam", "toggle_search_fam",
       0x144d6a0d0ULL, 70, 0x144d6a0a0ULL, ReturnContract::ConstantFalse},
      {"BCS_ChobiCommand_LockInput", "LockInput", "lock_input",
       0x144d70bd0ULL, 131, 0x144d70ba0ULL, ReturnContract::ConstantFalse},
      {"BCS_ChobiCommand_MarkPaintingSeen", "MarkPaintingSeen",
       "mark_painting_seen", 0x144d73060ULL, 107, 0x144d73030ULL,
       ReturnContract::ConstantFalse},
      {"BCS_ChobiCommand_MarkTipAcquired", "MarkTipAcquired",
       "mark_tip_acquired", 0x144d73160ULL, 55, 0x144d73130ULL,
       ReturnContract::ConstantFalse},
      {"BCS_ChobiCommand_PrepareBoardDrinkPreview", "PrepareBoardDrinkPreview",
       "board_drink_preview", 0x144d70fb0ULL, 42, 0x144d70f80ULL,
       ReturnContract::ConstantFalse},
      {"BCS_ChobiCommand_RecordOneNight", "RecordOneNight", "record_one_night",
       0x144d733c0ULL, 68, 0x144d73390ULL, ReturnContract::ConstantFalse},
      {"BCS_ChobiCommand_ResetDepthOfField", "ResetDepthOfField",
       "fade_reset", 0x144d67b70ULL, 152, 0x144d67b30ULL,
       ReturnContract::ConditionalYield},
      {"BCS_ChobiCommand_ResetScreenDark", "ResetScreenDark", "fade_reset",
       0x144d67d50ULL, 152, 0x144d67d10ULL,
       ReturnContract::ConditionalYield},
      {"BCS_ChobiCommand_ResetVignette", "ResetVignette", "fade_reset",
       0x144d67e30ULL, 152, 0x144d67df0ULL,
       ReturnContract::ConditionalYield},
      {"BCS_ChobiCommand_RestartMainGame", "RestartMainGame",
       "end_or_restart_main_game", 0x144d735c0ULL, 56, 0x144d73590ULL,
       ReturnContract::ConstantFalse},
      {"BCS_ChobiCommand_ResumeSearchMode", "ResumeSearchMode",
       "resume_search_mode", 0x144d73630ULL, 56, 0x144d73600ULL,
       ReturnContract::ConstantFalse},
      {"BCS_ChobiCommand_SetCameraFOV", "SetCameraFOV", "set_camera_fov",
       0x144d67f00ULL, 113, 0x144d67ed0ULL, ReturnContract::ConstantFalse},
      {"BCS_ChobiCommand_SetChallengeBGMLevel", "SetChallengeBGMLevel",
       "set_challenge_bgm_level", 0x144d73c10ULL, 54, 0x144d73be0ULL,
       ReturnContract::ConstantFalse},
      {"BCS_ChobiCommand_SetFamInRoom", "SetFamInRoom", "set_fam_in_room",
       0x144d73c80ULL, 82, 0x144d73c50ULL, ReturnContract::ConstantFalse},
      {"BCS_ChobiCommand_SetFamRoomDocumentsRead", "SetFamRoomDocumentsRead",
       "set_fam_room_documents_read", 0x144d73d10ULL, 55, 0x144d73ce0ULL,
       ReturnContract::ConstantFalse},
      {"BCS_ChobiCommand_SetGoddessFragmentDisplayHidden",
       "SetGoddessFragmentDisplayHidden",
       "set_goddess_fragment_display_hidden", 0x144d73d80ULL, 53,
       0x144d73d50ULL, ReturnContract::ConstantFalse},
      {"BCS_ChobiCommand_SetPlayerInFamRoom", "SetPlayerInFamRoom",
       "set_player_in_fam_room", 0x144d74720ULL, 55, 0x144d746f0ULL,
       ReturnContract::ConstantFalse},
      {"BCS_ChobiCommand_SetPlayerLocation", "SetPlayerLocation",
       "set_player_location", 0x144d71460ULL, 74, 0x144d71420ULL,
       ReturnContract::ConstantFalse},
      {"BCS_ChobiCommand_SetScreenDark", "SetScreenDark", "set_screen_dark",
       0x144d68940ULL, 160, 0x144d68900ULL,
       ReturnContract::ConditionalYield},
      {"BCS_ChobiCommand_SetVignette", "SetVignette", "set_vignette",
       0x144d68a20ULL, 160, 0x144d689e0ULL,
       ReturnContract::ConditionalYield},
      {"BCS_ChobiCommand_ShowBoardDrinkPreview", "ShowBoardDrinkPreview",
       "board_drink_preview", 0x144d71670ULL, 42, 0x144d71640ULL,
       ReturnContract::ConstantFalse},
      {"BCS_ChobiCommand_ShowSearchFam", "ShowSearchFam", "toggle_search_fam",
       0x144d6cb20ULL, 70, 0x144d6caf0ULL, ReturnContract::ConstantFalse},
      {"BCS_ChobiCommand_StartComicNoSkip", "StartComicNoSkip",
       "start_comic_no_skip", 0x144d8c0e0ULL, 80, 0x144d8c0b0ULL,
       ReturnContract::DynamicBool},
      {"BCS_ChobiCommand_TiltBoard", "TiltBoard", "tilt_board",
       0x144d74c60ULL, 79, 0x144d74c30ULL, ReturnContract::ConstantFalse},
      {"BCS_ChobiCommand_UseBarDrink", "UseBarDrink", "use_bar_drink",
       0x144d74ce0ULL, 123, 0x144d74cb0ULL, ReturnContract::ConstantFalse},
  };
  return kHandlers;
}

const HandlerInfo* find_handler(std::string_view class_name) {
  return find_handler_impl(class_name);
}

bool initialize_command(std::string_view class_name, CommandBytes& cmd) {
  if (find_handler_impl(class_name) == nullptr) {
    return false;
  }
  cmd.bytes.fill(0);
  if (class_name == "BCS_ChobiCommand_SetChallengeBGMLevel") {
    cmd.set_i32(0x98, 0);
  } else if (class_name == "BCS_ChobiCommand_SetFamRoomDocumentsRead" ||
             class_name == "BCS_ChobiCommand_SetPlayerInFamRoom" ||
             class_name == "BCS_ChobiCommand_SetFamInRoom" ||
             class_name == "BCS_ChobiCommand_TiltBoard") {
    cmd.set_u8(0x98, 0);
  } else if (class_name == "BCS_ChobiCommand_MarkTipAcquired" ||
             class_name == "BCS_ChobiCommand_MarkPaintingSeen") {
    cmd.set_u64(0x98, 0);
  } else if (class_name == "BCS_ChobiCommand_SetGoddessFragmentDisplayHidden") {
    cmd.set_u8(0x98, 1);
  } else if (class_name == "BCS_ChobiCommand_AddCoin") {
    cmd.set_i32(0x98, 0);
  } else if (class_name == "BCS_ChobiCommand_SetPlayerLocation") {
    cmd.write_zero(0x98, 24);  // Location (3 x double) ctor stores 0.0
  } else if (class_name == "BCS_ChobiCommand_LockInput") {
    cmd.set_u32(0x98, 0x00000000u);  // Seconds = 0.0f
  } else if (class_name == "BCS_ChobiCommand_AdvanceChallengeRounds") {
    cmd.set_i32(0x98, 5);
  } else if (class_name == "BCS_ChobiCommand_ResetDepthOfField" ||
             class_name == "BCS_ChobiCommand_ResetScreenDark" ||
             class_name == "BCS_ChobiCommand_ResetVignette") {
    cmd.set_u32(0x98, 0x3f000000u);  // Duration = 0.5f
    cmd.set_u8(0x9c, 0);
  } else if (class_name == "BCS_ChobiCommand_SetScreenDark") {
    cmd.set_u32(0x98, 0x3eb33333u);  // DarkAdd = 0.35f
    cmd.set_u32(0x9c, 0x3f000000u);  // Duration = 0.5f
    cmd.set_u8(0xa0, 0);
  } else if (class_name == "BCS_ChobiCommand_SetVignette") {
    cmd.set_u32(0x98, 0x3ecccccdU);  // Intensity = 0.4f
    cmd.set_u32(0x9c, 0x3f000000u);  // Duration = 0.5f
    cmd.set_u8(0xa0, 0);
  } else if (class_name == "BCS_ChobiCommand_SetCameraFOV") {
    cmd.set_u32(0x98, 0x00000000u);  // FOV = 0.0f
  }
  return true;
}

ExecResult execute_handler(std::string_view class_name,
                           const CommandBytes& cmd, Host& host) {
  const HandlerInfo* info = find_handler_impl(class_name);
  if (info == nullptr) {
    return ExecResult{false, false, false};
  }
  ExecResult out{true, true, false};
  const std::string_view name = info->short_name;

  if (name == "ApplyBattleStartBonus") {
    const Handle root = host.call(kFnRoot, {Arg::command()}).as_handle();
    if (root != kNull) {
      const Handle ctx =
          host.call(kFnBoardCtx, {Arg::handle(root)}).as_handle();
      if (ctx != kNull) {
        host.call(0x144deb400ULL, {Arg::handle(ctx)});
      }
    }
  } else if (name == "ClearFamRoomMorningTalk") {
    const Handle root = host.call(kFnRoot, {Arg::command()}).as_handle();
    if (root != kNull) {
      const Handle save =
          host.call(kFnSave, {Arg::handle(root)}).as_handle();
      if (save != kNull) {
        host.call(0x144e08aa0ULL, {Arg::handle(save)});
        host.call(0x144e06500ULL, {Arg::handle(save)});
      }
    }
  } else if (name == "RecordOneNight") {
    const Handle root = host.call(kFnRoot, {Arg::command()}).as_handle();
    if (root != kNull) {
      const Handle save =
          host.call(kFnSave, {Arg::handle(root)}).as_handle();
      if (save != kNull) {
        host.call(0x144e0f100ULL, {Arg::handle(save)});
        host.call(0x144e06500ULL, {Arg::handle(save)});
      }
    }
  } else if (name == "EndMainGame" || name == "RestartMainGame" ||
             name == "ResumeSearchMode") {
    const Handle root = host.call(kFnRoot, {Arg::command()}).as_handle();
    if (root != kNull) {
      const Handle root2 = host.call(kFnRoot, {Arg::command()}).as_handle();
      const uint64_t accessor = (name == "ResumeSearchMode") ? kFnUi
                                                             : kFnBoardCtx;
      const Handle obj =
          host.call(accessor, {Arg::handle(root2)}).as_handle();
      if (obj != kNull) {
        const uint64_t effect = (name == "EndMainGame")      ? 0x144defc00ULL
                                : (name == "RestartMainGame") ? 0x144df5ed0ULL
                                                              : 0x144e1e040ULL;
        host.call(effect, {Arg::handle(obj)});
      }
    }
  } else if (name == "PrepareBoardDrinkPreview" ||
             name == "ShowBoardDrinkPreview" ||
             name == "EndBoardDrinkPreview") {
    const Handle root = host.call(kFnRoot, {Arg::command()}).as_handle();
    if (root != kNull) {
      const Handle ui = host.call(kFnUi, {Arg::handle(root)}).as_handle();
      if (ui != kNull) {
        const uint64_t effect = (name == "PrepareBoardDrinkPreview")
                                    ? 0x144e1b770ULL
                                : (name == "ShowBoardDrinkPreview")
                                    ? 0x144e17740ULL
                                    : 0x144e189a0ULL;
        host.call(effect, {Arg::handle(ui)});
      }
    }
  } else if (name == "SetChallengeBGMLevel") {
    const Handle root = host.call(kFnRoot, {Arg::command()}).as_handle();
    if (root != kNull) {
      const Handle save = host.call(kFnSave, {Arg::handle(root)}).as_handle();
      if (save != kNull) {
        host.call(0x144e12700ULL,
                  {Arg::handle(save), Arg::i32(cmd.i32(0x98))});
      }
    }
  } else if (name == "SetFamRoomDocumentsRead") {
    const Handle root = host.call(kFnRoot, {Arg::command()}).as_handle();
    if (root != kNull) {
      const Handle ui = host.call(kFnUi, {Arg::handle(root)}).as_handle();
      if (ui != kNull) {
        host.call(0x144e1f400ULL,
                  {Arg::handle(ui), Arg::u8(cmd.u8(0x98))});
      }
    }
  } else if (name == "SetPlayerInFamRoom") {
    const Handle root = host.call(kFnRoot, {Arg::command()}).as_handle();
    if (root != kNull) {
      const Handle ui = host.call(kFnUi, {Arg::handle(root)}).as_handle();
      if (ui != kNull) {
        host.call(0x144e200d0ULL,
                  {Arg::handle(ui), Arg::u8(cmd.u8(0x98))});
      }
    }
  } else if (name == "SetFamInRoom") {
    const Handle root = host.call(kFnRoot, {Arg::command()}).as_handle();
    if (root != kNull) {
      const Handle save = host.call(kFnSave, {Arg::handle(root)}).as_handle();
      if (save != kNull) {
        host.call(0x144e12aa0ULL,
                  {Arg::handle(save), Arg::u8(cmd.u8(0x98))});
        host.call(0x144e06500ULL, {Arg::handle(save)});
      }
    }
  } else if (name == "MarkTipAcquired") {
    const Handle root = host.call(kFnRoot, {Arg::command()}).as_handle();
    if (root != kNull) {
      const Handle save = host.call(kFnSave, {Arg::handle(root)}).as_handle();
      if (save != kNull) {
        host.call(0x144e0dc30ULL,
                  {Arg::handle(save), Arg::u64(cmd.u64(0x98))});
      }
    }
  } else if (name == "MarkPaintingSeen") {
    const uint64_t painting_id = cmd.u64(0x98);
    if (host.call(0x144e1aa10ULL, {Arg::u64(painting_id)}).as_bool()) {
      const Handle root = host.call(kFnRoot, {Arg::command()}).as_handle();
      if (root != kNull) {
        const Handle save =
            host.call(kFnSave, {Arg::handle(root)}).as_handle();
        if (save != kNull) {
          if (host
                  .call(0x144e0d7d0ULL,
                        {Arg::handle(save), Arg::u64(painting_id)})
                  .as_bool()) {
            host.call(0x144e06500ULL, {Arg::handle(save)});
          }
        }
      }
    }
  } else if (name == "SetGoddessFragmentDisplayHidden") {
    const Handle root = host.call(kFnRoot, {Arg::command()}).as_handle();
    if (root != kNull) {
      const Handle ui = host.call(kFnUi, {Arg::handle(root)}).as_handle();
      if (ui != kNull) {
        host.store_u8(ui, 0x228, cmd.u8(0x98));
      }
    }
  } else if (name == "AddCoin") {
    const Handle root = host.call(kFnRoot, {Arg::command()}).as_handle();
    if (root != kNull) {
      const Handle save = host.call(kFnSave, {Arg::handle(root)}).as_handle();
      if (save != kNull) {
        const int64_t current =
            static_cast<int64_t>(static_cast<int32_t>(host.load_u32(save, 0x238)));
        const int64_t sum = current + static_cast<int64_t>(cmd.i32(0x98));
        int64_t clamped = sum;
        if (clamped > INT32_MAX) {
          clamped = INT32_MAX;
        }
        if (clamped < INT32_MIN) {
          clamped = INT32_MIN;
        }
        host.call(0x144e12810ULL,
                  {Arg::handle(save),
                   Arg::u32(static_cast<uint32_t>(static_cast<int32_t>(clamped)))});
      }
    }
  } else if (name == "HideSearchFam" || name == "ShowSearchFam") {
    const Handle root = host.call(kFnRoot, {Arg::command()}).as_handle();
    if (root != kNull) {
      if (host.call(kFnSearchFamGate, {Arg::handle(root)}).as_bool()) {
        const Handle obj =
            host.call(kFnSearchFam, {Arg::handle(root)}).as_handle();
        if (obj != kNull) {
          host.virtual_call(obj, 0x348,
                            {Arg::u8(name == "HideSearchFam" ? uint8_t{1}
                                                             : uint8_t{0})});
        }
      }
    }
  } else if (name == "TiltBoard") {
    const Handle root = host.call(kFnRoot, {Arg::command()}).as_handle();
    if (root != kNull) {
      const Handle ctx =
          host.call(kFnBoardCtx, {Arg::handle(root)}).as_handle();
      if (ctx != kNull) {
        const Handle actor = host.load_u64(ctx, 0x2a8);
        if (actor != kNull) {
          const uint64_t effect =
              cmd.u8(0x98) != 0 ? 0x144e42f40ULL : 0x144e428b0ULL;
          host.call(effect, {Arg::handle(actor)});
        }
      }
    }
  } else if (name == "BoardFaceToCamera" ||
             name == "BoardEndFaceToCamera") {
    const uint64_t string_va = (name == "BoardFaceToCamera") ? 0x147938af0ULL
                                                             : 0x147938b18ULL;
    const char* text = (name == "BoardFaceToCamera") ? "StartFaceToCamera"
                                                     : "EndFaceToCamera";
    const Result fname = host.call(
        kFnMakeFName,
        {Arg::local_ptr(0x38), Arg::string_literal(string_va, text)});
    host.call(0x144d72770ULL, {Arg::command(), Arg::fname(fname.u)});
  } else if (name == "StartComicNoSkip") {
    const Result comic =
        host.call(0x144d8be60ULL, {Arg::command()});
    out.yield = comic.as_bool();
    const Handle manager =
        host.call(0x144d55f90ULL, {Arg::command()}).as_handle();
    if (manager != kNull) {
      const Result fname = host.call(
          kFnMakeFName, {Arg::local_ptr(0x38),
                         Arg::string_literal(0x1479397b8ULL,
                                             "StartComicNoSkip")});
      host.call(0x144d56170ULL,
                {Arg::handle(manager), Arg::fname(fname.u)});
    }
  } else if (name == "SetPlayerLocation") {
    const Handle root = host.call(kFnRoot, {Arg::command()}).as_handle();
    if (root != kNull) {
      const Handle root2 = host.call(kFnRoot, {Arg::command()}).as_handle();
      const Handle actor =
          host.call(kFnPlayer, {Arg::handle(root2)}).as_handle();
      if (actor != kNull) {
        host.call(0x14240a3b0ULL,
                  {Arg::handle(actor), Arg::cmd_ptr(0x98), Arg::u32(0),
                   Arg::u32(0), Arg::u8(0)});
      }
    }
  } else if (name == "UseBarDrink") {
    const Handle root = host.call(kFnRoot, {Arg::command()}).as_handle();
    if (root != kNull) {
      const Handle ui = host.call(kFnUi, {Arg::handle(root)}).as_handle();
      const Handle save = host.call(kFnSave, {Arg::handle(root)}).as_handle();
      if (ui != kNull && save != kNull) {
        if (host.virtual_call(ui, 0x2e8, {}).as_bool()) {
          if (host.load_u8(ui, 0xc8) == 0) {
            if (host.load_u8(ui, 0x212) == 0) {
              host.call(0x144e0f760ULL, {Arg::handle(save)});
              host.call(0x144e1f3d0ULL, {Arg::handle(ui), Arg::u8(1)});
            }
          }
        }
      }
    }
  } else if (name == "LockInput") {
    const float seconds = cmd.f32(0x98);
    // comiss xmm0(0.0f), [cmd+0x98]; jae return -> proceed when !(0 >= sec)
    // (NaN proceeds, matching x86 comiss CF=1).
    if (!(0.0f >= seconds)) {
      const Handle controller =
          host.call(0x144de49e0ULL, {}).as_handle();
      if (controller != kNull) {
        const Result fname = host.call(
            kFnMakeFName,
            {Arg::local_ptr(0x58),
             Arg::string_literal(0x1471a29b8ULL, "Script")});
        host.call(0x144de5440ULL,
                  {Arg::handle(controller), Arg::local_ptr(0x50),
                   Arg::handle(controller), Arg::fname(fname.u),
                   Arg::f32(seconds)});
      }
    }
  } else if (name == "AdvanceChallengeRounds") {
    const Handle root = host.call(kFnRoot, {Arg::command()}).as_handle();
    if (root != kNull) {
      const Handle save = host.call(kFnSave, {Arg::handle(root)}).as_handle();
      if (save != kNull) {
        const int32_t count = cmd.i32(0x98);
        const uint32_t previous =
            host.call(0x144e0a690ULL,
                      {Arg::handle(save), Arg::i32(count)})
                .as_u32();
        host.call(0x144e13590ULL,
                  {Arg::handle(save), Arg::i32(count),
                   Arg::u32(previous)});
      }
    }
  } else if (name == "ResetDepthOfField" || name == "ResetScreenDark" ||
             name == "ResetVignette") {
    const Handle target = resolve_gate_target(cmd, host);
    if (target != kNull) {
      const uint64_t effect = (name == "ResetDepthOfField")
                                  ? 0x144db5cc0ULL
                              : (name == "ResetScreenDark") ? 0x144db5d80ULL
                                                            : 0x144db5dd0ULL;
      const float duration = cmd.f32(0x98);
      host.call(effect, {Arg::handle(target), Arg::f32(duration)});
      if (cmd.u8(0x9c) != 0 && duration > 0.0f) {
        host.call(kFnArmTimer, {Arg::command()});
        out.yield = true;
      }
    }
  } else if (name == "SetScreenDark" || name == "SetVignette") {
    const Handle target = resolve_gate_target(cmd, host);
    if (target != kNull) {
      const uint64_t effect =
          (name == "SetScreenDark") ? 0x144db5fa0ULL : 0x144db6010ULL;
      const float value = cmd.f32(0x98);
      const float duration = cmd.f32(0x9c);
      host.call(effect,
                {Arg::handle(target), Arg::f32(value), Arg::f32(duration)});
      if (cmd.u8(0xa0) != 0 && duration > 0.0f) {
        host.call(kFnArmTimer, {Arg::command()});
        out.yield = true;
      }
    }
  } else if (name == "SetCameraFOV") {
    const Handle target = resolve_gate_target(cmd, host);
    if (target != kNull) {
      const float fov = cmd.f32(0x98);
      const float clamped = fov > 0.0f ? fov : 0.0f;  // maxss xmm1, 0.0f
      host.store_f32(target, 0x29a0, clamped);
    }
  } else {
    out.found = false;
    out.modeled = false;
  }
  return out;
}

}  // namespace recovered_bcs_state
}  // namespace story
}  // namespace dg
