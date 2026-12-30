// p17 helper (agent-6): exe-recovered EventScript condition-model tests.
//
// Additive new-file test suite covering all 53 descriptors emitted by
// tools/gameplay/p17_agent6_condition_semantics.py:
//   * descriptor/table integrity and helper metadata (53 rows, 46 BCS / 7 CBS,
//     41 used / 12 unused, 37 exact / 8 delegated_gate / 1 delegated_int_compare
//     / 7 delegated);
//   * exact recovered predicates from the shipping-exe Evaluate bodies and leaf
//     helpers (compare ops, byte flags, cut-in mapping, challenge helpers,
//     endings, key lists, search/help flags, rabbit memo, alcohol percent);
//   * native CBS predicates (Bool, Random with exact 0x38000100 scale + SSE
//     clamp, ResultIndex/ResultTag);
//   * delegated gate short-circuits + resolver invocation contract + exact
//     0x14448d300 compare on FamTableLevel;
//   * default-state sweep: every one of the 53 rows returns false without
//     state/resolver (no lookup throws, no unknown kind).
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <limits>
#include <set>
#include <string>
#include <string_view>
#include <vector>

#include "dg/event_runtime/recovered_condition_model.hpp"
#include "test_framework.h"

namespace {

using dg::event_runtime::AccessorId;
using dg::event_runtime::ChallengeObjectState;
using dg::event_runtime::ConditionFamily;
using dg::event_runtime::ConditionKind;
using dg::event_runtime::ConditionSupport;
using dg::event_runtime::D30State;
using dg::event_runtime::EndingState;
using dg::event_runtime::KeyRegistryState;
using dg::event_runtime::RabbitMemoState;
using dg::event_runtime::RecoveredConditionCommand;
using dg::event_runtime::RecoveredConditionContext;
using dg::event_runtime::RecoveredConditionDescriptor;
using dg::event_runtime::RecoveredConditionState;

bool eval(std::string_view name, const RecoveredConditionState& state,
          const RecoveredConditionCommand& command,
          const RecoveredConditionContext& context = RecoveredConditionContext{}) {
  return dg::event_runtime::evaluate_recovered_condition(name, state, command, context);
}

RecoveredConditionCommand cmd_op(uint8_t op, int32_t rhs) {
  RecoveredConditionCommand command;
  command.u8_op_38 = op;
  command.i32_3c = rhs;
  return command;
}

}  // namespace

TEST_CASE("event_p17_agent6_table_integrity") {
  size_t count = 0;
  const RecoveredConditionDescriptor* rows =
      dg::event_runtime::recovered_condition_descriptors(&count);
  REQUIRE(rows != nullptr);
  CHECK_EQ(count, static_cast<size_t>(53));

  size_t bcs = 0;
  size_t cbs = 0;
  size_t used = 0;
  size_t exact = 0;
  size_t gate = 0;
  size_t int_compare = 0;
  size_t delegated = 0;
  std::set<std::string_view> names;
  for (size_t i = 0; i < count; ++i) {
    const RecoveredConditionDescriptor& row = rows[i];
    REQUIRE(row.class_name != nullptr);
    const std::string_view name(row.class_name);
    CHECK(names.insert(name).second);
    if (i > 0) {
      CHECK(std::string_view(rows[i - 1].class_name) < name);
    }
    const bool is_bcs = name.rfind("BCS_ChobiCondition_", 0) == 0;
    const bool is_cbs = name.rfind("CBS_Condition_", 0) == 0;
    CHECK(is_bcs != is_cbs);
    if (is_bcs) {
      ++bcs;
      CHECK(row.family == ConditionFamily::Bcs);
    }
    if (is_cbs) {
      ++cbs;
      CHECK(row.family == ConditionFamily::Cbs);
    }
    if (row.export_count > 0) {
      ++used;
    }
    switch (row.support) {
      case ConditionSupport::Exact:
        ++exact;
        break;
      case ConditionSupport::DelegatedGate:
        ++gate;
        break;
      case ConditionSupport::DelegatedIntCompare:
        ++int_compare;
        break;
      case ConditionSupport::Delegated:
        ++delegated;
        break;
    }
    CHECK(row.evaluate_va >= 0x140000000ull);
    CHECK(row.evaluate_size > 0);
    REQUIRE(row.evaluate_sha256 != nullptr);
    CHECK_EQ(std::strlen(row.evaluate_sha256), static_cast<size_t>(64));
    for (const char* p = row.evaluate_sha256; *p != '\0'; ++p) {
      const bool hex = (*p >= '0' && *p <= '9') || (*p >= 'a' && *p <= 'f');
      CHECK(hex);
    }
    REQUIRE(row.formula != nullptr);
    CHECK(std::string_view(row.formula).size() > 8);
    CHECK(row.param >= 0);
    const RecoveredConditionDescriptor* found =
        dg::event_runtime::find_recovered_condition(name);
    CHECK(found == &rows[i]);
    size_t chain_count = 0;
    const uint64_t* chain = dg::event_runtime::recovered_condition_helper_chain(row, &chain_count);
    CHECK_EQ(chain_count, static_cast<size_t>(row.helper_count));
    if (row.helper_count == 0) {
      CHECK(chain == nullptr);
      CHECK(chain_count == 0);
    } else {
      REQUIRE(chain != nullptr);
      CHECK_EQ(chain_count, static_cast<size_t>(row.helper_count));
      size_t vas_count = 0;
      const uint64_t* vas = dg::event_runtime::recovered_condition_helper_vas(&vas_count);
      REQUIRE(vas != nullptr);
      for (size_t j = 0; j < chain_count; ++j) {
        CHECK(std::binary_search(vas, vas + vas_count, chain[j]));
      }
    }
  }
  CHECK_EQ(bcs, static_cast<size_t>(46));
  CHECK_EQ(cbs, static_cast<size_t>(7));
  CHECK_EQ(used, static_cast<size_t>(41));
  CHECK_EQ(count - used, static_cast<size_t>(12));
  CHECK_EQ(exact, static_cast<size_t>(37));
  CHECK_EQ(gate, static_cast<size_t>(8));
  CHECK_EQ(int_compare, static_cast<size_t>(1));
  CHECK_EQ(delegated, static_cast<size_t>(7));

  size_t vas_count = 0;
  const uint64_t* vas = dg::event_runtime::recovered_condition_helper_vas(&vas_count);
  REQUIRE(vas != nullptr);
  CHECK_EQ(vas_count, static_cast<size_t>(70));
  std::set<uint64_t> union_vas;
  for (size_t i = 0; i < count; ++i) {
    size_t chain_count = 0;
    const uint64_t* chain =
        dg::event_runtime::recovered_condition_helper_chain(rows[i], &chain_count);
    for (size_t j = 0; j < chain_count; ++j) {
      union_vas.insert(chain[j]);
    }
  }
  CHECK_EQ(union_vas.size(), vas_count);
  for (size_t i = 0; i < vas_count; ++i) {
    CHECK(union_vas.count(vas[i]) == 1);
    if (i > 0) {
      CHECK(vas[i - 1] < vas[i]);
    }
  }
  for (size_t i = 0; i < vas_count; ++i) {
    CHECK(vas[i] >= 0x140000000ull);
  }

  CHECK(dg::event_runtime::find_recovered_condition("No_Such_Condition") == nullptr);
  CHECK(dg::event_runtime::find_recovered_condition("") == nullptr);
}

TEST_CASE("event_p17_agent6_helper_metadata") {
  const RecoveredConditionDescriptor* demo =
      dg::event_runtime::find_recovered_condition("BCS_ChobiCondition_DemoBuild");
  REQUIRE(demo != nullptr);
  CHECK_EQ(demo->evaluate_va, 0x144d90f80ull);
  CHECK_EQ(demo->evaluate_size, static_cast<uint32_t>(6));
  CHECK_EQ(std::string_view(demo->evaluate_sha256),
           std::string_view("aafd68f87be73c4708917bc022278e87374f9c9d8107baaa3baec87c76f5a647"));
  CHECK(demo->kind == ConditionKind::ConstantFalse);
  CHECK(demo->support == ConditionSupport::Exact);
  size_t chain_count = 0;
  const uint64_t* chain =
      dg::event_runtime::recovered_condition_helper_chain(*demo, &chain_count);
  REQUIRE(chain != nullptr);
  CHECK_EQ(chain_count, static_cast<size_t>(1));
  CHECK_EQ(chain[0], 0x144480680ull);

  const RecoveredConditionDescriptor* cbs_bool =
      dg::event_runtime::find_recovered_condition("CBS_Condition_Bool");
  REQUIRE(cbs_bool != nullptr);
  CHECK_EQ(cbs_bool->evaluate_va, 0x14448f650ull);
  CHECK_EQ(cbs_bool->evaluate_size, static_cast<uint32_t>(5));
  CHECK_EQ(std::string_view(cbs_bool->evaluate_sha256),
           std::string_view("e3d994c9dec2007c9417004921ee138de0e19659c3776e2dc16c0289b7bf2c28"));
  CHECK(cbs_bool->family == ConditionFamily::Cbs);
  CHECK(cbs_bool->support == ConditionSupport::Exact);
  CHECK_EQ(cbs_bool->helper_count, static_cast<uint32_t>(0));
  chain = dg::event_runtime::recovered_condition_helper_chain(*cbs_bool, &chain_count);
  CHECK(chain == nullptr);
  CHECK_EQ(chain_count, static_cast<size_t>(0));

  const RecoveredConditionDescriptor* sealed =
      dg::event_runtime::find_recovered_condition("BCS_ChobiCondition_FamDefeatSealedOnCheer");
  REQUIRE(sealed != nullptr);
  CHECK_EQ(sealed->evaluate_size, static_cast<uint32_t>(6));
  chain = dg::event_runtime::recovered_condition_helper_chain(*sealed, &chain_count);
  REQUIRE(chain != nullptr);
  CHECK_EQ(chain_count, static_cast<size_t>(1));
  CHECK_EQ(chain[0], 0x144d9cac0ull);

  const RecoveredConditionDescriptor* table_level =
      dg::event_runtime::find_recovered_condition("BCS_ChobiCondition_FamTableLevel");
  REQUIRE(table_level != nullptr);
  CHECK(table_level->support == ConditionSupport::DelegatedIntCompare);
  CHECK(table_level->kind == ConditionKind::DelegateIntCompare);
  chain = dg::event_runtime::recovered_condition_helper_chain(*table_level, &chain_count);
  REQUIRE(chain != nullptr);
  bool has_table = false;
  bool has_compare = false;
  for (size_t i = 0; i < chain_count; ++i) {
    if (chain[i] == 0x144e0b900ull) {
      has_table = true;
    }
    if (chain[i] == 0x14448d300ull) {
      has_compare = true;
    }
  }
  CHECK(has_table);
  CHECK(has_compare);

  const RecoveredConditionDescriptor* cutin =
      dg::event_runtime::find_recovered_condition("BCS_ChobiCondition_FamTrickCutIn");
  REQUIRE(cutin != nullptr);
  CHECK(cutin->support == ConditionSupport::Exact);
  CHECK_EQ(cutin->op_offset, static_cast<uint8_t>(0x38));
  CHECK_EQ(cutin->value_offset, static_cast<uint8_t>(0x39));
  CHECK_EQ(cutin->field_offset, static_cast<uint16_t>(0x154));
  CHECK_EQ(cutin->comparator, static_cast<uint8_t>(1));

  const RecoveredConditionDescriptor* random =
      dg::event_runtime::find_recovered_condition("CBS_Condition_Random");
  REQUIRE(random != nullptr);
  CHECK_EQ(random->evaluate_va, 0x14448f6a0ull);
  CHECK_EQ(random->evaluate_size, static_cast<uint32_t>(67));
  CHECK_EQ(random->value_offset, static_cast<uint8_t>(0x38));

  const RecoveredConditionDescriptor* arg_int =
      dg::event_runtime::find_recovered_condition("CBS_Condition_ArgInt");
  REQUIRE(arg_int != nullptr);
  CHECK(arg_int->support == ConditionSupport::DelegatedGate);
  CHECK_EQ(arg_int->op_offset, static_cast<uint8_t>(0x40));
  CHECK_EQ(arg_int->value_offset, static_cast<uint8_t>(0x44));

  const RecoveredConditionDescriptor* result_index =
      dg::event_runtime::find_recovered_condition("CBS_Condition_ResultIndex");
  REQUIRE(result_index != nullptr);
  CHECK_EQ(result_index->field_offset, static_cast<uint16_t>(0x180));
  CHECK_EQ(result_index->value_offset, static_cast<uint8_t>(0x3c));
  const RecoveredConditionDescriptor* result_tag =
      dg::event_runtime::find_recovered_condition("CBS_Condition_ResultTag");
  REQUIRE(result_tag != nullptr);
  CHECK_EQ(result_tag->field_offset, static_cast<uint16_t>(0x178));
  CHECK_EQ(result_tag->value_offset, static_cast<uint8_t>(0x38));
}

TEST_CASE("event_p17_agent6_compare_helpers") {
  using dg::event_runtime::recovered_compare_i32;
  using dg::event_runtime::recovered_compare_i64;
  for (uint8_t op = 0; op <= 5; ++op) {
    CHECK(recovered_compare_i64(op, 7, 7) == (op == 0 || op == 3 || op == 5));
    CHECK(recovered_compare_i64(op, 6, 7) == (op == 1 || op == 2 || op == 3));
    CHECK(recovered_compare_i64(op, 8, 7) == (op == 1 || op == 4 || op == 5));
    CHECK(recovered_compare_i32(op, 7, 7) == (op == 0 || op == 3 || op == 5));
    CHECK(recovered_compare_i32(op, 6, 7) == (op == 1 || op == 2 || op == 3));
    CHECK(recovered_compare_i32(op, 8, 7) == (op == 1 || op == 4 || op == 5));
  }
  CHECK(recovered_compare_i64(2, -5, 0));
  CHECK(!recovered_compare_i64(2, 0, -5));
  CHECK(recovered_compare_i64(4, -1, -2));
  CHECK(recovered_compare_i32(2, -2147483647 - 1, 2147483647));
  CHECK(!recovered_compare_i32(4, -2147483647 - 1, 2147483647));
  for (int op = 6; op <= 255; ++op) {
    CHECK(!recovered_compare_i64(static_cast<uint8_t>(op), 1, 1));
    CHECK(!recovered_compare_i32(static_cast<uint8_t>(op), 1, 1));
  }
}

TEST_CASE("event_p17_agent6_byte_flags") {
  // AfterRetry: d30+0x199, BarDrinkUsed: dc0+0x212, FamInRoom: d30+0x25c,
  // FamRoomDocumentsRead: dc0+0x211, FamRoomMorningTalk: d30+0x25d,
  // LevelAdvanced: ca0+0x45a, NewGame: d30+0x198, PlayerGoesFirst: ca0+0x394,
  // SearchResumed: dc0+0x1f0.
  RecoveredConditionCommand command;

  // AfterRetry
  RecoveredConditionState state;
  CHECK(!eval("BCS_ChobiCondition_AfterRetry", state, command));
  state.context_gate = false;
  state.d30.present = true;
  state.d30.after_retry_199 = 1;
  CHECK(!eval("BCS_ChobiCondition_AfterRetry", state, command));
  state.context_gate = true;
  CHECK(eval("BCS_ChobiCondition_AfterRetry", state, command));
  state.d30.after_retry_199 = 0;
  CHECK(!eval("BCS_ChobiCondition_AfterRetry", state, command));
  state.d30.present = false;
  state.d30.after_retry_199 = 0xff;
  CHECK(!eval("BCS_ChobiCondition_AfterRetry", state, command));

  // BarDrinkUsed / FamRoomDocumentsRead / SearchResumed share dc0.
  state = RecoveredConditionState{};
  state.context_gate = true;
  state.dc0.present = true;
  state.dc0.bar_drink_used_212 = 0x80;
  state.dc0.fam_room_documents_read_211 = 0;
  state.dc0.search_resumed_1f0 = 1;
  CHECK(eval("BCS_ChobiCondition_BarDrinkUsed", state, command));
  CHECK(!eval("BCS_ChobiCondition_FamRoomDocumentsRead", state, command));
  CHECK(eval("BCS_ChobiCondition_SearchResumed", state, command));
  CHECK(eval("BCS_ChobiCondition_AfterRetry", state, command) == false);
  state.dc0.fam_room_documents_read_211 = 1;
  state.dc0.bar_drink_used_212 = 0;
  state.dc0.search_resumed_1f0 = 0;
  CHECK(!eval("BCS_ChobiCondition_BarDrinkUsed", state, command));
  CHECK(eval("BCS_ChobiCondition_FamRoomDocumentsRead", state, command));
  CHECK(!eval("BCS_ChobiCondition_SearchResumed", state, command));
  state.dc0.present = false;
  state.dc0.fam_room_documents_read_211 = 1;
  CHECK(!eval("BCS_ChobiCondition_FamRoomDocumentsRead", state, command));
  state.dc0.present = true;
  state.context_gate = false;
  CHECK(!eval("BCS_ChobiCondition_FamRoomDocumentsRead", state, command));

  // D30 four flags.
  state = RecoveredConditionState{};
  state.d30.present = true;
  state.d30.new_game_198 = 1;
  state.d30.fam_in_room_25c = 0;
  state.d30.fam_room_morning_talk_25d = 1;
  state.d30.after_retry_199 = 0;
  CHECK(eval("BCS_ChobiCondition_NewGame", state, command));
  CHECK(!eval("BCS_ChobiCondition_FamInRoom", state, command));
  CHECK(eval("BCS_ChobiCondition_FamRoomMorningTalk", state, command));
  CHECK(!eval("BCS_ChobiCondition_AfterRetry", state, command));
  state.d30.fam_in_room_25c = 2;
  state.d30.new_game_198 = 0;
  CHECK(!eval("BCS_ChobiCondition_NewGame", state, command));
  CHECK(eval("BCS_ChobiCondition_FamInRoom", state, command));
  state.d30.present = false;
  CHECK(!eval("BCS_ChobiCondition_FamInRoom", state, command));
  state.d30.present = true;
  state.context_gate = false;
  CHECK(!eval("BCS_ChobiCondition_FamInRoom", state, command));
  CHECK(!eval("BCS_ChobiCondition_FamRoomMorningTalk", state, command));

  // CA0 two flags; the 9 byte_flag rows do not cross-read other accessors.
  state = RecoveredConditionState{};
  state.ca0.present = true;
  state.ca0.level_advanced_45a = 1;
  state.ca0.player_goes_first_394 = 0;
  CHECK(eval("BCS_ChobiCondition_LevelAdvanced", state, command));
  CHECK(!eval("BCS_ChobiCondition_PlayerGoesFirst", state, command));
  state.ca0.level_advanced_45a = 0;
  state.ca0.player_goes_first_394 = 3;
  CHECK(!eval("BCS_ChobiCondition_LevelAdvanced", state, command));
  CHECK(eval("BCS_ChobiCondition_PlayerGoesFirst", state, command));
  state.ca0.present = false;
  CHECK(!eval("BCS_ChobiCondition_PlayerGoesFirst", state, command));
  state.ca0.present = true;
  state.context_gate = false;
  CHECK(!eval("BCS_ChobiCondition_LevelAdvanced", state, command));
}

TEST_CASE("event_p17_agent6_zero_and_first_cheer") {
  RecoveredConditionCommand command;

  // FirstCheer: ca0+0x378 == 0 (ByteIsZero).
  RecoveredConditionState state;
  state.ca0.present = true;
  state.ca0.first_cheer_counter_378 = 0;
  CHECK(eval("BCS_ChobiCondition_FirstCheer", state, command));
  state.ca0.first_cheer_counter_378 = 1;
  CHECK(!eval("BCS_ChobiCondition_FirstCheer", state, command));
  state.ca0.first_cheer_counter_378 = 0;
  state.ca0.present = false;
  CHECK(!eval("BCS_ChobiCondition_FirstCheer", state, command));
  state.ca0.present = true;
  state.context_gate = false;
  CHECK(!eval("BCS_ChobiCondition_FirstCheer", state, command));

  // LoseSearch: dc0.present && byte[0xc8]==0 && byte[0x70]==0.
  state = RecoveredConditionState{};
  state.dc0.present = true;
  CHECK(eval("BCS_ChobiCondition_LoseSearch", state, command));
  state.dc0.lose_flag_c8 = 1;
  CHECK(!eval("BCS_ChobiCondition_LoseSearch", state, command));
  state.dc0.lose_flag_c8 = 0;
  state.dc0.lose_flag_70 = 1;
  CHECK(!eval("BCS_ChobiCondition_LoseSearch", state, command));
  state.dc0.lose_flag_70 = 0x80;
  CHECK(!eval("BCS_ChobiCondition_LoseSearch", state, command));
  state.dc0.lose_flag_70 = 0;
  state.dc0.present = false;
  CHECK(!eval("BCS_ChobiCondition_LoseSearch", state, command));
  state.dc0.present = true;
  state.context_gate = false;
  CHECK(!eval("BCS_ChobiCondition_LoseSearch", state, command));
}

TEST_CASE("event_p17_agent6_field_compares") {
  // CurrentPhase: 0x144d61630 signed i64 compare of ca0+0xc0 vs cmd+0x3c.
  RecoveredConditionState state;
  state.ca0.present = true;
  state.ca0.current_phase_c0 = 5;
  CHECK(eval("BCS_ChobiCondition_CurrentPhase", state, cmd_op(0, 5)));
  CHECK(eval("BCS_ChobiCondition_CurrentPhase", state, cmd_op(1, 4)));
  CHECK(eval("BCS_ChobiCondition_CurrentPhase", state, cmd_op(2, 6)));
  CHECK(!eval("BCS_ChobiCondition_CurrentPhase", state, cmd_op(2, 5)));
  CHECK(eval("BCS_ChobiCondition_CurrentPhase", state, cmd_op(3, 5)));
  CHECK(eval("BCS_ChobiCondition_CurrentPhase", state, cmd_op(4, 4)));
  CHECK(eval("BCS_ChobiCondition_CurrentPhase", state, cmd_op(5, 5)));
  CHECK(!eval("BCS_ChobiCondition_CurrentPhase", state, cmd_op(6, 5)));
  CHECK(!eval("BCS_ChobiCondition_CurrentPhase", state, cmd_op(255, 5)));
  state.ca0.current_phase_c0 = -1;
  CHECK(eval("BCS_ChobiCondition_CurrentPhase", state, cmd_op(2, 0)));
  CHECK(!eval("BCS_ChobiCondition_CurrentPhase", state, cmd_op(4, 0)));
  // cmd+0x38 is the op byte; cmd+0x3c is the rhs even if i32_38 is set.
  RecoveredConditionCommand command = cmd_op(0, 5);
  command.i32_38 = 12345;
  state.ca0.current_phase_c0 = 5;
  CHECK(eval("BCS_ChobiCondition_CurrentPhase", state, command));
  state.ca0.present = false;
  CHECK(!eval("BCS_ChobiCondition_CurrentPhase", state, cmd_op(0, 5)));
  state.ca0.present = true;
  state.context_gate = false;
  CHECK(!eval("BCS_ChobiCondition_CurrentPhase", state, cmd_op(0, 5)));

  // CurrentTurn: (int64)ca0+0x37c + 1 vs cmd+0x3c.
  state = RecoveredConditionState{};
  state.ca0.present = true;
  state.ca0.current_turn_raw_37c = 4;
  CHECK(eval("BCS_ChobiCondition_CurrentTurn", state, cmd_op(0, 5)));
  CHECK(!eval("BCS_ChobiCondition_CurrentTurn", state, cmd_op(2, 5)));
  CHECK(eval("BCS_ChobiCondition_CurrentTurn", state, cmd_op(4, 4)));
  state.ca0.current_turn_raw_37c = std::numeric_limits<int32_t>::max();
  // Sign-extended then incremented in 64 bits: 2147483648 > 2147483647.
  CHECK(eval("BCS_ChobiCondition_CurrentTurn", state,
             cmd_op(4, std::numeric_limits<int32_t>::max())));
  CHECK(!eval("BCS_ChobiCondition_CurrentTurn", state,
              cmd_op(0, std::numeric_limits<int32_t>::max())));
  state.ca0.current_turn_raw_37c = -2;
  CHECK(eval("BCS_ChobiCondition_CurrentTurn", state, cmd_op(0, -1)));
  state.ca0.present = false;
  CHECK(!eval("BCS_ChobiCondition_CurrentTurn", state, cmd_op(0, -1)));

  // GameLevel: challenge+0x19c vs cmd+0x3c via 0x14448d300 signed i32; the
  // Evaluate body does not call the 0x144d56780 context gate.
  state = RecoveredConditionState{};
  state.context_gate = false;
  state.challenge.present = true;
  state.challenge.level_19c = -3;
  CHECK(eval("BCS_ChobiCondition_GameLevel", state, cmd_op(0, -3)));
  CHECK(eval("BCS_ChobiCondition_GameLevel", state, cmd_op(2, 0)));
  CHECK(!eval("BCS_ChobiCondition_GameLevel", state, cmd_op(4, 0)));
  CHECK(eval("BCS_ChobiCondition_GameLevel", state, cmd_op(3, -3)));
  CHECK(!eval("BCS_ChobiCondition_GameLevel", state, cmd_op(6, -3)));
  state.challenge.present = false;
  CHECK(!eval("BCS_ChobiCondition_GameLevel", state, cmd_op(0, -3)));

  // RemainLife: challenge+0x244 vs cmd+0x3c.
  state = RecoveredConditionState{};
  state.challenge.present = true;
  state.challenge.remain_life_244 = 17;
  state.challenge.level_19c = 17;
  CHECK(eval("BCS_ChobiCondition_RemainLife", state, cmd_op(5, 17)));
  CHECK(eval("BCS_ChobiCondition_RemainLife", state, cmd_op(4, 16)));
  CHECK(!eval("BCS_ChobiCondition_RemainLife", state, cmd_op(2, 17)));
  state.challenge.remain_life_244 = 2000000000;
  CHECK(eval("BCS_ChobiCondition_RemainLife", state, cmd_op(4, 1999999999)));
}

TEST_CASE("event_p17_agent6_alcohol") {
  RecoveredConditionState state;
  state.c10.present = true;
  state.c10.alcohol_state_1a0 = 0x80;
  // CompareByteRhs: zero-extended byte 0x80 = 128 vs cmd byte rhs 0x7f = 127.
  RecoveredConditionCommand command;
  command.u8_op_38 = 4;
  command.u8_value_39 = 0x7f;
  CHECK(eval("BCS_ChobiCondition_FamAlcoholState", state, command));
  command.u8_op_38 = 2;
  command.u8_value_39 = 0x81;
  CHECK(eval("BCS_ChobiCondition_FamAlcoholState", state, command));
  command.u8_op_38 = 0;
  command.u8_value_39 = 0x80;
  CHECK(eval("BCS_ChobiCondition_FamAlcoholState", state, command));
  command.u8_op_38 = 6;
  CHECK(!eval("BCS_ChobiCondition_FamAlcoholState", state, command));
  state.c10.present = false;
  CHECK(!eval("BCS_ChobiCondition_FamAlcoholState", state, command));
  state.c10.present = true;
  state.context_gate = false;
  CHECK(!eval("BCS_ChobiCondition_FamAlcoholState", state, command));

  // FamAlcoholPercent: max(0,numer)*100/denom (truncated to int32) vs cmd+0x3c.
  state = RecoveredConditionState{};
  state.c10.present = true;
  state.c10.numerator_124 = 2;
  state.c10.denominator_12c = 3;
  CHECK(eval("BCS_ChobiCondition_FamAlcoholPercent", state, cmd_op(0, 66)));
  CHECK(eval("BCS_ChobiCondition_FamAlcoholPercent", state, cmd_op(2, 67)));
  CHECK(!eval("BCS_ChobiCondition_FamAlcoholPercent", state, cmd_op(4, 66)));
  state.c10.numerator_124 = 1;
  CHECK(eval("BCS_ChobiCondition_FamAlcoholPercent", state, cmd_op(0, 33)));
  state.c10.numerator_124 = -50;
  CHECK(eval("BCS_ChobiCondition_FamAlcoholPercent", state, cmd_op(0, 0)));
  state.c10.numerator_124 = 5;
  state.c10.denominator_12c = 0;
  CHECK(!eval("BCS_ChobiCondition_FamAlcoholPercent", state, cmd_op(0, 0)));
  state.c10.denominator_12c = -2;
  CHECK(!eval("BCS_ChobiCondition_FamAlcoholPercent", state, cmd_op(0, 0)));
  // (100000000 * 100) / 1 = 1e10; `movsxd rdx, ecx` keeps low 32 bits
  // (1410065408) before 0x144d61630.
  state.c10.numerator_124 = 100000000;
  state.c10.denominator_12c = 1;
  CHECK(eval("BCS_ChobiCondition_FamAlcoholPercent", state,
             cmd_op(0, 1410065408)));
  state.c10.present = false;
  CHECK(!eval("BCS_ChobiCondition_FamAlcoholPercent", state,
              cmd_op(0, 1410065408)));
  state.c10.present = true;
  state.context_gate = false;
  CHECK(!eval("BCS_ChobiCondition_FamAlcoholPercent", state,
              cmd_op(0, 1410065408)));
}

TEST_CASE("event_p17_agent6_cutin") {
  using dg::event_runtime::recovered_cutin_kind;
  CHECK_EQ(static_cast<int>(recovered_cutin_kind({})), 0);
  CHECK_EQ(static_cast<int>(recovered_cutin_kind({0})), 0);
  CHECK_EQ(static_cast<int>(recovered_cutin_kind({1})), 1);
  CHECK_EQ(static_cast<int>(recovered_cutin_kind({2})), 2);
  CHECK_EQ(static_cast<int>(recovered_cutin_kind({3})), 3);
  CHECK_EQ(static_cast<int>(recovered_cutin_kind({4})), 0);
  CHECK_EQ(static_cast<int>(recovered_cutin_kind({9})), 0);
  CHECK_EQ(static_cast<int>(recovered_cutin_kind({0, 0})), 0);
  CHECK_EQ(static_cast<int>(recovered_cutin_kind({0, 1})), 0);
  CHECK_EQ(static_cast<int>(recovered_cutin_kind({1, 0})), 0);
  CHECK_EQ(static_cast<int>(recovered_cutin_kind({0, 2})), 0);
  CHECK_EQ(static_cast<int>(recovered_cutin_kind({0, 3})), 0);
  CHECK_EQ(static_cast<int>(recovered_cutin_kind({1, 1})), 4);
  CHECK_EQ(static_cast<int>(recovered_cutin_kind({1, 2})), 5);
  CHECK_EQ(static_cast<int>(recovered_cutin_kind({2, 1})), 5);
  CHECK_EQ(static_cast<int>(recovered_cutin_kind({1, 3})), 6);
  CHECK_EQ(static_cast<int>(recovered_cutin_kind({1, 9})), 6);
  CHECK_EQ(static_cast<int>(recovered_cutin_kind({2, 2})), 7);
  CHECK_EQ(static_cast<int>(recovered_cutin_kind({2, 3})), 8);
  CHECK_EQ(static_cast<int>(recovered_cutin_kind({2, 9})), 8);
  CHECK_EQ(static_cast<int>(recovered_cutin_kind({3, 3})), 9);
  CHECK_EQ(static_cast<int>(recovered_cutin_kind({4, 5})), 9);
  // Only the first two non-null entries are consumed.
  CHECK_EQ(static_cast<int>(recovered_cutin_kind({1, 2, 3})), 5);
  CHECK_EQ(static_cast<int>(recovered_cutin_kind({0, 0, 1})), 0);

  RecoveredConditionState state;
  state.ca0.present = true;
  state.ca0.trick_cut_in_kinds_154 = {1, 2};
  RecoveredConditionCommand command;
  command.u8_op_38 = 0;
  command.u8_value_39 = 5;
  CHECK(eval("BCS_ChobiCondition_FamTrickCutIn", state, command));
  command.u8_op_38 = 4;
  command.u8_value_39 = 4;
  CHECK(eval("BCS_ChobiCondition_FamTrickCutIn", state, command));
  command.u8_op_38 = 2;
  command.u8_value_39 = 5;
  CHECK(!eval("BCS_ChobiCondition_FamTrickCutIn", state, command));
  // command+0x3c must not affect the byte rhs at +0x39.
  command = cmd_op(0, 999);
  command.u8_value_39 = 5;
  CHECK(eval("BCS_ChobiCondition_FamTrickCutIn", state, command));
  state.ca0.present = false;
  CHECK(!eval("BCS_ChobiCondition_FamTrickCutIn", state, command));
  state.ca0.present = true;
  state.context_gate = false;
  CHECK(!eval("BCS_ChobiCondition_FamTrickCutIn", state, command));
}

TEST_CASE("event_p17_agent6_challenge_helpers") {
  using dg::event_runtime::recovered_challenge_bgm_level;
  using dg::event_runtime::recovered_challenge_can_advance;

  ChallengeObjectState c;
  CHECK_EQ(static_cast<int>(recovered_challenge_bgm_level(c)), 0);
  c.present = true;
  c.has_sub_2d0 = false;
  c.level_19c = 5;
  c.bgm_level_1e4 = 2;
  CHECK_EQ(static_cast<int>(recovered_challenge_bgm_level(c)), 0);
  c.has_sub_2d0 = true;
  c.sub_2d0_max_level_120 = 1;
  CHECK_EQ(static_cast<int>(recovered_challenge_bgm_level(c)), 0);
  c.sub_2d0_max_level_120 = 3;
  c.level_19c = 2;
  CHECK_EQ(static_cast<int>(recovered_challenge_bgm_level(c)), 0);
  c.level_19c = 3;
  c.bgm_level_1e4 = 0;
  CHECK_EQ(static_cast<int>(recovered_challenge_bgm_level(c)), 0);
  c.bgm_level_1e4 = 4;
  CHECK_EQ(static_cast<int>(recovered_challenge_bgm_level(c)), 0);
  c.bgm_level_1e4 = 2;
  CHECK_EQ(static_cast<int>(recovered_challenge_bgm_level(c)), 2);
  c.bgm_level_1e4 = 3;
  CHECK_EQ(static_cast<int>(recovered_challenge_bgm_level(c)), 3);

  RecoveredConditionState state;
  state.context_gate = false;  // not gated: Evaluate resolves via vtable[0x170].
  state.challenge = c;
  state.challenge.bgm_level_1e4 = 2;
  CHECK(eval("BCS_ChobiCondition_ChallengeBGMLevel", state, cmd_op(0, 2)));
  CHECK(eval("BCS_ChobiCondition_ChallengeBGMLevel", state, cmd_op(5, 2)));
  CHECK(!eval("BCS_ChobiCondition_ChallengeBGMLevel", state, cmd_op(4, 2)));
  state.challenge.present = false;
  CHECK(!eval("BCS_ChobiCondition_ChallengeBGMLevel", state, cmd_op(0, 0)));

  // CurrentRound: inline jump table over challenge+0x26c.
  state = RecoveredConditionState{};
  state.challenge.present = true;
  state.challenge.round_26c = 4;
  CHECK(eval("BCS_ChobiCondition_CurrentRound", state, cmd_op(0, 4)));
  CHECK(eval("BCS_ChobiCondition_CurrentRound", state, cmd_op(1, 5)));
  CHECK(eval("BCS_ChobiCondition_CurrentRound", state, cmd_op(2, 5)));
  CHECK(eval("BCS_ChobiCondition_CurrentRound", state, cmd_op(3, 4)));
  CHECK(eval("BCS_ChobiCondition_CurrentRound", state, cmd_op(4, 3)));
  CHECK(eval("BCS_ChobiCondition_CurrentRound", state, cmd_op(5, 4)));
  CHECK(!eval("BCS_ChobiCondition_CurrentRound", state, cmd_op(6, 4)));
  CHECK(!eval("BCS_ChobiCondition_CurrentRound", state, cmd_op(7, 4)));
  state.challenge.round_26c = -1;
  CHECK(eval("BCS_ChobiCondition_CurrentRound", state, cmd_op(2, 0)));
  state.challenge.present = false;
  CHECK(!eval("BCS_ChobiCondition_CurrentRound", state, cmd_op(2, 0)));

  // ChallengeMode: 0x144e0c540.
  state = RecoveredConditionState{};
  state.d30.present = true;
  state.d30.has_challenge_2d0 = true;
  state.d30.challenge_max_level_120 = 3;
  state.d30.challenge_level_19c = 3;
  CHECK(eval("BCS_ChobiCondition_ChallengeMode", state, RecoveredConditionCommand{}));
  state.d30.challenge_level_19c = 2;
  CHECK(!eval("BCS_ChobiCondition_ChallengeMode", state, RecoveredConditionCommand{}));
  state.d30.challenge_level_19c = 3;
  state.d30.challenge_max_level_120 = 1;
  CHECK(!eval("BCS_ChobiCondition_ChallengeMode", state, RecoveredConditionCommand{}));
  state.d30.challenge_max_level_120 = 3;
  state.d30.has_challenge_2d0 = false;
  CHECK(!eval("BCS_ChobiCondition_ChallengeMode", state, RecoveredConditionCommand{}));
  state.d30.has_challenge_2d0 = true;
  state.d30.present = false;
  CHECK(!eval("BCS_ChobiCondition_ChallengeMode", state, RecoveredConditionCommand{}));
  state.d30.present = true;
  state.context_gate = false;
  CHECK(!eval("BCS_ChobiCondition_ChallengeMode", state, RecoveredConditionCommand{}));

  // ChallengeCanAdvance5/10: 0x144e08170.
  D30State d30;
  CHECK(!recovered_challenge_can_advance(d30, 5));
  d30.present = true;
  d30.has_challenge_2d0 = true;
  d30.challenge_max_level_120 = 3;
  d30.challenge_level_19c = 3;
  d30.advance_ctx_present = true;
  d30.advance_byte_90 = 1;
  d30.advance_limit_a8 = 20;
  d30.challenge_counter_274 = 2;
  d30.challenge_threshold_238 = 10;
  d30.advance_entries_40 = {{5, 4}, {10, 7}};
  CHECK(recovered_challenge_can_advance(d30, 5));
  CHECK(recovered_challenge_can_advance(d30, 10));
  CHECK(!recovered_challenge_can_advance(d30, 7));   // no entry
  CHECK(!recovered_challenge_can_advance(d30, 0));   // n <= 0
  CHECK(!recovered_challenge_can_advance(d30, -5));
  // counter+1=3, 3+10=13; limit boundary.
  d30.advance_limit_a8 = 12;
  CHECK(!recovered_challenge_can_advance(d30, 10));
  d30.advance_limit_a8 = 13;
  CHECK(recovered_challenge_can_advance(d30, 10));
  d30.advance_limit_a8 = 0;
  CHECK(!recovered_challenge_can_advance(d30, 5));
  d30.advance_limit_a8 = 20;
  // threshold boundary: threshold >= entry.value.
  d30.challenge_threshold_238 = 6;
  CHECK(!recovered_challenge_can_advance(d30, 10));
  d30.challenge_threshold_238 = 7;
  CHECK(recovered_challenge_can_advance(d30, 10));
  d30.challenge_threshold_238 = 10;
  // advance byte gate.
  d30.advance_byte_90 = 0;
  CHECK(!recovered_challenge_can_advance(d30, 5));
  d30.advance_byte_90 = 1;
  // entry value must be >= 0.
  d30.advance_entries_40 = {{5, -1}, {5, 4}};
  CHECK(!recovered_challenge_can_advance(d30, 5));
  d30.advance_entries_40 = {{5, 4}, {10, 7}};
  // 32-bit wraparound of `inc eax` makes counter+1 negative.
  d30.challenge_counter_274 = std::numeric_limits<int32_t>::max();
  CHECK(!recovered_challenge_can_advance(d30, 5));
  d30.challenge_counter_274 = -1;  // counter+1 = 0 < 1
  CHECK(!recovered_challenge_can_advance(d30, 5));
  d30.challenge_counter_274 = 2;
  d30.advance_ctx_present = false;
  CHECK(!recovered_challenge_can_advance(d30, 5));
  d30.advance_ctx_present = true;
  d30.challenge_level_19c = 2;
  CHECK(!recovered_challenge_can_advance(d30, 5));
  d30.challenge_level_19c = 3;
  d30.challenge_max_level_120 = 1;
  CHECK(!recovered_challenge_can_advance(d30, 5));
  d30.challenge_max_level_120 = 3;
  d30.has_challenge_2d0 = false;
  CHECK(!recovered_challenge_can_advance(d30, 5));

  // Evaluate wiring: param 5 vs param 10.
  state = RecoveredConditionState{};
  state.d30 = d30;
  state.d30.has_challenge_2d0 = true;
  state.d30.challenge_threshold_238 = 6;
  CHECK(eval("BCS_ChobiCondition_ChallengeCanAdvance5", state, RecoveredConditionCommand{}));
  CHECK(!eval("BCS_ChobiCondition_ChallengeCanAdvance10", state, RecoveredConditionCommand{}));
  state.d30.challenge_threshold_238 = 10;
  CHECK(eval("BCS_ChobiCondition_ChallengeCanAdvance10", state, RecoveredConditionCommand{}));
  state.context_gate = false;
  CHECK(!eval("BCS_ChobiCondition_ChallengeCanAdvance5", state, RecoveredConditionCommand{}));
  state.context_gate = true;
  state.d30.present = false;
  CHECK(!eval("BCS_ChobiCondition_ChallengeCanAdvance5", state, RecoveredConditionCommand{}));
}

TEST_CASE("event_p17_agent6_ending") {
  const char* achieved = "BCS_ChobiCondition_EndingAchieved";
  const char* this_run = "BCS_ChobiCondition_EndingReachedThisRun";
  RecoveredConditionCommand command;
  command.i32_38 = 42;
  command.i32_3c = 42;  // wrong slot; must be ignored

  RecoveredConditionState state;
  CHECK(!eval(achieved, state, command));
  CHECK(!eval(this_run, state, command));
  state.ending.present = true;
  CHECK(!eval(achieved, state, command));  // no 0x3e0, flag_3f0=0, no 0x3d8
  CHECK(!eval(this_run, state, command));  // no 0x3d8

  state.ending.has_3d8 = true;
  state.ending.obj_3d8_achieved_158 = {7, 42, 99};
  state.ending.obj_3d8_this_run_168 = {42, 43};
  // EndingAchieved: 0x3e0 null, flag_3f0 = 0, 3d8 present -> 158 list.
  CHECK(eval(achieved, state, command));
  CHECK(eval(this_run, state, command));  // 168 list
  command.i32_38 = 43;
  CHECK(!eval(achieved, state, command));
  CHECK(eval(this_run, state, command));
  command.i32_38 = 99;
  CHECK(eval(achieved, state, command));
  CHECK(!eval(this_run, state, command));
  command.i32_38 = 0;
  CHECK(!eval(achieved, state, command));
  CHECK(!eval(this_run, state, command));
  command.i32_38 = 42;

  // flag_3f0 nonzero suppresses the 0x3d8 fallback in EndingAchieved but not
  // in EndingReachedThisRun (which ignores 0x3f0).
  state.ending.flag_3f0 = 1;
  CHECK(!eval(achieved, state, command));
  CHECK(eval(this_run, state, command));

  // 0x3e0 present takes priority over 0x3d8 and 0x3f0.
  state.ending.ptr_3e0_present = true;
  state.ending.ptr_3e0_achieved_158 = {42};
  CHECK(eval(achieved, state, command));
  command.i32_38 = 7;  // only in 0x3d8 list -> must be false when 0x3e0 active.
  CHECK(!eval(achieved, state, command));
  state.ending.ptr_3e0_achieved_158 = {7};
  CHECK(eval(achieved, state, command));

  // EndingReachedThisRun requires has_3d8 even with id present elsewhere.
  state.ending.ptr_3e0_present = false;
  state.ending.has_3d8 = false;
  CHECK(!eval(this_run, state, command));
  CHECK(!eval(achieved, state, command));
  state.ending.present = false;
  CHECK(!eval(achieved, state, command));
  CHECK(!eval(this_run, state, command));

  // OneNightEnding.
  const char* one_night = "BCS_ChobiCondition_OneNightEnding";
  state = RecoveredConditionState{};
  CHECK(!eval(one_night, state, command));
  state.d30.present = true;
  state.d30.one_night_counter_260 = 2;
  CHECK(!eval(one_night, state, command));  // global_save absent
  state.global_save.present = true;
  state.global_save.required_2b4 = 3;
  CHECK(eval(one_night, state, command));   // 2+1 >= 3
  state.d30.one_night_counter_260 = 1;
  CHECK(!eval(one_night, state, command));  // 1+1 < 3
  state.d30.one_night_counter_260 = 10;
  state.global_save.required_2b4 = 5;
  CHECK(eval(one_night, state, command));
  state.global_save.required_2b4 = 0;
  CHECK(!eval(one_night, state, command));
  state.global_save.required_2b4 = -3;
  CHECK(!eval(one_night, state, command));
  state.global_save.required_2b4 = 11;
  state.d30.one_night_counter_260 = std::numeric_limits<int32_t>::max();
  CHECK(eval(one_night, state, command));  // 64-bit counter+1 = 2147483648
  state.d30.present = false;
  CHECK(!eval(one_night, state, command));
  state.d30.present = true;
  state.context_gate = false;
  CHECK(!eval(one_night, state, command));
}

TEST_CASE("event_p17_agent6_keys") {
  const char* ever = "BCS_ChobiCondition_EverAcquiredKey";
  const char* held = "BCS_ChobiCondition_HasKey";
  RecoveredConditionCommand command;
  command.u64_38 = 0x1234;
  command.u64_40 = 0x1234;  // wrong slot

  RecoveredConditionState state;
  CHECK(!eval(ever, state, command));
  CHECK(!eval(held, state, command));
  state.context_gate = false;  // not gated: vtable[0x170] lookup path.
  state.key_registry.present = true;
  CHECK(!eval(ever, state, command));
  CHECK(!eval(held, state, command));
  state.key_registry.ever_acquired_d8 = {0x1111, 0x1234};
  CHECK(eval(ever, state, command));
  CHECK(!eval(held, state, command));
  state.key_registry.ever_acquired_d8 = {0x1111};
  state.key_registry.held_c8 = {0x1234, 0x2222};
  CHECK(!eval(ever, state, command));
  CHECK(eval(held, state, command));
  command.u64_38 = 0x2222;
  CHECK(eval(held, state, command));
  command.u64_38 = 0;
  state.key_registry.ever_acquired_d8 = {0};
  state.key_registry.held_c8 = {0};
  CHECK(!eval(ever, state, command));  // key == 0 rejected by Evaluate
  CHECK(!eval(held, state, command));
  command.u64_38 = 0x1234;
  state.key_registry.present = false;
  CHECK(!eval(ever, state, command));
  CHECK(!eval(held, state, command));
}

TEST_CASE("event_p17_agent6_search_and_help") {
  const char* resume = "BCS_ChobiCondition_CanResumeSearch";
  const char* help = "BCS_ChobiCondition_SeenFirstPlayHelp";
  RecoveredConditionCommand command;

  RecoveredConditionState state;
  CHECK(!eval(resume, state, command));
  state.dc0.present = true;
  CHECK(!eval(resume, state, command));  // search_resume absent
  state.search_resume.present = true;
  state.search_resume.progress_28 = 7;
  state.search_resume.flag_280 = 1;
  CHECK(eval(resume, state, command));
  state.search_resume.progress_28 = 6;
  CHECK(!eval(resume, state, command));
  state.search_resume.progress_28 = 100;
  state.search_resume.flag_280 = 0;
  CHECK(!eval(resume, state, command));
  state.search_resume.flag_280 = 0xff;
  CHECK(eval(resume, state, command));
  state.dc0.present = false;
  CHECK(!eval(resume, state, command));
  state.dc0.present = true;
  state.search_resume.present = false;
  CHECK(!eval(resume, state, command));
  state.search_resume.present = true;
  state.context_gate = false;
  CHECK(!eval(resume, state, command));

  // SeenFirstPlayHelp: 0x144e0bfa0 chain.
  state = RecoveredConditionState{};
  CHECK(!eval(help, state, command));
  state.d30.present = true;
  CHECK(!eval(help, state, command));
  state.d30.tip_memo.ptr_3d8_present = true;
  state.d30.tip_memo.ptr_3d8_flag_17a = 1;
  CHECK(eval(help, state, command));
  state.d30.tip_memo.flag_3f0 = 1;
  CHECK(!eval(help, state, command));  // 0x3f0 suppresses fallback
  state.d30.tip_memo.flag_3f0 = 0;
  state.d30.tip_memo.ptr_3d8_flag_17a = 0;
  CHECK(!eval(help, state, command));
  state.d30.tip_memo.ptr_3e0_present = true;
  state.d30.tip_memo.ptr_3e0_flag_17a = 1;
  state.d30.tip_memo.ptr_3d8_flag_17a = 1;
  CHECK(eval(help, state, command));
  // 0x3e0 present with flag 0 must NOT fall back to 0x3d8.
  state.d30.tip_memo.ptr_3e0_flag_17a = 0;
  CHECK(!eval(help, state, command));
  state.d30.tip_memo.ptr_3e0_flag_17a = 2;
  CHECK(eval(help, state, command));
  state.d30.tip_memo.ptr_3e0_flag_17a = 1;
  state.d30.tip_memo.flag_3f0 = 1;  // ignored when 0x3e0 present
  CHECK(eval(help, state, command));
  state.d30.present = false;
  CHECK(!eval(help, state, command));
  state.d30.present = true;
  state.context_gate = false;
  CHECK(!eval(help, state, command));
}

TEST_CASE("event_p17_agent6_rabbit_and_famdefeat") {
  const char* rabbit = "BCS_ChobiCondition_RabbitHasMemo";
  const char* sealed = "BCS_ChobiCondition_FamDefeatSealedOnCheer";
  RecoveredConditionCommand command;

  RecoveredConditionState state;
  CHECK(!eval(rabbit, state, command));
  state.d30.present = true;
  CHECK(!eval(rabbit, state, command));  // target not resolved
  state.rabbit_memo.d30_80_target_present = true;
  CHECK(!eval(rabbit, state, command));  // empty entries
  RabbitMemoState::Entry nonmatch;
  nonmatch.target_matches = false;
  nonmatch.flag_1c = 0;
  nonmatch.value_4 = 99;
  state.rabbit_memo.dc0_200_entries = {nonmatch};
  CHECK(!eval(rabbit, state, command));
  RabbitMemoState::Entry skipped;
  skipped.target_matches = true;
  skipped.flag_1c = 1;  // flagged entries continue scanning
  skipped.value_4 = 0;
  RabbitMemoState::Entry zero;
  zero.target_matches = true;
  zero.flag_1c = 0;
  zero.value_4 = 0;
  state.rabbit_memo.dc0_200_entries = {nonmatch, skipped, zero};
  CHECK(!eval(rabbit, state, command));
  RabbitMemoState::Entry hit;
  hit.target_matches = true;
  hit.flag_1c = 0;
  hit.value_4 = 1;
  state.rabbit_memo.dc0_200_entries = {nonmatch, skipped, hit};
  CHECK(eval(rabbit, state, command));
  state.rabbit_memo.d30_80_target_present = false;
  CHECK(!eval(rabbit, state, command));
  state.rabbit_memo.d30_80_target_present = true;
  state.d30.present = false;
  CHECK(!eval(rabbit, state, command));
  state.d30.present = true;
  state.context_gate = false;
  CHECK(!eval(rabbit, state, command));

  // FamDefeatSealedOnCheer: 6-byte jmp to 0x144d9cac0 (no context gate).
  state = RecoveredConditionState{};
  CHECK(!eval(sealed, state, command));
  state.context_gate = false;
  state.fam_defeat.present = true;
  CHECK(!eval(sealed, state, command));
  state.fam_defeat.flag_121 = 0x40;
  CHECK(eval(sealed, state, command));
  state.fam_defeat.flag_121 = 0;
  CHECK(!eval(sealed, state, command));
  state.fam_defeat.present = false;
  state.fam_defeat.flag_121 = 1;
  CHECK(!eval(sealed, state, command));
}

TEST_CASE("event_p17_agent6_cbs_native") {
  // Bool leaf: movzx eax, byte [rcx+0x38].
  RecoveredConditionState state;
  RecoveredConditionCommand command;
  CHECK(!eval("CBS_Condition_Bool", state, command));
  command.bool_38 = true;
  CHECK(eval("CBS_Condition_Bool", state, command));

  // Random: p = clamp(float cmd+0x38,0,1); u=(rand()&0x7fff)*0x38000100f.
  const uint32_t expected_bits = 0x38000100u;
  float expected_scale = 0.0f;
  std::memcpy(&expected_scale, &expected_bits, sizeof(expected_scale));
  const float scale = dg::event_runtime::recovered_random_scale();
  CHECK(std::memcmp(&scale, &expected_scale, sizeof(float)) == 0);
  CHECK(scale > 0.000030518f);
  CHECK(scale < 0.00003052f);

  int calls = 0;
  int next_rand = 0;
  RecoveredConditionContext ctx;
  ctx.rand_fn = [&calls, &next_rand]() {
    ++calls;
    return next_rand;
  };
  const char* random = "CBS_Condition_Random";
  command = RecoveredConditionCommand{};
  command.float_38 = 1.0f;
  next_rand = 0;
  CHECK(eval(random, state, command, ctx));
  CHECK_EQ(calls, 1);

  command.float_38 = 0.0f;
  next_rand = 0;
  CHECK(!eval(random, state, command, ctx));

  command.float_38 = 0.5f;
  next_rand = 0x7fff;
  CHECK(!eval(random, state, command, ctx));
  next_rand = 0x4000;
  // u = 16384 * 0x38000100f = 32769/65536 = 0.5000152587890625 > 0.5
  CHECK(!eval(random, state, command, ctx));
  command.float_38 = 0.6f;
  CHECK(eval(random, state, command, ctx));

  // Higher bits of rand() and negative returns are masked with 0x7fff.
  // 32767 * 0x38000100f rounds to exactly 1.0f, so p=1.0 is not > u.
  next_rand = 0x12347fff;
  command.float_38 = 0.99f;
  CHECK(!eval(random, state, command, ctx));
  next_rand = -1;
  command.float_38 = 1.0f;
  CHECK(!eval(random, state, command, ctx));
  // -2 & 0x7fff = 0x7ffe -> u = 0.99996948f < 1.0f.
  next_rand = -2;
  CHECK(eval(random, state, command, ctx));
  CHECK_EQ(calls, 8);

  // Clamp p to [0,1].
  command.float_38 = 2.0f;
  next_rand = 0x7fff;
  CHECK(!eval(random, state, command, ctx));  // clamped to 1.0, u == 1.0
  next_rand = 0x7ffe;
  CHECK(eval(random, state, command, ctx));
  command.float_38 = -1.0f;
  next_rand = 0;
  CHECK(!eval(random, state, command, ctx));
  // SSE minss/maxss with NaN: minss(NaN,1.0f) -> 1.0f, maxss(1.0f,0.0f) -> 1.0f.
  command.float_38 = std::numeric_limits<float>::quiet_NaN();
  next_rand = 0;
  CHECK(eval(random, state, command, ctx));
  next_rand = 0x7fff;
  CHECK(!eval(random, state, command, ctx));
  // Default context rand_fn == null -> C rand() surrogate 0.
  command.float_38 = 0.001f;
  CHECK(eval(random, state, command, RecoveredConditionContext{}));
  command.float_38 = 0.0f;
  CHECK(!eval(random, state, command, RecoveredConditionContext{}));

  // ResultIndex: provider + 144487810 + 14448d300.
  const char* result_index = "CBS_Condition_ResultIndex";
  state = RecoveredConditionState{};
  state.cbs_result_index_180 = 10;
  CHECK(!eval(result_index, state, cmd_op(0, 10)));  // provider absent
  state.cbs_arg_provider_present = true;
  CHECK(eval(result_index, state, cmd_op(0, 10)));
  CHECK(eval(result_index, state, cmd_op(2, 11)));
  CHECK(eval(result_index, state, cmd_op(5, 10)));
  CHECK(!eval(result_index, state, cmd_op(4, 10)));
  CHECK(!eval(result_index, state, cmd_op(6, 10)));
  state.cbs_result_index_180 = -2;
  CHECK(eval(result_index, state, cmd_op(2, 0)));
  state.cbs_arg_provider_present = false;
  CHECK(!eval(result_index, state, cmd_op(2, 0)));

  // ResultTag: provider + 144487820 + FName equality (zero tag special case).
  const char* result_tag = "CBS_Condition_ResultTag";
  state = RecoveredConditionState{};
  command = RecoveredConditionCommand{};
  CHECK(!eval(result_tag, state, command));  // provider absent
  state.cbs_arg_provider_present = true;
  CHECK(eval(result_tag, state, command));  // 0 == 0
  state.cbs_result_tag_178 = 5;
  CHECK(!eval(result_tag, state, command));
  command.u64_38 = 5;
  CHECK(eval(result_tag, state, command));
  command.u64_40 = 5;  // wrong slot
  command.u64_38 = 0;
  CHECK(!eval(result_tag, state, command));
  state.cbs_result_tag_178 = 0;
  command.u64_38 = 0;
  CHECK(eval(result_tag, state, command));
  command.u64_38 = 5;
  CHECK(!eval(result_tag, state, command));
}

TEST_CASE("event_p17_agent6_delegated") {
  RecoveredConditionState state;
  RecoveredConditionCommand command;
  RecoveredConditionContext ctx;
  int resolver_calls = 0;
  std::string last_name;
  bool resolver_result = true;
  ctx.resolve = [&](const RecoveredConditionDescriptor& descriptor,
                    const RecoveredConditionState&, const RecoveredConditionCommand&) {
    ++resolver_calls;
    last_name = descriptor.class_name;
    return resolver_result;
  };

  // DelegateFull: 7 classes delegate with no model-side gate.
  const char* full_names[] = {
      "BCS_ChobiCondition_AdvanceConditionMetOnWin",
      "BCS_ChobiCondition_HasEscapeSpecialSoul",
      "BCS_ChobiCondition_KeyItemSpitOnWin",
      "BCS_ChobiCondition_KeyItemsReturnOnWin",
      "BCS_ChobiCondition_Language",
      "BCS_ChobiCondition_SoulEnduresRecall",
      "BCS_ChobiCondition_TripDeath",
  };
  for (const char* name : full_names) {
    resolver_calls = 0;
    resolver_result = true;
    state = RecoveredConditionState{};
    state.context_gate = false;
    CHECK(eval(name, state, command, ctx));
    CHECK_EQ(resolver_calls, 1);
    CHECK_EQ(last_name, std::string(name));
    resolver_result = false;
    CHECK(!eval(name, state, command, ctx));
    CHECK_EQ(resolver_calls, 2);
    CHECK(!eval(name, state, command, RecoveredConditionContext{}));
    const RecoveredConditionDescriptor* d =
        dg::event_runtime::find_recovered_condition(name);
    REQUIRE(d != nullptr);
    CHECK(d->support == ConditionSupport::Delegated);
    CHECK(d->kind == ConditionKind::DelegateFull);
  }

  // DelegateGateCa0: FamOverkill, FamRetreatOnWin (+ TrickOveruse in
  // delegate_gate_ca0).
  const char* ca0_names[] = {
      "BCS_ChobiCondition_FamOverkill",
      "BCS_ChobiCondition_FamRetreatOnWin",
      "BCS_ChobiCondition_TrickOveruse",
  };
  for (const char* name : ca0_names) {
    resolver_calls = 0;
    resolver_result = true;
    state = RecoveredConditionState{};
    CHECK(!eval(name, state, command, ctx));  // ca0 absent
    CHECK_EQ(resolver_calls, 0);
    state.ca0.present = true;
    state.context_gate = false;
    CHECK(!eval(name, state, command, ctx));  // gate false
    CHECK_EQ(resolver_calls, 0);
    state.context_gate = true;
    CHECK(eval(name, state, command, ctx));
    CHECK_EQ(resolver_calls, 1);
    CHECK_EQ(last_name, std::string(name));
    resolver_result = false;
    CHECK(!eval(name, state, command, ctx));
    CHECK_EQ(resolver_calls, 2);
    CHECK(!eval(name, state, command, RecoveredConditionContext{}));
  }

  // DelegateGateD30: RabbitMemoAcquired.
  {
    const char* name = "BCS_ChobiCondition_RabbitMemoAcquired";
    resolver_calls = 0;
    resolver_result = true;
    state = RecoveredConditionState{};
    CHECK(!eval(name, state, command, ctx));
    CHECK_EQ(resolver_calls, 0);
    state.d30.present = true;
    state.context_gate = false;
    CHECK(!eval(name, state, command, ctx));
    CHECK_EQ(resolver_calls, 0);
    state.context_gate = true;
    CHECK(eval(name, state, command, ctx));
    CHECK_EQ(resolver_calls, 1);
    resolver_result = false;
    CHECK(!eval(name, state, command, ctx));
    CHECK(!eval(name, state, command, RecoveredConditionContext{}));
  }

  // DelegateGateD30KeyNonzero: TipAcquired requires cmd+0x38 != 0.
  {
    const char* name = "BCS_ChobiCondition_TipAcquired";
    resolver_calls = 0;
    resolver_result = true;
    state = RecoveredConditionState{};
    state.d30.present = true;
    command.u64_38 = 0;
    CHECK(!eval(name, state, command, ctx));
    CHECK_EQ(resolver_calls, 0);
    command.u64_38 = 0xdeadbeefull;
    command.u64_40 = 0xdeadbeefull;  // wrong slot
    state.d30.present = false;
    CHECK(!eval(name, state, command, ctx));
    CHECK_EQ(resolver_calls, 0);
    state.d30.present = true;
    state.context_gate = false;
    CHECK(!eval(name, state, command, ctx));
    CHECK_EQ(resolver_calls, 0);
    state.context_gate = true;
    CHECK(eval(name, state, command, ctx));
    CHECK_EQ(resolver_calls, 1);
    CHECK_EQ(last_name, std::string(name));
    command.u64_38 = 0;
    CHECK(!eval(name, state, command, ctx));
    CHECK_EQ(resolver_calls, 1);
  }

  // DelegateGateCbsArg: ArgBool/ArgInt/ArgTag require provider 0x144487040.
  const char* arg_names[] = {
      "CBS_Condition_ArgBool",
      "CBS_Condition_ArgInt",
      "CBS_Condition_ArgTag",
  };
  for (const char* name : arg_names) {
    resolver_calls = 0;
    resolver_result = true;
    state = RecoveredConditionState{};
    command = RecoveredConditionCommand{};
    CHECK(!eval(name, state, command, ctx));
    CHECK_EQ(resolver_calls, 0);
    state.cbs_arg_provider_present = true;
    state.context_gate = false;  // CBS Arg* does not use 0x144d56780
    CHECK(eval(name, state, command, ctx));
    CHECK_EQ(resolver_calls, 1);
    CHECK_EQ(last_name, std::string(name));
    resolver_result = false;
    CHECK(!eval(name, state, command, ctx));
    CHECK_EQ(resolver_calls, 2);
    CHECK(!eval(name, state, command, RecoveredConditionContext{}));
    const RecoveredConditionDescriptor* d =
        dg::event_runtime::find_recovered_condition(name);
    REQUIRE(d != nullptr);
    CHECK(d->support == ConditionSupport::DelegatedGate);
    CHECK(d->accessor == AccessorId::CbsArgProvider);
  }

  // DelegateIntCompare: FamTableLevel lookup + resolve_int + 14448d300 compare.
  {
    const char* name = "BCS_ChobiCondition_FamTableLevel";
    int int_calls = 0;
    std::optional<int32_t> int_value = 7;
    RecoveredConditionContext ictx;
    ictx.resolve_int = [&](const RecoveredConditionDescriptor& descriptor,
                           const RecoveredConditionState&) -> std::optional<int32_t> {
      ++int_calls;
      CHECK_EQ(std::string_view(descriptor.class_name), std::string_view(name));
      return int_value;
    };
    command = cmd_op(0, 7);
    state = RecoveredConditionState{};
    state.context_gate = false;
    CHECK(!eval(name, state, command, ictx));
    CHECK_EQ(int_calls, 0);  // challenge absent -> false
    state.challenge.present = true;
    CHECK(!eval(name, state, command, RecoveredConditionContext{}));  // no resolver
    CHECK(eval(name, state, command, ictx));
    CHECK_EQ(int_calls, 1);
    // op0 lhs 7 == rhs 7; op2 lhs 7 vs rhs 5 would be false but with lhs=4 true.
    int_value = 4;
    CHECK(eval(name, state, cmd_op(2, 5), ictx));
    CHECK(eval(name, state, cmd_op(3, 4), ictx));
    CHECK(eval(name, state, cmd_op(4, 3), ictx));
    CHECK(!eval(name, state, cmd_op(6, 4), ictx));
    CHECK(!eval(name, state, cmd_op(0, 7), ictx));
    int_value = std::nullopt;
    CHECK(!eval(name, state, cmd_op(0, 7), ictx));
    CHECK_EQ(int_calls, 7);
  }
}

TEST_CASE("event_p17_agent6_default_all_false") {
  // Every one of the 53 rows with default state/command/context must return
  // false (no resolver, rand() surrogate 0, p=0), and unknown names false.
  size_t count = 0;
  const RecoveredConditionDescriptor* rows =
      dg::event_runtime::recovered_condition_descriptors(&count);
  REQUIRE(rows != nullptr);
  RecoveredConditionState state;
  RecoveredConditionCommand command;
  RecoveredConditionContext ctx;
  int resolver_calls = 0;
  int rand_calls = 0;
  ctx.resolve = [&](const RecoveredConditionDescriptor&, const RecoveredConditionState&,
                    const RecoveredConditionCommand&) {
    ++resolver_calls;
    return true;
  };
  ctx.resolve_int = [&](const RecoveredConditionDescriptor&,
                        const RecoveredConditionState&) -> std::optional<int32_t> {
    return 5;
  };
  ctx.rand_fn = [&]() {
    ++rand_calls;
    return 0;
  };
  bool saw_random = false;
  for (size_t i = 0; i < count; ++i) {
    const RecoveredConditionDescriptor& row = rows[i];
    // With default state the resolver-capable classes still hit their gates;
    // only Exact rows should evaluate without invoking resolver at all.
    const bool result = dg::event_runtime::evaluate_recovered_condition(row, state, command, ctx);
    if (row.kind == ConditionKind::CbsRandom) {
      saw_random = true;
      CHECK_EQ(rand_calls, 1);
    }
    if (row.support == ConditionSupport::Exact) {
      CHECK(!result);
    }
    if (row.kind == ConditionKind::ConstantFalse) {
      CHECK(!result);
    }
  }
  CHECK(saw_random);
  // Default context (no resolver, p=0) -> all 53 false.
  int default_false = 0;
  for (size_t i = 0; i < count; ++i) {
    if (!eval(rows[i].class_name, state, command, RecoveredConditionContext{})) {
      ++default_false;
    }
  }
  CHECK_EQ(default_false, static_cast<int>(count));
  CHECK(!eval("CBS_Condition_Unknown", state, command, ctx));
}
