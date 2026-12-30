// p17 helper (agent-6): exe-recovered EventScript condition model.
//
// Additive host-testable model covering all 53 EventScript condition classes
// (46 BCS_ChobiCondition_* + 7 CBS_Condition_*).  Every row in the generated
// descriptor table carries the shipping-exe Evaluate VA/size/SHA-256, the
// serialized-property offsets, the direct helper chain and a canonical formula
// string (see analysis/gameplay/p17_agent6_condition_semantics.json and
// tools/gameplay/p17_agent6_condition_semantics.py).
//
// Unlike the clean-room r14 condition_providers.cpp (38 BCS predicates over
// inferred RuntimeState), this model transcribes the exact native predicates:
//
//   exact (37)                predicate fully evaluated from explicit typed
//                             state slots mirroring the observed object fields;
//   delegated_gate (8)        the exact Evaluate gate/accessor preconditions
//                             (context gate 0x144d56780, ca0/d30 accessors,
//                             cbs arg provider 0x144487040, cmd+0x38 != 0 for
//                             TipAcquired) are enforced, then the unresolved
//                             helper body is delegated to a resolver hook with
//                             the helper VAs recorded in the manifest;
//   delegated_int_compare (1) challenge lookup + delegated helper value, then
//                             the recovered 0x14448d300 signed compare;
//   delegated (7)             whole predicate delegated (complex registry /
//                             array / probability helpers); VA chains recorded.
//
// The model never applies the outer bNegate XOR: like the raw VM predicate the
// return value is the un-negated Evaluate result.
#pragma once

#include <cstddef>
#include <cstdint>
#include <functional>
#include <optional>
#include <string_view>
#include <utility>
#include <vector>

namespace dg::event_runtime {

enum class ConditionFamily : uint8_t { Bcs = 0, Cbs = 1 };
enum class ConditionSupport : uint8_t {
  Exact = 0,
  DelegatedGate = 1,
  DelegatedIntCompare = 2,
  Delegated = 3,
};
enum class ConditionKind : uint8_t {
  ConstantFalse = 0,
  ByteFlag,
  ByteIsZero,
  ZeroPair,
  CompareFieldI32,
  CompareByteRhs,
  AlcoholPercent,
  CutInKindCompare,
  ChallengeBgmLevel,
  ChallengeMode,
  ChallengeCanAdvance,
  CurrentRoundInline,
  EndingAchieved,
  EndingReachedThisRun,
  OneNightEnding,
  EverAcquiredKey,
  HeldKey,
  CanResumeSearch,
  SeenFirstPlayHelp,
  RabbitHasMemo,
  FamDefeatSealed,
  CbsBool,
  CbsRandom,
  CbsResultIndex,
  CbsResultTag,
  DelegateGateCa0,
  DelegateGateD30,
  DelegateGateD30KeyNonzero,
  DelegateGateCbsArg,
  DelegateIntCompare,
  DelegateFull,
};
enum class AccessorId : uint8_t {
  None = 0,
  Ca0,
  Dc0,
  D30,
  C10,
  Challenge,
  Ending,
  KeyRegistry,
  CbsArgProvider,
  FamDefeat,
};

struct RecoveredConditionDescriptor {
  const char* class_name;
  ConditionFamily family;
  ConditionSupport support;
  ConditionKind kind;
  AccessorId accessor;
  // 0 = none; 1 = 0x144d61630 signed i64 compare; 2 = 0x14448d300 signed i32
  // compare; 3 = inline signed i32 jump table in CurrentRound Evaluate.
  uint8_t comparator;
  uint8_t op_offset;
  uint8_t value_offset;
  uint16_t field_offset;
  int32_t param;
  uint16_t export_count;
  uint8_t script_count;
  uint64_t evaluate_va;
  uint32_t evaluate_size;
  const char* evaluate_sha256;
  const char* formula;
  uint32_t helper_begin;
  uint32_t helper_count;
};

// Typed state slots.  Each field names its observed object offset in the
// recovered condition object graph.  `present` mirrors the weak-pointer /
// lookup chain having produced a non-null object.
struct Ca0State {
  bool present = false;
  int32_t current_phase_c0 = 0;       // +0xc0 CurrentPhase
  int32_t current_turn_raw_37c = 0;   // +0x37c CurrentTurn (Evaluate adds 1)
  uint8_t first_cheer_counter_378 = 0;  // +0x378 FirstCheer (== 0 -> true)
  uint8_t player_goes_first_394 = 0;  // +0x394 PlayerGoesFirst
  uint8_t level_advanced_45a = 0;     // +0x45a LevelAdvanced
  // Non-null items of the ca0 TArray at +0x2b8, in array order; each value is
  // the item's byte at +0x154 consumed by 0x144dce340 (FamTrickCutIn).
  std::vector<uint8_t> trick_cut_in_kinds_154;
};

struct Dc0State {
  bool present = false;
  uint8_t lose_flag_c8 = 0;                  // +0xc8 LoseSearch (== 0)
  uint8_t lose_flag_70 = 0;                  // +0x70 LoseSearch (== 0)
  uint8_t search_resumed_1f0 = 0;            // +0x1f0 SearchResumed
  uint8_t fam_room_documents_read_211 = 0;   // +0x211 FamRoomDocumentsRead
  uint8_t bar_drink_used_212 = 0;            // +0x212 BarDrinkUsed
};

struct TipMemoState {
  bool ptr_3e0_present = false;
  uint8_t ptr_3e0_flag_17a = 0;
  uint8_t flag_3f0 = 0;
  bool ptr_3d8_present = false;
  uint8_t ptr_3d8_flag_17a = 0;
};

struct D30State {
  bool present = false;
  uint8_t new_game_198 = 0;              // +0x198 NewGame
  uint8_t after_retry_199 = 0;           // +0x199 AfterRetry
  uint8_t fam_in_room_25c = 0;           // +0x25c FamInRoom
  uint8_t fam_room_morning_talk_25d = 0; // +0x25d FamRoomMorningTalk
  int32_t one_night_counter_260 = 0;     // +0x260 OneNightEnding (0x144e0b710)
  TipMemoState tip_memo;                 // +0x3e0/+0x3f0/+0x3d8 for 144e0bfa0
  // Challenge gates read from d30 by ChallengeMode (0x144e0c540) and
  // ChallengeCanAdvanceN (0x144e08170, via 0x144e0aec0).
  bool has_challenge_2d0 = false;        // d30+0x2d0 non-null
  int32_t challenge_max_level_120 = 0;   // [d30+0x2d0]+0x120
  int32_t challenge_level_19c = 0;       // d30+0x19c
  int32_t challenge_counter_274 = 0;     // d30+0x274
  int32_t challenge_threshold_238 = 0;   // d30+0x238
  bool advance_ctx_present = false;      // 0x144e0aec0(d30, level) non-null
  uint8_t advance_byte_90 = 0;           // advance ctx +0x90
  int32_t advance_limit_a8 = 0;          // advance ctx +0xa8
  // TArray at advance ctx +0x40, 8-byte entries {int32 key, int32 value}.
  std::vector<std::pair<int32_t, int32_t>> advance_entries_40;
};

struct C10State {
  bool present = false;       // 0x144d56c10 chain succeeded incl. [+0x340]
  int32_t numerator_124 = 0;  // +0x124 FamAlcoholPercent
  int32_t denominator_12c = 0;  // +0x12c FamAlcoholPercent
  uint8_t alcohol_state_1a0 = 0;  // +0x1a0 FamAlcoholState
};

struct ChallengeObjectState {
  bool present = false;           // 0x144cfba40 + 0x142f072e0 lookup succeeded
  bool has_sub_2d0 = false;       // [challenge+0x2d0] non-null
  int32_t sub_2d0_max_level_120 = 0;  // [[+0x2d0]+0x120]
  int32_t level_19c = 0;          // +0x19c GameLevel
  int32_t bgm_level_1e4 = 0;      // +0x1e4 ChallengeBGMLevel
  int32_t round_26c = 0;          // +0x26c CurrentRound
  int32_t remain_life_244 = 0;    // +0x244 RemainLife
};

struct EndingState {
  bool present = false;  // map lookup object non-null
  bool ptr_3e0_present = false;
  std::vector<int32_t> ptr_3e0_achieved_158;  // [+0x158..+0x160]
  uint8_t flag_3f0 = 0;
  bool has_3d8 = false;
  std::vector<int32_t> obj_3d8_achieved_158;  // [0x3d8]+0x158
  std::vector<int32_t> obj_3d8_this_run_168;  // [0x3d8]+0x168
};

struct KeyRegistryState {
  bool present = false;  // registry object non-null
  std::vector<uint64_t> ever_acquired_d8;  // +0xd8 / +0xe0
  std::vector<uint64_t> held_c8;           // +0xc8 / +0xd0
};

struct SearchResumeState {
  bool present = false;  // 0x144e181a0 lookup result non-null
  int32_t progress_28 = 0;  // +0x28
  uint8_t flag_280 = 0;     // +0x280
};

struct RabbitMemoState {
  bool d30_80_target_present = false;  // d30+0x80 target resolved via 0x144cfc020
  struct Entry {
    bool target_matches = false;  // entry+0x14 weak ptr == target
    uint8_t flag_1c = 0;          // entry+0x1c: ==0 decides, !=0 continue
    uint64_t value_4 = 0;         // qword at entry+4 (out param value)
  };
  std::vector<Entry> dc0_200_entries;  // dc0 TArray +0x200 stride 0x20
};

struct FamDefeatState {
  bool present = false;  // 0x144d9cac0 chain produced [..+0x340] object
  uint8_t flag_121 = 0;  // +0x121
};

struct GlobalSaveState {
  bool present = false;   // 0x144e03a70() non-null
  int32_t required_2b4 = 0;  // +0x2b4 (OneNightEnding)
};

struct RecoveredConditionState {
  // Result of the 0x144d56780 (->0x144d61720) context gate.  Only conditions
  // whose Evaluate calls the gate consult this flag.
  bool context_gate = true;
  Ca0State ca0;
  Dc0State dc0;
  D30State d30;
  C10State c10;
  ChallengeObjectState challenge;
  EndingState ending;
  KeyRegistryState key_registry;
  SearchResumeState search_resume;
  RabbitMemoState rabbit_memo;
  FamDefeatState fam_defeat;
  GlobalSaveState global_save;
  // CBS_Condition_ResultIndex / ResultTag / Arg* provider from 0x144487040.
  bool cbs_arg_provider_present = false;
  int32_t cbs_result_index_180 = 0;  // 0x144487810
  uint64_t cbs_result_tag_178 = 0;   // 0x144487820
};

// Raw serialized condition property slots (offsets on the condition object).
struct RecoveredConditionCommand {
  uint8_t u8_op_38 = 0;      // +0x38 compare op (BCS, CBS ResultIndex)
  uint8_t u8_op_40 = 0;      // +0x40 compare op (CBS ArgInt)
  uint8_t u8_value_39 = 0;   // +0x39 byte operand (FamAlcoholState/FamTrickCutIn)
  bool bool_38 = false;      // +0x38 CBS Bool leaf
  float float_38 = 0.0f;     // +0x38 CBS Random probability
  int32_t i32_38 = 0;        // +0x38 int32 EndingID (EndingAchieved/EndingReachedThisRun)
  int32_t i32_3c = 0;        // +0x3c int32 rhs (BCS table compares, CBS ResultIndex)
  uint32_t u32_44 = 0;       // +0x44 CBS ArgInt value
  uint64_t u64_38 = 0;       // +0x38 key/tag qword
  uint64_t u64_40 = 0;       // +0x40 tag qword (CBS ArgTag)
};

struct RecoveredConditionContext {
  using Resolver = std::function<bool(const RecoveredConditionDescriptor&,
                                      const RecoveredConditionState&,
                                      const RecoveredConditionCommand&)>;
  using IntResolver = std::function<std::optional<int32_t>(
      const RecoveredConditionDescriptor&, const RecoveredConditionState&)>;
  using RandFn = std::function<int()>;
  Resolver resolve;          // delegated_gate / delegated kinds
  IntResolver resolve_int;   // delegated_int_compare (FamTableLevel)
  RandFn rand_fn;            // C rand()-compatible source (default: 0)
};

// Metadata accessors backed by the generated table.
const RecoveredConditionDescriptor* recovered_condition_descriptors(size_t* count);
const RecoveredConditionDescriptor* find_recovered_condition(std::string_view class_name);
const uint64_t* recovered_condition_helper_vas(size_t* count);
// Returns the descriptor's direct helper VA chain and sets *count.
const uint64_t* recovered_condition_helper_chain(const RecoveredConditionDescriptor& descriptor,
                                                 size_t* count);

// Exact helper transcriptions.
// 0x144d61630: signed 64-bit compare, op>5 -> false.
bool recovered_compare_i64(uint8_t op, int64_t lhs, int64_t rhs);
// 0x14448d300: signed 32-bit compare, op>5 -> false.
bool recovered_compare_i32(uint8_t op, int32_t lhs, int32_t rhs);
// 0x146952cb4 float constant 0x38000100 = 0x1.0002p-15 (3.051851e-05f).
float recovered_random_scale();
// 0x144dce340 mapping over the first two non-null +0x154 bytes.
uint8_t recovered_cutin_kind(const std::vector<uint8_t>& kinds_154);
// 0x144e0a460 helper used by ChallengeBGMLevel.
int32_t recovered_challenge_bgm_level(const ChallengeObjectState& challenge);
// 0x144e08170 helper used by ChallengeCanAdvance5/10.
bool recovered_challenge_can_advance(const D30State& d30, int32_t n);

// Evaluates the raw (un-negated) predicate.  Unknown class names return false.
bool evaluate_recovered_condition(std::string_view class_name,
                                  const RecoveredConditionState& state,
                                  const RecoveredConditionCommand& command,
                                  const RecoveredConditionContext& context);
bool evaluate_recovered_condition(const RecoveredConditionDescriptor& descriptor,
                                  const RecoveredConditionState& state,
                                  const RecoveredConditionCommand& command,
                                  const RecoveredConditionContext& context);

}  // namespace dg::event_runtime
