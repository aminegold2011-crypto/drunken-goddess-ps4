// p16 agent-12: recovered-Fam session adapter tests.
//
// Exercises the isolated adapter in gameplay/p16_agent12_fam_session.h against
// the recovered public runtime (dg::gameplay::fam) and the live default session
// call sites in main_game_session.cpp (SuggestChangeRules selection/activation,
// BustBartender victory coin multiplier).
#include <cmath>
#include <cstddef>
#include <memory>
#include <optional>
#include <string>
#include <vector>

#include "gameplay/fam_skill_runtime.h"
#include "gameplay/main_game_session.h"
#include "gameplay/p16_agent12_fam_session.h"
#include "gameplay_test_runner.h"
#include "session_test_helpers.h"
#include "test_harness.h"

namespace fam = dg::gameplay::fam;
namespace scoring = dg::gameplay::scoring;
using namespace dg::gameplay::session;
using namespace dg::test::session_helpers;
namespace fam_session = dg::gameplay::session::p16_agent12;

namespace {

int count_combos(const fam_session::CookedFamLevel& level) {
    return static_cast<int>(level.combos.size());
}

int count_random_pair_combos(const fam_session::CookedFamLevel& level) {
    int count = 0;
    for (const fam_session::CookedFamLevelCombo& combo : level.combos) {
        if (combo.random_pair) {
            ++count;
        }
    }
    return count;
}

}  // namespace

DG_TEST(p16_agent12_cooked_levels_integrity) {
    const std::vector<fam_session::CookedFamLevel>& levels =
        fam_session::cooked_fam_levels();
    DG_CHECK_EQ(levels.size(), static_cast<std::size_t>(5));
    int total_items = 0;
    int total_combos = 0;
    int total_random_pairs = 0;
    for (std::size_t i = 0; i < levels.size(); ++i) {
        DG_CHECK_EQ(levels[i].level_index, static_cast<int>(i + 1));
        total_items += static_cast<int>(levels[i].items.size());
        total_combos += static_cast<int>(levels[i].combos.size());
        total_random_pairs += count_random_pair_combos(levels[i]);
    }
    DG_CHECK_EQ(total_items, 51);
    DG_CHECK_EQ(total_combos, 30);
    DG_CHECK_EQ(total_random_pairs, 3);

    const fam_session::CookedFamLevel& l1 = levels[0];
    DG_CHECK_EQ(l1.name, std::string("DA_GameLevel_01"));
    DG_CHECK_EQ(l1.fam_skill_combo_base_chance, 0.0);
    DG_CHECK_EQ(l1.random_fam_skill_pair_cost_percent, 100);
    DG_CHECK_EQ(l1.items.size(), static_cast<std::size_t>(5));
    DG_CHECK_EQ(l1.items[0].item_id, 1);
    DG_CHECK_EQ(l1.items[0].weight, 2.0f);
    DG_CHECK_EQ(l1.items[0].weight_scaling, 0);
    DG_CHECK_EQ(l1.items[0].change_cost, 100);
    DG_CHECK_EQ(l1.items[1].item_id, 3);
    DG_CHECK_EQ(l1.items[1].weight, 0.5f);
    DG_CHECK_EQ(l1.items[2].item_id, 4);
    DG_CHECK_EQ(l1.items[2].weight, 2.0f);
    DG_CHECK_EQ(l1.items[3].item_id, 5);
    DG_CHECK_EQ(l1.items[4].item_id, 7);
    DG_CHECK_EQ(count_combos(l1), 0);

    const fam_session::CookedFamLevel& l2 = levels[1];
    DG_CHECK_EQ(l2.fam_skill_combo_base_chance, 0.4);
    DG_CHECK_EQ(l2.items.size(), static_cast<std::size_t>(7));
    DG_CHECK_EQ(count_combos(l2), 6);
    DG_CHECK_EQ(count_random_pair_combos(l2), 1);

    const fam_session::CookedFamLevel& l3 = levels[2];
    DG_CHECK_EQ(l3.fam_skill_combo_base_chance, 0.7);
    DG_CHECK_EQ(l3.items.size(), static_cast<std::size_t>(11));
    DG_CHECK_EQ(count_combos(l3), 9);
    DG_CHECK_EQ(count_random_pair_combos(l3), 1);

    const fam_session::CookedFamLevel& l4 = levels[3];
    DG_CHECK_EQ(l4.fam_skill_combo_base_chance, 1.0);
    DG_CHECK_EQ(l4.items.size(), static_cast<std::size_t>(14));
    DG_CHECK_EQ(count_combos(l4), 15);
    DG_CHECK_EQ(count_random_pair_combos(l4), 1);

    const fam_session::CookedFamLevel& l5 = levels[4];
    DG_CHECK_EQ(l5.fam_skill_combo_base_chance, 0.0);
    DG_CHECK_EQ(l5.items.size(), static_cast<std::size_t>(14));
    DG_CHECK_EQ(count_combos(l5), 0);

    DG_CHECK(fam_session::find_cooked_fam_level(1) == &levels[0]);
    DG_CHECK(fam_session::find_cooked_fam_level(5) == &levels[4]);
    DG_CHECK(fam_session::find_cooked_fam_level(0) == nullptr);
    DG_CHECK(fam_session::find_cooked_fam_level(6) == nullptr);
}

DG_TEST(p16_agent12_deck_joins_recovered_catalog) {
    const fam_session::FamSessionDeck deck =
        fam_session::build_fam_session_deck(1, false);
    DG_CHECK(deck.level_found);
    DG_CHECK_EQ(deck.level_index, 1);
    DG_CHECK_EQ(deck.combo_chance, 0.0);
    DG_CHECK_EQ(deck.random_pair_cost_percent, 100);
    DG_CHECK_EQ(deck.items.size(), static_cast<std::size_t>(5));
    DG_CHECK_EQ(deck.combos.size(), static_cast<std::size_t>(0));
    DG_CHECK(deck.difficulty.ignore_ids.empty());
    DG_CHECK(deck.difficulty.combo_weight_mult.empty());
    DG_CHECK(deck.difficulty.item_weight_mult.empty());
    DG_CHECK_EQ(deck.difficulty.combo_chance, 0.0);

    const fam::FamSelectorItem& item1 = deck.items[0];
    DG_CHECK_EQ(item1.id, 1);
    DG_CHECK(item1.enabled);
    DG_CHECK_EQ(item1.cutin_category, 2);  // EBCS_FamTrickCategory::Rule
    DG_CHECK_EQ(item1.weight, 2.0f);
    DG_CHECK_EQ(item1.change_cost, 100);
    DG_CHECK_EQ(item1.required_fam_alcohol_percent, 0);
    DG_CHECK_EQ(item1.required_unlocked_special_drink_count, 0);

    const fam::FamSelectorItem& item5 = deck.items[3];
    DG_CHECK_EQ(item5.id, 5);
    DG_CHECK(!item5.enabled);  // serialized bIsEnabled=false

    const fam::FamSelectorItem& item7 = deck.items[4];
    DG_CHECK_EQ(item7.id, 7);
    DG_CHECK(item7.enabled);
    DG_CHECK_EQ(item7.required_unlocked_special_drink_count, 2);
    DG_CHECK_EQ(item7.cutin_category, 3);  // EBCS_FamTrickCategory::Card

    const fam_session::FamSessionDeck l3 = fam_session::build_fam_session_deck(3, false);
    DG_CHECK(l3.level_found);
    DG_CHECK_EQ(l3.items.size(), static_cast<std::size_t>(11));
    DG_CHECK_EQ(l3.combos.size(), static_cast<std::size_t>(9));
    // Combo (13, 6) maps asset ids to deck indices.
    bool found_13_6 = false;
    for (const fam::FamSelectorCombo& combo : l3.combos) {
        if (!combo.b_random_pair && combo.item_index >= 0 && combo.partner_index >= 0 &&
            l3.items[static_cast<std::size_t>(combo.item_index)].id == 13 &&
            l3.items[static_cast<std::size_t>(combo.partner_index)].id == 6) {
            found_13_6 = true;
            DG_CHECK_EQ(combo.change_cost, 280);
        }
    }
    DG_CHECK(found_13_6);

    const fam_session::FamSessionDeck missing =
        fam_session::build_fam_session_deck(6, false);
    DG_CHECK(!missing.level_found);
    DG_CHECK(missing.items.empty());
    DG_CHECK(missing.combos.empty());

    fam_session::FamSessionSelectionInput missing_input;
    missing_input.game_level_index = 0;
    const fam_session::FamSessionSelectionResult sel_missing =
        fam_session::select_fam_session_skill(missing_input);
    DG_CHECK(!sel_missing.ok);
    DG_CHECK_EQ(sel_missing.error, std::string("no_level"));
    DG_CHECK_EQ(sel_missing.rule_id, 0);
}

DG_TEST(p16_agent12_unlocked_drinks_bridge) {
    const std::vector<fam::FamUnlockedDrink> drinks =
        fam_session::build_fam_unlocked_drinks({50, 60, 10, 120, 999});
    DG_CHECK_EQ(drinks.size(), static_cast<std::size_t>(5));
    DG_CHECK_EQ(drinks[0].drink_id, 50);
    DG_CHECK(drinks[0].enabled);
    DG_CHECK(drinks[0].is_special);
    DG_CHECK(!drinks[0].draw_only_by_transform);
    DG_CHECK(drinks[1].is_special);
    DG_CHECK_EQ(drinks[2].drink_id, 10);
    DG_CHECK(!drinks[2].is_special);
    DG_CHECK_EQ(drinks[2].drink_id, 10);
    DG_CHECK_EQ(drinks[3].drink_id, 120);
    DG_CHECK(drinks[3].is_special);
    DG_CHECK(drinks[3].draw_only_by_transform);
    DG_CHECK_EQ(drinks[4].drink_id, 999);
    DG_CHECK(!drinks[4].is_special);  // unknown asset: not special
}

DG_TEST(p16_agent12_selector_level1_deterministic) {
    fam_session::FamSessionSelectionInput input;
    input.game_level_index = 1;
    input.fam_intoxication = 0;
    input.fam_alcohol_max = 14;

    // L1 eligible singles without unlocks: 1 (w 2.0), 3 (w 0.5), 4 (w 2.0),
    // total 4.5; item 5 disabled, item 7 needs 2 special drinks.
    input.rand15_single = 0;
    fam_session::FamSessionSelectionResult r =
        fam_session::select_fam_session_skill(input);
    DG_CHECK(r.ok);
    DG_CHECK_EQ(r.rule_id, 1);
    DG_CHECK(!r.is_combo);
    DG_CHECK_EQ(r.partner_id, 0);
    DG_CHECK_EQ(r.combo_cost, -1);
    DG_CHECK(r.level_found);

    input.rand15_single = 18000;
    r = fam_session::select_fam_session_skill(input);
    DG_CHECK(r.ok);
    DG_CHECK_EQ(r.rule_id, 3);

    input.rand15_single = 20000;
    r = fam_session::select_fam_session_skill(input);
    DG_CHECK(r.ok);
    DG_CHECK_EQ(r.rule_id, 4);

    input.rand15_single = 32767;
    r = fam_session::select_fam_session_skill(input);
    DG_CHECK(r.ok);
    DG_CHECK_EQ(r.rule_id, 4);

    // Disabled rule 5 is never returned, even at high alcohol / unlocks.
    input.fam_intoxication = 14;
    input.unlocked_drink_ids = {50, 60};
    input.rand15_single = 32767;
    r = fam_session::select_fam_session_skill(input);
    DG_CHECK(r.ok);
    DG_CHECK(r.rule_id != 5);

    // Two unlocked special drinks make item 7 eligible: weights
    // 1(2.0), 3(0.5), 4(2.0), 7(1.0), total 5.5.
    input.fam_intoxication = 0;
    input.unlocked_drink_ids = {50, 60};
    input.rand15_single = 26000;  // roll 4.364 -> item 4
    r = fam_session::select_fam_session_skill(input);
    DG_CHECK(r.ok);
    DG_CHECK_EQ(r.rule_id, 4);
    input.rand15_single = 30000;  // roll 5.035 -> item 7
    r = fam_session::select_fam_session_skill(input);
    DG_CHECK(r.ok);
    DG_CHECK_EQ(r.rule_id, 7);

    // Unknown unlocked ids are not special, so 7 stays ineligible.
    input.unlocked_drink_ids = {998, 999};
    input.rand15_single = 26000;
    r = fam_session::select_fam_session_skill(input);
    DG_CHECK(r.ok);
    DG_CHECK_EQ(r.rule_id, 4);
}

DG_TEST(p16_agent12_selector_combos_and_random_pair) {
    fam_session::FamSessionSelectionInput input;
    input.game_level_index = 2;
    input.fam_intoxication = 14;
    input.fam_alcohol_max = 14;

    // No combo when the level alcohol ratio is zero (chance 0.4 * 0 = 0).
    input.fam_intoxication = 0;
    input.rand15_combo = 0;
    input.rand15_single = 0;
    fam_session::FamSessionSelectionResult r =
        fam_session::select_fam_session_skill(input);
    DG_CHECK(r.ok);
    DG_CHECK_EQ(r.rule_id, 1);
    DG_CHECK(!r.is_combo);

    // Combo gate: chance 0.4 * 1.0 = 0.4; rand15_combo 13000 -> 0.3967 < 0.4.
    // Combo entries (empty unlocks): (8,9), (1,19), (8,1), (3,19), random pair
    // (5 entries, all weight 1). Roll = 13000/32768*5 = 1.983 -> (1,19).
    input.fam_intoxication = 14;
    input.rand15_combo = 13000;
    input.rand15_single = 0;
    r = fam_session::select_fam_session_skill(input);
    DG_CHECK(r.ok);
    DG_CHECK_EQ(r.rule_id, 1);
    DG_CHECK_EQ(r.partner_id, 19);
    DG_CHECK(r.is_combo);
    DG_CHECK_EQ(r.combo_cost, 210);

    // Gate fails at 0.41 (13400/32768 = 0.4089 > 0.4) -> single pick.
    input.rand15_combo = 13400;
    input.rand15_single = 0;
    r = fam_session::select_fam_session_skill(input);
    DG_CHECK(r.ok);
    DG_CHECK(!r.is_combo);
    DG_CHECK_EQ(r.rule_id, 1);

    // Forced combo attempt picks (8,9) with rand15_combo = 0 and cost 210.
    input.force_combo_attempt = true;
    input.rand15_combo = 0;
    input.rand15_single = 0;
    r = fam_session::select_fam_session_skill(input);
    DG_CHECK(r.ok);
    DG_CHECK_EQ(r.rule_id, 8);
    DG_CHECK_EQ(r.partner_id, 9);
    DG_CHECK(r.is_combo);
    DG_CHECK_EQ(r.combo_cost, 210);

    // Forced random pair: rand15_combo 32767 picks the 5th entry (random pair).
    // L2 singles weights (item 7 ineligible): 1(1.0), 3(0.5), 8(1.5), 19(1.5),
    // 9(1.5), total 6.0. rand15_single = 5461 -> 0.99994 -> item 1;
    // 5462 -> 1.00012 -> item 3. Random pair returns (1, 3) with cost -1.
    input.rand15_combo = 32767;
    input.rand15_single = 5461;
    r = fam_session::select_fam_session_skill(input);
    DG_CHECK(r.ok);
    DG_CHECK_EQ(r.rule_id, 1);
    DG_CHECK_EQ(r.partner_id, 3);
    DG_CHECK(r.is_combo);
    DG_CHECK_EQ(r.combo_cost, -1);

    // Two unlocked special drinks add (8, 7) as combo index 2: entries
    // (8,9), (1,19), (8,7), (8,1), (3,19), random pair; rand15_combo 16384 ->
    // 3.0 -> third entry (8,7) cost 210.
    input.unlocked_drink_ids = {50, 60};
    input.rand15_combo = 16384;
    input.rand15_single = 0;
    r = fam_session::select_fam_session_skill(input);
    DG_CHECK(r.ok);
    DG_CHECK_EQ(r.rule_id, 8);
    DG_CHECK_EQ(r.partner_id, 7);
    DG_CHECK(r.is_combo);
    DG_CHECK_EQ(r.combo_cost, 210);

    // L1 has no combos, so forced combo falls back to singles.
    input = fam_session::FamSessionSelectionInput{};
    input.game_level_index = 1;
    input.force_combo_attempt = true;
    input.rand15_combo = 0;
    input.rand15_single = 20000;
    r = fam_session::select_fam_session_skill(input);
    DG_CHECK(r.ok);
    DG_CHECK_EQ(r.rule_id, 4);
    DG_CHECK(!r.is_combo);
}

DG_TEST(p16_agent12_hard_modifiers_and_rule0006) {
    // GetDifficulty forces Hard on the final level; GetActiveDifficultyModifiers
    // applies HardModifiers when game level == count (5) or difficulty == Hard.
    DG_CHECK(!fam_session::fam_hard_modifiers_active(1, false));
    DG_CHECK(!fam_session::fam_hard_modifiers_active(4, false));
    DG_CHECK(fam_session::fam_hard_modifiers_active(5, false));
    DG_CHECK(fam_session::fam_hard_modifiers_active(1, true));
    DG_CHECK(fam_session::fam_hard_modifiers_active(5, true));

    const fam_session::FamSessionDeck normal =
        fam_session::build_fam_session_deck(3, false);
    DG_CHECK(normal.difficulty.ignore_ids.empty());
    DG_CHECK(normal.difficulty.combo_weight_mult.empty());
    const fam_session::FamSessionDeck hard =
        fam_session::build_fam_session_deck(3, true);
    DG_CHECK_EQ(hard.difficulty.ignore_ids.size(), static_cast<std::size_t>(1));
    DG_CHECK_EQ(hard.difficulty.ignore_ids[0], 6);
    DG_CHECK_EQ(hard.difficulty.combo_weight_mult.size(), static_cast<std::size_t>(1));
    DG_CHECK_EQ(hard.difficulty.combo_weight_mult.at(6), 2.0f);

    // Rule 6 needs drink 120 unlocked AND fam_intoxication >= 50% of max.
    // With drink 120 unlocked and fam_intoxication=0, only the hard ignore list
    // (FamSkillsIgnoringFamAlcoholCondition = [6]) makes rule 6 eligible.
    // L3 weights at alcohol 0 with 120 unlocked (7 ineligible, 5 disabled):
    // 2(1.0),8(1.0),9(1.0),11(1.5),12(1.5),19(1.5),13(1.5),14(1.0),[6(2.0)],
    // 7 skipped. Non-hard total 10.0; hard total 12.0.
    // rand15_single=28000: non-hard roll 8.545 -> item 13; hard roll 10.254
    // -> item 6.
    fam_session::FamSessionSelectionInput input;
    input.game_level_index = 3;
    input.fam_intoxication = 0;
    input.fam_alcohol_max = 14;
    input.unlocked_drink_ids = {120};
    input.rand15_combo = 0;
    input.rand15_single = 28000;

    input.difficulty_hard = false;
    fam_session::FamSessionSelectionResult r =
        fam_session::select_fam_session_skill(input);
    DG_CHECK(r.ok);
    DG_CHECK_EQ(r.rule_id, 13);
    DG_CHECK(!r.is_combo);

    input.difficulty_hard = true;
    r = fam_session::select_fam_session_skill(input);
    DG_CHECK(r.ok);
    DG_CHECK_EQ(r.rule_id, 6);
    DG_CHECK(!r.is_combo);

    // Without drink 120 even hard mode cannot select rule 6.
    input.unlocked_drink_ids.clear();
    r = fam_session::select_fam_session_skill(input);
    DG_CHECK(r.ok);
    DG_CHECK_EQ(r.rule_id, 13);

    // Hard combo weight multiplier: L3 combo (13, 6) weight 1.0, scaling None;
    // combo_weight_mult[6] = 2.0 doubles its weight only in hard mode. With
    // drink 120 unlocked and fam_intoxication=14 (50% satisfied), item 6 is
    // eligible normally. Forced combo picks among 9 entries:
    //   (2,12)1, (19,11)1, (14,19)2, (14,12)2, (14,9)2, (13,11)1,
    //   (13,6)1(normal)/2(hard), (13,2)1, random pair 1.
    // Normal total 12 -> rand15_combo 27500 roll 10.071 -> entry (13,2);
    // Hard total 13   -> roll 10.910 -> entry (13,6).
    input.fam_intoxication = 14;
    input.unlocked_drink_ids = {120};
    input.force_combo_attempt = true;
    input.rand15_combo = 27500;
    input.rand15_single = 0;

    input.difficulty_hard = false;
    r = fam_session::select_fam_session_skill(input);
    DG_CHECK(r.ok);
    DG_CHECK_EQ(r.rule_id, 13);
    DG_CHECK_EQ(r.partner_id, 2);
    DG_CHECK(r.is_combo);
    DG_CHECK_EQ(r.combo_cost, 210);

    input.difficulty_hard = true;
    r = fam_session::select_fam_session_skill(input);
    DG_CHECK(r.ok);
    DG_CHECK_EQ(r.rule_id, 13);
    DG_CHECK_EQ(r.partner_id, 6);
    DG_CHECK(r.is_combo);
    DG_CHECK_EQ(r.combo_cost, 280);

    // Final level (5) forces hard modifiers even with difficulty_hard=false:
    // L5 with drink 120 unlocked and fam_intoxication=0 selects rule 6 at
    // rand15_single=29000 (hard total 14.0, roll 12.390 -> item 6 at cum
    // 10.5..12.5; without the hard ignore list total 12.0, roll 10.620 ->
    // item 17 at cum 10.5..12).
    input = fam_session::FamSessionSelectionInput{};
    input.game_level_index = 5;
    input.difficulty_hard = false;
    input.fam_intoxication = 0;
    input.fam_alcohol_max = 14;
    input.unlocked_drink_ids = {120};
    input.rand15_single = 29000;
    r = fam_session::select_fam_session_skill(input);
    DG_CHECK(r.ok);
    DG_CHECK_EQ(r.rule_id, 6);
}

DG_TEST(p16_agent12_activation_rule0006_and_catalog) {
    // Rule 0006 halves Fam intoxication (localized rule text); default /2.
    fam_session::FamSessionActivationResult a =
        fam_session::apply_fam_session_rule_activation(6, 11);
    DG_CHECK(a.valid);
    DG_CHECK_EQ(a.rule_id, 6);
    DG_CHECK_EQ(a.fam_intoxication_before, 11);
    DG_CHECK_EQ(a.fam_intoxication_after, 5);
    DG_CHECK(a.halved_fam_intoxication);
    DG_CHECK(a.error.empty());

    // divide_round hook overrides the reference truncation.
    a = fam_session::apply_fam_session_rule_activation(
        6, 11, [](int numerator, int denominator) {
            return (numerator + denominator - 1) / denominator;
        });
    DG_CHECK(a.valid);
    DG_CHECK_EQ(a.fam_intoxication_after, 6);
    DG_CHECK(a.halved_fam_intoxication);

    // Even value is identical under both.
    a = fam_session::apply_fam_session_rule_activation(6, 10);
    DG_CHECK_EQ(a.fam_intoxication_after, 5);

    // Other enabled rules are valid and do not alter Fam intoxication.
    for (int rule_id : {1, 2, 3, 4, 7, 8, 9, 11, 12, 13, 14, 15, 17, 18, 19}) {
        a = fam_session::apply_fam_session_rule_activation(rule_id, 11);
        DG_CHECK(a.valid);
        DG_CHECK_EQ(a.rule_id, rule_id);
        DG_CHECK_EQ(a.fam_intoxication_after, 11);
        DG_CHECK(!a.halved_fam_intoxication);
        DG_CHECK(a.error.empty());
    }

    // Disabled items 5, 10, 16 and unknown ids are rejected.
    for (int rule_id : {5, 10, 16}) {
        a = fam_session::apply_fam_session_rule_activation(rule_id, 11);
        DG_CHECK(!a.valid);
        DG_CHECK_EQ(a.fam_intoxication_after, 11);
        DG_CHECK_EQ(a.error, std::string("disabled_rule"));
    }
    for (int rule_id : {0, -1, 20, 999}) {
        a = fam_session::apply_fam_session_rule_activation(rule_id, 11);
        DG_CHECK(!a.valid);
        DG_CHECK_EQ(a.fam_intoxication_after, 11);
        DG_CHECK_EQ(a.error, std::string("unknown_rule"));
    }
}

DG_TEST(p16_agent12_coin_multiplier_recovered_effects) {
    // Only items 1 and 2 carry MultiplyCostCoin (magnitudes 2.0 / 3.0).
    DG_CHECK_EQ(fam_session::fam_session_rule_coin_multiplier(1), 2);
    DG_CHECK_EQ(fam_session::fam_session_rule_coin_multiplier(2), 3);
    for (int rule_id : {0, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16,
                        17, 18, 19, 20, 999}) {
        DG_CHECK_EQ(fam_session::fam_session_rule_coin_multiplier(rule_id), 1);
    }
    // Exhaustive against the recovered catalog: exactly 1 -> 2, 2 -> 3.
    for (const fam::RecoveredFamSkillItem& item : fam::recovered_fam_skill_items()) {
        const int expected =
            !item.enabled ? 1 : (item.skill_item_id == 1 ? 2
                                 : (item.skill_item_id == 2 ? 3 : 1));
        DG_CHECK_EQ(fam_session::fam_session_rule_coin_multiplier(item.skill_item_id),
                    expected);
    }
}

DG_TEST(p16_agent12_session_suggest_change_rules_uses_recovered_path) {
    Rig rig;
    rig.ctx().fam_rule_gauge = 2;
    rig.ctx().fam_rule_gauge_trigger_due = true;
    rig.ctx().forced_next_turn = true;
    rig.ctx().current_turn = 4;
    rig.ctx().fam_intoxication = 10;
    rig.ctx().game_level_index = 1;
    rig.ctx().unlocked_drinks.clear();
    rig.enter(StateIndex::SuggestChangeRules);
    const SessionContext& ctx = rig.ctx();

    DG_CHECK_EQ(top_name(rig), std::string("PlayDrinkToBoard"));
    const int rule = ctx.active_fam_rule_id;
    // L1 recovered deck with empty unlocks can only select 1, 3 or 4.
    DG_CHECK(rule == 1 || rule == 3 || rule == 4);
    DG_CHECK(rule != 15);
    DG_CHECK_EQ(ctx.current_fam_skill, rule);
    DG_CHECK_EQ(ctx.pending_next_fam_skill, 0);
    DG_CHECK_EQ(ctx.current_turn, 5);
    DG_CHECK_EQ(ctx.fam_rule_gauge, 0);
    DG_CHECK(!ctx.fam_rule_gauge_trigger_due);
    DG_CHECK(!ctx.forced_next_turn);
    DG_CHECK_EQ(ctx.fam_intoxication, 10);  // none of 1/3/4 halves
    DG_CHECK(trace_has(ctx, "select_random_fam_skill", "SuggestChangeRules",
                       "rule=" + std::to_string(rule)));
    DG_CHECK(trace_has(ctx, "fam_rule_activated", "SuggestChangeRules",
                       "rule=" + std::to_string(rule) + " fam_intoxication=10"));
    DG_CHECK(trace_has(ctx, "transition", "SuggestChangeRules",
                       "to=PlayDrinkToBoard T13"));
    DG_CHECK(rig.scripts->has_call("CS_Battle_FamRule_CutIn"));
    DG_CHECK(rig.scripts->has_call("CS_Battle_FamRule_Suggest"));
}

DG_TEST(p16_agent12_session_suggest_change_rules_reject_and_no_rule) {
    // Policy rejection keeps the recovered selected rule id in the trace.
    {
        SessionDependencies deps;
        deps.policies.accept_fam_rule_suggestion = [](const SessionContext&, int) {
            return false;
        };
        Rig rig(std::move(deps));
        rig.ctx().fam_rule_gauge = 1;
        rig.ctx().current_turn = 0;
        rig.ctx().fam_intoxication = 10;
        rig.enter(StateIndex::SuggestChangeRules);
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(ctx.active_fam_rule_id, 0);
        DG_CHECK_EQ(ctx.current_fam_skill, 0);
        DG_CHECK_EQ(ctx.fam_intoxication, 10);
        DG_CHECK(trace_has(ctx, "select_random_fam_skill", "SuggestChangeRules",
                           "rule="));
        DG_CHECK(trace_has(ctx, "fam_rule_rejected", "SuggestChangeRules", "rule="));
        DG_CHECK(!trace_has(ctx, "fam_rule_activated"));
    }
    // Level with no cooked deck -> recovered adapter reports "no_level" and
    // the session records none (no_level) with no activation.
    {
        Rig rig;
        rig.ctx().game_level_index = 99;
        rig.ctx().fam_rule_gauge = 2;
        rig.ctx().fam_rule_gauge_trigger_due = true;
        rig.ctx().current_turn = 2;
        rig.enter(StateIndex::SuggestChangeRules);
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("PlayDrinkToBoard"));
        DG_CHECK_EQ(ctx.active_fam_rule_id, 0);
        DG_CHECK_EQ(ctx.current_fam_skill, 0);
        DG_CHECK_EQ(ctx.pending_next_fam_skill, 0);
        DG_CHECK(trace_has(ctx, "select_random_fam_skill", "SuggestChangeRules",
                           "none (no_level)"));
        DG_CHECK(trace_has(ctx, "fam_rule_rejected", "SuggestChangeRules", "no_rule"));
        DG_CHECK(!trace_has(ctx, "fam_rule_activated"));
    }
}

DG_TEST(p16_agent12_session_victory_coin_uses_recovered_coin_multiplier) {
    // Rule 1 (MultiplyCostCoin 2.0) doubles the hooked 100 base reward.
    {
        SessionDependencies deps;
        deps.scoring_hooks.victory_coin_reward =
            [](const scoring::VictoryCoinInput&) -> std::optional<int> { return 100; };
        Rig rig(std::move(deps));
        rig.progress->set_coin(5);
        rig.ctx().active_fam_rule_id = 1;
        rig.ctx().player_intoxication = 0;
        rig.ctx().fam_intoxication = 8;
        rig.ctx().player_drink_id = 10;
        rig.ctx().fam_drink_id = 40;
        rig.enter(StateIndex::Cheer);
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("ChoiseSkillItem"));
        DG_CHECK(trace_has(ctx, "victory_coin", "BustBartender",
                           "base=100 coins=200 resolved=true"));
        DG_CHECK(trace_has(ctx, "add_coin", "BustBartender",
                           "amount=200 coin=5->205"));
        DG_CHECK_EQ(rig.progress->coin(), 205);
        DG_CHECK_EQ(ctx.last_coin_delta, 200);
    }
    // Rule 2 (MultiplyCostCoin 3.0) triples it.
    {
        SessionDependencies deps;
        deps.scoring_hooks.victory_coin_reward =
            [](const scoring::VictoryCoinInput&) -> std::optional<int> { return 100; };
        Rig rig(std::move(deps));
        rig.progress->set_coin(0);
        rig.ctx().active_fam_rule_id = 2;
        rig.ctx().fam_drink_id = 40;
        rig.ctx().fam_intoxication = 8;
        rig.enter(StateIndex::Cheer);
        const SessionContext& ctx = rig.ctx();
        DG_CHECK(trace_has(ctx, "victory_coin", "BustBartender",
                           "base=100 coins=300 resolved=true"));
        DG_CHECK_EQ(ctx.last_coin_delta, 300);
    }
    // No active rule / disabled rule / unknown id -> x1 (100).
    for (int rule_id : {0, 5, 10, 15, 999}) {
        SessionDependencies deps;
        deps.scoring_hooks.victory_coin_reward =
            [](const scoring::VictoryCoinInput&) -> std::optional<int> { return 100; };
        Rig rig(std::move(deps));
        rig.ctx().active_fam_rule_id = rule_id;
        rig.ctx().fam_drink_id = 40;
        rig.ctx().fam_intoxication = 8;
        rig.enter(StateIndex::Cheer);
        const SessionContext& ctx = rig.ctx();
        DG_CHECK(trace_has(ctx, "victory_coin", "BustBartender",
                           "base=100 coins=100 resolved=true"));
        DG_CHECK_EQ(ctx.last_coin_delta, 100);
    }
}

DG_TEST(p16_agent12_full_round_scenario_activation_is_level1_recovered) {
    const ScenarioResult result = run_full_round_scenario();
    int activated_rule = 0;
    bool found = false;
    for (const SessionTraceEntry& entry : result.trace) {
        if (entry.action == "fam_rule_activated") {
            found = true;
            const std::size_t pos = entry.detail.find("rule=");
            if (pos != std::string::npos) {
                activated_rule = std::stoi(entry.detail.substr(pos + 5));
            }
        }
    }
    DG_CHECK(found);
    DG_CHECK(activated_rule == 1 || activated_rule == 3 || activated_rule == 4);
    DG_CHECK(activated_rule != 15);
    DG_CHECK(result.trace_hash != "5e94c23f6c5e4bbf");
}

int main() { return run_gameplay_test_suite("dg_p16_agent12_fam_session"); }
