// p16 agent-17 conformance test for the recovered search catalog slices
// (U06, U10, U13, U16, U17).
//
// Source vectors: analysis/gameplay/p06_search_rules_vectors.json
//   U06   4  propertyless SetFamInRoom/SetPlayerInFamRoom semantics
//   U10  26  challenge skip table, CanAdvanceChallenge, AdvanceChallengeRounds
//            (success, cost mismatch, and every inline gate reject)
//   U13  23  Data_PlayerSearch quantizer + float32 MaxWalkSpeed form
//   U16  10  condition defaults (GameLevel/RemainLife/ChallengeBGMLevel)
//   U17  35  compare_op 0..5 + ResultIndex/GameLevel defaults
// = 98 oracle vectors, plus catalog/flow assertions for the generated data.
#include <cmath>
#include <cstdint>
#include <cstring>
#include <map>
#include <string>
#include <string_view>
#include <vector>

#include "gameplay/data/json.h"
#include "gameplay/search_collection.h"
#include "gameplay_test_runner.h"
#include "search_collection_test_helpers.h"
#include "test_harness.h"

using dg::gameplay::data::JsonValue;
using namespace dg::gameplay::search;
using namespace dg::test::search_helpers;

namespace {

int jint(const JsonValue& obj, const char* key, int fallback = 0) {
    const JsonValue* value = obj.find(key);
    if (value == nullptr || value->is_null()) return fallback;
    int out = fallback;
    if (value->is_number()) return value->as_int(out) ? out : fallback;
    if (value->is_bool()) return value->as_bool() ? 1 : 0;
    return fallback;
}

double jdouble(const JsonValue& obj, const char* key, double fallback = 0.0) {
    const JsonValue* value = obj.find(key);
    if (value == nullptr || value->is_null()) return fallback;
    if (value->is_number()) return value->as_number();
    if (value->is_string()) {
        try {
            return std::stod(value->as_string());
        } catch (...) {
            return fallback;
        }
    }
    return fallback;
}

bool jbool(const JsonValue& obj, const char* key, bool fallback = false) {
    const JsonValue* value = obj.find(key);
    if (value == nullptr || value->is_null()) return fallback;
    if (value->is_bool()) return value->as_bool();
    if (value->is_number()) return value->as_number() != 0.0;
    return fallback;
}

NativeChallengeData parse_challenge_data(const JsonValue& obj) {
    NativeChallengeData data;
    data.max_level = jint(obj, "max_level");
    if (const JsonValue* cur = obj.find("cur_level")) {
        if (!cur->is_null() && cur->is_number()) {
            data.has_cur_level = true;
            int v = 0;
            if (cur->as_int(v)) data.cur_level = v;
        }
    }
    const JsonValue* records = obj.find("records");
    if (records != nullptr && records->is_object()) {
        for (const auto& kv : records->as_object()) {
            NativeChallengeRecord record;
            const int level = std::stoi(kv.first);
            record.enabled = jbool(kv.second, "enabled");
            record.required_wins = jint(kv.second, "required_wins");
            if (const JsonValue* opts = kv.second.find("skip_options")) {
                if (opts->is_object()) {
                    record.has_skip_options = true;
                    for (const auto& opt : opts->as_object()) {
                        NativeSkipOption option;
                        option.rounds = std::stoi(opt.first);
                        option.cost = static_cast<int>(opt.second.as_number());
                        record.skip_options.push_back(option);
                    }
                }
            }
            data.records[level] = record;
        }
    }
    return data;
}

NativeChallengePlayer parse_challenge_player(const JsonValue& obj) {
    NativeChallengePlayer player;
    player.level = jint(obj, "level");
    player.win_count = jint(obj, "win_count");
    player.coins = jint(obj, "coins");
    player.current_round = jint(obj, "current_round", 0);
    player.level_win_record_1a0 = jbool(obj, "level_win_record_1a0", false);
    player.dirty_41a = jbool(obj, "dirty_41a", false);
    return player;
}

void check_advance_after(const JsonValue& after, const NativeAdvanceRoundsOutcome& out,
                         const NativeChallengePlayer& player) {
    if (after.find("coins") != nullptr) {
        DG_CHECK_EQ(out.coins, jint(after, "coins"));
        DG_CHECK_EQ(player.coins, jint(after, "coins"));
    }
    if (after.find("win_count") != nullptr) {
        DG_CHECK_EQ(out.win_count, jint(after, "win_count"));
        DG_CHECK_EQ(player.win_count, jint(after, "win_count"));
    }
    if (after.find("level") != nullptr) {
        DG_CHECK_EQ(out.level, jint(after, "level"));
        DG_CHECK_EQ(player.level, jint(after, "level"));
    }
    if (after.find("cleared_1dc") != nullptr) {
        DG_CHECK_EQ(out.cleared_1dc, jint(after, "cleared_1dc"));
    }
    if (after.find("cleared_1e0") != nullptr) {
        DG_CHECK_EQ(out.cleared_1e0, jint(after, "cleared_1e0"));
    }
    if (after.find("touched_41a") != nullptr) {
        DG_CHECK_EQ(out.touched_41a, jint(after, "touched_41a"));
    }
}

std::string u32_hex(std::uint32_t value) {
    static const char* digits = "0123456789abcdef";
    std::string out(8, '0');
    for (int i = 7; i >= 0; --i) {
        out[static_cast<std::size_t>(i)] = digits[value & 0xFu];
        value >>= 4;
    }
    return out;
}

}  // namespace

DG_TEST(p16_agent17_p06_oracle_vectors_84) {
    std::string text;
    if (!dg::gameplay::data::read_text_file(DG_P16_AGENT17_VECTORS_PATH, text)) {
        DG_CHECK(false);
        return;
    }
    JsonValue root;
    DG_CHECK(dg::gameplay::data::parse_json(text, root));
    const JsonValue* vectors = root.find("vectors");
    DG_CHECK(vectors != nullptr && vectors->is_array());
    if (vectors == nullptr || !vectors->is_array()) return;

    int matched_vectors = 0;
    std::map<std::string, int> per_unit;
    for (const auto& vec : vectors->as_array()) {
        const JsonValue* u_value = vec.find("u");
        const JsonValue* rule_value = vec.find("rule");
        const JsonValue* input = vec.find("input");
        const JsonValue* expected = vec.find("expected");
        if (u_value == nullptr || rule_value == nullptr || input == nullptr ||
            expected == nullptr) {
            continue;
        }
        const std::string& u = u_value->as_string();
        if (u != "U06" && u != "U10" && u != "U13" && u != "U16" && u != "U17") continue;
        const std::string& rule = rule_value->as_string();
        ++matched_vectors;
        ++per_unit[u];

        if (rule == "propertyless_bool_default") {
            DG_CHECK_EQ(native_propertyless_bool_default(), expected->as_bool());
        } else if (rule == "set_fam_in_room") {
            const NativeBoolWriteOutcome out =
                native_set_fam_in_room(jbool(*input, "prev"), jbool(*input, "new"));
            DG_CHECK_EQ(out.value, jbool(*expected, "value"));
            DG_CHECK_EQ(out.broadcast, jbool(*expected, "broadcast"));
            DG_CHECK_EQ(out.mark_dirty, jbool(*expected, "mark_dirty"));
        } else if (rule == "set_player_in_fam_room") {
            const NativePlayerInFamRoomOutcome out =
                native_set_player_in_fam_room(jbool(*input, "new"));
            DG_CHECK_EQ(out.value, jbool(*expected, "value"));
        } else if (rule == "can_advance_challenge") {
            const NativeChallengeData data = parse_challenge_data(*input->find("data"));
            const NativeChallengePlayer player = parse_challenge_player(*input->find("player"));
            DG_CHECK_EQ(native_can_advance_challenge(player, &data, jint(*input, "N")),
                        expected->as_bool());
        } else if (rule == "advance_challenge_rounds") {
            NativeChallengeData data;
            const NativeChallengeData* data_ptr = nullptr;
            const JsonValue* data_value = input->find("data");
            if (data_value != nullptr && !data_value->is_null()) {
                data = parse_challenge_data(*data_value);
                data_ptr = &data;
            }
            NativeChallengePlayer player = parse_challenge_player(*input->find("player"));
            const int n = jint(*input, "N");
            const int cost_arg = jint(*input, "cost_arg");
            const NativeAdvanceRoundsOutcome out =
                native_advance_challenge_rounds(player, data_ptr, n, cost_arg);
            const JsonValue* result = expected->find("result");
            const JsonValue* after = expected->find("after");
            DG_CHECK(result != nullptr && after != nullptr);
            if (result == nullptr || after == nullptr) continue;
            DG_CHECK_EQ(out.ok, jbool(*result, "ok"));
            if (result->find("reason") != nullptr) {
                DG_CHECK_EQ(out.reason, result->find("reason")->as_string());
            }
            if (result->find("coins") != nullptr) {
                DG_CHECK_EQ(out.coins, jint(*result, "coins"));
            }
            if (result->find("win_count") != nullptr) {
                DG_CHECK_EQ(out.win_count, jint(*result, "win_count"));
            }
            check_advance_after(*after, out, player);
        } else if (rule == "quantize_search_speed") {
            const int out = native_quantize_search_speed(
                jdouble(*input, "q"), jint(*input, "min", 50), jint(*input, "max", 130),
                jint(*input, "interval", 10));
            int expected_int = 0;
            DG_CHECK(expected->as_int(expected_int));
            DG_CHECK_EQ(out, expected_int);
        } else if (rule == "search_speed") {
            int pct = jint(*input, "pct", 0);
            if (input->find("quantized_percent") != nullptr) {
                pct = jint(*input, "quantized_percent");
            }
            const NativeSearchSpeedOutcome out = native_search_speed(jdouble(*input, "base"), pct);
            const JsonValue* bits = expected->find("bits");
            const JsonValue* value = expected->find("value");
            DG_CHECK(bits != nullptr && value != nullptr);
            if (bits == nullptr || value == nullptr) continue;
            DG_CHECK_EQ(u32_hex(out.bits), bits->as_string());
            DG_CHECK_EQ(static_cast<double>(out.value), value->as_number());
        } else if (rule == "compare_op") {
            DG_CHECK_EQ(native_compare_op(jint(*input, "op"), jint(*input, "a"), jint(*input, "b")),
                        expected->as_bool());
        } else if (rule == "cond_default_compare") {
            const int current = jint(*input, "current");
            const int op = jint(*input, "op", 0);
            const int value = jint(*input, "value", 1);
            const std::string& kind = input->find("kind")->as_string();
            bool out = false;
            if (kind == "GameLevel") {
                out = native_cond_game_level(current, op, value);
            } else if (kind == "RemainLife") {
                out = native_cond_remain_life(current, op, value);
            } else if (kind == "ChallengeBGMLevel") {
                out = native_cond_challenge_bgm_level(current, op, value);
            } else {
                out = native_cond_default_compare(current, op, value);
            }
            DG_CHECK_EQ(out, expected->as_bool());
        } else if (rule == "cond_game_level") {
            DG_CHECK_EQ(native_cond_game_level(jint(*input, "current_level"),
                                               jint(*input, "op", 0), jint(*input, "value", 1)),
                        expected->as_bool());
        } else if (rule == "cond_result_index") {
            DG_CHECK_EQ(native_cond_result_index(jint(*input, "current"), jint(*input, "op", 0),
                                                 jint(*input, "value", 1)),
                        expected->as_bool());
        } else {
            DG_CHECK(false);
        }
    }
    DG_CHECK_EQ(matched_vectors, 98);
    DG_CHECK_EQ(per_unit["U06"], 4);
    DG_CHECK_EQ(per_unit["U10"], 26);
    DG_CHECK_EQ(per_unit["U13"], 23);
    DG_CHECK_EQ(per_unit["U16"], 10);
    DG_CHECK_EQ(per_unit["U17"], 35);
}

DG_TEST(p16_agent17_catalog_and_resolution_state) {
    const Catalog& catalog = default_catalog();
    // U13 recovered Data_PlayerSearch floats + separate BP defaults.
    DG_CHECK_NEAR(catalog.player.move_speed, 280.0, 1e-9);
    DG_CHECK_NEAR(catalog.player.camera_rotation_speed_rate, 1.5, 1e-9);
    DG_CHECK(catalog.player.data_move_speed_known);
    DG_CHECK(catalog.player.data_camera_rotation_speed_rate_known);
    DG_CHECK_NEAR(catalog.player.max_walk_speed, 105.0, 1e-9);
    DG_CHECK_NEAR(catalog.player.camera_relative_z, 65.0, 1e-9);

    // The 21-slot ledger keeps stable ids; these five slices are fully
    // resolved and moved out of unresolved_mechanics() into resolved_mechanics().
    // U17 records C03 resolved via ctor 0x14448f6f0.
    for (const char* id : {"U06", "U10", "U13", "U16", "U17"}) {
        DG_CHECK(find_unresolved(id) == nullptr);
        const ResolvedMechanic* item = find_resolved(id);
        DG_CHECK(item != nullptr);
        if (item != nullptr) {
            DG_CHECK_EQ(item->status, "resolved");
            DG_CHECK(!item->evidence.empty());
            DG_CHECK(!item->residual.empty());
        }
    }
    const ResolvedMechanic* u17 = find_resolved("U17");
    if (u17 != nullptr) {
        DG_CHECK(u17->residual.find("C03") != std::string_view::npos);
    }

    // U10 catalog projection: 5 cooked levels, level 5 required wins 99,
    // ctor-injected skip table (5 -> 400, 10 -> 800).
    const NativeChallengeData data = make_native_challenge_data(catalog);
    DG_CHECK_EQ(data.max_level, 5);
    DG_CHECK_EQ(data.records.size(), static_cast<std::size_t>(5));
    const auto level5 = data.records.find(5);
    DG_CHECK(level5 != data.records.end());
    if (level5 != data.records.end()) {
        DG_CHECK(level5->second.enabled);
        DG_CHECK_EQ(level5->second.required_wins, 99);
        DG_CHECK(!level5->second.has_skip_options);
        DG_CHECK_EQ(native_get_skip_cost(level5->second, 5), 400);
        DG_CHECK_EQ(native_get_skip_cost(level5->second, 10), 800);
        DG_CHECK_EQ(native_get_skip_cost(level5->second, 7), -1);
    }
    DG_CHECK_EQ(native_challenge_lookup_cost(&data, 5), 400);
    DG_CHECK_EQ(native_challenge_lookup_cost(&data, 10), 800);
    DG_CHECK_EQ(native_challenge_lookup_cost(nullptr, 5), -1);
}

DG_TEST(p16_agent17_flow_recovered_semantics) {
    const Catalog& catalog = default_catalog();

    // U16: bar drink glass label is the literal "1", not an @text token.
    SearchState state = make_initial_state(catalog);
    const BarDrinkResult drink = perform_bar_drink(catalog, state);
    DG_CHECK_EQ(drink.glass_label, "1");

    // U06: door case 1 runs propertyless SetFamInRoom -> false.
    state = make_initial_state(catalog);
    state.fam_in_room = true;
    FamRoomDoorResult door = choose_fam_room_door(catalog, state, 1);
    DG_CHECK(door.ok);
    DG_CHECK(door.entered_room);
    DG_CHECK(!state.fam_in_room);
    DG_CHECK(state.player_in_fam_room);

    // U06: door case 3 runs CS_EVENT_090_00 -> SetPlayerInFamRoom(true).
    state = make_initial_state(catalog);
    state.fam_in_room = true;
    state.player_in_fam_room = false;
    door = choose_fam_room_door(catalog, state, 3);
    DG_CHECK(door.ok);
    DG_CHECK(door.ran_event);
    DG_CHECK_EQ(door.event_script, "CS_EVENT_090_00");
    DG_CHECK(state.player_in_fam_room);
    DG_CHECK(state.fam_in_room);

    // U06: exit choice 1 clears player and (morning event) fam.
    state = make_initial_state(catalog);
    state.fam_in_room = true;
    state.player_in_fam_room = true;
    state.fam_room_morning_talk = true;
    const FamRoomExitResult exit = choose_fam_room_exit(catalog, state, 1);
    DG_CHECK(exit.ok);
    DG_CHECK(exit.ran_morning_event);
    DG_CHECK(!state.player_in_fam_room);
    DG_CHECK(!state.fam_in_room);

    // U17: DoorToBar RemainLife cases ==0, propertyless default ==1, >=2.
    state = make_initial_state(catalog);
    state.remain_life = 0;
    DG_CHECK_EQ(resolve_door_to_bar(catalog, state).remain_life_case, 0);
    state.remain_life = 1;
    DG_CHECK_EQ(resolve_door_to_bar(catalog, state).remain_life_case, 1);
    state.remain_life = 2;
    DG_CHECK_EQ(resolve_door_to_bar(catalog, state).remain_life_case, 2);
    state.remain_life = 5;
    DG_CHECK_EQ(resolve_door_to_bar(catalog, state).remain_life_case, 2);

    // U17: FamRoomDocuments read branch is ResultIndex == 1.
    const auto read_events = resolve_fam_room_documents(catalog, state, 1);
    const auto other_events = resolve_fam_room_documents(catalog, state, 2);
    DG_CHECK(!read_events.empty());
    DG_CHECK(!other_events.empty());
    DG_CHECK_EQ(read_events[0].b, 1);
    DG_CHECK_EQ(other_events[0].b, 0);
}

namespace {

void check_string_array(const std::vector<std::string_view>& got,
                        const JsonValue* expected) {
    DG_CHECK(expected != nullptr && expected->is_array());
    if (expected == nullptr || !expected->is_array()) return;
    const auto& arr = expected->as_array();
    DG_CHECK_EQ(got.size(), arr.size());
    for (std::size_t i = 0; i < got.size() && i < arr.size(); ++i) {
        DG_CHECK_EQ(got[i], std::string_view(arr[i].as_string()));
    }
}

}  // namespace

// p16 agent-49: recovery vectors and exe-level checks for U05 RabbitHasMemo
// (0x144e1a340), U10 SetLevelWinCount/AdvanceChallengeRounds side effects
// (0x144e12a30 / 0x144e13590), U11 recall/escape predicates
// (0x144d92950 / 0x144d91a70) and U19 NotifyFamDefeatedBySkillItem
// (0x144d24ba0 -> 0x144e2f190).
DG_TEST(p16_agent49_u05_u10_u11_u19_native_recovery) {
    std::string text;
    if (!dg::gameplay::data::read_text_file(DG_P16_AGENT17_VECTORS_PATH, text)) {
        DG_CHECK(false);
        return;
    }
    JsonValue root;
    DG_CHECK(dg::gameplay::data::parse_json(text, root));
    const JsonValue* vectors = root.find("vectors");
    DG_CHECK(vectors != nullptr && vectors->is_array());
    if (vectors == nullptr || !vectors->is_array()) return;

    int u05_memo = 0;
    int u10_advance = 0;
    int u11_recall = 0;
    int u19_notify = 0;
    for (const auto& vec : vectors->as_array()) {
        const JsonValue* u_value = vec.find("u");
        const JsonValue* rule_value = vec.find("rule");
        const JsonValue* input = vec.find("input");
        const JsonValue* expected = vec.find("expected");
        if (u_value == nullptr || rule_value == nullptr || input == nullptr ||
            expected == nullptr) {
            continue;
        }
        const std::string& u = u_value->as_string();
        const std::string& rule = rule_value->as_string();

        if (u == "U05" && rule == "rabbit_has_memo") {
            ++u05_memo;
            std::vector<NativeRabbitMemoEntry> entries;
            if (const JsonValue* arr = input->find("entries");
                arr != nullptr && arr->is_array()) {
                for (const auto& e : arr->as_array()) {
                    NativeRabbitMemoEntry entry;
                    entry.rabbit = jint(e, "rabbit");
                    entry.flag_1c = jint(e, "flag_1c") != 0;
                    entry.value_4 = static_cast<std::uint64_t>(
                        static_cast<std::uint32_t>(jint(e, "value_4")));
                    entries.push_back(entry);
                }
            }
            const auto out = native_rabbit_has_memo(entries, jint(*input, "rabbit_key"));
            if (expected->is_null()) {
                DG_CHECK(!out.has_value());
            } else {
                int exp = 0;
                DG_CHECK(expected->as_int(exp));
                DG_CHECK(out.has_value());
                if (out.has_value()) {
                    DG_CHECK_EQ(static_cast<long long>(*out), static_cast<long long>(exp));
                }
            }
        } else if (u == "U10" && rule == "advance_challenge_rounds") {
            ++u10_advance;
            NativeChallengeData data;
            const NativeChallengeData* data_ptr = nullptr;
            const JsonValue* data_value = input->find("data");
            if (data_value != nullptr && !data_value->is_null()) {
                data = parse_challenge_data(*data_value);
                data_ptr = &data;
            }
            NativeChallengePlayer player = parse_challenge_player(*input->find("player"));
            const int start_coins = player.coins;
            const int start_win = player.win_count;
            DG_CHECK(!player.dirty_41a);
            const NativeAdvanceRoundsOutcome out = native_advance_challenge_rounds(
                player, data_ptr, jint(*input, "N"), jint(*input, "cost_arg"));
            const JsonValue* result = expected->find("result");
            const JsonValue* after = expected->find("after");
            DG_CHECK(result != nullptr && after != nullptr);
            if (result == nullptr || after == nullptr) continue;
            DG_CHECK_EQ(out.ok, jbool(*result, "ok"));
            if (result->find("reason") != nullptr) {
                DG_CHECK_EQ(out.reason, result->find("reason")->as_string());
            }
            check_advance_after(*after, out, player);
            // Recovered side effects 0x144e13654-0x144e136a3 + 0x144e12a30.
            if (out.ok) {
                DG_CHECK_EQ(out.touched_41a, 1);
                DG_CHECK(player.dirty_41a);
                DG_CHECK(out.broadcast_b0_41a);
                DG_CHECK_EQ(out.broadcast_40_coins, out.coins != start_coins);
                DG_CHECK_EQ(out.set_win_count_changed, out.win_count != start_win);
                // Vector players omit current_round -> 0, and 0 % 10 == 0.
                DG_CHECK(out.level_win_record_1a0);
                DG_CHECK(player.level_win_record_1a0);
                DG_CHECK_EQ(out.cleared_1dc, 0);
                DG_CHECK_EQ(out.cleared_1e0, 0);
            } else {
                DG_CHECK_EQ(out.coins, start_coins);
                DG_CHECK_EQ(out.win_count, start_win);
                DG_CHECK(!out.broadcast_40_coins);
                DG_CHECK(!out.broadcast_b0_41a);
                DG_CHECK(!out.set_win_count_changed);
                DG_CHECK(!player.dirty_41a);
                DG_CHECK_EQ(out.touched_41a, 0);
            }
        } else if (u == "U11" && rule == "soul_endures_recall") {
            ++u11_recall;
            std::vector<std::string_view> keys;
            if (const JsonValue* arr = input->find("current_keys");
                arr != nullptr && arr->is_array()) {
                for (const auto& k : arr->as_array()) keys.push_back(k.as_string());
            }
            DG_CHECK_EQ(native_soul_endures_recall(keys), expected->as_bool());
        } else if (u == "U19" && rule == "notify_fam_defeated_by_skill_item") {
            ++u19_notify;
            std::vector<NativeFamDefeatGrantEntry> entries;
            if (const JsonValue* arr = input->find("entries");
                arr != nullptr && arr->is_array()) {
                for (const auto& e : arr->as_array()) {
                    const JsonValue* key = e.find("key");
                    if (key == nullptr || !key->is_string()) continue;
                    NativeFamDefeatGrantEntry entry;
                    entry.key = key->as_string();
                    entry.obj_null = jbool(e, "obj_null", false);
                    entry.soft_flag_80 = jint(e, "soft_flag_80", 1) != 0;
                    entry.resolved = jbool(e, "resolved", true);
                    entry.resolved_item_id = jint(e, "resolved_item_id");
                    entries.push_back(entry);
                }
            }
            std::map<std::string, bool> grant_results;
            if (const JsonValue* gr = input->find("grant_results");
                gr != nullptr && gr->is_object()) {
                for (const auto& kv : gr->as_object()) {
                    grant_results[kv.first] =
                        kv.second.is_bool() ? kv.second.as_bool()
                        : (kv.second.is_number() ? kv.second.as_number() != 0.0 : false);
                }
            }
            const NativeFamDefeatGrantOutcome out = native_notify_fam_defeated_by_skill_item(
                jint(*input, "item_id"), entries, [&](std::string_view key) {
                    const auto it = grant_results.find(std::string(key));
                    return it != grant_results.end() && it->second;
                });
            const JsonValue* result = expected->find("result");
            DG_CHECK(result != nullptr);
            if (result == nullptr) continue;
            if (result->is_bool()) {
                DG_CHECK_EQ(out.result, result->as_bool());
                DG_CHECK(out.matched.empty());
            } else {
                DG_CHECK_EQ(out.result, jbool(*result, "result"));
                check_string_array(out.matched, result->find("matched"));
            }
            check_string_array(out.calls, expected->find("calls"));
        }
    }
    DG_CHECK_EQ(u05_memo, 2);
    DG_CHECK_EQ(u10_advance, 16);
    DG_CHECK_EQ(u11_recall, 2);
    DG_CHECK_EQ(u19_notify, 2);

    // U05 RabbitHasMemo 0x144e1a340 exact cases (wrapper 0x144d92640).
    std::vector<NativeRabbitMemoEntry> memo = {
        NativeRabbitMemoEntry{7, false, 0x1234},
        NativeRabbitMemoEntry{8, true, 0x9999},
    };
    const auto hit = native_rabbit_has_memo(memo, 7);
    DG_CHECK(hit.has_value());
    if (hit.has_value()) DG_CHECK_EQ(*hit, static_cast<std::uint64_t>(0x1234));
    DG_CHECK(!native_rabbit_has_memo(memo, 8).has_value());  // flag_1c != 0
    DG_CHECK(!native_rabbit_has_memo(memo, 9).has_value());
    DG_CHECK(!native_rabbit_has_memo(memo, 0).has_value());  // 0x144e1a375 test rdi,rdi
    const std::vector<NativeRabbitMemoEntry> zero_value = {
        NativeRabbitMemoEntry{7, false, 0}};
    const auto zero = native_rabbit_has_memo(zero_value, 7);
    DG_CHECK(zero.has_value() && *zero == 0);  // wrapper turns 0 into false

    // U10 SetLevelWinCount 0x144e12a30: clamp, early return, +0x1a0 round%10,
    // +0x41a latch / +0xb0 broadcast.
    NativeChallengePlayer p;
    p.win_count = 5;
    p.current_round = 0;
    p.dirty_41a = false;
    NativeSetWinCountOutcome s = native_set_level_win_count(p, 5);
    DG_CHECK(!s.changed);  // je 0x144e12a99 before any write
    DG_CHECK(!s.level_win_record_1a0);
    DG_CHECK(!s.marked_dirty_41a);
    DG_CHECK(!p.dirty_41a);
    DG_CHECK_EQ(p.win_count, 5);
    s = native_set_level_win_count(p, -3);  // cmovs edx,eax -> 0
    DG_CHECK(s.changed);
    DG_CHECK_EQ(p.win_count, 0);
    DG_CHECK_EQ(s.win_count, 0);
    DG_CHECK(s.level_win_record_1a0);  // round 0 % 10 == 0
    DG_CHECK(p.level_win_record_1a0);
    DG_CHECK(s.marked_dirty_41a);
    DG_CHECK(p.dirty_41a);
    p.win_count = 5;
    p.current_round = 13;
    p.dirty_41a = true;  // latch already set -> no second broadcast
    s = native_set_level_win_count(p, 8);
    DG_CHECK(s.changed);
    DG_CHECK_EQ(p.win_count, 8);
    DG_CHECK(!s.level_win_record_1a0);  // 13 % 10 != 0
    DG_CHECK(!p.level_win_record_1a0);
    DG_CHECK(!s.marked_dirty_41a);
    DG_CHECK(p.dirty_41a);
    for (const int round : {10, 20, -10, 30}) {
        p.win_count = 1;
        p.current_round = round;
        s = native_set_level_win_count(p, 2);
        DG_CHECK(s.changed);
        DG_CHECK(s.level_win_record_1a0);
    }
    for (const int round : {1, 9, 11, 15, -11}) {
        p.win_count = 1;
        p.current_round = round;
        s = native_set_level_win_count(p, 2);
        DG_CHECK(s.changed);
        DG_CHECK(!s.level_win_record_1a0);
    }

    // U11 SoulEnduresRecall 0x144d92950 / HasEscapeSpecialSoul 0x144d91a70.
    // Native model follows the exe: each +0x238 entry carries ONE qword key at
    // +0x34 (loaded at 0x144d91c27) passed to IsSoulAcquired 0x144e2ea20;
    // loop 1 validates every entry and loop 2 requires every key acquired.
    // The p06 oracle has_escape_special_soul model (bool field_34 + soul_ids
    // list, first complete entry wins) diverges and its 3 vectors are not used
    // to assert native semantics here.
    DG_CHECK(!native_has_escape_special_soul({}, {}));
    std::vector<NativeEscapeSpecialSoulEntry> esc;
    esc.push_back(NativeEscapeSpecialSoulEntry{true, true, 1});
    esc.push_back(NativeEscapeSpecialSoulEntry{true, true, 2});
    DG_CHECK(native_has_escape_special_soul(esc, {{1, 1}, {2, 1}}));
    DG_CHECK(!native_has_escape_special_soul(esc, {{1, 1}, {2, 0}}));
    DG_CHECK(!native_has_escape_special_soul(esc, {{1, 1}, {2, -2}}));  // negative -> 0
    DG_CHECK(!native_has_escape_special_soul(esc, {{1, 1}}));           // key 2 missing
    DG_CHECK(native_has_escape_special_soul(
        std::vector<NativeEscapeSpecialSoulEntry>{
            NativeEscapeSpecialSoulEntry{true, true, 7}},
        {{7, 1}}));
    std::vector<NativeEscapeSpecialSoulEntry> bad = esc;
    bad[1].resolved = false;
    DG_CHECK(!native_has_escape_special_soul(bad, {{1, 1}, {2, 1}}));
    bad = esc;
    bad[0].class_ok = false;
    DG_CHECK(!native_has_escape_special_soul(bad, {{1, 1}, {2, 1}}));
    bad = esc;
    bad[1].soul_key_34 = 0;
    DG_CHECK(!native_has_escape_special_soul(bad, {{1, 1}, {2, 1}}));

    const Catalog& catalog = default_catalog();
    SearchState state = make_initial_state(catalog);
    DG_CHECK(!soul_endures_recall(state));
    DG_CHECK(!has_escape_special_soul(catalog, state));
    const KeyGrantResult fragment = grant_key_item(catalog, state, "KEY_GODDESS_FRAGMENT");
    DG_CHECK(fragment.granted);
    DG_CHECK(soul_endures_recall(state));
    DG_CHECK(!has_escape_special_soul(catalog, state));  // no Ice soul acquired yet
    DG_CHECK_EQ(catalog.main.escape_special_soul_ids.size(), static_cast<std::size_t>(3));
    for (const auto soul_id : catalog.main.escape_special_soul_ids) {
        state.set_acquired_soul_count(soul_id, 1);
    }
    DG_CHECK(has_escape_special_soul(catalog, state));
    state.set_acquired_soul_count(catalog.main.escape_special_soul_ids[0], 0);
    DG_CHECK(!has_escape_special_soul(catalog, state));

    // U19 NotifyFamDefeatedBySkillItem 0x144e2f190: extra skip cases and the
    // catalog projection (GrantOnFamDefeatedBy=9 -> KEY_GODDESS_FRAGMENT).
    std::vector<NativeFamDefeatGrantEntry> fam_entries;
    fam_entries.push_back(NativeFamDefeatGrantEntry{"KEY_NULL", true, true, true, 9});
    fam_entries.push_back(NativeFamDefeatGrantEntry{"KEY_UNRESOLVED", false, true, false, 9});
    fam_entries.push_back(NativeFamDefeatGrantEntry{"KEY_DISABLED", false, false, true, 9});
    fam_entries.push_back(NativeFamDefeatGrantEntry{"KEY_MATCH", false, true, true, 9});
    fam_entries.push_back(NativeFamDefeatGrantEntry{"KEY_OTHER", false, true, true, 3});
    std::vector<std::string_view> granted;
    const NativeFamDefeatGrantOutcome fam = native_notify_fam_defeated_by_skill_item(
        9, fam_entries, [&](std::string_view key) {
            granted.push_back(key);
            return key == "KEY_MATCH";
        });
    DG_CHECK(fam.result);
    DG_CHECK_EQ(fam.matched.size(), static_cast<std::size_t>(1));
    if (!fam.matched.empty()) DG_CHECK_EQ(fam.matched[0], "KEY_MATCH");
    DG_CHECK_EQ(granted.size(), static_cast<std::size_t>(1));
    if (!granted.empty()) DG_CHECK_EQ(granted[0], "KEY_MATCH");

    const KeyItemDef* fragment_def = catalog.find_key_item("KEY_GODDESS_FRAGMENT");
    DG_CHECK(fragment_def != nullptr);
    if (fragment_def != nullptr) DG_CHECK_EQ(fragment_def->grant_on_fam_defeated_by_skill, 9);
    SearchState fam_state = make_initial_state(catalog);
    const NativeFamDefeatGrantOutcome zero_fam =
        notify_fam_defeated_by_skill_item(catalog, fam_state, 0);
    DG_CHECK(!zero_fam.result);
    DG_CHECK(zero_fam.calls.empty());
    const NativeFamDefeatGrantOutcome real_fam =
        notify_fam_defeated_by_skill_item(catalog, fam_state, 9);
    DG_CHECK(real_fam.result);
    DG_CHECK_EQ(real_fam.calls.size(), static_cast<std::size_t>(1));
    if (!real_fam.calls.empty()) {
        DG_CHECK_EQ(real_fam.calls[0], "KEY_GODDESS_FRAGMENT");
    }
    DG_CHECK(fam_state.owns_key_item("KEY_GODDESS_FRAGMENT"));
}

int main() { return run_gameplay_test_suite("p16 agent-17 search catalog"); }
