// Unit tests for the pure deterministic gameplay rules (r03).
// Every expectation below is grounded in the derived fixture, which copies
// fields from analysis/gameplay/extracted without modifying values.
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <string>
#include <string_view>
#include <vector>

#include "gameplay/data/loader.h"
#include "gameplay/rules/rules.h"
#include "gameplay_test_runner.h"
#include "test_harness.h"

#ifndef DG_R03_FIXTURE_PATH
#define DG_R03_FIXTURE_PATH "tests/fixtures/gameplay/r03_gameplay_bundle.json"
#endif

using namespace dg::gameplay::data;
using namespace dg::gameplay::rules;

namespace {

GameplayBundle load_fixture_bundle() {
    GameplayBundle bundle;
    LoadReport report;
    if (!load_gameplay_bundle_from_file(DG_R03_FIXTURE_PATH, bundle,
                                        &report)) {
        dg::test::report_failure(__FILE__, __LINE__,
                                 "fixture failed to load:\n" + report.format());
    }
    return bundle;
}

const std::string kiSilver =
    "/Game/Bacchus/Gameplay/MainGame/KeyItem/DA_KeyItem_Silver";
const std::string kiGold =
    "/Game/Bacchus/Gameplay/MainGame/KeyItem/DA_KeyItem_Gold";
const std::string kiFragment =
    "/Game/Bacchus/Gameplay/MainGame/KeyItem/DA_KeyItem_GoddessFragment";
const std::string drink120 =
    "/Game/Bacchus/Gameplay/MainGame/Drink/DA_Drink_0120";
const std::string fam6Asset =
    "/Game/Bacchus/Gameplay/MainGame/SkillItem/FamSkill/DA_FamSkillItem_0006";

bool basename_is(const std::string& asset, const std::string& expected) {
    return asset_basename(asset) == expected;
}

} // namespace

DG_TEST(rules_drink_helpers) {
    const GameplayBundle bundle = load_fixture_bundle();
    const DrinkData* d10 = bundle.find_drink_by_id(10);
    const DrinkData* d30 = bundle.find_drink_by_id(30);
    const DrinkData* d80 = bundle.find_drink_by_id(80);
    const DrinkData* d120 = bundle.find_drink_by_id(120);
    const KeyItemData* fragment =
        bundle.find_key_item_by_id("KEY_GODDESS_FRAGMENT");
    const KeyItemData* silver = bundle.find_key_item_by_id("KEY_SILVER");
    DG_CHECK(d10 && d30 && d80 && d120 && fragment && silver);
    if (!(d10 && d30 && d80 && d120 && fragment && silver)) {
        return;
    }

    // bDrawOnlyByTransform: true on 0030/0040/0120.
    DG_CHECK(drink_is_deck_eligible(*d10));
    DG_CHECK(!drink_is_deck_eligible(*d30));
    DG_CHECK(!drink_is_deck_eligible(*d120));

    // TP is optional on 0080 and present (1) on 0010.
    DG_CHECK(drink_tp(*d10).has_value() && *drink_tp(*d10) == 1);
    DG_CHECK(!drink_tp(*d80).has_value());

    // Stored alcohol is returned verbatim, including negative Water (-3).
    DG_CHECK_EQ(drink_alcohol_static(*d10), 1);
    DG_CHECK_EQ(drink_alcohol_static(*d30), -3);
    // Astaquila stores 1; bAlcoholFollowsBartender makes this static value
    // non-final (documented unresolved formula).
    DG_CHECK(d120->alcohol_follows_bartender);
    DG_CHECK_EQ(drink_alcohol_static(*d120), 1);

    // GoddessFragment unlocks Astaquila; Silver does not unlock anything.
    DG_CHECK(key_item_unlocks_drink(*fragment, *d120));
    DG_CHECK(!key_item_unlocks_drink(*fragment, *d10));
    DG_CHECK(!key_item_unlocks_drink(*silver, *d120));
}

DG_TEST(rules_drink_transform_rules) {
    const GameplayBundle bundle = load_fixture_bundle();
    const MainGameRuleData& rule = bundle.main_game_rule;
    const DrinkData* d10 = bundle.find_drink_by_id(10);
    const DrinkData* d20 = bundle.find_drink_by_id(20);
    DG_CHECK(d10 && d20);
    if (!(d10 && d20)) {
        return;
    }
    DG_CHECK_EQ(static_cast<int>(rule.drink_transform_rules.size()), 2);
    if (rule.drink_transform_rules.size() != 2) {
        return;
    }
    const DrinkTransformRule& first = rule.drink_transform_rules[0];
    const DrinkTransformRule& second = rule.drink_transform_rules[1];
    DG_CHECK(drink_transform_source_matches(first, *d10));
    DG_CHECK(!drink_transform_source_matches(first, *d20));
    DG_CHECK_EQ(first.rate, 30);
    DG_CHECK_EQ(second.rate, 100);
    DG_CHECK(basename_is(first.target_drink, "DA_Drink_0030"));
    DG_CHECK(basename_is(second.target_drink, "DA_Drink_0040"));
    DG_CHECK(first.require_target_unlocked);
    DG_CHECK(second.require_target_unlocked);

    // Target-unlock gate.
    DG_CHECK(!drink_transform_target_allowed(first, false));
    DG_CHECK(drink_transform_target_allowed(first, true));
    DrinkTransformRule ungated = first;
    ungated.require_target_unlocked = false;
    DG_CHECK(drink_transform_target_allowed(ungated, false));

    // 0..99 percentage rolls: strictly below Rate fires.
    DG_CHECK(drink_transform_triggered(first, 0));
    DG_CHECK(drink_transform_triggered(first, 29));
    DG_CHECK(!drink_transform_triggered(first, 30));
    DG_CHECK(drink_transform_triggered(second, 99));
    DG_CHECK(!drink_transform_triggered(second, 100));
    DG_CHECK(!drink_transform_triggered(first, -1));
    DG_CHECK(!drink_transform_triggered(second, 100));

    // Declared-order resolution for the observed 0010 -> 0030 (30) /
    // 0010 -> 0040 (100) rules.
    const auto t0 = resolve_drink_transform_target(rule, *d10, true, 0);
    DG_CHECK(t0.has_value() && basename_is(*t0, "DA_Drink_0030"));
    const auto t29 = resolve_drink_transform_target(rule, *d10, true, 29);
    DG_CHECK(t29.has_value() && basename_is(*t29, "DA_Drink_0030"));
    const auto t30 = resolve_drink_transform_target(rule, *d10, true, 30);
    DG_CHECK(t30.has_value() && basename_is(*t30, "DA_Drink_0040"));
    const auto t99 = resolve_drink_transform_target(rule, *d10, true, 99);
    DG_CHECK(t99.has_value() && basename_is(*t99, "DA_Drink_0040"));
    DG_CHECK(!resolve_drink_transform_target(rule, *d10, true, 100).has_value());
    // Both rules require the target to be unlocked: locked gates everything.
    DG_CHECK(!resolve_drink_transform_target(rule, *d10, false, 0).has_value());
    DG_CHECK(!resolve_drink_transform_target(rule, *d10, false, 50).has_value());
    // Non-source drink never transforms.
    DG_CHECK(!resolve_drink_transform_target(rule, *d20, true, 0).has_value());
    DG_CHECK(!resolve_drink_transform_target(rule, *d20, true, 99).has_value());
}

DG_TEST(rules_deck_templates_and_patterns) {
    const GameplayBundle bundle = load_fixture_bundle();
    const MainGameRuleData& rule = bundle.main_game_rule;
    DG_CHECK_EQ(static_cast<int>(bundle.deck_templates.size()), 4);
    for (const DeckTemplateData& deck : bundle.deck_templates) {
        DG_CHECK_EQ(deck_template_card_count(deck), 6);
    }
    const DeckTemplateData* d03 =
        bundle.find_deck_template_by_asset("DA_DeckTemplate03");
    DG_CHECK(d03 != nullptr);
    if (d03) {
        DG_CHECK(!d03->rate.has_value());
        DG_CHECK(!d03->weak_drink_count.has_value());
        DG_CHECK(d03->strong_drink_count.has_value() &&
                 *d03->strong_drink_count == 6);
    }

    DG_CHECK_EQ(deck_pattern_total_weight(rule), 100);
    DG_CHECK_EQ(deck_pattern_weight_for_counts(rule, 1, 2), 45);
    DG_CHECK_EQ(deck_pattern_weight_for_counts(rule, 2, 1), 45);
    DG_CHECK_EQ(deck_pattern_weight_for_counts(rule, 0, 3), 5);
    DG_CHECK_EQ(deck_pattern_weight_for_counts(rule, 3, 0), 5);
    DG_CHECK_EQ(deck_pattern_weight_for_counts(rule, 9, 9), 0);

    const auto p0 = choose_deck_pattern(rule, 0.0);
    DG_CHECK(p0.has_value() && p0->first == 1 && p0->second == 2);
    const auto p44 = choose_deck_pattern(rule, 44.999);
    DG_CHECK(p44.has_value() && p44->first == 1 && p44->second == 2);
    const auto p45 = choose_deck_pattern(rule, 45.0);
    DG_CHECK(p45.has_value() && p45->first == 2 && p45->second == 1);
    const auto p89 = choose_deck_pattern(rule, 89.999);
    DG_CHECK(p89.has_value() && p89->first == 2 && p89->second == 1);
    const auto p90 = choose_deck_pattern(rule, 90.0);
    DG_CHECK(p90.has_value() && p90->first == 0 && p90->second == 3);
    const auto p95 = choose_deck_pattern(rule, 95.0);
    DG_CHECK(p95.has_value() && p95->first == 3 && p95->second == 0);
    const auto p99 = choose_deck_pattern(rule, 99.999);
    DG_CHECK(p99.has_value() && p99->first == 3 && p99->second == 0);
    DG_CHECK(!choose_deck_pattern(rule, 100.0).has_value());
    DG_CHECK(!choose_deck_pattern(rule, -0.01).has_value());
    MainGameRuleData empty;
    DG_CHECK(!choose_deck_pattern(empty, 0.0).has_value());
}

DG_TEST(rules_skill_selectability_and_rank_alcohol) {
    const GameplayBundle bundle = load_fixture_bundle();
    const SkillItemData* v2_1 =
        bundle.find_skill_by_asset("DA_SkillItemV2_0001");
    const SkillItemData* v2_9 =
        bundle.find_skill_by_asset("DA_SkillItemV2_0009");
    const SkillItemData* buff =
        bundle.find_skill_by_asset("DA_SkillItemV2_0101");
    const SkillItemData* legacy =
        bundle.find_skill_by_asset("DA_SkillItem_0006");
    DG_CHECK(v2_1 && v2_9 && buff && legacy);
    if (!(v2_1 && v2_9 && buff && legacy)) {
        return;
    }

    DG_CHECK(skill_card_is_selectable(*v2_1));
    DG_CHECK(!skill_card_is_selectable(*buff));   // bCanSelect: false
    DG_CHECK(!skill_card_is_selectable(*legacy)); // bIsEnabled: false

    // Absolute thresholds.
    const auto r0 = skill_rank_required_alcohol(*v2_1, 0, 14);
    DG_CHECK(r0.has_value() && *r0 == 1);
    const auto r3 = skill_rank_required_alcohol(*v2_1, 3, 14);
    DG_CHECK(r3.has_value() && *r3 == 37);
    DG_CHECK(!skill_rank_required_alcohol(*v2_1, 4, 14).has_value());
    DG_CHECK(!skill_rank_required_alcohol(*v2_1, -1, 14).has_value());
    // Absolute thresholds ignore player_alcohol_max.
    const auto r_large = skill_rank_required_alcohol(*v2_1, 1, 999);
    DG_CHECK(r_large.has_value() && *r_large == 13);

    // OffsetFromAlcoholMax thresholds on V2_0009: [-4,-3,-2,-1].
    const auto o0 = skill_rank_required_alcohol(*v2_9, 0, 14);
    DG_CHECK(o0.has_value() && *o0 == 10);
    const auto o1 = skill_rank_required_alcohol(*v2_9, 1, 14);
    DG_CHECK(o1.has_value() && *o1 == 11);
    const auto o2 = skill_rank_required_alcohol(*v2_9, 2, 14);
    DG_CHECK(o2.has_value() && *o2 == 12);
    const auto o3 = skill_rank_required_alcohol(*v2_9, 3, 14);
    DG_CHECK(o3.has_value() && *o3 == 13);
    const auto o3_max34 = skill_rank_required_alcohol(*v2_9, 3, 34);
    DG_CHECK(o3_max34.has_value() && *o3_max34 == 33);
    DG_CHECK(!skill_rank_required_alcohol(*v2_9, 4, 14).has_value());

    // No threshold table -> no invented requirement.
    DG_CHECK(!skill_rank_required_alcohol(*buff, 0, 14).has_value());

    DG_CHECK(skill_rank_unlocked_by_alcohol(*v2_1, 0, 1, 14));
    DG_CHECK(!skill_rank_unlocked_by_alcohol(*v2_1, 0, 0, 14));
    DG_CHECK(skill_rank_unlocked_by_alcohol(*v2_9, 0, 10, 14));
    DG_CHECK(!skill_rank_unlocked_by_alcohol(*v2_9, 0, 9, 14));
    DG_CHECK(!skill_rank_unlocked_by_alcohol(*buff, 0, 999, 14));
}

DG_TEST(rules_skill_draw_weights) {
    const GameplayBundle bundle = load_fixture_bundle();
    const DrinkData* d10 = bundle.find_drink_by_id(10);
    const SkillItemData* v2_1 =
        bundle.find_skill_by_asset("DA_SkillItemV2_0001");
    const SkillItemData* v2_2 =
        bundle.find_skill_by_asset("DA_SkillItemV2_0002");
    const SkillItemData* v2_4 =
        bundle.find_skill_by_asset("DA_SkillItemV2_0004");
    DG_CHECK(d10 && v2_1 && v2_2 && v2_4);
    if (!(d10 && v2_1 && v2_2 && v2_4)) {
        return;
    }

    // AdditionalSkills weights 70/20/10 (sum 100) on every drink; an empty
    // synthetic drink has weight 0 and no selectable entry.
    DG_CHECK_NEAR(drink_additional_skill_weight_total(*d10), 100.0, 1e-12);
    DrinkData empty_drink;
    DG_CHECK_NEAR(drink_additional_skill_weight_total(empty_drink), 0.0,
                  1e-12);
    const auto s0 = choose_drink_additional_skill(*d10, 0.0);
    DG_CHECK(s0.has_value() && basename_is(*s0, "DA_SkillItemV2_0001"));
    const auto s69 = choose_drink_additional_skill(*d10, 69.999);
    DG_CHECK(s69.has_value() && basename_is(*s69, "DA_SkillItemV2_0001"));
    const auto s70 = choose_drink_additional_skill(*d10, 70.0);
    DG_CHECK(s70.has_value() && basename_is(*s70, "DA_SkillItemV2_0002"));
    const auto s89 = choose_drink_additional_skill(*d10, 89.999);
    DG_CHECK(s89.has_value() && basename_is(*s89, "DA_SkillItemV2_0002"));
    const auto s90 = choose_drink_additional_skill(*d10, 90.0);
    DG_CHECK(s90.has_value() && basename_is(*s90, "DA_SkillItemV2_0003"));
    const auto s99 = choose_drink_additional_skill(*d10, 99.999);
    DG_CHECK(s99.has_value() && basename_is(*s99, "DA_SkillItemV2_0003"));
    DG_CHECK(!choose_drink_additional_skill(*d10, 100.0).has_value());
    DG_CHECK(!choose_drink_additional_skill(*d10, -0.01).has_value());
    DG_CHECK(!choose_drink_additional_skill(empty_drink, 0.0).has_value());

    // Explicitly flagged hypothesis: RandomDrawRate * HandCountDrawDecay^n.
    const auto w1_0 = skill_draw_weight_hypothesis(*v2_1, 0);
    const auto w1_3 = skill_draw_weight_hypothesis(*v2_1, 3);
    DG_CHECK(w1_0.has_value() && *w1_0 == 70.0);
    DG_CHECK(w1_3.has_value() && *w1_3 == 70.0); // no decay field
    const auto w2_0 = skill_draw_weight_hypothesis(*v2_2, 0);
    const auto w2_1 = skill_draw_weight_hypothesis(*v2_2, 1);
    const auto w2_2 = skill_draw_weight_hypothesis(*v2_2, 2);
    DG_CHECK(w2_0.has_value());
    DG_CHECK(w2_1.has_value());
    DG_CHECK(w2_2.has_value());
    if (w2_0 && w2_1 && w2_2) {
        DG_CHECK_NEAR(*w2_0, 20.0, 1e-9);
        DG_CHECK_NEAR(*w2_1, 14.0, 1e-9);
        DG_CHECK_NEAR(*w2_2, 9.8, 1e-9);
    }
    DG_CHECK(!skill_draw_weight_hypothesis(*v2_4, 0).has_value());
    DG_CHECK(!skill_draw_weight_hypothesis(*v2_1, -1).has_value());
}

DG_TEST(rules_fam_availability_and_flags) {
    const GameplayBundle bundle = load_fixture_bundle();
    const MainGameRuleData& rule = bundle.main_game_rule;
    const FamSkillData* fam5 =
        bundle.find_fam_skill_by_asset("DA_FamSkillItem_0005");
    const FamSkillData* fam6 =
        bundle.find_fam_skill_by_asset("DA_FamSkillItem_0006");
    const FamSkillData* fam7 =
        bundle.find_fam_skill_by_asset("DA_FamSkillItem_0007");
    const FamSkillData* fam10 =
        bundle.find_fam_skill_by_asset("DA_FamSkillItem_0010");
    const FamSkillData* fam16 =
        bundle.find_fam_skill_by_asset("DA_FamSkillItem_0016");
    const GameLevelData* l01 =
        bundle.find_game_level_by_asset("DA_GameLevel_01");
    const GameLevelData* l04 =
        bundle.find_game_level_by_asset("DA_GameLevel_04");
    const GameLevelData* l05 =
        bundle.find_game_level_by_asset("DA_GameLevel_05");
    DG_CHECK(fam5 && fam6 && fam7 && fam10 && fam16 && l01 && l04 && l05);
    if (!(fam5 && fam6 && fam7 && fam10 && fam16 && l01 && l04 && l05)) {
        return;
    }

    FamAvailabilityContext ctx;
    // RequiredUnlockedSpecialDrinkCount: 0005=1, 0007=2.
    DG_CHECK(!fam_skill_requirements_met(bundle, *fam5, ctx, &rule));
    ctx.unlocked_special_drink_count = 1;
    DG_CHECK(fam_skill_requirements_met(bundle, *fam5, ctx, &rule));
    DG_CHECK(!fam_skill_requirements_met(bundle, *fam7, ctx, &rule));
    ctx.unlocked_special_drink_count = 2;
    DG_CHECK(fam_skill_requirements_met(bundle, *fam7, ctx, &rule));

    // 0006 requires Astaquila unlocked AND fam alcohol >= 50%.
    FamAvailabilityContext c6;
    DG_CHECK(!fam_skill_requirements_met(bundle, *fam6, c6, &rule));
    c6.unlocked_special_drink_count = 5; // irrelevant to 0006
    c6.unlocked_drink_assets = {drink120};
    c6.fam_alcohol_percent = 49;
    DG_CHECK(!fam_skill_requirements_met(bundle, *fam6, c6, &rule));
    c6.fam_alcohol_percent = 50;
    DG_CHECK(fam_skill_requirements_met(bundle, *fam6, c6, &rule));
    c6.unlocked_drink_assets.clear();
    c6.fam_alcohol_percent = 100;
    DG_CHECK(!fam_skill_requirements_met(bundle, *fam6, c6, &rule));

    // HardModifiers.FamSkillsIgnoringFamAlcoholCondition contains 0006:
    // hard mode drops only the alcohol check, not the drink unlock check.
    c6.unlocked_drink_assets = {drink120};
    c6.fam_alcohol_percent = 0;
    DG_CHECK(!fam_skill_requirements_met(bundle, *fam6, c6, &rule));
    c6.hard_mode = true;
    DG_CHECK(fam_skill_ignores_alcohol_condition(rule, *fam6, true));
    DG_CHECK(!fam_skill_ignores_alcohol_condition(rule, *fam6, false));
    DG_CHECK(!fam_skill_ignores_alcohol_condition(rule, *fam5, true));
    DG_CHECK(fam_skill_requirements_met(bundle, *fam6, c6, &rule));
    c6.unlocked_drink_assets.clear();
    DG_CHECK(!fam_skill_requirements_met(bundle, *fam6, c6, &rule));
    // Without main_rule, no hard exception is applied.
    c6.unlocked_drink_assets = {drink120};
    DG_CHECK(!fam_skill_requirements_met(bundle, *fam6, c6, nullptr));

    // bIsEnabled flags and unresolved pool semantics: 0005/0016 are disabled
    // by flag yet still appear in level pools (0005 also in main rule list).
    DG_CHECK(!fam_skill_enabled_flag(*fam5));
    DG_CHECK(!fam_skill_enabled_flag(*fam10));
    DG_CHECK(!fam_skill_enabled_flag(*fam16));
    DG_CHECK(fam_skill_enabled_flag(*fam6));
    DG_CHECK(fam_skill_in_level_pool(*l01, *fam5));
    DG_CHECK(!fam_skill_in_level_pool(*l01, *fam16));
    DG_CHECK(fam_skill_in_level_pool(*l04, *fam16));
    DG_CHECK(!fam_skill_in_level_pool(*l04, *fam10));
    DG_CHECK(!fam_skill_in_level_pool(*l05, *fam10));
    DG_CHECK(fam_skill_in_level_pool(*l05, *fam5));
    DG_CHECK(fam_skill_in_main_rule_list(rule, *fam5));
    DG_CHECK(fam_skill_in_main_rule_list(rule, *fam16));
    DG_CHECK(!fam_skill_in_main_rule_list(rule, *fam10));
}

DG_TEST(rules_fam_effects_and_combo_weights) {
    const GameplayBundle bundle = load_fixture_bundle();
    const MainGameRuleData& rule = bundle.main_game_rule;
    const FamSkillData* fam1 =
        bundle.find_fam_skill_by_asset("DA_FamSkillItem_0001");
    const FamSkillData* fam2 =
        bundle.find_fam_skill_by_asset("DA_FamSkillItem_0002");
    const FamSkillData* fam3 =
        bundle.find_fam_skill_by_asset("DA_FamSkillItem_0003");
    const FamSkillData* fam10 =
        bundle.find_fam_skill_by_asset("DA_FamSkillItem_0010");
    const GameLevelData* l03 =
        bundle.find_game_level_by_asset("DA_GameLevel_03");
    DG_CHECK(fam1 && fam2 && fam3 && fam10 && l03);
    if (!(fam1 && fam2 && fam3 && fam10 && l03)) {
        return;
    }

    const std::vector<std::string> names1 =
        fam_skill_effect_ability_names(*fam1);
    DG_CHECK_EQ(static_cast<int>(names1.size()), 2);
    if (names1.size() == 2) {
        DG_CHECK_EQ(names1[0],
                    std::string("BCS_FamSkillAbility_MultiplyGlassAlcohol"));
        DG_CHECK_EQ(names1[1],
                    std::string("BCS_FamSkillAbility_MultiplyCostCoin"));
    }
    const std::vector<std::string> names2 =
        fam_skill_effect_ability_names(*fam2);
    DG_CHECK_EQ(static_cast<int>(names2.size()), 2);
    const std::vector<std::string> names3 =
        fam_skill_effect_ability_names(*fam3);
    DG_CHECK_EQ(static_cast<int>(names3.size()), 1);
    if (!names3.empty()) {
        DG_CHECK_EQ(names3[0], std::string("GA_FamSkillEffect_Chaser_C"));
    }
    DG_CHECK(fam_skill_effect_ability_names(*fam10).empty());
    int fam_with_effects = 0;
    for (const FamSkillData& fam : bundle.fam_skills) {
        if (!fam_skill_effect_ability_names(fam).empty()) {
            ++fam_with_effects;
        }
    }
    DG_CHECK_EQ(fam_with_effects, 18);

    // Hard combo weight multiplier: 0006 has 2.0 in hard mode, 1.0 normal.
    DG_CHECK_EQ(static_cast<int>(l03->fam_skill_combos.size()), 9);
    if (l03->fam_skill_combos.size() == 9) {
        const FamSkillCombo& with6 = l03->fam_skill_combos[6]; // 0013 + 0006
        DG_CHECK_NEAR(fam_combo_weight_multiplier(rule, with6, false), 1.0,
                      1e-12);
        DG_CHECK_NEAR(fam_combo_weight_multiplier(rule, with6, true), 2.0,
                      1e-12);
        const double normal_w =
            fam_combo_effective_weight(rule, with6, false, 6, 12);
        const double hard_w =
            fam_combo_effective_weight(rule, with6, true, 6, 12);
        DG_CHECK_NEAR(normal_w, 1.0, 1e-12);
        DG_CHECK_NEAR(hard_w, 2.0, 1e-12);

        const FamSkillCombo& without6 = l03->fam_skill_combos[0];
        DG_CHECK_NEAR(fam_combo_weight_multiplier(rule, without6, true), 1.0,
                      1e-12);
        DG_CHECK_NEAR(fam_combo_effective_weight(rule, without6, true, 6, 12),
                      1.0, 1e-12);

        // WeightScaling::FamAlcoholHalfDouble (original enum value 2, native
        // 0x144ded240 mode 2) doubles the weight when int64(alcohol)*2 >= max
        // and max > 0; otherwise it leaves the weight unchanged.
        const FamSkillCombo& scaled = l03->fam_skill_combos[2];
        DG_CHECK(scaled.weight_scaling == WeightScaling::FamAlcoholHalfDouble);
        DG_CHECK_EQ(static_cast<int>(scaled.weight_scaling), 2);
        const double scaled_static = scaled.weight;
        DG_CHECK_NEAR(fam_combo_effective_weight(rule, scaled, false, 6, 12),
                      scaled_static * 2.0, 1e-12);
        DG_CHECK_NEAR(fam_combo_effective_weight(rule, scaled, true, 6, 12),
                      scaled_static * 2.0, 1e-12);
        DG_CHECK_NEAR(fam_combo_effective_weight(rule, scaled, false, 5, 12),
                      scaled_static, 1e-12);
        DG_CHECK_NEAR(fam_combo_effective_weight(rule, scaled, false, 12, 12),
                      scaled_static * 2.0, 1e-12);
        DG_CHECK_NEAR(fam_combo_effective_weight(rule, scaled, false, 18, 12),
                      scaled_static * 2.0, 1e-12);
        DG_CHECK_NEAR(fam_combo_effective_weight(rule, scaled, false, 0, 12),
                      scaled_static, 1e-12);
        DG_CHECK_NEAR(fam_combo_effective_weight(rule, scaled, false, 6, 0),
                      scaled_static, 1e-12);
    }

    // Synthetic combo where SkillItem (not partner) is 0006.
    FamSkillCombo synthetic;
    synthetic.skill_item = fam6Asset;
    synthetic.weight = 3.0;
    DG_CHECK_NEAR(fam_combo_weight_multiplier(rule, synthetic, true), 2.0,
                  1e-12);
    const double synthetic_hard =
        fam_combo_effective_weight(rule, synthetic, true, 0, 0);
    DG_CHECK_NEAR(synthetic_hard, 6.0, 1e-12);
    DG_CHECK_NEAR(fam_combo_weight_multiplier(rule, synthetic, false), 1.0,
                  1e-12);

    // FamSkillEntry weight scaling (skill 0014 in levels 03-05).
    DG_CHECK_EQ(static_cast<int>(l03->fam_skill_items.size()), 11);
    int half_double_entries = 0;
    for (const FamSkillEntry& entry : l03->fam_skill_items) {
        if (entry.weight_scaling == WeightScaling::FamAlcoholHalfDouble) {
            ++half_double_entries;
            DG_CHECK_NEAR(fam_skill_entry_effective_weight(entry, 6, 12),
                          entry.weight * 2.0, 1e-12);
            DG_CHECK_NEAR(fam_skill_entry_effective_weight(entry, 12, 12),
                          entry.weight * 2.0, 1e-12);
            DG_CHECK_NEAR(fam_skill_entry_effective_weight(entry, 5, 12),
                          entry.weight, 1e-12);
            DG_CHECK_NEAR(fam_skill_entry_effective_weight(entry, 0, 12),
                          entry.weight, 1e-12);
            DG_CHECK_NEAR(fam_skill_entry_effective_weight(entry, 6, 0),
                          entry.weight, 1e-12);
        } else {
            DG_CHECK(entry.weight_scaling == WeightScaling::None);
            DG_CHECK_NEAR(fam_skill_entry_effective_weight(entry, 6, 12),
                          entry.weight, 1e-12);
        }
    }
    DG_CHECK_EQ(half_double_entries, 1);
}

DG_TEST(rules_fam_weight_scaling_recovered_p08) {
    // Exact 10 vectors from tests/vectors/p16_agent15_fam_vectors.json
    // (group "weight_scaling"), recovered from native 0x144ded240.
    struct WeightScalingVector {
        int mode;
        int alcohol;
        int max;
        double expected;
    };
    static const WeightScalingVector kP08WeightScalingVectors[] = {
        {0, 0, 12, 1.0},  {1, 0, 12, 0.0},  {1, 6, 12, 0.5},
        {1, 12, 12, 1.0}, {1, 15, 12, 1.0}, {1, 6, 0, 0.0},
        {2, 5, 12, 1.0},  {2, 6, 12, 2.0},  {2, 6, 0, 1.0},
        {3, 6, 12, 1.0},
    };
    for (const WeightScalingVector& v : kP08WeightScalingVectors) {
        const WeightScaling mode =
            static_cast<WeightScaling>(static_cast<std::uint8_t>(v.mode));
        const double got =
            fam_weight_scaling_multiplier(mode, v.alcohol, v.max);
        DG_CHECK_NEAR(got, v.expected, 1e-12);
    }
    // Original exe UEnum EBCS_FamSkillWeightScaling table (VA 0x1478ea2c8):
    // None=0, FamAlcoholRatio=1, FamAlcoholHalfDouble=2.
    static_assert(static_cast<std::uint8_t>(WeightScaling::None) == 0,
                  "WeightScaling::None must match exe UEnum value 0");
    static_assert(static_cast<std::uint8_t>(WeightScaling::FamAlcoholRatio) == 1,
                  "WeightScaling::FamAlcoholRatio must match exe UEnum value 1");
    static_assert(
        static_cast<std::uint8_t>(WeightScaling::FamAlcoholHalfDouble) == 2,
        "WeightScaling::FamAlcoholHalfDouble must match exe UEnum value 2");
    DG_CHECK_EQ(static_cast<int>(WeightScaling::None), 0);
    DG_CHECK_EQ(static_cast<int>(WeightScaling::FamAlcoholRatio), 1);
    DG_CHECK_EQ(static_cast<int>(WeightScaling::FamAlcoholHalfDouble), 2);
    DG_CHECK_EQ(std::string(weight_scaling_name(WeightScaling::None)),
                std::string("None"));
    DG_CHECK_EQ(std::string(weight_scaling_name(WeightScaling::FamAlcoholRatio)),
                std::string("FamAlcoholRatio"));
    DG_CHECK_EQ(
        std::string(weight_scaling_name(WeightScaling::FamAlcoholHalfDouble)),
        std::string("FamAlcoholHalfDouble"));

    // Mode 1 = FamAlcoholRatio: float32 division order and clamping edges.
    DG_CHECK_NEAR(
        fam_weight_scaling_multiplier(WeightScaling::FamAlcoholRatio, -4, 12),
        0.0, 1e-12);
    DG_CHECK_NEAR(
        fam_weight_scaling_multiplier(WeightScaling::FamAlcoholRatio, 4, 12),
        static_cast<double>(static_cast<float>(4) / static_cast<float>(12)),
        1e-12);
    DG_CHECK_NEAR(
        fam_weight_scaling_multiplier(WeightScaling::FamAlcoholRatio, 12, -1),
        0.0, 1e-12);
    DG_CHECK_NEAR(
        fam_weight_scaling_multiplier(WeightScaling::FamAlcoholRatio, 6, 12),
        0.5, 1e-12);

    // Mode 2 = FamAlcoholHalfDouble: threshold int64(alcohol)*2 >= max with
    // max > 0; max <= 0 and sub-threshold values fall back to 1.0.
    DG_CHECK_NEAR(fam_weight_scaling_multiplier(
                      WeightScaling::FamAlcoholHalfDouble, 6, 12),
                  2.0, 1e-12);
    DG_CHECK_NEAR(fam_weight_scaling_multiplier(
                      WeightScaling::FamAlcoholHalfDouble, 5, 12),
                  1.0, 1e-12);
    DG_CHECK_NEAR(fam_weight_scaling_multiplier(
                      WeightScaling::FamAlcoholHalfDouble, 0, 12),
                  1.0, 1e-12);
    DG_CHECK_NEAR(fam_weight_scaling_multiplier(
                      WeightScaling::FamAlcoholHalfDouble, -4, 12),
                  1.0, 1e-12);
    DG_CHECK_NEAR(fam_weight_scaling_multiplier(
                      WeightScaling::FamAlcoholHalfDouble, 6, 0),
                  1.0, 1e-12);
    DG_CHECK_NEAR(fam_weight_scaling_multiplier(
                      WeightScaling::FamAlcoholHalfDouble, 6, -1),
                  1.0, 1e-12);
    DG_CHECK_NEAR(fam_weight_scaling_multiplier(
                      WeightScaling::FamAlcoholHalfDouble, 18, 12),
                  2.0, 1e-12);
    // Mode 2 threshold equality (int64 product, no overflow for large ints).
    DG_CHECK_NEAR(fam_weight_scaling_multiplier(
                      WeightScaling::FamAlcoholHalfDouble, 2147483647,
                      2147483647),
                  2.0, 1e-12);
    DG_CHECK_NEAR(fam_weight_scaling_multiplier(
                      static_cast<WeightScaling>(2), 1073741823, 2147483646),
                  2.0, 1e-12);
    DG_CHECK_NEAR(fam_weight_scaling_multiplier(
                      static_cast<WeightScaling>(2), 1073741822, 2147483646),
                  1.0, 1e-12);
}

DG_TEST(rules_fam_weight_scaling_cooked_levels) {
    // All 5 shipped levels: 51 FamSkillItems + 30 FamSkillCombos. The original
    // cooked data serializes only None (72) and FamAlcoholHalfDouble (9);
    // FamAlcoholRatio (1) is defined by the exe UEnum but unused by shipped
    // assets. Exact affected locations (assets/indices) are pinned.
    const GameplayBundle bundle = load_fixture_bundle();
    const MainGameRuleData& rule = bundle.main_game_rule;
    int items = 0;
    int combos = 0;
    int none_count = 0;
    int ratio_count = 0;
    int half_double_count = 0;
    std::vector<std::string> affected;
    for (const GameLevelData& level : bundle.game_levels) {
        const std::string level_name(asset_basename(level.asset));
        for (std::size_t i = 0; i < level.fam_skill_items.size(); ++i) {
            const FamSkillEntry& entry = level.fam_skill_items[i];
            ++items;
            if (entry.weight_scaling == WeightScaling::FamAlcoholHalfDouble) {
                ++half_double_count;
                affected.push_back(level_name + " item " + std::to_string(i));
                DG_CHECK_NEAR(fam_skill_entry_effective_weight(entry, 6, 12),
                              entry.weight * 2.0, 1e-12);
                DG_CHECK_NEAR(fam_skill_entry_effective_weight(entry, 5, 12),
                              entry.weight, 1e-12);
                DG_CHECK_NEAR(fam_skill_entry_effective_weight(entry, 12, 12),
                              entry.weight * 2.0, 1e-12);
                DG_CHECK_NEAR(fam_skill_entry_effective_weight(entry, 0, 12),
                              entry.weight, 1e-12);
                DG_CHECK_NEAR(fam_skill_entry_effective_weight(entry, 6, 0),
                              entry.weight, 1e-12);
            } else if (entry.weight_scaling ==
                       WeightScaling::FamAlcoholRatio) {
                ++ratio_count;
                DG_CHECK_NEAR(fam_skill_entry_effective_weight(entry, 6, 12),
                              entry.weight * 0.5, 1e-12);
            } else {
                ++none_count;
                DG_CHECK(entry.weight_scaling == WeightScaling::None);
                DG_CHECK_NEAR(fam_skill_entry_effective_weight(entry, 6, 12),
                              entry.weight, 1e-12);
                DG_CHECK_NEAR(fam_skill_entry_effective_weight(entry, 0, 12),
                              entry.weight, 1e-12);
                DG_CHECK_NEAR(fam_skill_entry_effective_weight(entry, 6, 0),
                              entry.weight, 1e-12);
            }
        }
        for (std::size_t i = 0; i < level.fam_skill_combos.size(); ++i) {
            const FamSkillCombo& combo = level.fam_skill_combos[i];
            ++combos;
            if (combo.weight_scaling == WeightScaling::FamAlcoholHalfDouble) {
                ++half_double_count;
                affected.push_back(level_name + " combo " + std::to_string(i));
                DG_CHECK_NEAR(fam_combo_effective_weight(rule, combo, false, 6,
                                                         12),
                              combo.weight * 2.0, 1e-12);
                DG_CHECK_NEAR(fam_combo_effective_weight(rule, combo, true, 6,
                                                         12),
                              combo.weight * 2.0, 1e-12);
                DG_CHECK_NEAR(fam_combo_effective_weight(rule, combo, false, 5,
                                                         12),
                              combo.weight, 1e-12);
                DG_CHECK_NEAR(fam_combo_effective_weight(rule, combo, false, 12,
                                                         12),
                              combo.weight * 2.0, 1e-12);
                DG_CHECK_NEAR(fam_combo_effective_weight(rule, combo, false, 0,
                                                         12),
                              combo.weight, 1e-12);
                DG_CHECK_NEAR(fam_combo_effective_weight(rule, combo, false, 6,
                                                         0),
                              combo.weight, 1e-12);
            } else if (combo.weight_scaling == WeightScaling::FamAlcoholRatio) {
                ++ratio_count;
                DG_CHECK_NEAR(fam_combo_effective_weight(rule, combo, false, 6,
                                                         12),
                              combo.weight * 0.5, 1e-12);
            } else {
                ++none_count;
                DG_CHECK(combo.weight_scaling == WeightScaling::None);
                DG_CHECK_NEAR(
                    fam_combo_effective_weight(rule, combo, false, 6, 12),
                    combo.weight, 1e-12);
            }
        }
    }
    DG_CHECK_EQ(items, 51);
    DG_CHECK_EQ(combos, 30);
    DG_CHECK_EQ(none_count, 72);
    DG_CHECK_EQ(ratio_count, 0);
    DG_CHECK_EQ(half_double_count, 9);
    const std::vector<std::string> expected_affected = {
        "DA_GameLevel_03 item 8",  "DA_GameLevel_03 combo 2",
        "DA_GameLevel_03 combo 3", "DA_GameLevel_03 combo 4",
        "DA_GameLevel_04 item 7",  "DA_GameLevel_04 combo 8",
        "DA_GameLevel_04 combo 9", "DA_GameLevel_04 combo 10",
        "DA_GameLevel_05 item 7",
    };
    DG_CHECK(affected == expected_affected);
}

DG_TEST(rules_level_rounds_bgm_and_advance) {
    const GameplayBundle bundle = load_fixture_bundle();
    const MainGameRuleData& rule = bundle.main_game_rule;
    const GameLevelData* l01 =
        bundle.find_game_level_by_asset("DA_GameLevel_01");
    const GameLevelData* l02 =
        bundle.find_game_level_by_asset("DA_GameLevel_02");
    const GameLevelData* l03 =
        bundle.find_game_level_by_asset("DA_GameLevel_03");
    const GameLevelData* l04 =
        bundle.find_game_level_by_asset("DA_GameLevel_04");
    const GameLevelData* l05 =
        bundle.find_game_level_by_asset("DA_GameLevel_05");
    DG_CHECK(l01 && l02 && l03 && l04 && l05);
    if (!(l01 && l02 && l03 && l04 && l05)) {
        return;
    }

    // Reroll cost: level base, per-round override, or unresolved when both
    // are absent (DA_GameLevel_01 has neither RerollCostBase nor override).
    DG_CHECK(!level_round_reroll_cost(*l01, l01->rounds[0]).has_value());
    const auto r02 = level_round_reroll_cost(*l02, l02->rounds[0]);
    DG_CHECK(r02.has_value() && *r02 == 20);
    const auto r03 = level_round_reroll_cost(*l03, l03->rounds[0]);
    DG_CHECK(r03.has_value() && *r03 == 30);
    const auto r04 = level_round_reroll_cost(*l04, l04->rounds[0]);
    DG_CHECK(r04.has_value() && *r04 == 40);
    const auto r05 = level_round_reroll_cost(*l05, l05->rounds.front());
    DG_CHECK(r05.has_value() && *r05 == 50);
    const auto r05_last = level_round_reroll_cost(*l05, l05->rounds.back());
    DG_CHECK(r05_last.has_value() && *r05_last == 60);

    // HardModifiers.FamAlcoholMaxMultiplier = 1.5.
    DG_CHECK_NEAR(level_round_fam_alcohol_max(rule, l01->rounds[0], false),
                  6.0, 1e-12);
    DG_CHECK_NEAR(level_round_fam_alcohol_max(rule, l01->rounds[0], true), 9.0,
                  1e-12);
    DG_CHECK_NEAR(level_round_fam_alcohol_max(rule, l05->rounds.back(), true),
                  387.0, 1e-12);

    // BGM thresholds: greatest MinAlcohol <= alcohol.
    DG_CHECK(select_battle_bgm(*l01, -1) == nullptr);
    const BattleBgmEntry* b0 = select_battle_bgm(*l01, 0);
    DG_CHECK(b0 != nullptr && b0->min_alcohol == 0 &&
             basename_is(b0->sound_asset, "bgm020-1"));
    const BattleBgmEntry* b6 = select_battle_bgm(*l01, 6);
    DG_CHECK(b6 != nullptr && b6->min_alcohol == 0);
    const BattleBgmEntry* b7 = select_battle_bgm(*l01, 7);
    DG_CHECK(b7 != nullptr && b7->min_alcohol == 7 &&
             basename_is(b7->sound_asset, "bgm020-2"));
    const BattleBgmEntry* b13 = select_battle_bgm(*l01, 13);
    DG_CHECK(b13 != nullptr && b13->min_alcohol == 7);
    const BattleBgmEntry* b14 = select_battle_bgm(*l01, 14);
    DG_CHECK(b14 != nullptr && b14->min_alcohol == 14 &&
             basename_is(b14->sound_asset, "bgm020-4"));
    const BattleBgmEntry* b100 = select_battle_bgm(*l01, 100);
    DG_CHECK(b100 != nullptr && b100->min_alcohol == 14);

    // AdvanceCondition per level.
    AdvanceContext c;
    AdvanceCheck a01 = check_level_advance(*l01, c);
    DG_CHECK(a01.enabled && !a01.key_items_met && a01.missing_key_items);
    DG_CHECK(a01.win_count_met && a01.script_approval_met);
    DG_CHECK(!a01.can_advance());
    c.owned_key_item_assets = {"DA_KeyItem_Silver"}; // basename accepted
    a01 = check_level_advance(*l01, c);
    DG_CHECK(a01.can_advance());

    // Level 02 requires Gold, not Silver.
    DG_CHECK(!check_level_advance(*l02, c).can_advance());
    c.owned_key_item_assets = {kiGold};
    DG_CHECK(check_level_advance(*l02, c).can_advance());

    // Level 03: GoddessFragment + script approval + 3 wins.
    c.owned_key_item_assets = {kiFragment};
    c.level_win_count = 2;
    c.script_approved = true;
    AdvanceCheck a03 = check_level_advance(*l03, c);
    DG_CHECK(a03.key_items_met && a03.script_approval_met);
    DG_CHECK(!a03.win_count_met && a03.missing_wins);
    DG_CHECK(!a03.can_advance());
    c.level_win_count = 3;
    c.script_approved = false;
    a03 = check_level_advance(*l03, c);
    DG_CHECK(a03.key_items_met && a03.win_count_met);
    DG_CHECK(!a03.script_approval_met && a03.missing_script_approval);
    DG_CHECK(!a03.can_advance());
    c.script_approved = true;
    DG_CHECK(check_level_advance(*l03, c).can_advance());
    c.owned_key_item_assets.clear();
    a03 = check_level_advance(*l03, c);
    DG_CHECK(!a03.key_items_met && a03.missing_key_items);
    DG_CHECK(!a03.can_advance());

    // Level 04: only 3 wins required.
    c.owned_key_item_assets.clear();
    c.level_win_count = 2;
    c.script_approved = false;
    DG_CHECK(!check_level_advance(*l04, c).can_advance());
    c.level_win_count = 3;
    DG_CHECK(check_level_advance(*l04, c).can_advance());

    // Level 05: 99 wins required.
    c.level_win_count = 98;
    DG_CHECK(!check_level_advance(*l05, c).can_advance());
    c.level_win_count = 99;
    DG_CHECK(check_level_advance(*l05, c).can_advance());

    // Level 03 key item loss at start and return on wins.
    const std::vector<std::string> owned = {kiGold, kiFragment, kiSilver};
    const std::vector<std::string> lost = level_start_lost_key_items(*l03, owned);
    DG_CHECK_EQ(static_cast<int>(lost.size()), 2);
    if (lost.size() == 2) {
        DG_CHECK(basename_is(lost[0], "DA_KeyItem_Silver"));
        DG_CHECK(basename_is(lost[1], "DA_KeyItem_Gold"));
    }
    DG_CHECK(level_start_lost_key_items(*l03, {kiFragment}).empty());
    DG_CHECK(level_win_returned_key_items(*l03, 2).empty());
    const std::vector<std::string> returned3 =
        level_win_returned_key_items(*l03, 3);
    DG_CHECK_EQ(static_cast<int>(returned3.size()), 2);
    if (returned3.size() == 2) {
        DG_CHECK(basename_is(returned3[0], "DA_KeyItem_Silver"));
        DG_CHECK(basename_is(returned3[1], "DA_KeyItem_Gold"));
    }
    DG_CHECK_EQ(
        static_cast<int>(level_win_returned_key_items(*l03, 10).size()), 2);
    // Other levels have no lost/returned key items.
    DG_CHECK(level_start_lost_key_items(*l01, owned).empty());
    DG_CHECK(level_win_returned_key_items(*l01, 10).empty());
}

DG_TEST(rules_player_levels_and_localization) {
    const GameplayBundle bundle = load_fixture_bundle();
    const PlayerLevelTable& table = bundle.player_levels;

    DG_CHECK(player_level_for_xp(table, -1, false) == nullptr);
    const PlayerLevelRow* p0 = player_level_for_xp(table, 0, false);
    DG_CHECK(p0 != nullptr && p0->level == 1 && p0->alcohol_max == 15);
    const PlayerLevelRow* p29 = player_level_for_xp(table, 29, false);
    DG_CHECK(p29 != nullptr && p29->level == 1);
    const PlayerLevelRow* p30 = player_level_for_xp(table, 30, false);
    DG_CHECK(p30 != nullptr && p30->level == 2 && p30->alcohol_max == 16);
    const PlayerLevelRow* p33 = player_level_for_xp(table, 33, false);
    DG_CHECK(p33 != nullptr && p33->level == 3);
    const PlayerLevelRow* p124 = player_level_for_xp(table, 124, false);
    DG_CHECK(p124 != nullptr && p124->level == 19 && p124->alcohol_max == 33);
    const PlayerLevelRow* p125 = player_level_for_xp(table, 125, false);
    DG_CHECK(p125 != nullptr && p125->level == 20 &&
             p125->alcohol_max == 34);

    // Hard thresholds differ: row 2 is 33 (row 3 normal 33, hard 38).
    const PlayerLevelRow* h32 = player_level_for_xp(table, 32, true);
    DG_CHECK(h32 != nullptr && h32->level == 1);
    const PlayerLevelRow* h33 = player_level_for_xp(table, 33, true);
    DG_CHECK(h33 != nullptr && h33->level == 2);
    const PlayerLevelRow* h38 = player_level_for_xp(table, 38, true);
    DG_CHECK(h38 != nullptr && h38->level == 3);
    const PlayerLevelRow* h190 = player_level_for_xp(table, 190, true);
    DG_CHECK(h190 != nullptr && h190->level == 19);
    const PlayerLevelRow* h191 = player_level_for_xp(table, 191, true);
    DG_CHECK(h191 != nullptr && h191->level == 20);
    const PlayerLevelRow* huge = player_level_for_xp(table, 100000, true);
    DG_CHECK(huge != nullptr && huge->level == 20);

    const auto a1 = player_alcohol_max_for_level(table, 1);
    DG_CHECK(a1.has_value() && *a1 == 15);
    const auto a20 = player_alcohol_max_for_level(table, 20);
    DG_CHECK(a20.has_value() && *a20 == 34);
    DG_CHECK(!player_alcohol_max_for_level(table, 21).has_value());
    DG_CHECK(!player_alcohol_max_for_level(table, 0).has_value());
    PlayerLevelTable empty;
    DG_CHECK(player_level_for_xp(empty, 0, false) == nullptr);

    // Localization: exact language lookup, no fallback invented.
    const TextLookup en = lookup_localized_text(
        bundle, "DA_LocalizeTextData_Drink", "SYS_02BOT_10_00", "en");
    DG_CHECK(en.ok() && !en.missing_table && !en.missing_key &&
             !en.missing_language);
    if (en.text) {
        DG_CHECK_EQ(*en.text, std::string("Hellmouth"));
    }
    const TextLookup ja = lookup_localized_text(
        bundle, "DA_LocalizeTextData_Drink", "SYS_02BOT_10_00", "ja");
    DG_CHECK(ja.ok());
    if (ja.text) {
        DG_CHECK_EQ(*ja.text, std::string("\xE3\x83\x98\xE3\x83\xAB\xE3\x83"
                                          "\xA2\xE3\x83\x83\xE3\x83\x88"));
    }
    const TextLookup fr = lookup_localized_text(
        bundle, "DA_LocalizeTextData_Drink", "SYS_02BOT_10_00", "fr");
    DG_CHECK(!fr.ok() && !fr.missing_table && !fr.missing_key &&
             fr.missing_language);
    const TextLookup missing_key = lookup_localized_text(
        bundle, "DA_LocalizeTextData_Drink", "SYS_01RUL_10_00", "en");
    DG_CHECK(!missing_key.ok() && !missing_key.missing_table &&
             missing_key.missing_key && !missing_key.missing_language);
    const TextLookup missing_table = lookup_localized_text(
        bundle, "DA_LocalizeTextData_DoesNotExist", "SYS_02BOT_10_00", "en");
    DG_CHECK(!missing_table.ok() && missing_table.missing_table);

    // Confirmed localization gap: FamRule 10 name + rank 0 description are
    // referenced by DA_FamSkillItem_0010 but absent from the original table.
    const FamSkillData* fam10 =
        bundle.find_fam_skill_by_asset("DA_FamSkillItem_0010");
    DG_CHECK(fam10 != nullptr);
    if (fam10) {
        const TextLookup name =
            lookup_localized_text(bundle, fam10->item_name, "en");
        DG_CHECK(!name.ok() && name.missing_key && !name.missing_table);
        const SkillRankData* rank = fam10->primary_rank();
        DG_CHECK(rank != nullptr);
        if (rank) {
            const TextLookup desc =
                lookup_localized_text(bundle, rank->description, "en");
            DG_CHECK(!desc.ok() && desc.missing_key && !desc.missing_table);
        }
    }

    // Literal FText resolves without touching a localization table.
    const SkillItemData* legacy =
        bundle.find_skill_by_asset("DA_SkillItem_0006");
    DG_CHECK(legacy != nullptr);
    if (legacy) {
        const TextLookup lit =
            lookup_localized_text(bundle, legacy->item_name, "en");
        DG_CHECK(lit.ok() && !lit.missing_table && !lit.missing_key &&
                 !lit.missing_language);
        if (lit.text) {
            DG_CHECK(!lit.text->empty());
        }
    }
}

int main() { return run_gameplay_test_suite("dg_gameplay_rules"); }
