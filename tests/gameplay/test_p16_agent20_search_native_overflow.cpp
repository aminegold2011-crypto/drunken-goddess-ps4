// p16 helper agent-20: U10 CanAdvanceChallenge 32-bit win+1 wrap / 64-bit
// sum regression test.
//
// Static shipping-exe evidence at 0x144e08170 (image base 0x140000000):
//   144e08212  mov eax, dword ptr [rdi+0x274]  ; win_count (s32)
//   144e08218  inc eax                          ; 32-bit wrap win+1
//   144e0821a  cmp eax, 1
//   144e0821d  jl  0x144e081f0                  ; signed win+1 < 1 -> false
//   144e08236  movsxd rcx, eax                  ; sign-extend wrapped win+1
//   144e08239  add rcx, rbx                     ; + sign-extended rounds (i64)
//   144e0823c  cmp rcx, rdx                     ; vs sign-extended req (i64)
//   144e0823f  jg  0x144e081f0                  ; signed 64-bit compare
//
// Release g++ folded the old C++ `win + 1 < 1` to `win < 0` and wrapped the
// sum in 32 bits (signed overflow UB), returning true for win_count near
// INT_MAX while native_advance_challenge_rounds / the p06 oracle reject.
// These tests pin the recovered exe arithmetic and require can_advance and
// advance to agree on every edge case.
#include <climits>
#include <cstdint>
#include <cstring>
#include <vector>

#include "gameplay/search_collection.h"
#include "gameplay_test_runner.h"
#include "test_harness.h"

using namespace dg::gameplay::search;

namespace {

NativeChallengeData make_data(int required_wins, bool enabled = true) {
    NativeChallengeData data;
    data.max_level = 5;
    NativeChallengeRecord record;
    record.enabled = enabled;
    record.required_wins = required_wins;
    record.has_skip_options = false;  // ctor-injected (5,400),(10,800)
    data.records[5] = record;
    return data;
}

NativeChallengePlayer make_player(int win_count, int rounds, int coins) {
    NativeChallengePlayer player;
    player.level = 5;
    player.win_count = win_count;
    player.coins = coins;
    (void)rounds;
    return player;
}

int wrapped_win_plus_one(int win) {
    const std::uint32_t bits = static_cast<std::uint32_t>(win) + 1u;
    int out = 0;
    std::memcpy(&out, &bits, sizeof(out));
    return out;
}

bool reference_can_advance(const NativeChallengePlayer& player,
                           const NativeChallengeData& data, int rounds) {
    if (data.max_level <= 1) return false;
    if (player.level != data.max_level) return false;
    const auto it = data.records.find(data.max_level);
    if (it == data.records.end()) return false;
    const int cost = native_get_skip_cost(it->second, rounds);
    if (cost < 0) return false;
    if (!it->second.enabled) return false;
    const int win_plus_one = wrapped_win_plus_one(player.win_count);
    if (win_plus_one < 1) return false;
    if (rounds <= 0) return false;
    if (player.coins < cost) return false;
    if (it->second.required_wins <= 0) return false;
    const long long sum = static_cast<long long>(win_plus_one) +
                          static_cast<long long>(rounds);
    if (sum > static_cast<long long>(it->second.required_wins)) return false;
    return true;
}

}  // namespace

DG_TEST(p16_agent20_can_advance_intmax_edges) {
    // required_wins = 10, rounds = 5, cost = 400, coins = 1000.
    const NativeChallengeData data10 = make_data(10);
    DG_CHECK_EQ(native_can_advance_challenge(
                    make_player(INT_MAX, 5, 1000), &data10, 5),
                false);
    DG_CHECK_EQ(native_can_advance_challenge(
                    make_player(INT_MAX - 1, 5, 1000), &data10, 5),
                false);
    DG_CHECK_EQ(native_can_advance_challenge(
                    make_player(INT_MAX - 5, 5, 1000), &data10, 5),
                false);
    DG_CHECK_EQ(native_can_advance_challenge(
                    make_player(INT_MAX - 6, 5, 1000), &data10, 5),
                false);
    DG_CHECK_EQ(native_can_advance_challenge(
                    make_player(INT_MAX - 7, 5, 1000), &data10, 5),
                false);
    DG_CHECK_EQ(native_can_advance_challenge(
                    make_player(4, 5, 500), &data10, 5),
                true);  // win+1+N = 10 <= 10
    DG_CHECK_EQ(native_can_advance_challenge(
                    make_player(5, 5, 500), &data10, 5),
                false);  // win+1+N = 11 > 10
    const NativeChallengeData data99 = make_data(99);
    DG_CHECK_EQ(native_can_advance_challenge(
                    make_player(93, 5, 500), &data99, 5),
                true);  // 94+5 = 99 <= 99 (p06 win_limit_93)
    DG_CHECK_EQ(native_can_advance_challenge(
                    make_player(94, 5, 500), &data99, 5),
                false);  // 95+5 = 100 > 99 (p06 win_limit_94)

    // required_wins = INT_MAX exposes the 64-bit sum boundary.
    const NativeChallengeData data_max = make_data(INT_MAX);
    // INT_MAX-6 (2147483641): win+1 = 2147483642, +5 = 2147483647 <= INT_MAX.
    DG_CHECK_EQ(native_can_advance_challenge(
                    make_player(INT_MAX - 6, 5, 1000), &data_max, 5),
                true);
    // INT_MAX-5 (2147483642): sum = 2147483648 > INT_MAX -> reject.
    DG_CHECK_EQ(native_can_advance_challenge(
                    make_player(INT_MAX - 5, 5, 1000), &data_max, 5),
                false);
    // INT_MAX wraps 32-bit win+1 to INT_MIN -> reject at the <1 gate.
    DG_CHECK_EQ(native_can_advance_challenge(
                    make_player(INT_MAX, 5, 1000), &data_max, 5),
                false);
    // Rounds INT_MAX-1 from win 0: sum == INT_MAX <= INT_MAX.
    const NativeChallengeData data_rounds = make_data(INT_MAX);
    NativeChallengeRecord rec = data_rounds.records.at(5);
    rec.has_skip_options = true;
    rec.skip_options.push_back({INT_MAX - 1, 0});
    NativeChallengeData data_rounds_valid = data_rounds;
    data_rounds_valid.records[5] = rec;
    DG_CHECK_EQ(native_can_advance_challenge(make_player(0, INT_MAX - 1, 1000),
                                             &data_rounds_valid, INT_MAX - 1),
                true);
    DG_CHECK_EQ(native_can_advance_challenge(make_player(1, INT_MAX - 1, 1000),
                                             &data_rounds_valid, INT_MAX - 1),
                false);

    // Negative / INT_MIN win counts fail the signed win+1 >= 1 gate.
    DG_CHECK_EQ(native_can_advance_challenge(make_player(-1, 5, 1000), &data_max, 5),
                false);
    DG_CHECK_EQ(native_can_advance_challenge(make_player(-2, 5, 1000), &data_max, 5),
                false);
    DG_CHECK_EQ(native_can_advance_challenge(make_player(INT_MIN, 5, 1000), &data_max, 5),
                false);
}

DG_TEST(p16_agent20_can_advance_agrees_with_advance_matrix) {
    const int wins[] = {INT_MIN, -2, -1, 0, 1, 88, 89, 93, 94, 95,
                        2147483641, 2147483642, 2147483645, 2147483646, INT_MAX};
    const int rounds_list[] = {-1, 0, 5, 10, 2147483646, INT_MAX};
    const int required_list[] = {10, 99, INT_MAX};
    int checked = 0;
    for (const int required : required_list) {
        for (const int win : wins) {
            for (const int rounds : rounds_list) {
                for (const int coins : {399, 400, 800, 1000}) {
                    const NativeChallengeData data = make_data(required);
                    NativeChallengePlayer player =
                        make_player(win, rounds, coins);
                    const int cost =
                        native_get_skip_cost(data.records.at(5), rounds);
                    const bool expected =
                        reference_can_advance(player, data, rounds);
                    const bool can =
                        native_can_advance_challenge(player, &data, rounds);
                    DG_CHECK_EQ(can, expected);

                    NativeChallengePlayer advance_player = player;
                    const NativeAdvanceRoundsOutcome outcome =
                        native_advance_challenge_rounds(advance_player, &data,
                                                        rounds, cost);
                    DG_CHECK_EQ(outcome.ok, expected);
                    DG_CHECK_EQ(can, outcome.ok);
                    if (!outcome.ok) {
                        // Reject leaves the player untouched.
                        DG_CHECK_EQ(outcome.coins, player.coins);
                        DG_CHECK_EQ(outcome.win_count, player.win_count);
                        DG_CHECK_EQ(advance_player.coins, player.coins);
                        DG_CHECK_EQ(advance_player.win_count, player.win_count);
                    }
                    if (win == INT_MAX && rounds == 5 && coins >= 400 &&
                        (required == 10 || required == INT_MAX)) {
                        DG_CHECK_EQ(outcome.reason, "win_plus_one_nonpositive");
                    }
                    if ((win == INT_MAX - 1 || win == INT_MAX - 2 ||
                         win == INT_MAX - 5) &&
                        rounds == 5 && coins >= 400 && required == 10) {
                        DG_CHECK_EQ(outcome.reason, "exceeds_required_wins");
                    }
                    ++checked;
                }
            }
        }
    }
    DG_CHECK_EQ(checked, 15 * 6 * 3 * 4);
}

int main() {
    return run_gameplay_test_suite("p16 agent-20 search can_advance overflow");
}
