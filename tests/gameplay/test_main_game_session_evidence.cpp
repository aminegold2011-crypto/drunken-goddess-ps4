// r15 evidence-table, service-adapter, policy and trace-format tests.
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <iomanip>
#include <memory>
#include <optional>
#include <set>
#include <sstream>
#include <string>
#include <string_view>
#include <vector>

#include "gameplay/data/json.h"
#include "gameplay/main_game_session.h"
#include "gameplay_test_runner.h"
#include "scoring_ui/recovered_result_composition.h"
#include "session_test_helpers.h"
#include "test_harness.h"

#ifndef DG_R15_STATE_MACHINE_JSON
#define DG_R15_STATE_MACHINE_JSON "analysis/gameplay/state_machine.json"
#endif

namespace bar = dg::gameplay::bar;
namespace scoring = dg::gameplay::scoring;
namespace rec_scoring = dg::gameplay::scoring::recovered;
namespace ui_rec = dg::scoring_ui::recovered;
namespace jdata = dg::gameplay::data;
using namespace dg::gameplay::session;
using namespace dg::test::session_helpers;

namespace {

const jdata::JsonValue& state_machine_json() {
    static const jdata::JsonValue doc = [] {
        std::string text;
        std::string error;
        jdata::JsonValue value;
        if (!jdata::read_text_file(DG_R15_STATE_MACHINE_JSON, text, &error)) {
            dg::test::report_failure(__FILE__, __LINE__,
                                     "unable to read state_machine.json: " + error);
            return value;
        }
        jdata::JsonParseError parse_error;
        if (!jdata::parse_json(text, value, &parse_error)) {
            dg::test::report_failure(
                __FILE__, __LINE__,
                "unable to parse state_machine.json at " +
                    std::to_string(parse_error.offset) + ": " + parse_error.message);
        }
        return value;
    }();
    return doc;
}

std::string must_str(const jdata::JsonValue& obj, const char* key) {
    const jdata::JsonValue* value = obj.find(key);
    if (value == nullptr || !value->is_string()) {
        dg::test::report_failure(__FILE__, __LINE__,
                                 std::string("missing string key ") + key);
        return {};
    }
    return value->as_string();
}

bool must_bool(const jdata::JsonValue& obj, const char* key) {
    const jdata::JsonValue* value = obj.find(key);
    if (value == nullptr || !value->is_bool()) {
        dg::test::report_failure(__FILE__, __LINE__,
                                 std::string("missing bool key ") + key);
        return false;
    }
    return value->as_bool();
}

std::optional<int> opt_int(const jdata::JsonValue& obj, const char* key) {
    const jdata::JsonValue* value = obj.find(key);
    if (value == nullptr) {
        return std::nullopt;
    }
    int out = 0;
    if (!value->as_int(out)) {
        dg::test::report_failure(__FILE__, __LINE__,
                                 std::string("non-integer key ") + key);
        return std::nullopt;
    }
    return out;
}

std::optional<bool> opt_bool(const jdata::JsonValue& obj, const char* key) {
    const jdata::JsonValue* value = obj.find(key);
    if (value == nullptr) {
        return std::nullopt;
    }
    if (!value->is_bool()) {
        dg::test::report_failure(__FILE__, __LINE__,
                                 std::string("non-bool key ") + key);
        return std::nullopt;
    }
    return value->as_bool();
}

std::optional<std::string> opt_str(const jdata::JsonValue& obj, const char* key) {
    const jdata::JsonValue* value = obj.find(key);
    if (value == nullptr || value->is_null()) {
        return std::nullopt;
    }
    if (!value->is_string()) {
        dg::test::report_failure(__FILE__, __LINE__,
                                 std::string("non-string key ") + key);
        return std::nullopt;
    }
    return value->as_string();
}

std::string joined_evidence(const jdata::JsonValue& obj) {
    const jdata::JsonValue* value = obj.find("evidence");
    if (value == nullptr || !value->is_array()) {
        dg::test::report_failure(__FILE__, __LINE__, "missing evidence array");
        return {};
    }
    std::string out;
    for (const jdata::JsonValue& item : value->as_array()) {
        if (!item.is_string()) {
            dg::test::report_failure(__FILE__, __LINE__, "non-string evidence item");
            continue;
        }
        if (!out.empty()) {
            out += " | ";
        }
        out += item.as_string();
    }
    return out;
}

const jdata::JsonValue& require_object(const jdata::JsonValue& obj, const char* key) {
    const jdata::JsonValue* value = obj.find(key);
    static const jdata::JsonValue empty;
    if (value == nullptr || !value->is_object()) {
        dg::test::report_failure(__FILE__, __LINE__,
                                 std::string("missing object key ") + key);
        return empty;
    }
    return *value;
}

StatusCheckPhase parse_status_phase(const std::optional<std::string>& value) {
    if (!value.has_value() || *value == "None") {
        return StatusCheckPhase::None;
    }
    if (*value == "CardSelect") {
        return StatusCheckPhase::CardSelect;
    }
    if (*value == "GlassSelect") {
        return StatusCheckPhase::GlassSelect;
    }
    if (*value == "HandCheck") {
        return StatusCheckPhase::HandCheck;
    }
    dg::test::report_failure(__FILE__, __LINE__, "unknown status phase " + *value);
    return StatusCheckPhase::None;
}

DG_TEST(r15_evidence_state_table_matches_b05_json) {
    const jdata::JsonValue& doc = state_machine_json();
    const jdata::JsonValue* states = doc.find("states");
    DG_CHECK(states != nullptr && states->is_array());
    if (states == nullptr || !states->is_array()) {
        return;
    }
    const auto& array = states->as_array();
    DG_CHECK_EQ(array.size(), kStateCount);
    DG_CHECK_EQ(state_specs().size(), kStateCount);

    int blocks = 0;
    int fam_skill_ends = 0;
    int reroll_states = 0;
    int terminal_states = 0;
    int ending_states = 0;
    std::set<std::string> ids;

    const std::size_t count = array.size() < kStateCount ? array.size() : kStateCount;
    for (std::size_t i = 0; i < count; ++i) {
        const jdata::JsonValue& js = array[i];
        const StateSpec& spec = state_specs()[i];
        DG_CHECK(spec.index == static_cast<StateIndex>(i));
        DG_CHECK_EQ(spec.b05_index, static_cast<int>(i + 1));
        DG_CHECK_EQ(static_cast<int>(spec.index), static_cast<int>(i));
        DG_CHECK_EQ(must_str(js, "id"), std::string(spec.id));
        DG_CHECK_EQ(must_str(js, "asset"), std::string(spec.asset));
        DG_CHECK_EQ(must_str(js, "class_path"), std::string(spec.class_path));
        DG_CHECK_EQ(static_cast<int>(opt_int(js, "index").value_or(-1)), spec.b05_index);
        DG_CHECK_EQ(must_str(js, "phase"),
                    std::string(game_phase_name(spec.phase)));
        DG_CHECK_EQ(must_bool(js, "terminal"), spec.terminal);
        DG_CHECK_EQ(must_bool(js, "blocks_game_menu"), spec.blocks_game_menu);
        DG_CHECK_EQ(static_cast<int>(parse_status_phase(opt_str(js, "status_check_phase"))),
                    static_cast<int>(spec.status_check_phase));
        DG_CHECK_EQ(std::string(status_check_phase_name(spec.status_check_phase)),
                    opt_str(js, "status_check_phase").value_or("None"));
        DG_CHECK(ids.insert(std::string(spec.id)).second);
        DG_CHECK(!spec.evidence.empty());

        const jdata::JsonValue* tags = js.find("owned_tags");
        DG_CHECK(tags != nullptr && tags->is_array());
        if (tags != nullptr && tags->is_array()) {
            DG_CHECK_EQ(spec.owned_tags.size(), tags->as_array().size());
            const std::size_t tag_count =
                spec.owned_tags.size() < tags->as_array().size() ? spec.owned_tags.size()
                                                                 : tags->as_array().size();
            for (std::size_t t = 0; t < tag_count; ++t) {
                DG_CHECK(tags->as_array()[t].is_string());
                if (tags->as_array()[t].is_string()) {
                    DG_CHECK_EQ(std::string(spec.owned_tags[t]),
                                tags->as_array()[t].as_string());
                }
            }
        }

        const jdata::JsonValue& cdo = require_object(js, "cdo_properties");
        std::string expected_name;
        if (const auto state_name = opt_str(cdo, "StateName")) {
            expected_name = *state_name;
        } else if (const auto ending_name = opt_str(cdo, "Ending Name")) {
            expected_name = *ending_name;
        }
        DG_CHECK_EQ(std::string(spec.state_name_ja), expected_name);
        DG_CHECK_EQ(std::string(spec.next_state_class),
                    opt_str(cdo, "NextStateAbilityClass").value_or(""));
        // next_state mirrors the fixed CDO NextStateAbilityClass successor; states
        // with dynamic/conditional or absent CDO Next keep Count.
        StateIndex expected_next = StateIndex::Count;
        const std::optional<std::string> next_class = opt_str(cdo, "NextStateAbilityClass");
        if (next_class.has_value() && !next_class->empty()) {
            const std::string prefix = "GA_MainGameState_";
            const std::string suffix = "_C";
            if (next_class->size() > prefix.size() + suffix.size() &&
                next_class->compare(0, prefix.size(), prefix) == 0 &&
                next_class->compare(next_class->size() - suffix.size(), suffix.size(), suffix) ==
                    0) {
                const std::string next_id =
                    next_class->substr(prefix.size(), next_class->size() - prefix.size() -
                                                         suffix.size());
                expected_next = state_index_from_id(next_id);
            }
        }
        DG_CHECK(spec.next_state == expected_next);
        DG_CHECK_EQ(spec.reroll_cost, opt_int(cdo, "RerollCost").value_or(0));
        DG_CHECK_EQ(spec.ends_fam_skill_on_begin,
                    opt_bool(cdo, "bEndsFamSkillOnBegin").value_or(false));
        DG_CHECK_EQ(std::string(spec.achievement_stat),
                    opt_str(cdo, "AchievementStatOnActivate").value_or(""));
        DG_CHECK_EQ(spec.ending_id, opt_int(cdo, "Ending ID").value_or(kNoEndingId));

        if (spec.blocks_game_menu) {
            ++blocks;
        }
        if (spec.ends_fam_skill_on_begin) {
            ++fam_skill_ends;
        }
        if (spec.reroll_cost != 0) {
            ++reroll_states;
        }
        if (spec.terminal) {
            ++terminal_states;
        }
        if (spec.ending_id != kNoEndingId) {
            ++ending_states;
        }
    }

    DG_CHECK_EQ(blocks, 2);
    DG_CHECK_EQ(fam_skill_ends, 1);
    DG_CHECK_EQ(reroll_states, 2);
    DG_CHECK_EQ(terminal_states, 5);
    DG_CHECK_EQ(ending_states, 3);
    DG_CHECK(state_spec(StateIndex::DrawCard).blocks_game_menu);
    DG_CHECK(state_spec(StateIndex::Cheer).blocks_game_menu);
    DG_CHECK(state_spec(StateIndex::DrawCard).ends_fam_skill_on_begin);
    DG_CHECK_EQ(state_spec(StateIndex::PlayDrinkToBoard).reroll_cost, 10);
    DG_CHECK_EQ(state_spec(StateIndex::CustomDeck).reroll_cost, 10);
    DG_CHECK_EQ(std::string(state_spec(StateIndex::BustPlayer).achievement_stat),
                std::string("FAM_LOSE"));
    DG_CHECK_EQ(std::string(state_spec(StateIndex::BustBartender).achievement_stat),
                std::string("FAM_WIN"));
    DG_CHECK_EQ(state_spec(StateIndex::Ending).ending_id, -1);
    DG_CHECK_EQ(state_spec(StateIndex::Ending_01).ending_id, 1);
    DG_CHECK_EQ(state_spec(StateIndex::Ending_02).ending_id, 2);
    DG_CHECK_EQ(std::string(state_spec(StateIndex::FirstCheers).id), std::string("1stCheers"));
    DG_CHECK_EQ(std::string(state_spec(StateIndex::Ending_01).state_name_ja),
                std::string("敗北"));
    DG_CHECK_EQ(std::string(state_spec(StateIndex::Ending_02).state_name_ja),
                std::string("通常勝利"));
}

DG_TEST(r15_evidence_transition_table_matches_b05_json) {
    const jdata::JsonValue& doc = state_machine_json();
    const jdata::JsonValue* transitions = doc.find("transitions");
    DG_CHECK(transitions != nullptr && transitions->is_array());
    if (transitions == nullptr || !transitions->is_array()) {
        return;
    }
    const auto& array = transitions->as_array();
    DG_CHECK_EQ(array.size(), transition_specs().size());
    DG_CHECK_EQ(array.size(), static_cast<std::size_t>(42));

    int confirmed = 0;
    int mixed = 0;
    int hypothesized = 0;
    int spec_confirmed = 0;
    int spec_partial = 0;
    int spec_blocked = 0;
    int spec_dev = 0;
    std::set<std::string> ids;
    const std::size_t count =
        array.size() < transition_specs().size() ? array.size() : transition_specs().size();
    for (std::size_t i = 0; i < count; ++i) {
        const jdata::JsonValue& jt = array[i];
        const TransitionSpec& spec = transition_specs()[i];
        DG_CHECK_EQ(std::string(spec.id), must_str(jt, "id"));
        DG_CHECK_EQ(std::string(spec.from), must_str(jt, "from"));
        DG_CHECK_EQ(std::string(spec.to), must_str(jt, "to"));
        // trigger/condition/evidence remain the immutable b05 evidence text
        // (analysis/gameplay/state_machine.json is p05-provenance pinned);
        // the recovered p05 status lives in spec.confidence/hook.
        DG_CHECK_EQ(std::string(spec.trigger), must_str(jt, "trigger"));
        DG_CHECK_EQ(std::string(spec.condition), must_str(jt, "condition"));
        DG_CHECK_EQ(std::string(spec.evidence), joined_evidence(jt));
        DG_CHECK(!spec.evidence.empty());
        DG_CHECK(!spec.hook.empty());
        DG_CHECK(ids.insert(std::string(spec.id)).second);

        const std::string confidence = must_str(jt, "confidence");
        TransitionConfidence b05_expected = TransitionConfidence::Hypothesized;
        if (confidence == "confirmed") {
            b05_expected = TransitionConfidence::Confirmed;
            ++confirmed;
        } else if (confidence == "hypothesized") {
            b05_expected = TransitionConfidence::Hypothesized;
            ++hypothesized;
        } else if (confidence.find("confirmed") != std::string::npos &&
                   confidence.find("hypothesized") != std::string::npos) {
            b05_expected = TransitionConfidence::ConfirmedCallHypothesizedCondition;
            ++mixed;
        } else {
            dg::test::report_failure(__FILE__, __LINE__,
                                     std::string("unexpected confidence: ") + confidence);
        }
        // p05 recovered statuses supersede the b05 confidence for 12 rows.
        TransitionConfidence expected = b05_expected;
        const std::string id(spec.id);
        if (id == "T12") {
            expected = TransitionConfidence::ConfirmedCallPartialGuard;
        } else if (id == "T29") {
            expected = TransitionConfidence::BlockedReclassified;
        } else if (id == "G13") {
            expected = TransitionConfidence::ConfirmedDevPath;
        } else if (id == "T06" || id == "T08" || id == "T10" || id == "T19" ||
                   id == "T23" || id == "T24" || id == "T25" || id == "T27" ||
                   id == "G09") {
            expected = TransitionConfidence::Confirmed;
        }
        DG_CHECK(spec.confidence == expected);
        switch (spec.confidence) {
        case TransitionConfidence::Confirmed: ++spec_confirmed; break;
        case TransitionConfidence::ConfirmedCallPartialGuard: ++spec_partial; break;
        case TransitionConfidence::BlockedReclassified: ++spec_blocked; break;
        case TransitionConfidence::ConfirmedDevPath: ++spec_dev; break;
        default: break;
        }
        DG_CHECK(spec.from_state == state_index_from_id(spec.from));
        DG_CHECK(spec.to_state == state_index_from_id(spec.to));

        const TransitionSpec* found = find_transition(spec.id);
        DG_CHECK(found == &spec);
        if (found != nullptr) {
            DG_CHECK_EQ(std::string(found->id), std::string(spec.id));
            DG_CHECK(found->from_state == spec.from_state);
            DG_CHECK(found->to_state == spec.to_state);
            DG_CHECK(found->confidence == spec.confidence);
        }
    }
    DG_CHECK_EQ(confirmed, 31);
    DG_CHECK_EQ(mixed, 5);
    DG_CHECK_EQ(hypothesized, 6);
    // p05 recovered status counts (39/1/1/1).
    DG_CHECK_EQ(spec_confirmed, 39);
    DG_CHECK_EQ(spec_partial, 1);
    DG_CHECK_EQ(spec_blocked, 1);
    DG_CHECK_EQ(spec_dev, 1);
    DG_CHECK(find_transition("NOPE") == nullptr);
    DG_CHECK(find_transition("T20") != nullptr);
    if (find_transition("T20") != nullptr) {
        DG_CHECK(find_transition("T20")->from_state == StateIndex::Cheer);
        DG_CHECK(find_transition("T20")->to_state == StateIndex::BustPlayer);
    }
    if (find_transition("T24") != nullptr) {
        DG_CHECK(find_transition("T24")->to_state == StateIndex::Count);
        DG_CHECK_EQ(std::string(find_transition("T24")->hook),
                    std::string("EqualEqual_IntInt(GetLP,0)==false -> "
                                "RunScriptAsync(CS_Battle_Lose) -> CoinFlipResult=false -> "
                                "SearchModeService::start(false,false)@3867 -> "
                                "K2_EndAbility@1988"));
    }
    if (find_transition("T17") != nullptr) {
        DG_CHECK(find_transition("T17")->from_state == StateIndex::FirstCheers);
        DG_CHECK(find_transition("T17")->to_state == StateIndex::SelectGlassBartender);
    }
    if (find_transition("T29") != nullptr) {
        DG_CHECK(find_transition("T29")->from_state == StateIndex::Count);
        DG_CHECK(find_transition("T29")->to_state == StateIndex::Count);
    }
    if (find_transition("T28") != nullptr) {
        DG_CHECK(find_transition("T28")->from_state == StateIndex::Ending_01);
        DG_CHECK(find_transition("T28")->to_state == StateIndex::Count);
        DG_CHECK_EQ(std::string(find_transition("T28")->hook),
                    std::string("WB_Ending_Kari To GameOver"));
    }
    if (find_transition("G10") != nullptr) {
        DG_CHECK_EQ(std::string(find_transition("G10")->hook),
                    std::string("policy.retry_open_level_options"));
    }
    if (find_transition("G11") != nullptr) {
        DG_CHECK_EQ(std::string(find_transition("G11")->hook),
                    std::string("OpenLevelBySoftObjectPtr(Boot, From=Menu?)"));
    }
}

DG_TEST(r15_names_enums_and_state_factories) {
    DG_CHECK_EQ(std::string(state_id(StateIndex::FirstCheers)), std::string("1stCheers"));
    DG_CHECK_EQ(std::string(state_name(StateIndex::FirstCheers)), std::string("FirstCheers"));
    DG_CHECK(state_index_from_id("1stCheers") == StateIndex::FirstCheers);
    DG_CHECK(state_index_from_id("FirstCheers") == StateIndex::FirstCheers);
    DG_CHECK(state_index_from_id("SelectGlassBartender") == StateIndex::SelectGlassBartender);
    DG_CHECK(state_index_from_id("MissingState") == StateIndex::Count);
    DG_CHECK_EQ(std::string(state_id(StateIndex::Count)), std::string("Invalid"));
    DG_CHECK_EQ(std::string(state_name(StateIndex::Count)), std::string("Invalid"));
    DG_CHECK(state_spec(StateIndex::Count).index == StateIndex::Start);
    DG_CHECK(state_spec(StateIndex::Ending_02).index == StateIndex::Ending_02);

    DG_CHECK_EQ(std::string(game_phase_name(GamePhase::MainGameEntry)),
                std::string("main_game_entry"));
    DG_CHECK_EQ(std::string(game_phase_name(GamePhase::MainGameTurn)),
                std::string("main_game_turn"));
    DG_CHECK_EQ(std::string(game_phase_name(GamePhase::MainGameReward)),
                std::string("main_game_reward"));
    DG_CHECK_EQ(std::string(game_phase_name(GamePhase::MainGameFirstRound)),
                std::string("main_game_first_round"));
    DG_CHECK_EQ(std::string(game_phase_name(GamePhase::MainGameResult)),
                std::string("main_game_result"));
    DG_CHECK_EQ(std::string(game_phase_name(GamePhase::GameOver)), std::string("game_over"));
    DG_CHECK_EQ(std::string(game_phase_name(GamePhase::Ending)), std::string("ending"));

    DG_CHECK_EQ(std::string(status_check_phase_name(StatusCheckPhase::None)),
                std::string("None"));
    DG_CHECK_EQ(std::string(status_check_phase_name(StatusCheckPhase::CardSelect)),
                std::string("CardSelect"));
    DG_CHECK_EQ(std::string(status_check_phase_name(StatusCheckPhase::GlassSelect)),
                std::string("GlassSelect"));
    DG_CHECK_EQ(std::string(status_check_phase_name(StatusCheckPhase::HandCheck)),
                std::string("HandCheck"));

    DG_CHECK_EQ(std::string(transition_confidence_name(TransitionConfidence::Confirmed)),
                std::string("confirmed"));
    DG_CHECK_EQ(
        std::string(transition_confidence_name(
            TransitionConfidence::ConfirmedCallHypothesizedCondition)),
        std::string("confirmed_call/hypothesized_condition"));
    DG_CHECK_EQ(std::string(transition_confidence_name(TransitionConfidence::Hypothesized)),
                std::string("hypothesized"));
    DG_CHECK_EQ(std::string(transition_confidence_name(
                    TransitionConfidence::ConfirmedCallPartialGuard)),
                std::string("confirmed_call_partial_guard"));
    DG_CHECK_EQ(std::string(transition_confidence_name(
                    TransitionConfidence::BlockedReclassified)),
                std::string("blocked_reclassified"));
    DG_CHECK_EQ(std::string(transition_confidence_name(
                    TransitionConfidence::ConfirmedDevPath)),
                std::string("confirmed_dev_path"));

    DG_CHECK_EQ(std::string(map_entry_mode_name(MapEntryMode::NewGame)),
                std::string("NewGame"));
    DG_CHECK_EQ(std::string(map_entry_mode_name(MapEntryMode::Continue)),
                std::string("Continue"));
    DG_CHECK_EQ(std::string(map_entry_mode_name(MapEntryMode::Direct)),
                std::string("Direct/StartGamePhase"));

    DG_CHECK_EQ(std::string(bust_player_decision_name(BustPlayerDecision::GameOver)),
                std::string("GameOver"));
    DG_CHECK_EQ(std::string(bust_player_decision_name(BustPlayerDecision::SearchMode)),
                std::string("SearchMode"));
    DG_CHECK_EQ(std::string(bust_player_decision_name(BustPlayerDecision::ChoiceSkillItem)),
                std::string("ChoiceSkillItem"));

    DG_CHECK_EQ(std::string(event_type_name(session_events::kShuffleStart)),
                std::string("Shuffle.Start"));
    DG_CHECK_EQ(std::string(event_type_name(session_events::kShuffleEnd)),
                std::string("Shuffle.End"));
    DG_CHECK_EQ(std::string(event_type_name(session_events::kSkillMovieEnd)),
                std::string("Skill.Movie.End"));
    DG_CHECK_EQ(std::string(event_type_name(session_events::kGlassSelected)),
                std::string("Glass.Selected"));
    DG_CHECK_EQ(std::string(event_type_name(session_events::kGlassSelectedFam)),
                std::string("Glass.Selected.Fam"));
    DG_CHECK_EQ(std::string(event_type_name(session_events::kGlassReturnToDeck)),
                std::string("Glass.ReturnToDeck"));
    DG_CHECK_EQ(std::string(event_type_name(session_events::kTurnEnd)),
                std::string("Turn.End"));
    DG_CHECK_EQ(std::string(event_type_name(session_events::kDrank)), std::string("Drank"));
    DG_CHECK_EQ(std::string(event_type_name(session_events::kCoinFlipFinish)),
                std::string("CoinFlip.Finish"));
    DG_CHECK_EQ(std::string(event_type_name(session_events::kCoolOffFinish)),
                std::string("CoolOff.Finish"));
    DG_CHECK_EQ(std::string(event_type_name(session_events::kSkillItemHovered)),
                std::string("SkillItem.Hovered"));
    DG_CHECK_EQ(std::string(event_type_name(session_events::kSkillItemUnHovered)),
                std::string("SkillItem.UnHovered"));
    DG_CHECK_EQ(std::string(event_type_name(session_events::kSkillItemSelected)),
                std::string("SkillItem.Selected"));
    DG_CHECK_EQ(std::string(event_type_name(session_events::kInputNext)),
                std::string("Input.Next"));
    DG_CHECK_EQ(std::string(event_type_name(session_events::kInputDown)),
                std::string("Input.Down"));
    DG_CHECK_EQ(std::string(event_type_name(session_events::kInputUp)), std::string("Input.Up"));
    DG_CHECK_EQ(std::string(event_type_name(session_events::kInputRight)),
                std::string("Input.Right"));
    DG_CHECK_EQ(std::string(event_type_name(session_events::kInputLeft)),
                std::string("Input.Left"));
    DG_CHECK_EQ(std::string(event_type_name(session_events::kInputInteract)),
                std::string("Input.Interact"));
    DG_CHECK_EQ(std::string(event_type_name(session_events::kGameOverRetry)),
                std::string("GameOver.Retry"));
    DG_CHECK_EQ(std::string(event_type_name(session_events::kGameOverTitle)),
                std::string("GameOver.Title"));
    DG_CHECK_EQ(std::string(event_type_name(session_events::kReroll)), std::string("Reroll"));
    DG_CHECK_EQ(std::string(event_type_name(session_events::kCoinFlipPressed)),
                std::string("BustPlayer.CoinFlip.Pressed"));
    // Cross-branch event-id uniqueness guard (a57 integration review): session
    // events must not alias each other or the reused core menu events. 1022 is
    // intentionally unused here (reserved for F5 kGameOverSkipGrowth), so the
    // coin-flip press lives at 1023.
    {
        const dg::core::EventType ids[] = {
            session_events::kShuffleStart,
            session_events::kShuffleEnd,
            session_events::kSkillMovieEnd,
            session_events::kGlassSelected,
            session_events::kGlassSelectedFam,
            session_events::kGlassReturnToDeck,
            session_events::kTurnEnd,
            session_events::kDrank,
            session_events::kCoinFlipFinish,
            session_events::kCoolOffFinish,
            session_events::kSkillItemHovered,
            session_events::kSkillItemUnHovered,
            session_events::kSkillItemSelected,
            session_events::kInputNext,
            session_events::kInputDown,
            session_events::kInputUp,
            session_events::kInputRight,
            session_events::kInputLeft,
            session_events::kInputInteract,
            session_events::kGameOverRetry,
            session_events::kGameOverTitle,
            session_events::kReroll,
            session_events::kCoinFlipPressed,
            session_events::kConfirm,
            session_events::kCancel,
            session_events::kPause,
            session_events::kQuit,
        };
        constexpr std::size_t count = sizeof(ids) / sizeof(ids[0]);
        for (std::size_t i = 0; i < count; ++i) {
            for (std::size_t j = i + 1; j < count; ++j) {
                DG_CHECK(ids[i] != ids[j]);
            }
        }
        DG_CHECK_EQ(session_events::kCoinFlipPressed,
                    static_cast<dg::core::EventType>(1023));
    }
    DG_CHECK_EQ(std::string(event_type_name(dg::core::event_type::kAppQuit)),
                std::string("App.Quit"));
    DG_CHECK_EQ(std::string(event_type_name(dg::core::event_type::kMenuConfirm)),
                std::string("Menu.Confirm"));
    DG_CHECK_EQ(std::string(event_type_name(dg::core::event_type::kMenuCancel)),
                std::string("Menu.Cancel"));
    DG_CHECK_EQ(std::string(event_type_name(dg::core::event_type::kMenuPause)),
                std::string("Menu.Pause"));
    DG_CHECK_EQ(std::string(event_type_name(4242u)), std::string("Unknown"));

    auto ctx = std::make_shared<SessionContext>();
    for (int i = 0; i < static_cast<int>(StateIndex::Count); ++i) {
        const StateIndex index = static_cast<StateIndex>(i);
        auto state = make_state(index, ctx);
        DG_CHECK(state != nullptr);
        if (state != nullptr) {
            DG_CHECK_EQ(std::string(state->name()), std::string(state_id(index)));
        }
    }
    DG_CHECK(make_state(StateIndex::Count, ctx) == nullptr);
    auto map_state = make_map_entry_state(ctx, "From=NewGame?");
    DG_CHECK(map_state != nullptr);
    if (map_state != nullptr) {
        DG_CHECK_EQ(std::string(map_state->name()), std::string("MapEntry"));
    }
}

DG_TEST(r15_map_entry_option_parser) {
    struct Case {
        const char* input;
        const char* from;
        MapEntryMode mode;
        const char* script;
        bool async;
    };
    const Case cases[] = {
        {"", "", MapEntryMode::Direct, "", false},
        {"From=NewGame?", "NewGame", MapEntryMode::NewGame, "CS_EVENT_000_00", true},
        {"From=Continue?", "Continue", MapEntryMode::Continue, "CS_Search_Continue", false},
        {"from=continue?", "continue", MapEntryMode::Continue, "CS_Search_Continue", false},
        {"FROM=NEWGAME?", "NEWGAME", MapEntryMode::NewGame, "CS_EVENT_000_00", true},
        {"?From=Continue?", "Continue", MapEntryMode::Continue, "CS_Search_Continue", false},
        {" From=NewGame?extra=1", "NewGame", MapEntryMode::NewGame, "CS_EVENT_000_00", true},
        {"Foo=Bar?From=NewGame?", "NewGame", MapEntryMode::NewGame, "CS_EVENT_000_00", true},
        {"NoEquals?From=Continue?", "Continue", MapEntryMode::Continue, "CS_Search_Continue",
         false},
        {"From=Unknown?", "Unknown", MapEntryMode::Direct, "", false},
        {"From=", "", MapEntryMode::Direct, "", false},
        {"From=NewGame", "NewGame", MapEntryMode::NewGame, "CS_EVENT_000_00", true},
        {"From=NewGame?From=Continue?", "NewGame", MapEntryMode::NewGame, "CS_EVENT_000_00",
         true},
        {"From=Direct?", "Direct", MapEntryMode::Direct, "", false},
        {"Continue", "", MapEntryMode::Direct, "", false},
    };
    for (const Case& item : cases) {
        const MapEntryPlan plan = parse_map_entry_options(item.input);
        DG_CHECK_EQ(plan.from_option, std::string(item.from));
        DG_CHECK(plan.mode == item.mode);
        DG_CHECK_EQ(plan.script, std::string(item.script));
        DG_CHECK_EQ(plan.script_async, item.async);
    }
}

DG_TEST(r15_memory_services) {
    // --- Script runner: immediate vs deferred FIFO pump ---
    {
        MemoryScriptRunner immediate(true);
        int completed = 0;
        immediate.run_script("A", true, [&completed] { ++completed; });
        DG_CHECK_EQ(completed, 1);
        DG_CHECK_EQ(immediate.calls().size(), static_cast<std::size_t>(1));
        DG_CHECK_EQ(immediate.calls()[0].script, std::string("A"));
        DG_CHECK(immediate.calls()[0].async);
        DG_CHECK_EQ(immediate.pending_count(), static_cast<std::size_t>(0));
        DG_CHECK(immediate.has_call("A"));
        DG_CHECK(!immediate.has_call("B"));

        int sync_completed = 0;
        immediate.run_script("B", false, [&sync_completed] { ++sync_completed; });
        DG_CHECK_EQ(sync_completed, 1);
        DG_CHECK_EQ(immediate.calls().size(), static_cast<std::size_t>(2));
        DG_CHECK(!immediate.calls()[1].async);

        MemoryScriptRunner deferred(false);
        std::vector<std::string> order;
        deferred.run_script("X", true, [&order] { order.push_back("X"); });
        deferred.run_script("Y", true, [&order] { order.push_back("Y"); });
        deferred.run_script("S", false, [&order] { order.push_back("S"); });
        DG_CHECK_EQ(deferred.calls().size(), static_cast<std::size_t>(3));
        DG_CHECK_EQ(deferred.pending_count(), static_cast<std::size_t>(2));
        DG_CHECK_EQ(order.size(), static_cast<std::size_t>(1));
        DG_CHECK_EQ(order[0], std::string("S"));
        deferred.pump();
        DG_CHECK_EQ(order.size(), static_cast<std::size_t>(3));
        DG_CHECK_EQ(order[1], std::string("X"));
        DG_CHECK_EQ(order[2], std::string("Y"));
        DG_CHECK_EQ(deferred.pending_count(), static_cast<std::size_t>(0));
        deferred.pump();
        DG_CHECK_EQ(order.size(), static_cast<std::size_t>(3));
    }

    // --- Progress / save mirrors ---
    {
        // fix12/par03 LP residual: fresh ProgressSnapshot mirrors the original
        // BCS_PlayerProgressSubsystem ctor 0x144d11460 @0x144d11683
        // (qword +0x244 = LP=MaxLP=0, level=1, XP=0) and DT row 1 LP=0.
        // p16_agent10_lp_start_evidence.json B_LP_START.
        ProgressSnapshot defaults;
        DG_CHECK_EQ(defaults.lp, 0);
        DG_CHECK_EQ(defaults.max_lp, 0);
        DG_CHECK_EQ(defaults.player_level, 1);
        DG_CHECK_EQ(defaults.total_xp, 0);
        {
            MemoryProgressService fresh;
            DG_CHECK_EQ(fresh.get_lp(), 0);
            DG_CHECK_EQ(fresh.max_lp(), 0);
        }

        ProgressSnapshot snapshot;
        snapshot.coin = 10;
        snapshot.lp = 2;
        snapshot.max_lp = 3;
        snapshot.run_alcohol_consumed = 7;
        snapshot.fam_won = true;
        snapshot.save_exists = true;
        snapshot.difficulty = scoring::Difficulty::Normal;
        MemoryProgressService progress(snapshot);
        progress.add_coin(5);
        DG_CHECK_EQ(progress.coin(), 15);

        // StartNewGameWithDifficulty 0x144e13350 -> ResetOrTransitionCore
        // 0x144e106f0: XP=0 -> CalcLevelForXP(0)=1 -> ApplyLevelRow row 1
        // LP=0 -> LP=MaxLP=0 (no extra LP write, no initial_lp=3 constant).
        progress.start_new_game_with_difficulty(scoring::Difficulty::Hard);
        DG_CHECK(progress.difficulty() == scoring::Difficulty::Hard);
        DG_CHECK(progress.b_start_new_game());
        DG_CHECK_EQ(progress.get_lp(), 0);
        DG_CHECK_EQ(progress.max_lp(), 0);
        DG_CHECK_EQ(progress.player_level(), 1);
        DG_CHECK_EQ(progress.get_run_alcohol_consumed(), 0);
        DG_CHECK(!progress.fam_won());
        DG_CHECK_EQ(progress.new_game_count(), 1);

        progress.prepare_normal_continue_from_title();
        DG_CHECK(progress.difficulty() == scoring::Difficulty::Normal);
        DG_CHECK(!progress.b_start_new_game());
        DG_CHECK_EQ(progress.continue_count(), 1);

        progress.set_lp(1);
        progress.set_max_lp(3);
        progress.set_run_alcohol_consumed(9);
        // Original 0x144e0d530: first MarkFamWon sets bFamWon (+0x1b8) and
        // returns TRUE; a second call sees it set and returns FALSE.
        DG_CHECK(progress.mark_fam_won());
        DG_CHECK(progress.fam_won());
        DG_CHECK(!progress.mark_fam_won());
        progress.reset_progress_for_new_game();
        // ResetProgressForNewGame 0x144d273e0 -> ResetOrTransitionCore reset
        // path recomputes level from saved XP and applies the row LP.
        DG_CHECK_EQ(progress.get_lp(), 0);
        DG_CHECK_EQ(progress.max_lp(), 0);
        DG_CHECK_EQ(progress.player_level(), 1);
        DG_CHECK_EQ(progress.get_run_alcohol_consumed(), 0);
        DG_CHECK(!progress.fam_won());
        DG_CHECK_EQ(progress.reset_count(), 1);

        progress.set_total_xp_and_level(0, 1);
        progress.set_difficulty(scoring::Difficulty::Normal);
        const int total = progress.add_battle_xp(50);
        DG_CHECK_EQ(total, 50);
        DG_CHECK_EQ(progress.total_xp(), 50);
        DG_CHECK_EQ(progress.player_level(),
                    scoring::player_level_for_total_xp(scoring::Difficulty::Normal, 50));

        progress.achieve_ending(1);
        progress.achieve_ending(1);
        progress.achieve_ending(2);
        DG_CHECK_EQ(progress.achieved_endings().size(), static_cast<std::size_t>(2));
        if (progress.achieved_endings().size() == 2) {
            DG_CHECK_EQ(progress.achieved_endings()[0], 1);
            DG_CHECK_EQ(progress.achieved_endings()[1], 2);
        }
        progress.async_save_data();
        DG_CHECK_EQ(progress.save_count(), 1);
        progress.set_b_start_new_game(true);
        DG_CHECK(progress.b_start_new_game());
        progress.set_save_exists(true);
        DG_CHECK(progress.does_save_data_exist());
        progress.set_save_exists(false);
        DG_CHECK(!progress.does_save_data_exist());
        progress.set_b_level_advanced_on_this_start(true);
        DG_CHECK(progress.b_level_advanced_on_this_start());
    }

    // --- Presentation, search mode, navigation and game-menu sinks ---
    {
        MemoryPresentationService pres;
        pres.show_widget("W");
        pres.hide_widget("H");
        pres.out_coin_ui("WB_MainGame");
        pres.set_text("T", "V");
        pres.play_audio("A");
        pres.play_sequence("S");
        pres.set_camera_mode("Near");
        pres.start_camera_fade(0.5);
        pres.update_coin_display(25, 15);
        pres.set_draw_cards(3);
        scoring::ChoiceDialogModel dialog;
        dialog.left_text_key = "L";
        dialog.right_text_key = "R";
        dialog.use_money = false;
        dialog.retry_text_resolved = true;
        pres.show_choice_dialog(dialog);
        DG_CHECK_EQ(pres.events().size(), static_cast<std::size_t>(11));
        DG_CHECK_EQ(pres.count("show_widget"), 1);
        DG_CHECK_EQ(pres.count("hide_widget"), 1);
        DG_CHECK_EQ(pres.count("out_coin_ui"), 1);
        DG_CHECK(pres.has("out_coin_ui", "WB_MainGame"));
        DG_CHECK_EQ(pres.count("sequence"), 1);
        DG_CHECK(pres.has("set_text", "T=V"));
        DG_CHECK(pres.has("audio", "A"));
        DG_CHECK(pres.has("sequence", "S"));
        DG_CHECK(pres.has("camera_mode", "Near"));
        DG_CHECK(pres.has("camera_fade", "0.50"));
        DG_CHECK(pres.has("coin_display", "old=25 new=15"));
        DG_CHECK(pres.has("draw_cards", "3"));
        DG_CHECK(pres.has("choice_dialog",
                          "left=L right=R use_money=false retry_text_resolved=true"));
    }
    {
        MemorySearchModeService search;
        search.start(true, false);
        DG_CHECK_EQ(search.calls().size(), static_cast<std::size_t>(1));
        if (!search.calls().empty()) {
            DG_CHECK(search.calls()[0].arg_a);
            DG_CHECK(!search.calls()[0].arg_b);
        }
        MemoryMapNavigationService nav;
        nav.open_level_by_soft_object_ptr("/Map", true, "From=NewGame?");
        DG_CHECK_EQ(nav.requests().size(), static_cast<std::size_t>(1));
        if (!nav.requests().empty()) {
            DG_CHECK_EQ(nav.requests()[0].map_path, std::string("/Map"));
            DG_CHECK(nav.requests()[0].absolute);
            DG_CHECK_EQ(nav.requests()[0].options, std::string("From=NewGame?"));
        }
        MemoryGameMenuService menu;
        menu.open_game_menu();
        DG_CHECK_EQ(menu.open_count(), 1);
    }
}

DG_TEST(r15_default_policies_and_rig_merge) {
    auto progress = std::make_shared<MemoryProgressService>();
    SessionContext ctx;
    ctx.progress = progress;
    const SessionPolicies policies = default_session_policies();
    // Three documented advisory seams remain, plus the F6-recovered G10
    // retry_open_level_options default (still overridable) and the observer;
    // the six recovered b05 policies were removed in p15.
    DG_CHECK(policies.suggest_rules_fast_path && !policies.suggest_rules_fast_path(ctx));
    DG_CHECK(policies.accept_fam_rule_suggestion &&
             policies.accept_fam_rule_suggestion(ctx, 1));
    DG_CHECK(policies.accept_fam_rule_suggestion &&
             !policies.accept_fam_rule_suggestion(ctx, 0));
    // p07 U16 GetRetryOpenLevelOptions: non-challenge default is From=NewGame?;
    // challenge mode resolves to empty.
    DG_CHECK(policies.retry_open_level_options &&
             policies.retry_open_level_options(ctx) == "From=NewGame?");
    ctx.challenge_choice_only = true;
    DG_CHECK(policies.retry_open_level_options(ctx).empty());
    ctx.challenge_choice_only = false;
    // F6 (agent-22): full 32-row truth table from the original Shipping exe
    // bytes (tools/parity/fix12_agent22_retry_open_level_options.py):
    // subsystem_present, challenge(+0x3f0==1), continue(+0x1b7), +0x1d4, +0x1b5
    // -> From=NewGame? 17, From=Continue? 4, "" 11.
    {
        SessionContext rctx;
        int count_new = 0;
        int count_continue = 0;
        int count_empty = 0;
        for (int mask = 0; mask < 32; ++mask) {
            rctx.retry_has_game_instance = true;
            rctx.retry_subsystem_present = (mask & 0x10) != 0;
            rctx.retry_challenge_flag_3f0 = (mask & 0x08) ? 1 : 0;
            rctx.retry_continue_flag_1b7 = (mask & 0x04) != 0;
            rctx.retry_block_flag_1d4 = (mask & 0x02) != 0;
            rctx.retry_block_flag_1b5 = (mask & 0x01) != 0;
            rctx.retry_demo_build = false;
            rctx.challenge_choice_only = false;
            const std::string out = policies.retry_open_level_options(rctx);
            if (out == "From=NewGame?") {
                ++count_new;
            } else if (out == "From=Continue?") {
                ++count_continue;
            } else if (out.empty()) {
                ++count_empty;
            } else {
                DG_CHECK(false);
            }
        }
        DG_CHECK_EQ(count_new, 17);
        DG_CHECK_EQ(count_continue, 4);
        DG_CHECK_EQ(count_empty, 11);
    }
    {
        // F6 precedence edge cases from the original impl bytes.
        DG_CHECK_EQ(ctx.retry_has_game_instance, true);
        DG_CHECK_EQ(ctx.retry_subsystem_present, true);
        DG_CHECK_EQ(ctx.retry_challenge_flag_3f0, 0);
        DG_CHECK(!ctx.retry_continue_flag_1b7);
        DG_CHECK(!ctx.retry_block_flag_1d4);
        DG_CHECK(!ctx.retry_block_flag_1b5);
        DG_CHECK(!ctx.retry_demo_build);
        SessionContext rctx;
        DG_CHECK_EQ(policies.retry_open_level_options(rctx), std::string("From=NewGame?"));
        // ChallengeCheck 0x144e0c370 cmp byte [rbx+0x3f0],1: only exactly 1.
        rctx.retry_challenge_flag_3f0 = 2;
        DG_CHECK_EQ(policies.retry_open_level_options(rctx), std::string("From=NewGame?"));
        rctx.retry_challenge_flag_3f0 = 1;
        DG_CHECK(policies.retry_open_level_options(rctx).empty());
        // Challenge beats continue (+0x1b7) and block bytes (+0x1d4/+0x1b5).
        rctx.retry_continue_flag_1b7 = true;
        rctx.retry_block_flag_1d4 = true;
        rctx.retry_block_flag_1b5 = true;
        DG_CHECK(policies.retry_open_level_options(rctx).empty());
        // Continue (+0x1b7) is checked before block bytes +0x1d4/+0x1b5.
        rctx.retry_challenge_flag_3f0 = 0;
        DG_CHECK_EQ(policies.retry_open_level_options(rctx), std::string("From=Continue?"));
        // Block bytes alone resolve to the empty option string.
        rctx.retry_continue_flag_1b7 = false;
        DG_CHECK(policies.retry_open_level_options(rctx).empty());
        rctx.retry_block_flag_1d4 = false;
        DG_CHECK(policies.retry_open_level_options(rctx).empty());
        rctx.retry_block_flag_1b5 = false;
        DG_CHECK_EQ(policies.retry_open_level_options(rctx), std::string("From=NewGame?"));
        // Missing GI or subsystem short-circuits to From=NewGame?.
        rctx.retry_challenge_flag_3f0 = 1;
        rctx.retry_continue_flag_1b7 = true;
        rctx.retry_has_game_instance = false;
        DG_CHECK_EQ(policies.retry_open_level_options(rctx), std::string("From=NewGame?"));
        rctx.retry_has_game_instance = true;
        rctx.retry_subsystem_present = false;
        DG_CHECK_EQ(policies.retry_open_level_options(rctx), std::string("From=NewGame?"));
        // ShippingDemoFlag 0x144480680 is false in Shipping; when modelled
        // true (demo build) ChallengeCheck is bypassed -> NewGame path here.
        rctx.retry_subsystem_present = true;
        rctx.retry_continue_flag_1b7 = false;
        rctx.retry_demo_build = true;
        DG_CHECK_EQ(policies.retry_open_level_options(rctx), std::string("From=NewGame?"));
        // bChallengeChoiceOnly forces the challenge path (+0x3f0 treated as 1).
        rctx.retry_demo_build = false;
        rctx.retry_challenge_flag_3f0 = 0;
        rctx.challenge_choice_only = true;
        DG_CHECK(policies.retry_open_level_options(rctx).empty());
    }
    DG_CHECK(policies.retry_text_override_key && policies.retry_text_override_key(ctx).empty());
    DG_CHECK(policies.retry_text_hidden && !policies.retry_text_hidden(ctx));
    DG_CHECK(!policies.on_state_entered);

    // Recovered deterministic twister/RNG/handler inputs default to the
    // standard T05 / T07 / T18 / T25 branches.
    DG_CHECK(!ctx.glass_twice_player_tag);
    DG_CHECK(!ctx.glass_skip_player_tag);
    DG_CHECK(!ctx.glass_twice_fam_tag);
    DG_CHECK(ctx.glass_is_selected_by_player_and_bartender);
    DG_CHECK_EQ(ctx.coin_flip_rand_result, 6);
    DG_CHECK(!ctx.coin_flip_fix_result_front);
    // fix12 F4: WB_CoinFlipResult.CoinFlipResult comes from RandomBool()
    // (ctx.rng) unless the host fixes it with bust_coin_flip_fix_result.
    DG_CHECK(!ctx.bust_coin_flip_fix_result);
    DG_CHECK(!ctx.bust_coin_flip_result);
    DG_CHECK(!ctx.start_game_phase_finished_opening);

    SessionDependencies deps;
    deps.policies.suggest_rules_fast_path = [](const SessionContext&) { return true; };
    Rig rig(std::move(deps));
    const SessionPolicies& merged = rig.ctx().policies;
    DG_CHECK(merged.suggest_rules_fast_path && merged.suggest_rules_fast_path(rig.ctx()));
    DG_CHECK(merged.accept_fam_rule_suggestion &&
             merged.accept_fam_rule_suggestion(rig.ctx(), 1));
    DG_CHECK(merged.retry_open_level_options &&
             merged.retry_open_level_options(rig.ctx()) == "From=NewGame?");
    DG_CHECK(merged.retry_text_override_key &&
             merged.retry_text_override_key(rig.ctx()).empty());
    DG_CHECK(merged.retry_text_hidden && !merged.retry_text_hidden(rig.ctx()));
    DG_CHECK(!merged.on_state_entered);
    DG_CHECK_EQ(rig.ctx().rng_seed, 20261229ULL);
    // Fresh subsystem ctor 0x144d11460 @0x144d11683: LP(+0x244)=MaxLP(+0x248)=0.
    DG_CHECK_EQ(rig.progress->get_lp(), 0);
    DG_CHECK(!rig.ctx().unlocked_drinks.empty());
    DG_CHECK(rig.scripts != nullptr);
    DG_CHECK(rig.progress != nullptr);
    DG_CHECK(rig.presentation != nullptr);
    DG_CHECK(rig.search_mode != nullptr);
    DG_CHECK(rig.navigation != nullptr);
    DG_CHECK(rig.game_menu != nullptr);
}

DG_TEST(r15_title_handoff_helpers) {
    Rig rig;
    const std::string new_game = begin_new_game_from_title(rig.ctx(), scoring::Difficulty::Hard);
    DG_CHECK_EQ(new_game, std::string("From=NewGame?"));
    DG_CHECK(rig.progress->difficulty() == scoring::Difficulty::Hard);
    DG_CHECK(rig.progress->b_start_new_game());
    DG_CHECK_EQ(rig.progress->new_game_count(), 1);
    DG_CHECK(trace_has(rig.ctx(), "title_new_game", "Title", "difficulty=Hard"));
    DG_CHECK(trace_has(rig.ctx(), "title_new_game", "Title", "bStartNewGame=true"));
    const MapEntryPlan parsed_new = parse_map_entry_options(new_game);
    DG_CHECK(parsed_new.mode == MapEntryMode::NewGame);
    DG_CHECK_EQ(parsed_new.script, std::string("CS_EVENT_000_00"));

    const std::string cont = begin_continue_from_title(rig.ctx());
    DG_CHECK_EQ(cont, std::string("From=Continue?"));
    DG_CHECK(rig.progress->difficulty() == scoring::Difficulty::Normal);
    DG_CHECK(!rig.progress->b_start_new_game());
    DG_CHECK_EQ(rig.progress->continue_count(), 1);
    DG_CHECK(trace_has(rig.ctx(), "title_continue", "Title",
                       "PrepareNormalContinueFromTitle"));
    const MapEntryPlan parsed_cont = parse_map_entry_options(cont);
    DG_CHECK(parsed_cont.mode == MapEntryMode::Continue);
    DG_CHECK_EQ(parsed_cont.script, std::string("CS_Search_Continue"));
}

DG_TEST(r15_trace_format_and_hash) {
    DG_CHECK_EQ(MainGameSession::hash_trace({}), std::string("cbf29ce484222325"));
    std::vector<SessionTraceEntry> trace;
    SessionTraceEntry enter;
    enter.tick = 5;
    enter.sequence = 1;
    enter.action = "enter";
    enter.state = "Start";
    trace.push_back(enter);
    SessionTraceEntry transition;
    transition.tick = 7;
    transition.sequence = 2;
    transition.action = "transition";
    transition.state = "Start";
    transition.detail = "to=PlayDrinkToBoard T01";
    trace.push_back(transition);

    const std::string formatted = MainGameSession::format_trace(trace);
    DG_CHECK_EQ(formatted,
                std::string("1|5|enter|Start\n2|7|transition|Start|to=PlayDrinkToBoard T01"));
    std::uint64_t hash = 14695981039346656037ULL;
    for (const unsigned char ch : formatted) {
        hash ^= static_cast<std::uint64_t>(ch);
        hash *= 1099511628211ULL;
    }
    std::ostringstream oss;
    oss << std::hex << std::setw(16) << std::setfill('0') << hash;
    DG_CHECK_EQ(MainGameSession::hash_trace(trace), oss.str());
}

// fix12c F6 witness table: the full GetRetryOpenLevelOptions truth table over
// every has_gi/subsystem/challenge/continue/+0x1d4/+0x1b5 combination, plus
// raw-byte edges (ChallengeCheck 0x144e0c370 compares byte +0x3f0 == 1;
// continue/+0x1d4/+0x1b5 test the low byte), ShippingDemoFlag=0x144480680
// bypass, bChallengeChoiceOnly forcing, and the rec_scoring / scoring_ui
// duplicate implementations and SessionContext default policy agreeing on
// every row. Anchors: impl 0x144e65a70..0x144e65be6, thunk 0x144d208e0,
// ChallengeCheck 0x144e0c370, demo byte 0x144480680 (false in Shipping).
DG_TEST(fix12c_f6_retry_open_level_witness_table) {
    auto expected = [](bool has_gi, bool has_subsystem,
                       long long challenge_flag_3f0,
                       long long continue_flag_1b7, long long flag_1d4,
                       long long flag_1b5,
                       bool demo_build) -> std::string {
        if (!has_gi || !has_subsystem) return "From=NewGame?";
        if (!demo_build && (challenge_flag_3f0 & 0xFF) == 1) return "";
        if ((continue_flag_1b7 & 0xFF) != 0) return "From=Continue?";
        if ((flag_1d4 & 0xFF) != 0 || (flag_1b5 & 0xFF) != 0) return "";
        return "From=NewGame?";
    };
    const SessionPolicies policies = default_session_policies();
    DG_CHECK(static_cast<bool>(policies.retry_open_level_options));

    int checked = 0;
    int count_new = 0;
    int count_continue = 0;
    int count_empty = 0;
    for (int has_gi = 0; has_gi < 2; ++has_gi) {
        for (int mask = 0; mask < 32; ++mask) {
            const bool subsystem = (mask & 0x10) != 0;
            const long long challenge = (mask & 0x08) ? 1 : 0;
            const long long cont = (mask & 0x04) ? 1 : 0;
            const long long block1d4 = (mask & 0x02) ? 1 : 0;
            const long long block1b5 = (mask & 0x01) ? 1 : 0;
            const std::string want =
                expected(has_gi != 0, subsystem, challenge, cont, block1d4,
                         block1b5, false);
            if (want == "From=NewGame?") {
                ++count_new;
            } else if (want == "From=Continue?") {
                ++count_continue;
            } else {
                ++count_empty;
            }
            DG_CHECK_EQ(rec_scoring::get_retry_open_level_options(
                            has_gi != 0, subsystem, challenge, cont, block1d4,
                            block1b5, false),
                        want);
            DG_CHECK_EQ(ui_rec::get_retry_open_level_options(
                            has_gi != 0, subsystem,
                            static_cast<std::int32_t>(challenge),
                            static_cast<std::int32_t>(cont),
                            static_cast<std::int32_t>(block1d4),
                            static_cast<std::int32_t>(block1b5), false),
                        want);
            SessionContext ctx;
            ctx.retry_has_game_instance = has_gi != 0;
            ctx.retry_subsystem_present = subsystem;
            ctx.retry_challenge_flag_3f0 = static_cast<int>(challenge);
            ctx.retry_continue_flag_1b7 = cont != 0;
            ctx.retry_block_flag_1d4 = block1d4 != 0;
            ctx.retry_block_flag_1b5 = block1b5 != 0;
            ctx.retry_demo_build = false;
            ctx.challenge_choice_only = false;
            DG_CHECK_EQ(policies.retry_open_level_options(ctx), want);
            // bChallengeChoiceOnly forces the challenge byte to 1; GI and
            // subsystem short-circuits still win over it.
            const std::string want_forced =
                expected(has_gi != 0, subsystem, 1, cont, block1d4, block1b5,
                         false);
            ctx.challenge_choice_only = true;
            DG_CHECK_EQ(policies.retry_open_level_options(ctx), want_forced);
            ++checked;
        }
    }
    DG_CHECK_EQ(checked, 64);
    DG_CHECK_EQ(count_new, 49);
    DG_CHECK_EQ(count_continue, 4);
    DG_CHECK_EQ(count_empty, 11);

    // Raw flag bytes: only the low byte participates, mirroring the original
    // byte loads/cmp byte [rbx+0x3f0],1. Low byte 1 (0x101) challenges; 0x100
    // does not; -1 (0xff) is not 1 for challenge but is non-zero for +0x1b7 /
    // +0x1d4 / +0x1b5.
    const long long raw_values[] = {-1LL, 0LL, 1LL, 2LL, 0xFFLL, 0x100LL, 0x101LL};
    int raw_checked = 0;
    for (long long v : raw_values) {
        for (bool subsystem : {false, true}) {
            for (bool demo : {false, true}) {
                const bool want_challenge = !demo && subsystem && (v & 0xFF) == 1;
                DG_CHECK_EQ(rec_scoring::challenge_check(subsystem, v, demo),
                            want_challenge);
                DG_CHECK_EQ(ui_rec::challenge_check(
                                subsystem, static_cast<std::int32_t>(v), demo),
                            want_challenge);
                for (long long c : raw_values) {
                    const std::string want =
                        expected(true, subsystem, v, c, 0, 0, demo);
                    DG_CHECK_EQ(rec_scoring::get_retry_open_level_options(
                                    true, subsystem, v, c, 0, 0, demo),
                                want);
                    DG_CHECK_EQ(ui_rec::get_retry_open_level_options(
                                    true, subsystem,
                                    static_cast<std::int32_t>(v),
                                    static_cast<std::int32_t>(c), 0, 0, demo),
                                want);
                    ++raw_checked;
                }
            }
        }
    }
    for (long long b : raw_values) {
        for (bool flag1b5 : {false, true}) {
            const long long flag1d4 = flag1b5 ? 0 : b;
            const long long flag1b5_value = flag1b5 ? b : 0;
            const std::string want =
                expected(true, true, 0, 0, flag1d4, flag1b5_value, false);
            DG_CHECK_EQ(rec_scoring::get_retry_open_level_options(
                            true, true, 0, 0, flag1d4, flag1b5_value, false),
                        want);
            DG_CHECK_EQ(ui_rec::get_retry_open_level_options(
                            true, true, 0, 0,
                            static_cast<std::int32_t>(flag1d4),
                            static_cast<std::int32_t>(flag1b5_value), false),
                        want);
            ++raw_checked;
        }
    }
    DG_CHECK_EQ(raw_checked, 210);

    // Explicit precedence witnesses: challenge > continue > block bytes.
    SessionContext ctx;
    ctx.retry_challenge_flag_3f0 = 1;
    ctx.retry_continue_flag_1b7 = true;
    ctx.retry_block_flag_1d4 = true;
    ctx.retry_block_flag_1b5 = true;
    DG_CHECK(policies.retry_open_level_options(ctx).empty());
    ctx.retry_challenge_flag_3f0 = 0;
    DG_CHECK_EQ(policies.retry_open_level_options(ctx),
                std::string("From=Continue?"));
    ctx.retry_continue_flag_1b7 = false;
    DG_CHECK(policies.retry_open_level_options(ctx).empty());
    ctx.retry_block_flag_1d4 = false;
    DG_CHECK(policies.retry_open_level_options(ctx).empty());
    ctx.retry_block_flag_1b5 = false;
    DG_CHECK_EQ(policies.retry_open_level_options(ctx),
                std::string("From=NewGame?"));
    ctx.retry_has_game_instance = false;
    ctx.retry_challenge_flag_3f0 = 1;
    ctx.retry_continue_flag_1b7 = true;
    ctx.challenge_choice_only = true;
    DG_CHECK_EQ(policies.retry_open_level_options(ctx),
                std::string("From=NewGame?"));
    ctx.retry_has_game_instance = true;
    ctx.retry_subsystem_present = false;
    DG_CHECK_EQ(policies.retry_open_level_options(ctx),
                std::string("From=NewGame?"));
    ctx.retry_subsystem_present = true;
    ctx.challenge_choice_only = false;
    ctx.retry_demo_build = true;
    DG_CHECK_EQ(policies.retry_open_level_options(ctx),
                std::string("From=Continue?"));
    DG_CHECK_EQ(rec_scoring::get_retry_open_level_options(
                    true, true, 1, 1, 0, 0, true),
                std::string("From=Continue?"));
    DG_CHECK(ui_rec::get_retry_open_level_options(true, true, 1, 1, 0, 0, true) ==
             "From=Continue?");
    std::printf(
        "fix12c_f6_witness: base_rows=%d raw_rows=%d counts new=%d "
        "continue=%d empty=%d\n",
        checked, raw_checked, count_new, count_continue, count_empty);
}

}  // namespace
