// Drunken Goddess Reflux PS4 port - recovered main-game session controller
// (originally r15; p86 conformance pass removes the host coin override, aligns
// scoring defaults with p07 recovered runtime and keeps remaining hypotheses
// behind explicit SessionPolicies; see main_game_session.h).
//
// Evidence: analysis/gameplay/state_machine.json + docs/gameplay/state_machine.md
// (task b05), pure rules from src/gameplay/bar_rules.* (g01) and
// src/gameplay/scoring.* (g02).  Every transition in this file carries its b05
// transition id (T01..T29, G06..G11) in the trace so a run can be replayed
// against the evidence table.
#include "gameplay/main_game_session.h"

#include "gameplay/p16_agent12_fam_session.h"
#include "gameplay/p16_agent37_fam_session.h"
#include "gameplay/p87_agent43_fam_level_state.h"
#include "gameplay/story_script_runner.h"

#include <algorithm>
#include <iomanip>
#include <optional>
#include <sstream>
#include <utility>

namespace dg::gameplay::session {

namespace fam_session = p16_agent12;
namespace fam_session_a37 = p16_agent37;
namespace fam_level = dg::gameplay::fam::p87_agent43;
namespace rec_scoring = scoring::recovered;

// ---------------------------------------------------------------------------
// Names / evidence tables
// ---------------------------------------------------------------------------

std::string_view event_type_name(dg::core::EventType type) {
    switch (type) {
    case session_events::kShuffleStart: return "Shuffle.Start";
    case session_events::kShuffleEnd: return "Shuffle.End";
    case session_events::kSkillMovieEnd: return "Skill.Movie.End";
    case session_events::kGlassSelected: return "Glass.Selected";
    case session_events::kGlassSelectedFam: return "Glass.Selected.Fam";
    case session_events::kGlassReturnToDeck: return "Glass.ReturnToDeck";
    case session_events::kTurnEnd: return "Turn.End";
    case session_events::kDrank: return "Drank";
    case session_events::kCoinFlipFinish: return "CoinFlip.Finish";
    case session_events::kCoolOffFinish: return "CoolOff.Finish";
    case session_events::kSkillItemHovered: return "SkillItem.Hovered";
    case session_events::kSkillItemUnHovered: return "SkillItem.UnHovered";
    case session_events::kSkillItemSelected: return "SkillItem.Selected";
    case session_events::kInputNext: return "Input.Next";
    case session_events::kInputDown: return "Input.Down";
    case session_events::kInputUp: return "Input.Up";
    case session_events::kInputRight: return "Input.Right";
    case session_events::kInputLeft: return "Input.Left";
    case session_events::kInputInteract: return "Input.Interact";
    case session_events::kGameOverRetry: return "GameOver.Retry";
    case session_events::kGameOverTitle: return "GameOver.Title";
    case session_events::kReroll: return "Reroll";
    case session_events::kCoinFlipPressed: return "BustPlayer.CoinFlip.Pressed";
    case session_events::kGameOverSkipGrowth: return "GameOver.SkipGrowth";
    case dg::core::event_type::kAppQuit: return "App.Quit";
    case dg::core::event_type::kMenuConfirm: return "Menu.Confirm";
    case dg::core::event_type::kMenuCancel: return "Menu.Cancel";
    case dg::core::event_type::kMenuPause: return "Menu.Pause";
    default: return "Unknown";
    }
}

const std::array<StateSpec, kStateCount>& state_specs() {
    static const std::array<StateSpec, kStateCount> table = {{
        {StateIndex::Start, "Start", "GA_MainGameState_Start.uasset", "/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_Start.GA_MainGameState_Start_C", "ゲーム開始:", "GA_MainGameState_PlayDrinkToBoard_C", StateIndex::PlayDrinkToBoard, 1, GamePhase::MainGameEntry, StatusCheckPhase::None, false, false, false, "", 0, {}, -99, "Start CDO StateName/Next=PlayDrinkToBoard; K[62] @1752 RunScript(CS_Battle_Start); K[64] @1793 TransitionToNextState (T01)"},
        {StateIndex::PlayDrinkToBoard, "PlayDrinkToBoard", "GA_MainGameState_PlayDrinkToBoard.uasset", "/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_PlayDrinkToBoard.GA_MainGameState_PlayDrinkToBoard_C", "酒デッキを選択:", "GA_MainGameState_ShuffleDrinksOnBoard_C", StateIndex::ShuffleDrinksOnBoard, 2, GamePhase::MainGameTurn, StatusCheckPhase::None, false, false, false, "", 10, {"Bacchus.MainGame.State.PlayDrinkToBoard"}, -99, "CDO Next=ShuffleDrinksOnBoard RerollCost=10 tag PlayDrinkToBoard; K[106] Bottle_Wait_Select, K[61] Confirm, K[58] Cancel; K[203] @5991 TransitionToNextState (T02)"},
        {StateIndex::ShuffleDrinksOnBoard, "ShuffleDrinksOnBoard", "GA_MainGameState_ShuffleDrinksOnBoard.uasset", "/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_ShuffleDrinksOnBoard.GA_MainGameState_ShuffleDrinksOnBoard_C", "酒をシャッフル:", "GA_MainGameState_SelectTrickCard_C", StateIndex::SelectTrickCard, 3, GamePhase::MainGameTurn, StatusCheckPhase::None, false, false, false, "", 0, {}, -99, "CDO Next=SelectTrickCard; K[76] @2893 Shuffle.Start, K[5] @130 Shuffle.End, K[27] @1093 GiveAbilityAndActivateOnceOnDirector(SelectTrickCard) (T03)"},
        {StateIndex::SelectTrickCard, "SelectTrickCard", "GA_MainGameState_SelectTrickCard.uasset", "/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_SelectTrickCard.GA_MainGameState_SelectTrickCard_C", "トリックカード選択:", "GA_MainGameState_SelectGlassPlayer_C", StateIndex::SelectGlassPlayer, 4, GamePhase::MainGameTurn, StatusCheckPhase::CardSelect, false, false, false, "", 0, {"Bacchus.MainGame.State.SelectTrickCard"}, -99, "CDO Next=SelectGlassPlayer StatusCheckPhase=CardSelect tag SelectTrickCard; K[73] Trick_Wait_Select, K[88]/K[91] Trick_Select_End, K[224] Skill.Movie.End, K[155] @4002 TransitionToNextState (T04)"},
        {StateIndex::SelectGlassPlayer, "SelectGlassPlayer", "GA_MainGameState_SelectGlassPlayer.uasset", "/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_SelectGlassPlayer.GA_MainGameState_SelectGlassPlayer_C", "グラス選択 PL:", "", StateIndex::Count, 5, GamePhase::MainGameTurn, StatusCheckPhase::GlassSelect, false, false, false, "", 0, {"Bacchus.MainGame.State.PlayerSelectGlass", "Bacchus.MainGame.Camera.Mode.Near"}, -99, "CDO StatusCheckPhase=GlassSelect tags PlayerSelectGlass+Camera.Mode.Near; K[78] Glass_Wait_Select, K[34] Glass_Selected, K[61] @2256 Glass.Selected, K[44] SelectGlassBartender (T05), K[48] self (T06)"},
        {StateIndex::SelectGlassBartender, "SelectGlassBartender", "GA_MainGameState_SelectGlassBartender.uasset", "/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_SelectGlassBartender.GA_MainGameState_SelectGlassBartender_C", "グラス選択 BT:", "", StateIndex::Count, 6, GamePhase::MainGameTurn, StatusCheckPhase::None, false, false, false, "", 0, {"Bacchus.MainGame.Camera.Mode.Near"}, -99, "CDO tag Camera.Mode.Near; K[37] GA_Fam_SelectGlass_C, K[28] @711 Glass.Selected.Fam, K[57] @1995 SelectedGlassBoth (T07), K[53] @1722 dynamic class (T08)"},
        {StateIndex::SelectedGlassBoth, "SelectedGlassBoth", "GA_MainGameState_SelectedGlassBoth.uasset", "/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_SelectedGlassBoth.GA_MainGameState_SelectedGlassBoth_C", "両グラス選択後:", "GA_MainGameState_DrawCard_C", StateIndex::DrawCard, 7, GamePhase::MainGameTurn, StatusCheckPhase::None, false, false, false, "", 0, {"Bacchus.MainGame.Camera.Mode.Near"}, -99, "CDO Next=DrawCard tag Camera.Mode.Near; K[12] @219 WaitGameplayEvent(Turn.End), K[26] @536 Send(Turn.End), K[27] @729 TransitionToNextState (T09), K[103] @2961 Cheer (T10)"},
        {StateIndex::DrawCard, "DrawCard", "GA_MainGameState_DrawCard.uasset", "/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_DrawCard.GA_MainGameState_DrawCard_C", "ドローカード:", "GA_MainGameState_SuggestChangeRules_C", StateIndex::SuggestChangeRules, 8, GamePhase::MainGameTurn, StatusCheckPhase::None, true, true, false, "", 0, {}, -99, "CDO Next=SuggestChangeRules bBlocksGameMenu=true bEndsFamSkillOnBegin=true; K[134] Skill Item Datas, K[137] Finish, K[142] HideHandCards, K[140] @4074 TransitionToNextState (T11)"},
        {StateIndex::SuggestChangeRules, "SuggestChangeRules", "GA_MainGameState_SuggestChangeRules.uasset", "/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_SuggestChangeRules.GA_MainGameState_SuggestChangeRules_C", "Fam ルール提案:", "GA_MainGameState_PlayDrinkToBoard_C", StateIndex::PlayDrinkToBoard, 9, GamePhase::MainGameTurn, StatusCheckPhase::None, false, false, false, "", 0, {"Bacchus.MainGame.State.SuggestChangeRules"}, -99, "CDO Next=PlayDrinkToBoard Fam Skill Data=DA_FamSkillItem_0001 tag SuggestChangeRules; K[9] @234 ResetFamRuleGauge+K[10] @266 (T12 fast); K[103] Idle, K[64] FamRule_CutIn, K[125] FamRule_Suggest, K[178] @5008 CoolOff.Finish, K[113] @2961 (T13 main)"},
        {StateIndex::ChoiseSkillItem, "ChoiseSkillItem", "GA_MainGameState_ChoiseSkillItem.uasset", "/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_ChoiseSkillItem.GA_MainGameState_ChoiseSkillItem_C", "LvUp報酬選択:", "GA_MainGameState_SuggestChangeRules_C", StateIndex::SuggestChangeRules, 10, GamePhase::MainGameReward, StatusCheckPhase::None, false, false, false, "", 0, {}, -99, "CDO Next=SuggestChangeRules; K[27] Wait SkillItem.Hovered, K[132] Wait SkillItem.Selected, K[80]/K[81] TotalTP==0, K[122]/K[123] ActiveSkills, K[94]/K[124]/K[129] TransitionToNextState (T14)"},
        {StateIndex::ReduceAlcohol, "ReduceAlcohol", "GA_MainGameState_ReduceAlcohol.uasset", "/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_ReduceAlcohol.GA_MainGameState_ReduceAlcohol_C", "酔い度減少:", "GA_MainGameState_PlayDrinkToBoard_C", StateIndex::PlayDrinkToBoard, 11, GamePhase::MainGameTurn, StatusCheckPhase::None, false, false, false, "", 0, {}, -99, "CDO Next=PlayDrinkToBoard; K[1] @10 TransitionToNextState (T15); secondary K[15] @302 AddCurrentTurn, K[17] @369 CoolOff.Finish when bIsFinished1stCheer"},
        {StateIndex::CustomDeck, "CustomDeck", "GA_MainGameState_CustomDeck.uasset", "/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_CustomDeck.GA_MainGameState_CustomDeck_C", "酒デッキカスタム:", "GA_MainGameState_1stCheers_C", StateIndex::FirstCheers, 12, GamePhase::MainGameTurn, StatusCheckPhase::None, false, false, false, "", 10, {}, -99, "CDO Next=1stCheers RerollCost=10; K[2] @40 SetupDrinkDeck, K[3] @72 TransitionToNextState (T16)"},
        {StateIndex::FirstCheers, "1stCheers", "GA_MainGameState_1stCheers.uasset", "/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_1stCheers.GA_MainGameState_1stCheers_C", "最初の乾杯:", "", StateIndex::Count, 13, GamePhase::MainGameFirstRound, StatusCheckPhase::None, false, false, false, "", 0, {"Bacchus.MainGame.Camera.Mode.Near"}, -99, "CDO CurrentIndex=-1 tag Camera.Mode.Near; K[84] @2400 SelectGlassBartender, K[85] @2590 K2_EndAbility (T17)"},
        {StateIndex::CoinFlip, "CoinFlip", "GA_MainGameState_CoinFlip.uasset", "/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_CoinFlip.GA_MainGameState_CoinFlip_C", "コインフリップ:", "", StateIndex::Count, 14, GamePhase::MainGameTurn, StatusCheckPhase::None, false, false, false, "", 0, {"Bacchus.MainGame.State.CoinFlip"}, -99, "CDO tag CoinFlip; K[69] @2182 CoinFlip.Finish, K[76] @2336 SelectGlassPlayer (T18), K[11] @188 dynamic class (T19)"},
        {StateIndex::Cheer, "Cheer", "GA_MainGameState_Cheer.uasset", "/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_Cheer.GA_MainGameState_Cheer_C", "乾杯:", "", StateIndex::Count, 15, GamePhase::MainGameTurn, StatusCheckPhase::None, true, false, false, "", 0, {}, -99, "CDO bBlocksGameMenu=true OnFinishCheer; K[217] CS_Battle_Cheers, K[337] CS_Battle_Judge_Start, K[25] Glass.ReturnToDeck, K[27] Drank; Busted K[12] @201 K2Node_Select -> BustPlayer/BustBartender/BustBoth (T20-T22)"},
        {StateIndex::BustPlayer, "BustPlayer", "GA_MainGameState_BustPlayer.uasset", "/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustPlayer.GA_MainGameState_BustPlayer_C", "嘔吐 PL :", "", StateIndex::Count, 16, GamePhase::MainGameResult, StatusCheckPhase::None, false, false, false, "FAM_LOSE", 0, {"Bacchus.MainGame.Camera.Mode.Near"}, -99, "CDO AchievementStatOnActivate=FAM_LOSE tag Camera.Mode.Near; K[139] GetLP, K[141] EqualEqual, K[36] GameOver (T23), K[145] SearchModeSubsystem:Start (T24); K[48] CS_EVENT_020_00, K[65] CS_Battle_Lose, K[108] @2857 Turn.End, K[110] ChoiseSkillItem (T25)"},
        {StateIndex::BustBartender, "BustBartender", "GA_MainGameState_BustBartender.uasset", "/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustBartender.GA_MainGameState_BustBartender_C", "嘔吐 BT :", "", StateIndex::Count, 17, GamePhase::MainGameResult, StatusCheckPhase::None, false, false, false, "FAM_WIN", 0, {"Bacchus.MainGame.Camera.Mode.Near"}, -99, "CDO AchievementStatOnActivate=FAM_WIN tag Camera.Mode.Near; CS_EVENT_010_00/CS_Battle_Win, CalcVictoryCoinReward/AddCoin/MarkFamWon; K[28] @875 Turn.End, K[30] @1088 ChoiseSkillItem (T26)"},
        {StateIndex::BustBoth, "BustBoth", "GA_MainGameState_BustBoth.uasset", "/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustBoth.GA_MainGameState_BustBoth_C", "嘔吐 両者:", "", StateIndex::Count, 18, GamePhase::MainGameResult, StatusCheckPhase::None, false, false, true, "", 0, {"Bacchus.MainGame.Camera.Mode.Near"}, -99, "CDO terminal tag Camera.Mode.Near; K[4] @127 RunScriptAsync(CS_Battle_Draw), K[1] @10 K2_EndAbility (T27)"},
        {StateIndex::GameOver, "GameOver", "GA_MainGameState_GameOver.uasset", "/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_GameOver.GA_MainGameState_GameOver_C", "ゲームオーバー:", "", StateIndex::Count, 19, GamePhase::GameOver, StatusCheckPhase::None, false, false, true, "", 0, {}, -99, "CDO terminal; K[2] @108 RunScriptAsync(CS_Battle_GameOver), creates WB_GameOver_C; WB_GameOver K[9]-K[32] growth/AddBattleXP/AsyncSaveData, K[40]-K[47] Retry (G10), K[49] Title Boot From=Menu? (G11)"},
        {StateIndex::Ending, "Ending", "GA_MainGameState_Ending.uasset", "/Game/Bacchus/Gameplay/MainGame/State/ED/GA_MainGameState_Ending.GA_MainGameState_Ending_C", "", "", StateIndex::Count, 20, GamePhase::Ending, StatusCheckPhase::None, false, false, true, "", 0, {}, -1, "CDO Ending ID=-1; GetDisplayText formats Name/ID; no transition calls observed (abstract template, Q2)"},
        {StateIndex::Ending_01, "Ending_01", "GA_MainGameState_Ending_01.uasset", "/Game/Bacchus/Gameplay/MainGame/State/ED/GA_MainGameState_Ending_01.GA_MainGameState_Ending_01_C", "敗北", "", StateIndex::Count, 21, GamePhase::Ending, StatusCheckPhase::None, false, false, true, "", 0, {}, 1, "CDO Ending ID=1 Ending Name=Defeat; WB_Ending_Kari runs CS_Battle_GameOver sync once, formats 'Ending ID 1', Delay(5.0), AchieveEnding(1), creates WB_GameOver directly, RemoveFromParent; no GameOver state transition (T28 is a UI/widget hook, not a state change)"},
        {StateIndex::Ending_02, "Ending_02", "GA_MainGameState_Ending_02.uasset", "/Game/Bacchus/Gameplay/MainGame/State/ED/GA_MainGameState_Ending_02.GA_MainGameState_Ending_02_C", "通常勝利", "", StateIndex::Count, 22, GamePhase::Ending, StatusCheckPhase::None, false, false, true, "", 0, {}, 2, "CDO Ending ID=2 Ending Name=Normal victory; package data/CDO-only (2 exports, no functions); Q2 hypothesis keeps the ending-family widget flow (localized message falls back to formatted ID; no GameOver state transition)"},
    }};
    return table;
}

const StateSpec& state_spec(StateIndex index) {
    const std::size_t i = static_cast<std::size_t>(index);
    if (i >= kStateCount) {
        return state_specs()[static_cast<std::size_t>(StateIndex::Start)];
    }
    return state_specs()[i];
}

const char* state_id(StateIndex index) {
    const std::size_t i = static_cast<std::size_t>(index);
    if (i >= kStateCount) {
        return "Invalid";
    }
    return state_specs()[i].id.data();
}

const char* state_name(StateIndex index) {
    switch (index) {
    case StateIndex::Start: return "Start";
    case StateIndex::PlayDrinkToBoard: return "PlayDrinkToBoard";
    case StateIndex::ShuffleDrinksOnBoard: return "ShuffleDrinksOnBoard";
    case StateIndex::SelectTrickCard: return "SelectTrickCard";
    case StateIndex::SelectGlassPlayer: return "SelectGlassPlayer";
    case StateIndex::SelectGlassBartender: return "SelectGlassBartender";
    case StateIndex::SelectedGlassBoth: return "SelectedGlassBoth";
    case StateIndex::DrawCard: return "DrawCard";
    case StateIndex::SuggestChangeRules: return "SuggestChangeRules";
    case StateIndex::ChoiseSkillItem: return "ChoiseSkillItem";
    case StateIndex::ReduceAlcohol: return "ReduceAlcohol";
    case StateIndex::CustomDeck: return "CustomDeck";
    case StateIndex::FirstCheers: return "FirstCheers";
    case StateIndex::CoinFlip: return "CoinFlip";
    case StateIndex::Cheer: return "Cheer";
    case StateIndex::BustPlayer: return "BustPlayer";
    case StateIndex::BustBartender: return "BustBartender";
    case StateIndex::BustBoth: return "BustBoth";
    case StateIndex::GameOver: return "GameOver";
    case StateIndex::Ending: return "Ending";
    case StateIndex::Ending_01: return "Ending_01";
    case StateIndex::Ending_02: return "Ending_02";
    case StateIndex::Count: break;
    }
    return "Invalid";
}

StateIndex state_index_from_id(std::string_view id) {
    if (id == "FirstCheers") {
        return StateIndex::FirstCheers;
    }
    for (const StateSpec& spec : state_specs()) {
        if (spec.id == id) {
            return spec.index;
        }
    }
    return StateIndex::Count;
}

const char* game_phase_name(GamePhase phase) {
    switch (phase) {
    case GamePhase::MainGameEntry: return "main_game_entry";
    case GamePhase::MainGameTurn: return "main_game_turn";
    case GamePhase::MainGameReward: return "main_game_reward";
    case GamePhase::MainGameFirstRound: return "main_game_first_round";
    case GamePhase::MainGameResult: return "main_game_result";
    case GamePhase::GameOver: return "game_over";
    case GamePhase::Ending: return "ending";
    }
    return "unknown";
}

const char* status_check_phase_name(StatusCheckPhase phase) {
    switch (phase) {
    case StatusCheckPhase::None: return "None";
    case StatusCheckPhase::CardSelect: return "CardSelect";
    case StatusCheckPhase::GlassSelect: return "GlassSelect";
    case StatusCheckPhase::HandCheck: return "HandCheck";
    }
    return "None";
}

const char* transition_confidence_name(TransitionConfidence value) {
    switch (value) {
    case TransitionConfidence::Confirmed: return "confirmed";
    case TransitionConfidence::ConfirmedCallHypothesizedCondition:
        return "confirmed_call/hypothesized_condition";
    case TransitionConfidence::Hypothesized: return "hypothesized";
    case TransitionConfidence::ConfirmedCallPartialGuard: return "confirmed_call_partial_guard";
    case TransitionConfidence::BlockedReclassified: return "blocked_reclassified";
    case TransitionConfidence::ConfirmedDevPath: return "confirmed_dev_path";
    }
    return "hypothesized";
}

const std::array<TransitionSpec, 42>& transition_specs() {
    static const std::array<TransitionSpec, 42> table = {{
        {"T01", "Start", "PlayDrinkToBoard", StateIndex::Start, StateIndex::PlayDrinkToBoard, TransitionConfidence::Confirmed, "Start ability init/run completes (CS_Battle_Start run)", "NextStateAbilityClass default = GA_MainGameState_PlayDrinkToBoard_C", "GA_MainGameState_Start ExecuteUbergraph K[62] @1752 RunScript(CS_Battle_Start); K[64] @1793 TransitionToNextState; CDO NextStateAbilityClass", "TransitionToNextState (NextStateAbilityClass)"},
        {"T02", "PlayDrinkToBoard", "ShuffleDrinksOnBoard", StateIndex::PlayDrinkToBoard, StateIndex::ShuffleDrinksOnBoard, TransitionConfidence::Confirmed, "Drink placement/selection accepted", "NextStateAbilityClass default = GA_MainGameState_ShuffleDrinksOnBoard_C", "GA_MainGameState_PlayDrinkToBoard ExecuteUbergraph K[203] @5991 TransitionToNextState; K[106] @3263 RunScript(CS_Battle_Bottle_Wait_Select); K[58]/K[61] Cancel/Confirm scripts; CDO NextStateAbilityClass", "TransitionToNextState (Accept -> NextStateAbilityClass)"},
        {"T03", "ShuffleDrinksOnBoard", "SelectTrickCard", StateIndex::ShuffleDrinksOnBoard, StateIndex::SelectTrickCard, TransitionConfidence::Confirmed, "Board shuffle animation/events finish", "Unconditional at end of shuffle flow", "GA_MainGameState_ShuffleDrinksOnBoard ExecuteUbergraph K[27] @1093 GiveAbilityAndActivateOnceOnDirector(GA_MainGameState_SelectTrickCard_C); K[22] @1004 K2_EndAbility; K[5]/K[76] SendGameplayEventToAll", "GiveAbilityAndActivateOnceOnDirector(SelectTrickCard)"},
        {"T04", "SelectTrickCard", "SelectGlassPlayer", StateIndex::SelectTrickCard, StateIndex::SelectGlassPlayer, TransitionConfidence::Confirmed, "Trick card selection phase ends", "NextStateAbilityClass default = GA_MainGameState_SelectGlassPlayer_C", "GA_MainGameState_SelectTrickCard ExecuteUbergraph K[155] @4002 TransitionToNextState; K[88]/K[91] RunScript(CS_Battle_Trick_Select_End); K[73] RunScript(CS_Battle_Trick_Wait_Select); CDO NextStateAbilityClass", "TransitionToNextState (NextStateAbilityClass)"},
        {"T05", "SelectGlassPlayer", "SelectGlassBartender", StateIndex::SelectGlassPlayer, StateIndex::SelectGlassBartender, TransitionConfidence::Confirmed, "Player glass selection resolved", "Standard player-select branch (alternative is self re-entry T06)", "GA_MainGameState_SelectGlassPlayer ExecuteUbergraph K[44] @1548 GiveAbilityAndActivateOnceWithEventData(GA_MainGameState_SelectGlassBartender_C); K[45] @1738 K2_EndAbility; K[61] @2256 SendGameplayEventToAll(Bacchus.Event.Glass.Selected)", "GiveAbilityAndActivateOnceWithEventData(SelectGlassBartender)"},
        {"T06", "SelectGlassPlayer", "SelectGlassPlayer", StateIndex::SelectGlassPlayer, StateIndex::SelectGlassPlayer, TransitionConfidence::Confirmed, "Repeated/alternate player glass selection", "Branch alternative to T05 (e.g. reverse glass select / second pick); exact predicate not decoded", "GA_MainGameState_SelectGlassPlayer ExecuteUbergraph K[48] @1773 GiveAbilityAndActivateOnceWithEventData(GA_MainGameState_SelectGlassPlayer_C); K[49] @1963 K2_EndAbility", "HasGameplayTag(Twice.Player)@1753 -> GiveAbilityAndActivateOnceWithEventData(SelectGlassPlayer_C,Level=1) (Skip.Player fast path -> T05)"},
        {"T07", "SelectGlassBartender", "SelectedGlassBoth", StateIndex::SelectGlassBartender, StateIndex::SelectedGlassBoth, TransitionConfidence::Confirmed, "Both player and bartender have selected", "IsSelectedByPlayerAndBartender (helper call observed in function flow)", "GA_MainGameState_SelectGlassBartender ExecuteUbergraph K[57] @1995 GiveAbilityAndActivateOnceWithEventData(GA_MainGameState_SelectedGlassBoth_C); K[37] @1076 GA_Fam_SelectGlass_C; K[28] @711 SendGameplayEventToAll(Bacchus.Event.Glass.Selected.Fam)", "GiveAbilityAndActivateOnceWithEventData (IsSelectedByPlayerAndBartender)"},
        {"T08", "SelectGlassBartender", "SelectGlassPlayer", StateIndex::SelectGlassBartender, StateIndex::SelectGlassPlayer, TransitionConfidence::Confirmed, "Only one side selected / re-open player selection", "Target class read from Temp_class_Variable; SelectGlassPlayer_C is the only other state class constant in function scope besides SelectedGlassBoth_C", "GA_MainGameState_SelectGlassBartender ExecuteUbergraph K[53] @1722 GiveAbilityAndActivateOnceWithEventData (no direct class const on line); class constants at K[37] GA_Fam_SelectGlass_C, K[48]/K[57] SelectedGlassBoth_C, K[51] SelectGlassPlayer_C; K[54] @1956 K2_EndAbility", "SelectGlassBartender: Twice.Fam loop -> Skip.Player -> IsSelectedByPlayerAndBartender switch@1722 -> SelectGlassPlayer_C K[53]"},
        {"T09", "SelectedGlassBoth", "DrawCard", StateIndex::SelectedGlassBoth, StateIndex::DrawCard, TransitionConfidence::Confirmed, "Bacchus.Event.Turn.End handled after post-selection choreography", "NextStateAbilityClass default = GA_MainGameState_DrawCard_C; WaitGameplayEvent Turn.End then re-Send Turn.End", "GA_MainGameState_SelectedGlassBoth ExecuteUbergraph K[12] @219 WaitGameplayEvent(Bacchus.Event.Turn.End); K[26] @536 SendGameplayEventToAll(Bacchus.Event.Turn.End); K[27] @729 TransitionToNextState; CDO NextStateAbilityClass", "TransitionToNextState (Wait Turn.End -> Send Turn.End)"},
        {"T10", "SelectedGlassBoth", "Cheer", StateIndex::SelectedGlassBoth, StateIndex::Cheer, TransitionConfidence::Confirmed, "Glass return/cheer choreography point (After Cheer / Start Return Glass to Center / timeline callbacks)", "Exact branch condition not decoded; Cheer activation call is present in ubergraph", "GA_MainGameState_SelectedGlassBoth ExecuteUbergraph K[103] @2961 GiveAbilityAndActivateOnceWithEventData(GA_MainGameState_Cheer_C); entry points After Cheer @2315, Start Return Glass to Center @3041, ToEnd @3031, timeline callbacks @1558/@1975", "WaitDelay(0.2) -> OnFinish_1A2F@3213 -> GiveAbilityAndActivateOnceWithEventData(Cheer_C)@2961 (unconditional T10)"},
        {"T11", "DrawCard", "SuggestChangeRules", StateIndex::DrawCard, StateIndex::SuggestChangeRules, TransitionConfidence::Confirmed, "Card draw/discard finished and skill-item loop drained", "NextStateAbilityClass default = GA_MainGameState_SuggestChangeRules_C; bBlocksGameMenu=true, bEndsFamSkillOnBegin=true during DrawCard", "GA_MainGameState_DrawCard ExecuteUbergraph K[140] @4074 TransitionToNextState; K[134] @3988 Array_IsNotEmpty(Skill Item Datas); K[137] @4058 Finish; K[142] @4085 HideHandCards; CDO NextStateAbilityClass", "TransitionToNextState (NextStateAbilityClass)"},
        {"T12", "SuggestChangeRules", "PlayDrinkToBoard", StateIndex::SuggestChangeRules, StateIndex::PlayDrinkToBoard, TransitionConfidence::ConfirmedCallPartialGuard, "Fast path: no rule suggestion needed / gauge reset path", "Path containing ResetFamRuleGauge at K[9]; predicate not fully decoded", "GA_MainGameState_SuggestChangeRules ExecuteUbergraph K[9] @234 ResetFamRuleGauge; K[10] @266 TransitionToNextState; CDO NextStateAbilityClass=GA_MainGameState_PlayDrinkToBoard_C", "policy.suggest_rules_fast_path (recovered BooleanOR(IsFamRuleGaugeFull,ForceSuggest) predicate; helper native bodies open)"},
        {"T13", "SuggestChangeRules", "PlayDrinkToBoard", StateIndex::SuggestChangeRules, StateIndex::PlayDrinkToBoard, TransitionConfidence::Confirmed, "Fam rule proposal flow completes (cut-in / suggest / idle animation)", "Main path containing PlayFamAnimaiton Idle, CS_Battle_FamRule_CutIn, CS_Battle_FamRule_Suggest, SendGameplayEventToAll(CoolOff.Finish)", "GA_MainGameState_SuggestChangeRules ExecuteUbergraph K[103] @2641 PlayFamAnimaiton(Idle); K[113] @2961 TransitionToNextState; K[64] @1740 RunScriptAsync(CS_Battle_FamRule_CutIn); K[125] @3354 RunScript(CS_Battle_FamRule_Suggest); K[178] @5008 SendGameplayEventToAll(CoolOff.Finish)", "policy.suggest_rules_fast_path + policy.accept_fam_rule_suggestion"},
        {"T14", "ChoiseSkillItem", "SuggestChangeRules", StateIndex::ChoiseSkillItem, StateIndex::SuggestChangeRules, TransitionConfidence::Confirmed, "Reward/skill item selection finished (or wait-delay/loop exit)", "Three call sites: after WaitDelay (K[94]), after skill-card loop (K[124]), break path (K[129]); NextStateAbilityClass = SuggestChangeRules", "GA_MainGameState_ChoiseSkillItem ExecuteUbergraph K[94] @2441, K[124] @3284, K[129] @3316 TransitionToNextState; K[80]/K[81] TotalTP==0 check; K[122]/K[123] ActiveSkills; CDO NextStateAbilityClass", "TransitionToNextState (3 call sites)"},
        {"T15", "ReduceAlcohol", "PlayDrinkToBoard", StateIndex::ReduceAlcohol, StateIndex::PlayDrinkToBoard, TransitionConfidence::Confirmed, "State entry", "Immediate call at entry; secondary flow sends CoolOff.Finish when bIsFinished1stCheer", "GA_MainGameState_ReduceAlcohol ExecuteUbergraph K[1] @10 TransitionToNextState; K[15] @302 AddCurrentTurn; K[17] @369 SendGameplayEventToAll(Bacchus.Event.CoolOff.Finish); CDO NextStateAbilityClass", "TransitionToNextState (K[1] @10)"},
        {"T16", "CustomDeck", "1stCheers", StateIndex::CustomDeck, StateIndex::FirstCheers, TransitionConfidence::Confirmed, "State entry / deck setup", "SetupDrinkDeck on BCS_MainGameSubsystem immediately before transition; only 6 bytecode statements in ubergraph", "GA_MainGameState_CustomDeck ExecuteUbergraph K[2] @40 SetupDrinkDeck; K[3] @72 TransitionToNextState; CDO NextStateAbilityClass=GA_MainGameState_1stCheers_C", "TransitionToNextState (NextStateAbilityClass=1stCheers)"},
        {"T17", "1stCheers", "SelectGlassBartender", StateIndex::FirstCheers, StateIndex::SelectGlassBartender, TransitionConfidence::Confirmed, "First-cheers glass selection made", "Unconditional in the observed select branch; CurrentIndex=-1 field on CDO", "GA_MainGameState_1stCheers ExecuteUbergraph K[84] @2400 GiveAbilityAndActivateOnceWithEventData(GA_MainGameState_SelectGlassBartender_C); K[85] @2590 K2_EndAbility; K[88] @2610 K2_OnEndAbility", "GiveAbilityAndActivateOnceWithEventData (K[84])"},
        {"T18", "CoinFlip", "SelectGlassPlayer", StateIndex::CoinFlip, StateIndex::SelectGlassPlayer, TransitionConfidence::Confirmed, "Coin flip finished (Bacchus.Event.CoinFlip.Finish sent)", "Flow following CoinFlip.Finish K[69]", "GA_MainGameState_CoinFlip ExecuteUbergraph K[69] @2182 SendGameplayEventToAll(Bacchus.Event.CoinFlip.Finish); K[76] @2336 GiveAbilityAndActivateOnceWithEventData(GA_MainGameState_SelectGlassPlayer_C); K[77] @2526 K2_EndAbility", "GiveAbilityAndActivateOnceWithEventData (K[76])"},
        {"T19", "CoinFlip", "SelectGlassBartender", StateIndex::CoinFlip, StateIndex::SelectGlassBartender, TransitionConfidence::Confirmed, "Dynamic coin-result branch at state start / result", "Class selected at runtime; constants nearby include SelectGlassPlayer_C and SelectGlassBartender_C; exact result mapping not decoded", "GA_MainGameState_CoinFlip ExecuteUbergraph K[11] @188 GiveAbilityAndActivateOnceWithEventData (no direct class const on line); K[12] @422 K2_EndAbility; WB_CoinFlip/WB_CoinFlipResult object constants in package", "CoinFlip @77/@188: RandResult>=4 SelectGlassPlayer_C (T18) else RandResult<4 SelectGlassBartender_C (T19)"},
        {"T20", "Cheer", "BustPlayer", StateIndex::Cheer, StateIndex::BustPlayer, TransitionConfidence::Confirmed, "Judge result: only player busted (IsBustedPlayer true, IsBustedBartender false)", "Busted function selector; PlayScript(Judge_Start) drives the verdict", "GA_MainGameState_Cheer Busted K[12] @201 GiveAbilityAndActivateOnceWithEventData; K2Node_Select among GA_MainGameState_BustBoth_C / BustPlayer_C / BustBartender_C using IsBustedPlayer / IsBustedBartender; ExecuteUbergraph K[103] @3082 vcall Busted; K[337] @10199 RunScript(CS_Battle_Judge_Start)", "K2Node_Select(Busted) -> GiveAbilityAndActivateOnceWithEventData"},
        {"T21", "Cheer", "BustBartender", StateIndex::Cheer, StateIndex::BustBartender, TransitionConfidence::Confirmed, "Judge result: only bartender busted (IsBustedBartender true, IsBustedPlayer false)", "Busted function selector", "Same Busted selector evidence as T20 (GA_MainGameState_Cheer Busted K[12] @201)", "K2Node_Select(Busted) -> GiveAbilityAndActivateOnceWithEventData"},
        {"T22", "Cheer", "BustBoth", StateIndex::Cheer, StateIndex::BustBoth, TransitionConfidence::Confirmed, "Judge result: both player and bartender busted", "Busted function selector", "Same Busted selector evidence as T20 (GA_MainGameState_Cheer Busted K[12] @201)", "K2Node_Select(Busted) -> GiveAbilityAndActivateOnceWithEventData"},
        {"T23", "BustPlayer", "GameOver", StateIndex::BustPlayer, StateIndex::GameOver, TransitionConfidence::Confirmed, "Player has no remaining LP on bust", "Bust entry reads BCS_PlayerProgressSubsystem:GetLP then EqualEqual_IntInt and branches; GameOver call is at K[36] @633 (also K[9] @100 in callback entry). Compared constant assumed 0.", "GA_MainGameState_BustPlayer ExecuteUbergraph K[139] @3704 GetLP -> K[141] EqualEqual_IntInt -> K[142] JumpIfNot -> K[143] Jump @567; K[36] @633 GiveAbilityAndActivateOnceWithEventData(GA_MainGameState_GameOver_C); K[9] @100 same call in script-callback path; b05_bust_entries.txt", "EqualEqual_IntInt(GetLP,0)==true -> RunScriptAsync(CS_EVENT_020_00) -> GameOver_C@100 (entry@633)"},
        {"T24", "BustPlayer", "SearchMode (subsystem sub-loop)", StateIndex::BustPlayer, StateIndex::Count, TransitionConfidence::Confirmed, "Player bust with LP remaining / search-mode branch", "Other side of the LP equality branch in Bust entry (K[145] @3867 Start; K[146] Jump @1988 K2_EndAbility); player controller also calls SearchModeSubsystem:Start(true,false) before StartGamePhase and Start(false,false) separately", "GA_MainGameState_BustPlayer ExecuteUbergraph K[144] @3837 GetWorldSubsystem; K[145] @3867 BCS_SearchModeSubsystem:Start; K[146] @3901 Jump 1988; K[78] @1988 K2_EndAbility; BP_PlayerController_MainGame K[101] @2344 / K[166] @3253 SearchModeSubsystem:Start", "EqualEqual_IntInt(GetLP,0)==false -> RunScriptAsync(CS_Battle_Lose) -> CoinFlipResult=false -> SearchModeService::start(false,false)@3867 -> K2_EndAbility@1988"},
        {"T25", "BustPlayer", "ChoiseSkillItem", StateIndex::BustPlayer, StateIndex::ChoiseSkillItem, TransitionConfidence::Confirmed, "Player bust result flow reaches reward selection (after Turn.End)", "Observed in ubergraph after glass restart loop: K[108] Turn.End, K[110] ChoiseSkillItem, K[111] K2_EndAbility. Relationship to the Bust-entry LP branch/T24 is not fully traced.", "GA_MainGameState_BustPlayer ExecuteUbergraph K[65] @1615 RunScriptAsync(CS_Battle_Lose); K[108] @2857 SendGameplayEventToAll(Bacchus.Event.Turn.End); K[110] @3070 GiveAbilityAndActivateOnceWithEventData(GA_MainGameState_ChoiseSkillItem_C); K[111] @3260 K2_EndAbility", "RunScriptAsync(CS_Battle_Lose) -> CoinFlipResult=true -> Shuffle(false)@3965 -> glass Restart@2504 -> Turn.End@2857 -> ChoiseSkillItem_C@3070 -> K2_EndAbility@3260"},
        {"T26", "BustBartender", "ChoiseSkillItem", StateIndex::BustBartender, StateIndex::ChoiseSkillItem, TransitionConfidence::Confirmed, "Bartender-bust (win) result flow", "Unconditional in observed ubergraph block; reward UI/coin handling also runs in this package", "GA_MainGameState_BustBartender ExecuteUbergraph K[28] @875 SendGameplayEventToAll(Bacchus.Event.Turn.End); K[30] @1088 GiveAbilityAndActivateOnceWithEventData(GA_MainGameState_ChoiseSkillItem_C); K[31] @1278 K2_EndAbility; K[155] @4546 RunScriptAsync", "GiveAbilityAndActivateOnceWithEventData (K[30])"},
        {"T27", "BustBoth", "Terminal (CS_Battle_Draw)", StateIndex::BustBoth, StateIndex::Count, TransitionConfidence::Confirmed, "Double bust result", "No successor state activation or TransitionToNextState observed in package", "GA_MainGameState_BustBoth ExecuteUbergraph K[4] @127 RunScriptAsync(CS_Battle_Draw); K[1] @10 K2_EndAbility", "CS_Battle_Draw export18 RestartMainGame 0x144df5ed0 -> EndGamePhase -> StartGamePhase 0x144df8240 -> GA_MainGameState_Start"},
        {"T28", "Ending_01", "WB_GameOver (UI)", StateIndex::Ending_01, StateIndex::Count, TransitionConfidence::Confirmed, "Ending screen choreography complete (after AchieveEnding)", "Ending ID formatted into Message text; Delay before AchieveEnding/To GameOver; WB_Ending_Kari also runs CS_Battle_GameOver", "WB_Ending_Kari (33 exprs): Create WB_GameOver_C + AddToPlayerScreen; RunScript(CS_Battle_GameOver); KismetTextLibrary:Format stringtable A277EB524F4944BE08AEC28EB59328A1; BCS_PlayerProgressSubsystem:AchieveEnding; vcall To GameOver | GA_MainGameState_Ending_01 K2_ActivateAbility -> ubergraph: Create(WB_Ending_Kari_C), SetIntPropertyByName Ending ID, SetTextPropertyByName Message, AddToPlayerScreen", "WB_Ending_Kari To GameOver"},
        {"T29", "Ending trigger (unobserved)", "Ending_01 / Ending_02", StateIndex::Count, StateIndex::Count, TransitionConfidence::BlockedReclassified, "Reaching an ending (Ending ID 1 = 敗北/Defeat, Ending ID 2 = 通常勝利/Normal victory)", "No BlueprintGeneratedClass reference to GA_MainGameState_Ending_01_C / Ending_02_C was found in the 32 state/system packages or 5 flow-probe packages", "GA_MainGameState_Ending_01 CDO Ending ID=1 Ending Name=敗北 | GA_MainGameState_Ending_02 CDO Ending ID=2 Ending Name=通常勝利 (no functions) | Cross-package class reference scan over b05_state_probe_k.json + b05_flow_probe_k.json", "B-T29-BLUEPRINT-ENDING-TRIGGER: event-script AchieveEnding(1..11) + ShowEnding/HideEnding 0x144d86610/0x144d7f010; legacy enter_ending hook removed in fix12d (tests/tools push ending states via enter_state)"},
        {"G01", "Boot.umap (BP_GameMode_Boot / BP_PlayerController_Boot)", "Title (WB_Title)", StateIndex::Count, StateIndex::Count, TransitionConfidence::Confirmed, "Boot level BeginPlay; language select finished; logo movie finished / WB_Boot.OnFinishFadeOut", "Game default map Boot.umap (127 ubergraph exprs)", "Boot.umap ExecuteUbergraph: Create WB_Boot/WB_Title + AddToPlayerScreen; BCS_AsyncAction_FirstLanguageSelect:ShowFirstLanguageSelectIfNeeded(WB_LanguageSelect, 10000) K[27]; WB_Boot.Play LogoMovie K[40]; Show Title K[88]; WB_Boot.OnFinishFadeOut delegate", "boot flow (dg_boot_sequence)"},
        {"G02", "Title (WB_Title)", "LV_Sandbox_MainGame", StateIndex::Count, StateIndex::Count, TransitionConfidence::Confirmed, "New Game confirmed and difficulty selected", "NewGame flow; existing save triggers overwrite confirm first", "WB_Title ExecuteUbergraph K[84] @2372 DoesSaveDataExist; K[85]/K[86] @2428 OpenConfirmDialog(WB_Setting_Confirm_C, NewGame); K[88] @2475 OpenDifficultySelect(WB_DifficultySelect_C); K[297]/K[299] confirm request NewGame -> OpenDifficultySelect; K[311] @8215 StartNewGameWithDifficulty; K[61] @1935 OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, \"From=NewGame?\")", "r11 title flow (BootFlow)"},
        {"G03", "Title (WB_Title)", "LV_Sandbox_MainGame", StateIndex::Count, StateIndex::Count, TransitionConfidence::Confirmed, "Continue selected with existing save", "Button_Continue enabled iff DoesSaveDataExist; challenge save opens WB_ChoiseSimple challenge choice", "WB_Title ExecuteUbergraph K[144] @3968 PrepareNormalContinueFromTitle (K[143] @3938 GetGameInstanceSubsystem(BCS_PlayerProgressSubsystem)); K[70] @2120 OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, \"From=Continue?\") | K[157] @4306 PrepareChallengeContinueFromTitle (K[156] @4276 GetGameInstanceSubsystem); K[170] @4695 OpenChoiceDialog(WB_ChoiseSimple_C, ChallengeChoice); K[168] @4572 GetChallengeContinueLabel; K[169] @4622 challenge choice array = GetChallengeContinueLabel + SYS_05BTN_TTL_000; K[277] @7583 SetIsEnabled(Button_Continue, DoesSaveDataExist)", "r11 title flow (BootFlow)"},
        {"G04", "Title (WB_Title)", "LV_Sandbox_MainGame", StateIndex::Count, StateIndex::Count, TransitionConfidence::Confirmed, "Challenge start from title", "Challenge mode button / RequestId ChallengeNewGame or ChallengeChoice", "WB_Title ExecuteUbergraph K[119] @3375 StartChallengeFromTitle; K[138] @3768 GetChallengeStartMapOptions; K[139] @3818 OpenLevelBySoftObjectPtr; K[295] @7992 StartChallengeNewGame; K[326] @8529 StartChallengeContinue", "r11 title flow (BootFlow)"},
        {"G05", "Title (WB_Title)", "Quit", StateIndex::Count, StateIndex::Count, TransitionConfidence::Confirmed, "Exit confirmed", "Exit confirm request id Exit; CS_Title_Exit RunScriptAsync also runs on exit button", "WB_Title ExecuteUbergraph K[43] @1503 RunScriptAsync(CS_Title_Exit); K[249] @6696 OpenConfirmDialog(WB_Setting_Confirm_C, ExitConfirmMessage, request Exit); K[301] @8088 EqualEqual_NameName(RequestId, Exit); K[303] @8144 vcall Start Quit; K[79] @2306 QuitGame", "r11 title flow (BootFlow)"},
        {"G06", "LV_Sandbox_MainGame (LevelScriptActor)", "CS_EVENT_000_00 (NewGame intro)", StateIndex::Count, StateIndex::Count, TransitionConfidence::Confirmed, "Map option From == NewGame", "Launch string \"From=NewGame?\" supplied by WB_Title K[61] @1935; switch falls into the NewGame branch when From == \"NewGame\" (NotEqual false -> JumpIfNot @225 jumps to @369), skipping the Continue check and the else StartGamePhase block", "LV_Sandbox_MainGame.umap ExecuteUbergraph K[8] @122 ParseOption(\"From\"); K[9] @187 NotEqual_StriStri(From, \"NewGame\"); K[10] @225 JumpIfNot -> 369; K[17] @467 RunScriptAsync(CS_EVENT_000_00); K[18]-K[28] IsValid, bind OnStarted/OnCompleted/OnAborted/OnFailed delegates, Activate; K[29] @839 PopExecutionFlow | OnCompleted_D8373AFC457010D7C93FC699316D542B entry @1019 -> K[37] @1019 copy param; K[38] @1038 GetGameInstanceSubsystem(BCS_PlayerProgressSubsystem); K[39] @1068 bStartNewGame=false; K[40] @1101 PopExecutionFlow; OnStarted entry @1102, OnAborted @999, OnFailed @979 copy param only | WB_Title K[61] @1935 passes \"From=NewGame?\"", "enter_from_map (From=NewGame)"},
        {"G07", "LV_Sandbox_MainGame (LevelScriptActor)", "CS_Search_Continue (continue script)", StateIndex::Count, StateIndex::Count, TransitionConfidence::Confirmed, "Map option From == Continue", "Launch string \"From=Continue?\" supplied by WB_Title K[70] @2120; switch falls into the Continue branch when From == \"Continue\" (NotEqual false -> JumpIfNot @278 jumps to @840)", "LV_Sandbox_MainGame.umap ExecuteUbergraph K[11] @239 NotEqual_StriStri(From, \"Continue\"); K[12] @278 JumpIfNot -> 840; K[30] @840 CS_ScriptArgs; K[31] @938 RunScript(CS_Search_Continue); K[32] @978 PopExecutionFlow | WB_Title K[70] @2120 passes \"From=Continue?\"", "enter_from_map (From=Continue)"},
        {"G08", "LV_Sandbox_MainGame (LevelScriptActor)", "BCS_MainGameSubsystem:StartGamePhase", StateIndex::Count, StateIndex::Count, TransitionConfidence::Confirmed, "Map option From is neither NewGame nor Continue (or absent)", "From differs from both \"NewGame\" and \"Continue\" (or is absent): neither JumpIfNot target (369 for NewGame, 840 for Continue) is taken. Separately, the ReceiveBeginPlay entry path (entry @1396 -> K[52] Jump 1223) pushes flow 1346, calls StartCameraFade, creates WB_SharedDialogue_C + AddToPlayerScreen(0), pops to 1346 and calls DelayUntilNextTick; the periodic check is K[4] IsAnyScriptRunning / K[5] JumpIfNot -> 101. OnCompleted of CS_EVENT_000_00 clears bStartNewGame (K[39] @1068).", "LV_Sandbox_MainGame.umap ExecuteUbergraph K[10] @225 JumpIfNot(..., 369); K[12] @278 JumpIfNot(..., 840); K[13] @292 LetObj GetWorldSubsystem(BCS_MainGameSubsystem); K[14] @322 LetBool Context(vcall StartGamePhase); K[15] @368 PopExecutionFlow | BeginPlay path: ReceiveBeginPlay entry @1396 -> K[52] Jump 1223; K[46] @1223 PushExecutionFlow 1346; K[47] GetPlayerCameraManager; K[48] @1254 StartCameraFade(1,1,0.016667,LinearColor(0,0,0,0),false,true); K[49] Jump 1122; K[43] @1122 Create(WB_SharedDialogue_C); K[44] @1175 AddToPlayerScreen(0); K[45] @1222 Pop -> 1346; K[50] @1346 DelayUntilNextTick (SkipOffset 15); K[51] @1395 Pop -> 1401; K[2] @15 DelayUntilNextTick (SkipOffset 65); K[4] @65 IsAnyScriptRunning; K[5] @86 JumpIfNot -> 101; strings parsed: \"From\", \"NewGame\", \"Continue\" | bStartNewGame=false is K[39] @1068 inside CS_EVENT_000_00's OnCompleted handler (entry @1019), not the fall-through branch (K[14] @322 is the StartGamePhase vcall)", "enter_from_map (other/absent)"},
        {"G09", "BCS_MainGameSubsystem:StartGamePhase", "GA_MainGameState_Start", StateIndex::Count, StateIndex::Count, TransitionConfidence::Confirmed, "Main game phase starts after map load / intro script", "Inferred because no Blueprint in the probed set references GA_MainGameState_Start_C except its own package; all other states are referenced from other states or native subsystem", "BP_PlayerController_MainGame ExecuteUbergraph K[3] @45 and K[104] @2409 vcall StartGamePhase; K[101] @2344 SearchModeSubsystem:Start(true,false) before K[104]; LV_Sandbox_MainGame K[13] @292 StartGamePhase | No external BlueprintGeneratedClass reference to GA_MainGameState_Start found in cross-package scan", "BCS_MainGameSubsystem::StartGamePhase 0x144dd6b90 +0x58 guard -> OnStartGamePhase(+0x38) -> BP_Drinker_Player Start grant Level=FinishedOpening"},
        {"G10", "WB_GameOver", "LV_Sandbox_MainGame (Retry)", StateIndex::Count, StateIndex::Count, TransitionConfidence::Confirmed, "Retry / New Game pressed on GameOver screen", "bChallengeChoiceOnly / bStartNewGame handling; WB_Choise UseMoney property; retry button label ResolveRetryButtonText(SYS_05BTN_TTL_000)", "WB_GameOver ExecuteUbergraph: K[96] @2771 Create(WB_Choise_C); K[97] @2824 SYS_05BTN_END_000; K[99] @2936 SYS_05BTN_TTL_000; K[100] @3017 ResolveRetryButtonText; K[101] @3054 SetTextPropertyByName Text_Right; K[102] @3095 SetBoolPropertyByName UseMoney; K[104] @3147 bind On Title + K[105] AddMulticastDelegate OnPressedLeftFast; K[106] @3211 bind On Retry + K[107] AddMulticastDelegate OnPressedRightFast; K[108] @3275 AddToPlayerScreen(0) | On Retry entry @3956 -> K[126] @3956 widget animation; Finished_831C0AB5426E5F91AFD42098EAB7C41C entry @4276 -> K[138] @4276 Fade Out + K[139] @4312 Delay 0.6 (SkipOffset 1222) -> K[40] @1252 ResetProgressForNewGame; K[42] @1324 AsyncSaveData; K[44] @1396 Not_PreBool(bChallengeChoiceOnly); K[45] @1425 set bStartNewGame; K[46] @1466 GetRetryOpenLevelOptions; K[47] @1494 OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, options); K[48] @1593 PopExecutionFlow", "policy.retry_open_level_options"},
        {"G11", "WB_GameOver", "Boot.umap (Title)", StateIndex::Count, StateIndex::Count, TransitionConfidence::Confirmed, "Title pressed on GameOver screen", "On Title delegate", "WB_GameOver ExecuteUbergraph K[104] @3147 bind On Title -> OnPressedLeftFast; K[106] @3211 bind On Retry -> OnPressedRightFast; On Title entry @4116 -> K[132] @4116 widget animation; Finished_3688DF84445D0B92C70D4382005C1FFA entry @1710 -> K[57] @1710 Fade Out + K[58] @1746 Delay 0.6 (SkipOffset 1594) -> K[49] @1594 OpenLevelBySoftObjectPtr(\"/Game/Bacchus/Maps/Boot.Boot\", \"From=Menu?\"); K[50] @1649 PopExecutionFlow", "OpenLevelBySoftObjectPtr(Boot, From=Menu?)"},
        {"G12", "WB_Title button", "WB_DifficultySelect / WB_Confirm", StateIndex::Count, StateIndex::Count, TransitionConfidence::Confirmed, "New Game pressed", "Existing save requires overwrite confirmation; OnDifficultySelected event carries difficulty -> StartNewGameWithDifficulty", "WB_Title ExecuteUbergraph K[84]-K[88]; K[297]-K[299]; OnDifficultySelected handler K[310]/K[311]", "r11 title flow (BootFlow)"},
        {"G13", "Boot.umap", "LV_Sandbox_MainGame", StateIndex::Count, StateIndex::Count, TransitionConfidence::ConfirmedDevPath, "Possible developer/test shortcut key (InpActEvt_AnyKey/F/One/Two)", "Condition not decoded; key functions adjacent in Boot ubergraph; likely debug/quick-start, not used by normal Title flow", "Boot.umap ExecuteUbergraph K[12] LoadAsset(LV_Sandbox_MainGame) and K[17] OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, true, \"\"); input-key functions InpActEvt_AnyKey/F/One/Two present in Boot package", "Boot.umap DevelopmentBuild + InpActEvt_Two + Temp_bool_IsClosed one-shot -> OpenLevel; normal startup LoadAsset@216 only"},
    }};
    return table;
}

const TransitionSpec* find_transition(std::string_view id) {
    for (const TransitionSpec& spec : transition_specs()) {
        if (spec.id == id) {
            return &spec;
        }
    }
    return nullptr;
}

const char* map_entry_mode_name(MapEntryMode mode) {
    switch (mode) {
    case MapEntryMode::NewGame: return "NewGame";
    case MapEntryMode::Continue: return "Continue";
    case MapEntryMode::Direct: return "Direct/StartGamePhase";
    }
    return "Direct/StartGamePhase";
}

const char* bust_player_decision_name(BustPlayerDecision decision) {
    switch (decision) {
    case BustPlayerDecision::GameOver: return "GameOver";
    case BustPlayerDecision::SearchMode: return "SearchMode";
    case BustPlayerDecision::ChoiceSkillItem: return "ChoiceSkillItem";
    }
    return "GameOver";
}

namespace {

std::string lowered(std::string_view text) {
    std::string out;
    out.reserve(text.size());
    for (const char ch : text) {
        if (ch >= 'A' && ch <= 'Z') {
            out.push_back(static_cast<char>(ch - 'A' + 'a'));
        } else {
            out.push_back(ch);
        }
    }
    return out;
}

} // namespace

MapEntryPlan parse_map_entry_options(std::string_view options_string) {
    MapEntryPlan plan;
    // UGameplayStatics-style ParseOption("From"): keys are case-insensitive,
    // values end at '?' (the launch string from WB_Title is "From=NewGame?").
    std::string text(options_string);
    std::size_t pos = 0;
    while (pos < text.size()) {
        while (pos < text.size() && (text[pos] == '?' || text[pos] == ' ')) {
            ++pos;
        }
        std::size_t end = pos;
        while (end < text.size() && text[end] != '?') {
            ++end;
        }
        const std::string token = text.substr(pos, end - pos);
        const std::size_t eq = token.find('=');
        if (eq != std::string::npos) {
            const std::string key = lowered(std::string_view(token).substr(0, eq));
            if (key == "from") {
                plan.from_option = token.substr(eq + 1);
                break;
            }
        }
        pos = end;
    }

    // b05 G06/G07 compare with NotEqual_StriStri (case-insensitive), so the
    // option value is matched case-insensitively as well.
    const std::string from_value = lowered(plan.from_option);
    if (from_value == "newgame") {
        plan.mode = MapEntryMode::NewGame;
        plan.script = "CS_EVENT_000_00";
        plan.script_async = true;
    } else if (from_value == "continue") {
        plan.mode = MapEntryMode::Continue;
        plan.script = "CS_Search_Continue";
        plan.script_async = false;
    } else {
        plan.mode = MapEntryMode::Direct;
    }
    return plan;
}

// ---------------------------------------------------------------------------
// Memory services
// ---------------------------------------------------------------------------

std::string ScriptRunArgs::describe() const {
    std::string out;
    for (const auto& [key, value] : ints) {
        if (!out.empty()) {
            out.push_back(' ');
        }
        out += key;
        out.push_back('=');
        out += std::to_string(value);
    }
    return out;
}

void MemoryScriptRunner::run_script(std::string_view script_id, bool async, ScriptDone done) {
    ScriptRequest request;
    request.script_id = std::string(script_id);
    request.async = async;
    run_script(request, std::move(done), {});
}

void MemoryScriptRunner::run_script(const ScriptRequest& request, ScriptDone done,
                                    ScriptDone on_aborted) {
    calls_.push_back(Call{request.script_id, request.async, request.args});
    if (request.async && !complete_immediately_) {
        pending_.push_back(Pending{request.script_id, request.async, request.args,
                                   std::move(done), std::move(on_aborted)});
        return;
    }
    completed_.push_back(request.script_id);
    if (done) {
        done();
    }
}

void MemoryScriptRunner::run_script(const ScriptRequest& request, ScriptDone done,
                                    ScriptDone on_aborted, ScriptDone on_failed) {
    // Memory double: every script succeeds, so OnFailed is never dispatched.
    (void)on_failed;
    run_script(request, std::move(done), std::move(on_aborted));
}

void MemoryScriptRunner::pump() {
    std::vector<Pending> pending = std::move(pending_);
    pending_.clear();
    for (Pending& item : pending) {
        completed_.push_back(item.script);
        if (item.done) {
            item.done();
        }
    }
}

void MemoryScriptRunner::abort_pending() {
    std::vector<Pending> pending = std::move(pending_);
    pending_.clear();
    for (Pending& item : pending) {
        aborted_.push_back(item.script);
        if (item.on_aborted) {
            item.on_aborted();
        } else if (item.done) {
            item.done();
        }
    }
}

bool MemoryScriptRunner::has_call(std::string_view script_id) const {
    for (const Call& call : calls_) {
        if (call.script == script_id) {
            return true;
        }
    }
    return false;
}

int MemoryProgressService::add_battle_xp(int amount) {
    // Recovered BCS_PlayerProgressSubsystem.AddBattleXP 0x144e05570
    // (docs/gameplay/scoring_recovered.md H3, vectors H3_U03_001..028):
    //   1. RunAlcoholConsumed (+0x258) is always read and zeroed first;
    //      amount < 0 clamps to 0.
    //   2. Early-out when amount <= 0 (the recovered 20-row table is the
    //      DataTable at +0x2d8): no XP/level/LP change.
    //   3. total_xp = min(INT_MAX, int32(total_xp + amount)) (no lower clamp).
    //   4. eff = GetEffectiveTotalXP(total_xp, GetDifficulty()); new_level =
    //      CalcLevelForXP(eff).  The stored level is only raised, never lowered.
    //   5. On level-up: level = new_level, ApplyLevelRow(new row) (MaxLP and
    //      current LP from the row), then LP carry
    //      lp = clamp(old_lp + max(0, new_max_lp - old_max_lp), 0, new_max_lp).
    //   6. The once-ever +0x41a flag/+0xb0 broadcast is not surfaced by the
    //      ProgressService interface; recovered events are kept in last_battle_xp_.
    // The previous host stub ignored the stored level/LP, accepted negative
    // amounts and never zeroed RunAlcoholConsumed (P03-B mismatch par03/a22).
    const rec_scoring::Rule rule;
    const std::vector<rec_scoring::PlayerLevelRow>& rows =
        rec_scoring::default_level_rows();
    rec_scoring::PlayerState state;
    state.total_xp = snapshot_.total_xp;
    state.level = snapshot_.player_level;
    state.lp = snapshot_.lp;
    state.max_lp = snapshot_.max_lp;
    state.difficulty =
        snapshot_.difficulty == scoring::Difficulty::Hard ? 1LL : 0LL;
    // H6 final-level Hard force (GetDifficulty 0x144e0aad0): when the current
    // game level equals rule GameLevelCount (5) the effective difficulty is
    // Hard regardless of the stored Normal/Hard byte.  ProgressSnapshot now
    // carries current_game_level (default 1 = first level, no force).
    state.current_game_level = snapshot_.current_game_level;
    state.run_alcohol_consumed = snapshot_.run_alcohol_consumed;
    const rec_scoring::BattleXpResult result =
        rec_scoring::add_battle_xp(state, amount, &rows, &rule);
    snapshot_.total_xp = static_cast<int>(result.total_xp);
    snapshot_.player_level = static_cast<int>(result.level);
    snapshot_.lp = static_cast<int>(state.lp);
    snapshot_.max_lp = static_cast<int>(state.max_lp);
    snapshot_.run_alcohol_consumed = static_cast<int>(state.run_alcohol_consumed);
    last_battle_xp_ = result;
    return snapshot_.total_xp;
}

void MemoryProgressService::achieve_ending(int ending_id) {
    if (std::find(snapshot_.achieved_endings.begin(), snapshot_.achieved_endings.end(),
                  ending_id) == snapshot_.achieved_endings.end()) {
        snapshot_.achieved_endings.push_back(ending_id);
    }
}

void MemoryProgressService::restore_saved_progress(
    bool saved_has_won_against_fam,
    const std::vector<int>& saved_achieved_endings) {
    // BCS_SaveGame bHasWonAgainstFam (+0x1b8) restored as-is: Continue keeps
    // the loaded value; New Game / Retry reset 0x144e106f0 clears it.
    snapshot_.fam_won = saved_has_won_against_fam;
    // AchievedEndingIDs (+0x168): the native subsystem array mirrors the saved
    // array and AchieveEnding 0x144e051a0 only appends when absent, so keep
    // first-seen order and drop duplicate ids.
    snapshot_.achieved_endings.clear();
    for (const int ending_id : saved_achieved_endings) {
        if (std::find(snapshot_.achieved_endings.begin(), snapshot_.achieved_endings.end(),
                      ending_id) == snapshot_.achieved_endings.end()) {
            snapshot_.achieved_endings.push_back(ending_id);
        }
    }
}

void MemoryProgressService::reset_recovered_progress_baseline() {
    // Recovered BCS_PlayerProgressSubsystem::ResetOrTransitionCore 0x144e106f0
    // reset path (@0x144e10cb7..0x144e111ff, p16_agent10_lp_start_evidence.json;
    // re-verified disassembly in reports/evidence/fix12/agent48/):
    //   saved = {level +0x24c, xp +0x250, diff +0x254}; DeleteOldSave 0x144e11540;
    //   diff = saved.diff; xp = max(0, saved.xp);
    //   threshold = GetEffectiveTotalXP(xp, effective difficulty) 0x144e0ad70;
    //   candidate = CalcLevelForXP(threshold, effective difficulty) 0x144e07fb0
    //               (row XPToThisLevelHard if Hard else XPToThisLevel);
    //   level = clamp(candidate, 1, GetMaxPlayerLevel 0x144e0b670);
    //   row = GetLevelRow(level); ApplyLevelRow 0x144e05e50 ->
    //   MaxLP (+0x248) = LP (+0x244) = row.LP raw (row 1 = 0; bands
    //   1-2:0, 3-5:1, 6-9:2, 10-20:3 from DT_PlayerLevelStatus).
    // The host's old initial_lp=3 restore did not model this recompute.
    const rec_scoring::Rule rule;
    const std::vector<rec_scoring::PlayerLevelRow>& rows =
        rec_scoring::default_level_rows();
    rec_scoring::PlayerState probe;
    probe.difficulty =
        snapshot_.difficulty == scoring::Difficulty::Hard ? 1LL : 0LL;
    probe.current_game_level = snapshot_.current_game_level;
    // GetDifficulty (scoring_recovered::get_difficulty): demo flag false in
    // Shipping; final game level hard override when rule GameLevelCount (>1)
    // matches; else the difficulty byte.
    const long long difficulty =
        rec_scoring::get_difficulty(probe, &rule, false);
    const long long xp =
        static_cast<long long>(std::max(0, snapshot_.total_xp));
    const long long threshold =
        rec_scoring::effective_total_xp(xp, difficulty, &rule);
    const long long candidate =
        rec_scoring::calc_level_for_xp(threshold, difficulty, &rows, &rule);
    const long long max_level = rec_scoring::max_player_level(&rows, &rule);
    const long long level = std::max(1LL, std::min(max_level, candidate));
    snapshot_.total_xp = static_cast<int>(xp);
    snapshot_.player_level = static_cast<int>(level);
    if (const rec_scoring::PlayerLevelRow* row =
            rec_scoring::get_level_row(&rows, level)) {
        snapshot_.max_lp = static_cast<int>(row->lp);
        snapshot_.lp = static_cast<int>(row->lp);
    }
}

void MemoryProgressService::reset_progress_for_new_game() {
    // Recovered ResetProgressForNewGame 0x144d273e0 -> ResetOrTransitionCore
    // 0x144e106f0 reset path.  LP/MaxLP come from the level row recomputed
    // from saved XP/difficulty, not from a host initial_lp constant.
    reset_recovered_progress_baseline();
    snapshot_.run_alcohol_consumed = 0;
    snapshot_.fam_won = false;
    ++reset_count_;
}

void MemoryProgressService::start_new_game_with_difficulty(scoring::Difficulty difficulty) {
    // Recovered StartNewGameWithDifficulty impl 0x144e13350: guard bytes
    // +0x418/+0x419, optional Precheck only when +0x3f0==1, clear +0x1b0/
    // +0x1d4, write difficulty byte +0x254 (Shipping demo flag 0x144480680 is
    // false, so the argument is kept), then ResetOrTransitionCore 0x144e106f0.
    // On success only NotifyHelper 0x144e124c0 runs - no extra LP write.
    snapshot_.difficulty = difficulty;
    snapshot_.start_new_game = true;
    reset_recovered_progress_baseline();
    snapshot_.run_alcohol_consumed = 0;
    snapshot_.fam_won = false;
    ++new_game_count_;
}

void MemoryProgressService::prepare_normal_continue_from_title() {
    snapshot_.difficulty = scoring::Difficulty::Normal;
    snapshot_.start_new_game = false;
    ++continue_count_;
}

namespace {

std::string choice_dialog_detail(const scoring::ChoiceDialogModel& dialog) {
    return "left=" + dialog.left_text_key + " right=" + dialog.right_text_key +
           " use_money=" + (dialog.use_money ? "true" : "false") +
           " retry_text_resolved=" + (dialog.retry_text_resolved ? "true" : "false");
}

} // namespace

void MemoryPresentationService::push(std::string kind, std::string detail) {
    events_.push_back(Event{std::move(kind), std::move(detail)});
}

void MemoryPresentationService::show_widget(std::string_view widget) {
    push("show_widget", std::string(widget));
}

void MemoryPresentationService::hide_widget(std::string_view widget) {
    push("hide_widget", std::string(widget));
}

void MemoryPresentationService::out_coin_ui(std::string_view widget) {
    push("out_coin_ui", std::string(widget));
}

void MemoryPresentationService::pop_coin_ui(std::string_view widget) {
    push("pop_coin_ui", std::string(widget));
}

void MemoryPresentationService::set_text(std::string_view target, std::string_view value) {
    push("set_text", std::string(target) + "=" + std::string(value));
}

void MemoryPresentationService::play_audio(std::string_view cue) {
    push("audio", std::string(cue));
}

void MemoryPresentationService::play_sequence(std::string_view sequence) {
    push("sequence", std::string(sequence));
}

void MemoryPresentationService::set_camera_mode(std::string_view mode) {
    push("camera_mode", std::string(mode));
}

void MemoryPresentationService::start_camera_fade(double seconds) {
    std::ostringstream oss;
    oss << std::fixed << std::setprecision(2) << seconds;
    push("camera_fade", oss.str());
}

void MemoryPresentationService::set_bgm_volume(double volume) {
    std::ostringstream oss;
    oss << std::fixed << std::setprecision(2) << volume;
    push("bgm_volume", oss.str());
}

void MemoryPresentationService::show_choice_dialog(const scoring::ChoiceDialogModel& dialog) {
    push("choice_dialog", choice_dialog_detail(dialog));
}

void MemoryPresentationService::update_coin_display(int old_coin, int new_coin) {
    push("coin_display", "old=" + std::to_string(old_coin) + " new=" + std::to_string(new_coin));
}

void MemoryPresentationService::set_draw_cards(int count) {
    push("draw_cards", std::to_string(count));
}

int MemoryPresentationService::count(std::string_view kind) const {
    int n = 0;
    for (const Event& event : events_) {
        if (event.kind == kind) {
            ++n;
        }
    }
    return n;
}

bool MemoryPresentationService::has(std::string_view kind, std::string_view detail_substring) const {
    for (const Event& event : events_) {
        if (event.kind == kind && event.detail.find(detail_substring) != std::string::npos) {
            return true;
        }
    }
    return false;
}

void MemoryMapNavigationService::open_level_by_soft_object_ptr(std::string_view map_path,
                                                               bool absolute,
                                                               std::string_view options) {
    requests_.push_back(Request{std::string(map_path), absolute, std::string(options)});
}

// ---------------------------------------------------------------------------
// Default policies
// ---------------------------------------------------------------------------

SessionPolicies default_session_policies() {
    SessionPolicies policies;
    // T12/T13: the recovered Kismet predicate is
    // BooleanOR(IsFamRuleGaugeFull(), this.ForceSuggest) (agent-36 decode);
    // the exact native helper bodies / ForceSuggest writer remain a documented
    // partial guard, so the host seam is retained. Default false.
    policies.suggest_rules_fast_path = [](const SessionContext&) { return false; };
    // T13 main path accepts the randomly selected rule when one is eligible.
    policies.accept_fam_rule_suggestion = [](const SessionContext&, int suggested_rule_id) {
        return suggested_rule_id > 0;
    };
    // G10 GetRetryOpenLevelOptions recovered from p07 U16
    // (0x144e65a70, vectors U16_018..U16_027) and re-proven from the original
    // Shipping exe by the F6 probe (agent-22):
    //   no GI / no subsystem -> "From=NewGame?";
    //   ChallengeCheck -> "" (subsystem +0x3f0 exactly 1; demo flag false in
    //     Shipping, byte 0x144480680 = 32 c0 c3);
    //   continue byte +0x1b7 -> "From=Continue?" (checked before +0x1d4/+0x1b5);
    //   +0x1d4 or +0x1b5 -> ""; otherwise -> "From=NewGame?".
    // bChallengeChoiceOnly forces the challenge path (equivalent to +0x3f0==1);
    // otherwise the subsystem +0x3f0 byte is modelled by the host mirror. The
    // continue/blocked bytes are host policy inputs until save state exposes
    // them; the zero-flag default still resolves From=NewGame?.
    policies.retry_open_level_options = [](const SessionContext& ctx) {
        const long long challenge_flag =
            ctx.challenge_choice_only ? 1 : ctx.retry_challenge_flag_3f0;
        if (ctx.retry_state && ctx.retry_state->engaged) {
            // fix12 agent-6: a RetryFrom*OnRetry command drove the recovered
            // state machine; GetRetryOpenLevelOptions 0x144e65a70 reads the
            // subsystem bytes +0x1b7/+0x1d4/+0x1b5 (+0x3f0) live.
            const RetrySaveState& rs = *ctx.retry_state;
            const long long state_challenge =
                ctx.challenge_choice_only ? 1 : (rs.challenge_flag_3f0 & 0xFF);
            return rec_scoring::get_retry_open_level_options(
                ctx.retry_has_game_instance, ctx.retry_subsystem_present,
                state_challenge, rs.byte_1b7 ? 1 : 0, rs.byte_1d4 ? 1 : 0,
                rs.byte_1b5 ? 1 : 0, ctx.retry_demo_build);
        }
        return rec_scoring::get_retry_open_level_options(
            ctx.retry_has_game_instance, ctx.retry_subsystem_present,
            challenge_flag, ctx.retry_continue_flag_1b7 ? 1 : 0,
            ctx.retry_block_flag_1d4 ? 1 : 0, ctx.retry_block_flag_1b5 ? 1 : 0,
            ctx.retry_demo_build);
    };
    // p07 U16: retry label resolver recovered (ResolveRetryButtonText).
    // Empty override uses the resolved default key; hide byte +0x340 -> false.
    policies.retry_text_override_key = [](const SessionContext&) { return std::string(); };
    policies.retry_text_hidden = [](const SessionContext&) { return false; };
    // G09 policy.start_game_phase intentionally empty: maybe_start_game_phase
    // uses the default deferred replace with GA_MainGameState_Start.
    return policies;
}

// ---------------------------------------------------------------------------
// SessionContext
// ---------------------------------------------------------------------------

namespace {

std::string_view active_trace_name(const SessionContext& ctx) {
    if (ctx.active_state < StateIndex::Count) {
        return state_id(ctx.active_state);
    }
    return kMapEntryStateName;
}

} // namespace

SessionContext::SessionContext() : rng(rng_seed) {
    retry_state = std::make_shared<RetrySaveState>();
}

const bar::RulesCatalog& SessionContext::rules_catalog() const {
    return bar_catalog_override != nullptr ? *bar_catalog_override : bar::default_catalog();
}

const scoring::ScoringCatalog& SessionContext::scoring_catalog() const {
    return scoring_catalog_override != nullptr ? *scoring_catalog_override
                                               : scoring::default_catalog();
}

void SessionContext::record(std::string_view action, std::string_view state_name_value,
                            std::uint64_t tick, std::string detail) {
    SessionTraceEntry entry;
    entry.tick = tick;
    entry.sequence = ++trace_sequence;
    entry.action = std::string(action);
    entry.state = std::string(state_name_value);
    entry.detail = std::move(detail);
    trace.push_back(std::move(entry));
}

void SessionContext::record_active(std::string_view action, std::uint64_t tick,
                                   std::string detail) {
    record(action, active_trace_name(*this), tick, std::move(detail));
}

namespace {

// The host harness auto-advances player-input waits (WaitNext/WaitConfirm/
// WaitChoice/WaitEvent/external waits and non-auto dialogue) by one
// StoryScriptRunner::Options::step_seconds step (default 0.1 s). The original
// game waits for real player input there; the replay timeline mirrors the
// runner's deterministic step so effects after a UI wait stay ordered after it
// instead of collapsing onto the same tick.
void apply_script_effect(SessionContext& ctx, const PendingScriptEffect& effect) {
    if (effect.kind == "achieve_ending") {
        // BCS_ChobiCommand_AchieveEnding.
        if (effect.ending_id > 0 && ctx.progress) {
            ctx.progress->achieve_ending(effect.ending_id);
        }
        return;
    }
    if (!ctx.presentation) {
        return;
    }
    if (effect.kind == "show_ending") {
        // BCS_ChobiCommand_ShowEnding (0x144d86610) applies the decoded
        // Heading/Name/Voice text keys to the ending widget. ShowEnding x11 all
        // carry T_ENDING_*, END_HEADING_*, END_*_VOICE and END_*
        // (docs/gameplay/av_cues_recovered.md).
        ctx.presentation->show_widget("WB_Ending");
        if (!effect.heading_key.empty()) {
            ctx.presentation->set_text("WB_Ending.Heading", effect.heading_key);
        }
        if (!effect.name_key.empty()) {
            ctx.presentation->set_text("WB_Ending.Name", effect.name_key);
        }
        // Voice cue by key name convention (END_000_VOICE ->
        // /Game/Bacchus/Audio/Voice/END_000_VOICE); the exe-level lookup is a
        // documented hypothesis (av_cues_recovered.md).
        if (!effect.voice_key.empty()) {
            ctx.presentation->play_audio(effect.voice_key);
        }
    } else if (effect.kind == "hide_ending") {
        ctx.presentation->hide_widget("WB_Ending");
    } else if (effect.kind == "fade_in" || effect.kind == "fade_out") {
        ctx.presentation->start_camera_fade(effect.duration);
    } else if (effect.kind == "set_bgm_volume") {
        if (effect.has_volume) {
            ctx.presentation->set_bgm_volume(effect.volume);
        }
    }
}

}  // namespace

void SessionContext::apply_script_effects_due() {
    if (pending_script_effects.empty()) {
        return;
    }
    // Order queued effects by their due time so effects from an earlier
    // execution that waits longer do not jump ahead of a later short wait.
    std::stable_sort(pending_script_effects.begin(), pending_script_effects.end(),
                     [](const PendingScriptEffect& a, const PendingScriptEffect& b) {
                         return a.due_seconds < b.due_seconds;
                     });
    const double now = current_seconds + 1e-9;
    std::vector<PendingScriptEffect> due;
    std::vector<PendingScriptEffect> remaining;
    due.reserve(pending_script_effects.size());
    remaining.reserve(pending_script_effects.size());
    for (PendingScriptEffect& effect : pending_script_effects) {
        if (effect.due_seconds <= now) {
            due.push_back(std::move(effect));
        } else {
            remaining.push_back(std::move(effect));
        }
    }
    pending_script_effects = std::move(remaining);
    for (const PendingScriptEffect& effect : due) {
        apply_script_effect(*this, effect);
    }
}

void SessionContext::apply_script_execution_effects() {
    auto* story_runner = dynamic_cast<StoryScriptRunner*>(scripts.get());
    if (story_runner == nullptr) {
        // MemoryScriptRunner / RecordingRunner doubles record calls only and
        // expose no decoded event stream.
        applied_script_runner = nullptr;
        applied_script_executions = 0;
        pending_script_effects.clear();
        return;
    }
    if (applied_script_runner != scripts.get()) {
        applied_script_runner = scripts.get();
        applied_script_executions = 0;
        pending_script_effects.clear();
    }
    if (applying_script_effects) {
        return;
    }
    applying_script_effects = true;
    auto payload_string = [](const dg::story::OutputEvent& event,
                             std::string_view key) -> std::string {
        const dg::story::Json* value = event.payload.find(key);
        return value != nullptr && value->is_string() ? value->as_string()
                                                      : std::string{};
    };
    auto payload_number = [](const dg::story::OutputEvent& event,
                             std::string_view key, double fallback) -> double {
        const dg::story::Json* value = event.payload.find(key);
        return value != nullptr && value->is_number() ? value->as_double()
                                                      : fallback;
    };
    auto payload_bool = [](const dg::story::OutputEvent& event,
                           std::string_view key, bool fallback) -> bool {
        const dg::story::Json* value = event.payload.find(key);
        return value != nullptr && value->is_bool() ? value->as_bool() : fallback;
    };
    // Host deterministic step for player-gated UI waits; read from the active
    // runner so a custom step_seconds keeps the replay timeline consistent.
    const double auto_advance_seconds = story_runner->options().step_seconds;
    // FText payload extraction: ScriptVm FieldNormalization::Text emits both
    // "<field>_key" (StringTableEntry key) and "<field>" (raw FText struct);
    // fall back to the struct's "key" member if only the struct is present.
    auto payload_text_key = [](const dg::story::OutputEvent& event,
                               std::string_view key_field,
                               std::string_view struct_field) -> std::string {
        if (const dg::story::Json* direct = event.payload.find(key_field);
            direct != nullptr && direct->is_string()) {
            return direct->as_string();
        }
        const dg::story::Json* value = event.payload.find(struct_field);
        if (value != nullptr && value->is_object()) {
            const dg::story::Json* key = value->find("key");
            if (key != nullptr && key->is_string()) {
                return key->as_string();
            }
        }
        return std::string{};
    };
    // Re-read executions().size() each pass and copy the event list: a
    // presentation adapter may re-enter run_script and grow the runner's
    // execution vector while effects are applied (the nested call returns
    // early through the reentrancy guard and this outer loop consumes it).
    while (applied_script_executions < story_runner->executions().size()) {
        const std::size_t index = applied_script_executions++;
        const ScriptExecution& execution = story_runner->executions()[index];
        if (suppress_decoded_ending_script_effects &&
            execution.script == "CS_Battle_GameOver") {
            // Ending_02 (CDO-only, Q2): retain the recorded sync call but do
            // not apply Ending_01's decoded ending commands (AchieveEnding(1),
            // WB_Ending END_HEADING_BAD, END_000_VOICE, FadeIn(0.5),
            // SetBGMVolume(0.3), HideEnding) to ending id 2.
            continue;
        }
        const std::vector<dg::story::OutputEvent> events = execution.events;
        double cumulative_delay = 0.0;
        bool blocked_by_wait = false;
        auto queue_effect = [&](PendingScriptEffect effect) {
            effect.due_seconds = current_seconds + cumulative_delay;
            if (blocked_by_wait) {
                pending_script_effects.push_back(std::move(effect));
            } else {
                apply_script_effect(*this, effect);
            }
        };
        for (const dg::story::OutputEvent& event : events) {
            // Decoded wait barriers: CBS_Command_Wait / WaitScriptTime /
            // WaitMovieTime carry Seconds (0 s returns Flow::Continue in
            // ScriptVm::enter_timer_wait and is not a barrier); WaitNext /
            // WaitConfirm / WaitChoice / WaitEvent / external waits and
            // non-auto dialogue require a host advance. StoryScriptRunner
            // auto-advances them synchronously; replay keeps ShowEnding and
            // HideEnding ordered on the state-machine clock instead of
            // firing them in the same call.
            if (event.kind == "wait" || event.kind == "wait_script_time" ||
                event.kind == "wait_movie_time") {
                const double seconds = payload_number(
                    event, "seconds", payload_number(event, "duration", 0.0));
                if (seconds > 0.0) {
                    cumulative_delay += seconds;
                    blocked_by_wait = true;
                }
                continue;
            }
            if (event.kind == "wait_next" || event.kind == "wait_confirm" ||
                event.kind == "wait_choice" || event.kind == "wait_event" ||
                event.kind == "wait_pick_key_items" ||
                event.kind == "wait_select_glass" ||
                event.kind == "wait_camera_fade" ||
                event.kind == "wait_fullscreen_movie") {
                cumulative_delay += auto_advance_seconds;
                blocked_by_wait = true;
                continue;
            }
            if (event.kind == "dialogue" && !payload_bool(event, "auto", false)) {
                cumulative_delay += auto_advance_seconds;
                blocked_by_wait = true;
                continue;
            }
            if (event.kind == "achieve_ending") {
                PendingScriptEffect effect;
                effect.kind = event.kind;
                effect.ending_id =
                    static_cast<int>(payload_number(event, "ending_id", 0.0));
                queue_effect(std::move(effect));
            } else if (event.kind == "show_ending") {
                PendingScriptEffect effect;
                effect.kind = event.kind;
                effect.heading_key = payload_string(event, "heading_key");
                effect.name_key = payload_string(event, "name_key");
                effect.voice_key = payload_string(event, "voice_key");
                queue_effect(std::move(effect));
            } else if (event.kind == "hide_ending") {
                PendingScriptEffect effect;
                effect.kind = event.kind;
                queue_effect(std::move(effect));
            } else if (event.kind == "fade_in" || event.kind == "fade_out") {
                PendingScriptEffect effect;
                effect.kind = event.kind;
                effect.duration = payload_number(event, "duration", 0.0);
                queue_effect(std::move(effect));
            } else if (event.kind == "set_bgm_volume") {
                PendingScriptEffect effect;
                effect.kind = event.kind;
                effect.duration = payload_number(event, "duration", 0.0);
                const dg::story::Json* volume = event.payload.find("volume");
                if (volume != nullptr && volume->is_number()) {
                    effect.has_volume = true;
                    effect.volume = volume->as_double();
                }
                queue_effect(std::move(effect));
            } else if (event.kind == "show_growth_screen") {
                // BCS_ChobiCommand_ShowGrowthScreen Execute 0x144d86f30:
                // fresh WB_GameOver_C with IsLevelUpOnly=0, RetryText override
                // = decoded RetryText (8 exports, all SYS_05BTN_END_020) and
                // hide byte +0x340 = 0. No trace row; the GameOver-state flag
                // and the command-widget instance are separate.
                growth_widget.apply_show_growth_screen(
                    payload_text_key(event, "retry_text_key", "retry_text"));
            } else if (event.kind == "show_growth_screen_left_only") {
                // BCS_ChobiCommand_ShowGrowthScreenLeftOnly virtual slot
                // +0x2e8 -> 0x144d872c0: fresh WB_GameOver_C with
                // IsLevelUpOnly=0, empty override, hide byte +0x340 = 1.
                growth_widget.apply_show_growth_screen_left_only();
            } else if (event.kind == "show_level_up") {
                // BCS_ChobiCommand_ShowLevelUp Execute 0x144d890b0: fresh
                // WB_GameOver_C with IsLevelUpOnly=1, empty override, hide=0
                // (OnGrowthFinished opens WB_LevelUpOk).
                growth_widget.apply_show_level_up();
            }
        }
    }
    applying_script_effects = false;
    apply_script_effects_due();
}

void SessionContext::run_script(std::string_view script_id, bool async, ScriptDone on_complete,
                                const ScriptRunArgs& args, ScriptDone on_aborted,
                                ScriptDone on_failed, ScriptDone on_executed) {
    last_script = std::string(script_id);
    ++running_scripts;
    std::string detail = std::string(script_id) + (async ? " async" : " sync");
    const std::string args_text = args.describe();
    if (!args_text.empty()) {
        detail += " " + args_text;
    }
    record("script", active_trace_name(*this), current_tick, detail);
    std::string script_copy(script_id);
    auto finish = [this, script_copy, body = std::move(on_executed),
                   cb = std::move(on_complete)]() {
        // Original semantics (RunScriptAsync): the script's decoded commands
        // execute inside the script body and OnCompleted fires only after the
        // script finishes, so body effects record before script_completed.
        if (body) {
            body();
        }
        if (running_scripts > 0) {
            --running_scripts;
        }
        last_script_completed = script_copy;
        record("script_completed", active_trace_name(*this), current_tick, script_copy);
        // Apply decoded script effects before the continuation observes them.
        apply_script_execution_effects();
        if (cb) {
            cb();
        }
    };
    auto abort = [this, script_copy, cb = std::move(on_aborted)]() {
        if (running_scripts > 0) {
            --running_scripts;
        }
        last_script_completed = script_copy;
        record("script_aborted", active_trace_name(*this), current_tick, script_copy);
        apply_script_execution_effects();
        if (cb) {
            cb();
        }
    };
    // OnFailed has its own continuation. When the caller did not supply one,
    // leave the callback empty so the runner falls back to on_aborted (and
    // finally on_complete), matching the pre-fix 2-callback contract.
    ScriptDone fail;
    if (on_failed) {
        fail = [this, script_copy, cb = std::move(on_failed)]() {
            if (running_scripts > 0) {
                --running_scripts;
            }
            last_script_completed = script_copy;
            record("script_failed", active_trace_name(*this), current_tick, script_copy);
            // Same contract as finish/abort: a faulted execution's decoded
            // events (if any) are applied before the OnFailed continuation.
            apply_script_execution_effects();
            if (cb) {
                cb();
            }
        };
    }
    if (!scripts) {
        finish();
        return;
    }
    ScriptRequest request;
    request.script_id = script_copy;
    request.async = async;
    request.args = args;
    scripts->run_script(request, std::move(finish), std::move(abort), std::move(fail));
    // StoryScriptRunner records its execution before returning (even when an
    // async completion callback is deferred); consume it now so script
    // effects are visible to the caller before any pump().
    apply_script_execution_effects();
}

// ---------------------------------------------------------------------------
// State implementation helpers
// ---------------------------------------------------------------------------

namespace {

using dg::core::Event;
using dg::core::EventResult;
using dg::core::EventType;
using dg::core::State;
using dg::core::StateMachine;
using dg::core::TickContext;

std::string bool_text(bool value) { return value ? "true" : "false"; }

// Trace rows are line-oriented (seq|tick|action|state|detail); keep embedded
// CR/LF in recovered localized ending text escaped.
std::string escape_trace_detail(std::string_view text) {
    std::string out;
    out.reserve(text.size());
    for (const char ch : text) {
        if (ch == '\r') {
            out += "\\r";
        } else if (ch == '\n') {
            out += "\\n";
        } else {
            out.push_back(ch);
        }
    }
    return out;
}

// SendGameplayEventToAll broadcasts carry a marker payload so the session's
// own input handlers never mistake a re-broadcast tag (for example
// Glass.Selected sent by SelectGlassPlayer K[61]) for a fresh external input.
struct BroadcastEchoTag {
    std::uint32_t magic = 0x44474543u; // 'DGEC'
};
constexpr std::uint32_t kBroadcastEchoMagic = 0x44474543u;

bool is_broadcast_echo(const Event& event) {
    return event.holds<BroadcastEchoTag>() &&
           event.as<BroadcastEchoTag>().magic == kBroadcastEchoMagic;
}

std::unique_ptr<State> make_state_impl(StateIndex index, std::shared_ptr<SessionContext> context);

class SessionStateBase : public State {
public:
    SessionStateBase(std::shared_ptr<SessionContext> ctx, StateIndex index)
        : ctx_(std::move(ctx)), index_(index) {}

    std::string_view name() const override { return state_id(index_); }

    EventResult handle_event(StateMachine& sm, const Event& event) final {
        SessionContext& ctx = *ctx_;
        ctx.current_tick = sm.tick_index();
        ctx.current_seconds = sm.elapsed();
        ctx.apply_script_execution_effects();
        if (is_broadcast_echo(event)) {
            return EventResult::Consumed; // own SendGameplayEventToAll tag
        }
        if (event.type == session_events::kPause) {
            if (ctx.menu_blocked) {
                ctx.record("menu_blocked", name(), sm.tick_index(),
                           "bBlocksGameMenu=true pause_ignored");
            } else {
                ctx.record("open_game_menu", name(), sm.tick_index(), "game_menu");
                if (ctx.game_menu) {
                    ctx.game_menu->open_game_menu();
                }
            }
            return EventResult::Consumed;
        }
        return handle_game_event(sm, event);
    }

    // Restores the CDO-driven context fields when a state below a popped
    // overlay becomes active again (for example SelectedGlassBoth after Cheer).
    void on_resume(StateMachine& sm) override { restore_active_context(sm); }

    // Advance the decoded-script effect timeline (timed Wait / WaitNext
    // barriers) on the state-machine clock. BustPlayerState and GameOverState
    // override update() and call this base implementation first.
    void update(StateMachine& sm, const TickContext& tick) override {
        (void)tick;
        SessionContext& ctx = *ctx_;
        ctx.current_seconds = sm.elapsed();
        ctx.apply_script_execution_effects();
    }

protected:
    void restore_active_context(StateMachine& sm) {
        SessionContext& ctx = *ctx_;
        ctx.current_tick = sm.tick_index();
        ctx.current_seconds = sm.elapsed();
        ctx.apply_script_execution_effects();
        const StateSpec& spec = state_spec(index_);
        ctx.active_state = index_;
        ctx.current_phase = spec.phase;
        ctx.menu_blocked = spec.blocks_game_menu;
    }

    virtual EventResult handle_game_event(StateMachine& sm, const Event& event) {
        (void)sm;
        (void)event;
        return EventResult::PassThrough;
    }

    std::shared_ptr<SessionContext> ctx_;
    StateIndex index_;
};

void begin_gameplay_state(SessionContext& ctx, StateIndex index, StateMachine& sm) {
    const StateSpec& spec = state_spec(index);
    ctx.active_state = index;
    ctx.current_phase = spec.phase;
    ctx.menu_blocked = spec.blocks_game_menu;
    ctx.current_seconds = sm.elapsed();
    ctx.apply_script_execution_effects();
    ctx.last_achievement_stat.clear();
    ctx.record("enter", spec.id, sm.tick_index());
    if (spec.blocks_game_menu) {
        ctx.record("menu_block", spec.id, sm.tick_index(), "bBlocksGameMenu=true");
    }
    if (spec.ends_fam_skill_on_begin) {
        ctx.record("fam_skill_end", spec.id, sm.tick_index(), "bEndsFamSkillOnBegin=true");
    }
    if (!spec.achievement_stat.empty()) {
        ctx.last_achievement_stat = std::string(spec.achievement_stat);
        ctx.record("achievement_stat", spec.id, sm.tick_index(),
                   std::string(spec.achievement_stat));
    }
    bool camera_near = false;
    for (const std::string_view tag : spec.owned_tags) {
        ctx.record("tag", spec.id, sm.tick_index(), std::string(tag));
        if (tag == "Bacchus.MainGame.Camera.Mode.Near") {
            camera_near = true;
        }
    }
    if (camera_near) {
        if (ctx.presentation) {
            ctx.presentation->set_camera_mode("Near");
        }
        ctx.record("camera_mode", spec.id, sm.tick_index(), "Near");
    }
    if (ctx.policies.on_state_entered) {
        ctx.policies.on_state_entered(ctx, index);
    }
}

void replace_with(StateMachine& sm, const std::shared_ptr<SessionContext>& ctx, StateIndex from,
                  StateIndex to, std::string_view tid, std::string_view suffix = {}) {
    std::string detail = "to=" + std::string(state_id(to)) + " " + std::string(tid);
    if (!suffix.empty()) {
        detail += " " + std::string(suffix);
    }
    ctx->record("transition", state_id(from), sm.tick_index(), std::move(detail));
    sm.request_replace(make_state_impl(to, ctx));
}

void broadcast(StateMachine& sm, SessionContext& ctx, std::string_view state,
               EventType type, std::string_view detail = {}) {
    std::string text(event_type_name(type));
    if (!detail.empty()) {
        text += " " + std::string(detail);
    }
    ctx.record("send_event", state, sm.tick_index(), std::move(text));
    (void)sm.events().push(Event::make(type, BroadcastEchoTag{}));
}

bar::RuleContext make_rule_context(const SessionContext& ctx) {
    bar::RuleContext rc;
    rc.hard_mode = ctx.progress && ctx.progress->difficulty() == scoring::Difficulty::Hard;
    rc.player_intoxication = ctx.player_intoxication;
    rc.player_alcohol_max = ctx.player_alcohol_max;
    rc.fam_intoxication = ctx.fam_intoxication;
    rc.fam_alcohol_max = ctx.fam_alcohol_max;
    rc.unlocked_drinks = ctx.unlocked_drinks;
    rc.combo_pick = false;
    return rc;
}

// p16 agent-12: build the recovered-selector input from the session mirror.
// Session RNG is host SplitMix64 (bar::DeterministicRng), not native CRT rand();
// two draws are mapped to 15-bit selector rolls for the combo gate and the
// weighted pick. This bridge is isolated here and documented as a host policy
// (native seedless rand() cannot be replayed).
fam_session::FamSessionSelectionInput make_fam_selection_input(SessionContext& ctx) {
    fam_session::FamSessionSelectionInput input;
    input.game_level_index = ctx.game_level_index;
    input.difficulty_hard =
        ctx.progress && ctx.progress->difficulty() == scoring::Difficulty::Hard;
    input.fam_intoxication = ctx.fam_intoxication;
    input.fam_alcohol_max = ctx.fam_alcohol_max;
    input.unlocked_drink_ids = ctx.unlocked_drinks;
    input.rand15_combo = static_cast<int>(ctx.rng.next_u64() & 0x7FFFu);
    input.rand15_single = static_cast<int>(ctx.rng.next_u64() & 0x7FFFu);
    return input;
}

void setup_drink_deck(SessionContext& ctx, StateMachine& sm, std::string_view state) {
    const bar::RulesCatalog& catalog = ctx.rules_catalog();
    bar::DeckBuildResult res = bar::build_turn_glasses(catalog, make_rule_context(ctx),
                                                       ctx.active_fam_rule_id, ctx.rng,
                                                       ctx.rule_hooks);
    if (res.ok) {
        ctx.board_glasses = res.glasses;
        ctx.board_glass_count = static_cast<int>(res.glasses.size());
        ctx.record("setup_drink_deck", state, sm.tick_index(),
                   "ok=true pattern=" + std::to_string(res.pattern_index) +
                       " glasses=" + std::to_string(res.glasses.size()));
    } else {
        ctx.board_glasses.clear();
        ctx.board_glass_count = 0;
        std::string unresolved(res.unresolved_id);
        if (unresolved.empty()) {
            unresolved = res.error.empty() ? "unknown" : res.error;
        }
        ctx.record("setup_drink_deck", state, sm.tick_index(),
                   "ok=false unresolved=" + unresolved + " glasses=0");
    }
}

bool is_bust_outcome(bar::BustOutcome outcome) {
    return outcome == bar::BustOutcome::Busted || outcome == bar::BustOutcome::OverkillBusted;
}

// p87: recovered BCS_PlayerProgressSubsystem / BCS_GameManager / level data
// adapter (p87_agent43_fam_level_state.h, native 0x144de6ab0/0x144de6b00/
// 0x144df0df0/0x144df0c30/0x144e0ab30). SessionContext::round_index is the
// 1-based round number; native progress+0x274 stores round_index-1 and
// callers pass +0x274+1 to GetRoundData/GetRoundCostBase.
fam_level::LevelRuntimeState make_level_runtime_state(const SessionContext& ctx) {
    fam_level::LevelRuntimeState st;
    st.game_level_index = ctx.game_level_index;
    st.round_index = ctx.round_index > 0 ? ctx.round_index - 1 : 0;
    st.hard_flag =
        ctx.progress && ctx.progress->difficulty() == scoring::Difficulty::Hard;
    st.manager_present = true;
    st.manager_level_count = fam_level::kCookedGameLevelCount;
    st.epoch = ctx.level_epoch;
    st.price_scale = ctx.price_scale;
    st.free_reroll_base = ctx.free_reroll_base;
    st.free_reroll_bonus = ctx.free_reroll_bonus;
    st.reroll_epoch_cache = ctx.reroll_epoch_cache;
    st.reroll_cached_max = ctx.reroll_cached_max;
    return st;
}

void store_reroll_cache(SessionContext& ctx, const fam_level::LevelRuntimeState& st) {
    // Native GetRerollCost mutates +0x66c/+0x670 only on the epoch-mismatch or
    // count < cachedMax reset path (D1: same-epoch count>=cachedMax leaves
    // +0x670 unchanged).
    ctx.reroll_epoch_cache = st.reroll_epoch_cache;
    ctx.reroll_cached_max = st.reroll_cached_max;
}

void refresh_recovered_level_state(SessionContext& ctx) {
    fam_level::LevelRuntimeState st = make_level_runtime_state(ctx);
    const dg::gameplay::fam::RecoveredGameLevel* level =
        fam_level::get_current_game_level(st);
    const int round_number = ctx.round_index > 0 ? ctx.round_index : 1;
    ctx.hard_modifiers_active = fam_level::select_active_difficulty(st).hard;
    ctx.fam_alcohol_max = fam_level::current_fam_alcohol_max(st);
    ctx.reroll_cost =
        level != nullptr ? fam_level::get_round_cost_base(*level, round_number)
                         : fam_level::kLevelRerollFallback;
    ctx.level_round_count =
        level != nullptr ? static_cast<int>(level->rounds.size()) : 0;
    ctx.level_fam_alcohol_max =
        level != nullptr
            ? fam_level::get_round_data(*level, round_number).fam_alcohol_max
            : 0;
    store_reroll_cache(ctx, st);
}

void sync_reroll_baseline(SessionContext& ctx) {
    // Host policy: like a Blueprint HUD query with count=0, seed the native
    // epoch cache on state entry. On an epoch mismatch GetRerollCost stores
    // (epoch, count=0) and returns cost 0, so the first paid reroll ordinal 1
    // is charged the recovered round base cost.
    fam_level::LevelRuntimeState st = make_level_runtime_state(ctx);
    (void)fam_level::get_reroll_cost(st, 0);
    store_reroll_cache(ctx, st);
}

bool handle_reroll(SessionContext& ctx, StateMachine& sm, std::string_view state) {
    // p87: recovered GetRerollCost 0x144df0c30 for the upcoming reroll ordinal
    // (count = reroll_count + 1). Rejected attempts leave the native epoch
    // cache untouched. The active Fam rule MultiplyCostCoin multiplier is the
    // same recovered CostScaler layer used by p16 agent-37.
    fam_level::LevelRuntimeState rt = make_level_runtime_state(ctx);
    const int ordinal = ctx.reroll_count + 1;
    const fam_level::RerollCostResult quote =
        fam_level::preview_reroll_cost(rt, ordinal);
    const int cost =
        fam_session_a37::fam_session_spend_cost(quote.cost, ctx.active_fam_rule_id);
    if (ctx.progress->coin() < cost) {
        ctx.record("reroll_rejected", state, sm.tick_index(),
                   "cost=" + std::to_string(cost) +
                       " coin=" + std::to_string(ctx.progress->coin()));
        return true;
    }
    // Commit native GetRerollCost cache side effects (+0x66c/+0x670).
    const fam_level::RerollCostResult applied = fam_level::get_reroll_cost(rt, ordinal);
    store_reroll_cache(ctx, rt);
    const int charged =
        fam_session_a37::fam_session_spend_cost(applied.cost, ctx.active_fam_rule_id);
    const int before_coin = ctx.progress->coin();
    ctx.progress->add_coin(-charged);
    const int after_coin = ctx.progress->coin();
    if (ctx.presentation) {
        ctx.presentation->update_coin_display(before_coin, after_coin);
    }
    ctx.last_coin_delta = -charged;
    ++ctx.reroll_count;
    ctx.record("reroll", state, sm.tick_index(),
               "cost=" + std::to_string(charged) + " coin=" + std::to_string(before_coin) +
                   "->" + std::to_string(after_coin) +
                   " count=" + std::to_string(ctx.reroll_count));
    return true;
}

// ---------------------------------------------------------------------------
// MapEntry (LV_Sandbox_MainGame LevelScriptActor: G06/G07/G08)
// ---------------------------------------------------------------------------

class MapEntryState final : public SessionStateBase {
public:
    MapEntryState(std::shared_ptr<SessionContext> ctx, std::string options)
        : SessionStateBase(std::move(ctx), StateIndex::Count), options_(std::move(options)) {}

    std::string_view name() const override { return kMapEntryStateName; }

    void on_enter(StateMachine& sm) override {
        SessionContext& ctx = *ctx_;
        ctx.current_tick = sm.tick_index();
        ctx.map_active = true;
        ctx.map_entered = true;
        ctx.map_options = options_;
        ctx.level_exited = false;
        ctx.start_game_phase_started = false;
        ctx.awaiting_start_game_phase = true;
        ctx.active_state = StateIndex::Count;
        ctx.menu_blocked = false;
        ctx.record("map_enter", kMapEntryStateName, sm.tick_index(),
                   "options=" + (options_.empty() ? std::string("<none>") : options_));

        // ReceiveBeginPlay: StartCameraFade + WB_SharedDialogue_C added to screen (0).
        if (ctx.presentation) {
            ctx.presentation->start_camera_fade(1.0);
            ctx.presentation->show_widget("WB_SharedDialogue");
        }
        ctx.record("begin_play", kMapEntryStateName, sm.tick_index(),
                   "StartCameraFade+WB_SharedDialogue");

        const MapEntryPlan plan = parse_map_entry_options(options_);
        ctx.entry_mode = plan.mode;
        ctx.record("from_option", kMapEntryStateName, sm.tick_index(),
                   "From=" + (plan.from_option.empty() ? std::string("<absent>")
                                                        : plan.from_option) +
                       " branch=" + map_entry_mode_name(plan.mode));

        const std::shared_ptr<SessionContext> self = ctx_;
        if (plan.mode == MapEntryMode::NewGame) {
            // G06: From=="NewGame" -> RunScriptAsync(CS_EVENT_000_00); OnCompleted K[39] @1068
            // clears bStartNewGame.
            ctx.b_is_event_scene = true;
            ctx.run_script(plan.script, true, [self]() {
                self->progress->set_b_start_new_game(false);
                self->record("clear_start_new_game", kMapEntryStateName, self->current_tick,
                             "OnCompleted CS_EVENT_000_00 bStartNewGame=false");
            });
        } else if (plan.mode == MapEntryMode::Continue) {
            // G07: From=="Continue" -> RunScript(CS_Search_Continue).
            ctx.b_is_event_scene = false;
            ctx.run_script(plan.script, false);
        } else {
            // G08: otherwise GetWorldSubsystem(BCS_MainGameSubsystem) + StartGamePhase.
            ctx.b_is_event_scene = false;
            ctx.record("direct_entry", kMapEntryStateName, sm.tick_index(),
                       "From absent/other -> StartGamePhase");
        }
        maybe_start_game_phase(ctx, sm, self);
    }

    void on_exit(StateMachine& sm) override {
        (void)sm;
        ctx_->awaiting_start_game_phase = false;
    }

private:
    std::string options_;
};

// ---------------------------------------------------------------------------
// Start (T01)
// ---------------------------------------------------------------------------

class StartState final : public SessionStateBase {
public:
    explicit StartState(std::shared_ptr<SessionContext> ctx)
        : SessionStateBase(std::move(ctx), StateIndex::Start) {}

    void on_enter(StateMachine& sm) override {
        SessionContext& ctx = *ctx_;
        ctx.current_tick = sm.tick_index();
        begin_gameplay_state(ctx, StateIndex::Start, sm);
        // fix12a helper agent-56: original RestartMainGame 0x144df5ed0 sets
        // +0x459=1 (0x144df5ef8) before calling StartGamePhase override
        // 0x144df8240. StartGamePhase branches at 0x144df831b (cmp byte
        // [rdi+0x459],r13b) / 0x144df8322 (jne 0x144df8600), skipping
        // 0x144df8328..0x144df85dc: no round/level parameter recompute
        // (progress+0x274+1 at 0x144df836c, 0x144e35b20 at 0x144df8428) and
        // no 0x144e06a30/[0x644] reset. Keep the same round and runtime
        // mirrors on the T27 restart; only a normal Start advances 0->1.
        const bool restart_main_game = ctx.start_game_phase_restart;
        ctx.start_game_phase_restart = false;
        if (restart_main_game) {
            ctx.record("start_game_phase_restart", name(), sm.tick_index(),
                       "RestartMainGame [0x459]=1 -> skip round_index advance/level refresh "
                       "(0x144df831b/0x144df8322 jne 0x144df8600) round_index=" +
                           std::to_string(ctx.round_index));
        } else {
            ctx.round_index += 1;
            // p87: recovered GetCurrentFamAlcoholMax / GetRoundCostBase for the
            // current level and 1-based round (DA_GameLevel_01..05).
            refresh_recovered_level_state(ctx);
        }
        if (ctx.presentation) {
            ctx.presentation->show_widget("WB_MainGame");
        }
        ctx.record("init", name(), sm.tick_index(),
                   "round_index=" + std::to_string(ctx.round_index) +
                       " max_alcohol=" + std::to_string(ctx.player_alcohol_max) +
                       " event_scene=" + bool_text(ctx.b_is_event_scene));
        ctx.record("level_runtime", name(), sm.tick_index(),
                   "level=" + std::to_string(ctx.game_level_index) +
                       " round=" + std::to_string(ctx.round_index) +
                       " fam_alcohol_max=" + std::to_string(ctx.fam_alcohol_max) +
                       " round_cost_base=" + std::to_string(ctx.reroll_cost) +
                       " hard=" + bool_text(ctx.hard_modifiers_active));
        ctx.record("activate_effect", name(), sm.tick_index(), "GA_MainGame_UpdateDrunkEffect");
        if (ctx.b_is_event_scene) {
            ctx.record("run_by_event", name(), sm.tick_index(), "bIsEventScene=true");
        } else {
            ctx.record("run", name(), sm.tick_index(), "bIsEventScene=false");
        }
        ctx.run_script("CS_Battle_Start", false);
        replace_with(sm, ctx_, StateIndex::Start, StateIndex::PlayDrinkToBoard, "T01");
    }
};

// ---------------------------------------------------------------------------
// PlayDrinkToBoard (T02)
// ---------------------------------------------------------------------------

class PlayDrinkToBoardState final : public SessionStateBase {
public:
    explicit PlayDrinkToBoardState(std::shared_ptr<SessionContext> ctx)
        : SessionStateBase(std::move(ctx), StateIndex::PlayDrinkToBoard) {}

    void on_enter(StateMachine& sm) override {
        SessionContext& ctx = *ctx_;
        ctx.current_tick = sm.tick_index();
        begin_gameplay_state(ctx, StateIndex::PlayDrinkToBoard, sm);
        // p87: refresh recovered level/round mirrors, then set the state's
        // RerollCost variable to GetRoundCostBase and seed the D1 reroll cache.
        refresh_recovered_level_state(ctx);
        sync_reroll_baseline(ctx);
        ctx.reroll_count = 0;
        ctx.record("variable", name(), sm.tick_index(),
                   "RerollCost=" + std::to_string(ctx.reroll_cost));
        ctx.run_script("CS_Battle_Bottle_Wait_Select", false);
        ctx.record("wait", name(), sm.tick_index(),
                   "bottle_select Accept=Menu.Confirm Cancel=Menu.Cancel Reroll=Reroll");
    }

protected:
    EventResult handle_game_event(StateMachine& sm, const Event& event) override {
        SessionContext& ctx = *ctx_;
        if (event.type == session_events::kConfirm) {
            ctx.record("action", name(), sm.tick_index(), "Accept");
            ctx.run_script("CS_Battle_Bottle_Confirm", false);
            replace_with(sm, ctx_, StateIndex::PlayDrinkToBoard,
                         StateIndex::ShuffleDrinksOnBoard, "T02",
                         "bIsFinished1stCheer=" + bool_text(ctx.b_is_finished_1st_cheer));
            return EventResult::Consumed;
        }
        if (event.type == session_events::kCancel) {
            ctx.record("action", name(), sm.tick_index(), "Cancel");
            ctx.run_script("CS_Battle_Bottle_Cancel", false);
            return EventResult::Consumed;
        }
        if (event.type == session_events::kReroll) {
            handle_reroll(ctx, sm, name());
            return EventResult::Consumed;
        }
        return EventResult::PassThrough;
    }
};

// ---------------------------------------------------------------------------
// ShuffleDrinksOnBoard (T03)
// ---------------------------------------------------------------------------

class ShuffleDrinksOnBoardState final : public SessionStateBase {
public:
    explicit ShuffleDrinksOnBoardState(std::shared_ptr<SessionContext> ctx)
        : SessionStateBase(std::move(ctx), StateIndex::ShuffleDrinksOnBoard) {}

    void on_enter(StateMachine& sm) override {
        SessionContext& ctx = *ctx_;
        ctx.current_tick = sm.tick_index();
        begin_gameplay_state(ctx, StateIndex::ShuffleDrinksOnBoard, sm);
        broadcast(sm, ctx, name(), session_events::kShuffleStart);
        setup_drink_deck(ctx, sm, name());
        broadcast(sm, ctx, name(), session_events::kShuffleEnd);
        if (ctx.presentation) {
            ctx.presentation->play_sequence("LS_GlassShuffle");
        }
        ctx.record("sequence", name(), sm.tick_index(), "LS_GlassShuffle");
        ctx.record("activate_on_director", name(), sm.tick_index(),
                   "GA_MainGameState_SelectTrickCard_C");
        replace_with(sm, ctx_, StateIndex::ShuffleDrinksOnBoard, StateIndex::SelectTrickCard, "T03");
    }
};

// ---------------------------------------------------------------------------
// SelectTrickCard (T04)
// ---------------------------------------------------------------------------

class SelectTrickCardState final : public SessionStateBase {
public:
    explicit SelectTrickCardState(std::shared_ptr<SessionContext> ctx)
        : SessionStateBase(std::move(ctx), StateIndex::SelectTrickCard) {}

    void on_enter(StateMachine& sm) override {
        SessionContext& ctx = *ctx_;
        ctx.current_tick = sm.tick_index();
        begin_gameplay_state(ctx, StateIndex::SelectTrickCard, sm);
        ctx.run_script("CS_Battle_Trick_Wait_Select", false);
        ctx.record("wait", name(), sm.tick_index(),
                   "trick_card_select SkillItem.Selected|Menu.Confirm");
    }

protected:
    EventResult handle_game_event(StateMachine& sm, const Event& event) override {
        SessionContext& ctx = *ctx_;
        if (event.type == session_events::kSkillItemSelected) {
            const int skill = event.holds<int>() ? event.as<int>() : ctx.default_skill_item;
            ctx.selected_trick_skill_id = skill;
            ctx.record("select_trick_card", name(), sm.tick_index(),
                       "skill=" + std::to_string(skill));
        } else if (event.type == session_events::kConfirm) {
            ctx.selected_trick_skill_id = 0;
            ctx.record("finish_trick_card", name(), sm.tick_index(), "confirm_no_card");
        } else {
            return EventResult::PassThrough;
        }
        ctx.run_script("CS_Battle_Trick_Select_End", false);
        broadcast(sm, ctx, name(), session_events::kSkillMovieEnd);
        replace_with(sm, ctx_, StateIndex::SelectTrickCard, StateIndex::SelectGlassPlayer, "T04");
        return EventResult::Consumed;
    }
};

// ---------------------------------------------------------------------------
// SelectGlassPlayer (T05 / T06)
// ---------------------------------------------------------------------------

class SelectGlassPlayerState final : public SessionStateBase {
public:
    explicit SelectGlassPlayerState(std::shared_ptr<SessionContext> ctx)
        : SessionStateBase(std::move(ctx), StateIndex::SelectGlassPlayer) {}

    void on_enter(StateMachine& sm) override {
        SessionContext& ctx = *ctx_;
        ctx.current_tick = sm.tick_index();
        begin_gameplay_state(ctx, StateIndex::SelectGlassPlayer, sm);
        ctx.run_script("CS_Battle_Glass_Wait_Select", false);
        ctx.record("activate_ability", name(), sm.tick_index(), "GA_Fam_WaitPlayerAction");
        ctx.record("wait", name(), sm.tick_index(), "Glass.Selected");
    }

protected:
    EventResult handle_game_event(StateMachine& sm, const Event& event) override {
        SessionContext& ctx = *ctx_;
        if (event.type != session_events::kGlassSelected) {
            return EventResult::PassThrough;
        }
        GlassSelection pick;
        if (event.holds<GlassSelection>()) {
            pick = event.as<GlassSelection>();
        } else {
            pick = GlassSelection{0, ctx.player_drink_id};
        }
        ctx.player_glass_slot = pick.slot;
        ctx.player_drink_id = pick.drink_id;
        ctx.record("glass_selected", name(), sm.tick_index(),
                   "slot=" + std::to_string(pick.slot) + " drink=" + std::to_string(pick.drink_id));
        ctx.run_script("CS_Battle_Glass_Selected", false);
        broadcast(sm, ctx, name(), session_events::kGlassSelected,
                  "slot=" + std::to_string(pick.slot) + " drink=" + std::to_string(pick.drink_id));
        // T06 recovered guard: HasGameplayTag(Twice.Player) OnHasTag @1753
        // (Skip.Player fast path is absent in SelectGlassPlayer) ->
        // GiveAbilityAndActivateOnceWithEventData(SelectGlassPlayer_C, Level=1)
        // -> K2_EndAbility self re-entry. Otherwise T05 SelectGlassBartender.
        const bool twice_player = ctx.glass_twice_player_tag && !ctx.glass_skip_player_tag;
        ctx.record("tag_check", name(), sm.tick_index(),
                   "HasGameplayTag(Twice.Player)@1753=" + bool_text(twice_player) +
                       " Skip.Player=" + bool_text(ctx.glass_skip_player_tag));
        if (twice_player) {
            ctx.b_is_reverse_glass_select = true;
            ctx.record("reactivate_self", name(), sm.tick_index(),
                       "GiveAbilityAndActivateOnceWithEventData(GA_MainGameState_SelectGlassPlayer_C, Level=1)");
            replace_with(sm, ctx_, StateIndex::SelectGlassPlayer, StateIndex::SelectGlassPlayer,
                         "T06", "Twice.Player@1753 Level=1");
        } else {
            ctx.b_is_reverse_glass_select = false;
            replace_with(sm, ctx_, StateIndex::SelectGlassPlayer, StateIndex::SelectGlassBartender,
                         "T05");
        }
        return EventResult::Consumed;
    }
};

// ---------------------------------------------------------------------------
// SelectGlassBartender (T07 / T08)
// ---------------------------------------------------------------------------

class SelectGlassBartenderState final : public SessionStateBase {
public:
    explicit SelectGlassBartenderState(std::shared_ptr<SessionContext> ctx)
        : SessionStateBase(std::move(ctx), StateIndex::SelectGlassBartender) {}

    void on_enter(StateMachine& sm) override {
        SessionContext& ctx = *ctx_;
        ctx.current_tick = sm.tick_index();
        begin_gameplay_state(ctx, StateIndex::SelectGlassBartender, sm);
        ctx.fam_glass_selected = false;
        ctx.record("activate_ability", name(), sm.tick_index(), "GA_Fam_SelectGlass");
        ctx.record("wait", name(), sm.tick_index(), "Glass.Selected.Fam");
    }

protected:
    EventResult handle_game_event(StateMachine& sm, const Event& event) override {
        SessionContext& ctx = *ctx_;
        if (event.type != session_events::kGlassSelectedFam) {
            return EventResult::PassThrough;
        }
        GlassSelection pick;
        if (event.holds<GlassSelection>()) {
            pick = event.as<GlassSelection>();
        } else {
            pick = GlassSelection{1, ctx.fam_drink_id};
        }
        ctx.fam_glass_slot = pick.slot;
        ctx.fam_drink_id = pick.drink_id;
        ctx.fam_glass_selected = true;
        ctx.record("glass_selected_fam", name(), sm.tick_index(),
                   "slot=" + std::to_string(pick.slot) + " drink=" + std::to_string(pick.drink_id));
        broadcast(sm, ctx, name(), session_events::kGlassSelectedFam,
                  "slot=" + std::to_string(pick.slot) + " drink=" + std::to_string(pick.drink_id));
        // T07/T08 recovered guard:
        //   HasGameplayTag(Twice.Fam) -> SendGameplayEventToAll(Glass.Selected.Fam)
        //     + re-grant GA_Fam_SelectGlass_C (self loop, no transition row).
        //   HasGameplayTag(Skip.Player) @1975 -> unconditional T07.
        //   GlassPlacementHandler::IsSelectedByPlayerAndBartender() switch @1722:
        //     true -> T07 SelectedGlassBoth; false -> T08 SelectGlassPlayer_C K[53].
        if (ctx.glass_twice_fam_tag) {
            ctx.record("tag_check", name(), sm.tick_index(),
                       "HasGameplayTag(Twice.Fam)=true -> SendGameplayEventToAll + re-grant GA_Fam_SelectGlass_C");
            return EventResult::Consumed;
        }
        const bool skip_player = ctx.glass_skip_player_tag;
        const bool both = skip_player || ctx.glass_is_selected_by_player_and_bartender;
        ctx.record("tag_check", name(), sm.tick_index(),
                   "Skip.Player@1975=" + bool_text(skip_player) +
                       " IsSelectedByPlayerAndBartender=" +
                       bool_text(ctx.glass_is_selected_by_player_and_bartender));
        if (both) {
            ctx.both_glass_slot = pick.slot;
            replace_with(sm, ctx_, StateIndex::SelectGlassBartender, StateIndex::SelectedGlassBoth,
                         "T07", "IsSelectedByPlayerAndBartender=true");
        } else {
            replace_with(sm, ctx_, StateIndex::SelectGlassBartender, StateIndex::SelectGlassPlayer,
                         "T08", "switch@1722 SelectGlassPlayer_C K[53]");
        }
        return EventResult::Consumed;
    }
};

// ---------------------------------------------------------------------------
// SelectedGlassBoth (T09 / T10)
// ---------------------------------------------------------------------------

class SelectedGlassBothState final : public SessionStateBase {
public:
    explicit SelectedGlassBothState(std::shared_ptr<SessionContext> ctx)
        : SessionStateBase(std::move(ctx), StateIndex::SelectedGlassBoth) {}

    void on_enter(StateMachine& sm) override {
        SessionContext& ctx = *ctx_;
        ctx.current_tick = sm.tick_index();
        begin_gameplay_state(ctx, StateIndex::SelectedGlassBoth, sm);
        forwarded_ = false;
        ctx.cheer_launched = false;
        ctx.waiting_for_turn_end = true;
        if (ctx.presentation) {
            ctx.presentation->play_sequence("GlassToCenter");
        }
        ctx.record("choreography", name(), sm.tick_index(), "glass_to_center_timeline");
        // T10 recovered (p05 V-T10): unconditional entry K2_ActivateAbility ->
        // WaitDelay(0.2) -> OnFinish_1A2F @3213 -> K[103] @2961
        // GiveAbilityAndActivateOnceWithEventData(GA_MainGameState_Cheer_C).
        ctx.cheer_launched = true;
        ctx.record("wait_delay", name(), sm.tick_index(), "0.2 -> OnFinish_1A2F@3213");
        ctx.record("transition", name(), sm.tick_index(),
                   "to=Cheer T10 (GiveAbilityAndActivateOnceWithEventData)");
        sm.request_push(make_state_impl(StateIndex::Cheer, ctx_));
        ctx.record("wait", name(), sm.tick_index(), "Turn.End (K[12] @219; source unresolved Q3)");
    }

    void on_pause(StateMachine& sm) override {
        ctx_->current_tick = sm.tick_index();
        ctx_->record("pause", name(), sm.tick_index(),
                     "cheer_launched=" + bool_text(ctx_->cheer_launched));
    }

    void on_resume(StateMachine& sm) override {
        // Cheer safe path pops back here (K[462] K2_EndAbility).
        restore_active_context(sm);
        ctx_->record("resume", name(), sm.tick_index(),
                     "waiting_for_turn_end=" + bool_text(ctx_->waiting_for_turn_end));
    }

protected:
    EventResult handle_game_event(StateMachine& sm, const Event& event) override {
        SessionContext& ctx = *ctx_;
        if (event.type != session_events::kTurnEnd) {
            return EventResult::PassThrough;
        }
        if (forwarded_) {
            // Echo of our own K[26] SendGameplayEventToAll(Turn.End).
            return EventResult::Consumed;
        }
        if (!ctx.waiting_for_turn_end) {
            return EventResult::PassThrough;
        }
        ctx.record("receive_event", name(), sm.tick_index(), "Turn.End");
        forwarded_ = true;
        ctx.waiting_for_turn_end = false;
        // K[26] @536 forwards Turn.End to all listeners before K[27] transition.
        broadcast(sm, ctx, name(), session_events::kTurnEnd);
        replace_with(sm, ctx_, StateIndex::SelectedGlassBoth, StateIndex::DrawCard, "T09");
        return EventResult::Consumed;
    }

private:
    bool forwarded_ = false;
};

// ---------------------------------------------------------------------------
// DrawCard (T11)
// ---------------------------------------------------------------------------

class DrawCardState final : public SessionStateBase {
public:
    explicit DrawCardState(std::shared_ptr<SessionContext> ctx)
        : SessionStateBase(std::move(ctx), StateIndex::DrawCard) {}

    void on_enter(StateMachine& sm) override {
        SessionContext& ctx = *ctx_;
        ctx.current_tick = sm.tick_index();
        begin_gameplay_state(ctx, StateIndex::DrawCard, sm);
        // bEndsFamSkillOnBegin=true: the active Fam skill ends at state begin.
        if (ctx.current_fam_skill != 0) {
            ctx.record("clear_current_fam_skill", name(), sm.tick_index(),
                       "was=" + std::to_string(ctx.current_fam_skill));
        }
        ctx.current_fam_skill = 0;
        ctx.pending_next_fam_skill = 0;
        if (ctx.presentation) {
            ctx.presentation->show_widget("WB_MainGame_BeforeStart_V2");
            ctx.presentation->show_widget("WB_MainGame_DrawCard");
            ctx.presentation->set_draw_cards(ctx.draw_card_count);
        }
        ctx.record("draw_card", name(), sm.tick_index(),
                   "count=" + std::to_string(ctx.draw_card_count) + " EnterDiscardMode=true");
        ctx.record("hide_hand_cards", name(), sm.tick_index(), "K[142] HideHandCards");
        replace_with(sm, ctx_, StateIndex::DrawCard, StateIndex::SuggestChangeRules, "T11");
    }
};

// ---------------------------------------------------------------------------
// SuggestChangeRules (T12 fast / T13 main)
// ---------------------------------------------------------------------------

class SuggestChangeRulesState final : public SessionStateBase {
public:
    explicit SuggestChangeRulesState(std::shared_ptr<SessionContext> ctx)
        : SessionStateBase(std::move(ctx), StateIndex::SuggestChangeRules) {}

    void on_enter(StateMachine& sm) override {
        SessionContext& ctx = *ctx_;
        ctx.current_tick = sm.tick_index();
        begin_gameplay_state(ctx, StateIndex::SuggestChangeRules, sm);
        const bool fast = ctx.policies.suggest_rules_fast_path &&
                          ctx.policies.suggest_rules_fast_path(ctx);
        if (fast) {
            // T12: ResetFamRuleGauge (K[9] @234) -> TransitionToNextState (K[10] @266).
            ctx.fam_rule_gauge = 0;
            ctx.fam_rule_gauge_trigger_due = false;
            ctx.forced_next_turn = false;
            ctx.record("reset_fam_rule_gauge", name(), sm.tick_index(), "K[9] @234 fast_path");
            replace_with(sm, ctx_, StateIndex::SuggestChangeRules, StateIndex::PlayDrinkToBoard,
                         "T12");
            return;
        }

        // T13 main path: Fam Idle -> SelectRandomFamSkillItem -> CutIn/Suggest
        // -> Pay/IsFull logic -> AddCurrentTurn -> CoolOff.Finish -> NextState.
        if (ctx.presentation) {
            ctx.presentation->play_sequence("Fam_Idle");
        }
        ctx.record("play_sequence", name(), sm.tick_index(), "Fam_Idle (PlayFamAnimaiton)");
        // p16 agent-12: recovered selector 0x144df6270 over cooked per-level
        // decks; replaces bar::select_fam_rule on the default session path.
        const fam_session::FamSessionSelectionResult selection =
            fam_session::select_fam_session_skill(make_fam_selection_input(ctx));
        if (selection.ok) {
            ctx.pending_next_fam_skill = selection.rule_id;
            ctx.record("select_random_fam_skill", name(), sm.tick_index(),
                       "rule=" + std::to_string(selection.rule_id));
        } else {
            ctx.pending_next_fam_skill = 0;
            ctx.record("select_random_fam_skill", name(), sm.tick_index(),
                       "none (" +
                           (selection.error.empty() ? std::string("no_eligible_rule")
                                                    : selection.error) +
                           ")");
        }
        ctx.run_script("CS_Battle_FamRule_CutIn", true); // K[64] RunScriptAsync
        ctx.run_script("CS_Battle_FamRule_Suggest", false); // K[125] RunScript

        // PayFamRuleChangeCost / IsFamRuleGaugeFull predicate is hypothesized
        // (T13); the accept/reject decision is isolated in the policy.
        const bool accept =
            selection.ok && (!ctx.policies.accept_fam_rule_suggestion ||
                             ctx.policies.accept_fam_rule_suggestion(ctx, selection.rule_id));
        if (accept) {
            const int rule_id = selection.rule_id;
            // p15/p71 recovered ApplyFamSkill activation (rule 0006 halving via
            // recovered bar::apply_fam_rule_activation; other effect bodies
            // remain gap 1).
            const bar::FamActivationResult activation = bar::apply_fam_rule_activation(
                ctx.rules_catalog(), rule_id, ctx.fam_intoxication, ctx.rule_hooks);
            ctx.fam_intoxication = activation.fam_intoxication_after;
            ctx.active_fam_rule_id = rule_id;
            ctx.current_fam_skill = rule_id;
            ctx.pending_next_fam_skill = 0;
            ctx.record("fam_rule_activated", name(), sm.tick_index(),
                       "rule=" + std::to_string(rule_id) +
                           " fam_intoxication=" + std::to_string(ctx.fam_intoxication));
        } else {
            ctx.record("fam_rule_rejected", name(), sm.tick_index(),
                       selection.ok ? "rule=" + std::to_string(selection.rule_id)
                                    : std::string("no_rule"));
        }
        // Host mirror: b05 only proves ResetFamRuleGauge on the T12 fast path
        // (K[9] @234); gauge reset after a main-path suggestion is assumed.
        ctx.fam_rule_gauge = 0;
        ctx.fam_rule_gauge_trigger_due = false;
        ctx.forced_next_turn = false;
        ctx.record("reset_fam_rule_gauge", name(), sm.tick_index(),
                   "after_pay_or_reject (host assumption; K[9] only proven on T12)");
        ctx.current_turn += 1;
        ctx.record("add_current_turn", name(), sm.tick_index(),
                   "current_turn=" + std::to_string(ctx.current_turn));
        broadcast(sm, ctx, name(), session_events::kCoolOffFinish);
        replace_with(sm, ctx_, StateIndex::SuggestChangeRules, StateIndex::PlayDrinkToBoard, "T13");
    }
};

// ---------------------------------------------------------------------------
// ChoiseSkillItem (T14)
// ---------------------------------------------------------------------------

class ChoiseSkillItemState final : public SessionStateBase {
public:
    explicit ChoiseSkillItemState(std::shared_ptr<SessionContext> ctx)
        : SessionStateBase(std::move(ctx), StateIndex::ChoiseSkillItem) {}

    void on_enter(StateMachine& sm) override {
        SessionContext& ctx = *ctx_;
        ctx.current_tick = sm.tick_index();
        begin_gameplay_state(ctx, StateIndex::ChoiseSkillItem, sm);
        if (ctx.presentation) {
            ctx.presentation->show_widget("WB_MainGame_SelectSkillItem");
        }
        ctx.record("setup_skill_item_options", name(), sm.tick_index(), "SelectSkillCard");
        if (ctx.total_tp == 0) {
            // K[80]/K[81] EqualEqual_IntInt(TotalTP, 0) -> SetTotalTP + vcall Start.
            ctx.total_tp = 1; // host default (exact native value unresolved)
            ctx.record("start_select_skill_item", name(), sm.tick_index(),
                       "TotalTP==0 -> SetTotalTP=1 Start");
        }
        ctx.record("wait", name(), sm.tick_index(), "SkillItem.Hovered|SkillItem.Selected");
    }

protected:
    EventResult handle_game_event(StateMachine& sm, const Event& event) override {
        SessionContext& ctx = *ctx_;
        if (event.type == session_events::kSkillItemHovered) {
            const int skill = event.holds<int>() ? event.as<int>() : ctx.default_skill_item;
            ctx.hovered_skill_item = skill;
            ctx.record("hover_skill_item", name(), sm.tick_index(),
                       "skill=" + std::to_string(skill));
            return EventResult::Consumed;
        }
        if (event.type == session_events::kSkillItemSelected) {
            const int skill = event.holds<int>() ? event.as<int>() : ctx.default_skill_item;
            ctx.selected_skill_item = skill;
            ctx.record("select_skill_item", name(), sm.tick_index(),
                       "skill=" + std::to_string(skill));
            ctx.record("activate_skill", name(), sm.tick_index(),
                       "skill=" + std::to_string(skill) + " ActiveSkills=true");
            replace_with(sm, ctx_, StateIndex::ChoiseSkillItem, StateIndex::SuggestChangeRules,
                         "T14", "K[124] loop_exit");
            return EventResult::Consumed;
        }
        if (event.type == session_events::kConfirm) {
            ctx.record("break_skill_select", name(), sm.tick_index(), "K[129] break_path");
            replace_with(sm, ctx_, StateIndex::ChoiseSkillItem, StateIndex::SuggestChangeRules,
                         "T14", "K[129] break_path");
            return EventResult::Consumed;
        }
        return EventResult::PassThrough;
    }
};

// ---------------------------------------------------------------------------
// ReduceAlcohol (T15)
// ---------------------------------------------------------------------------

class ReduceAlcoholState final : public SessionStateBase {
public:
    explicit ReduceAlcoholState(std::shared_ptr<SessionContext> ctx)
        : SessionStateBase(std::move(ctx), StateIndex::ReduceAlcohol) {}

    void on_enter(StateMachine& sm) override {
        SessionContext& ctx = *ctx_;
        ctx.current_tick = sm.tick_index();
        begin_gameplay_state(ctx, StateIndex::ReduceAlcohol, sm);
        // Secondary flow (K[3] WaitDelay): only when bIsFinished1stCheer,
        // AddCurrentTurn (K[15] @302) + SendGameplayEventToAll(CoolOff.Finish) (K[17] @369).
        if (ctx.b_is_finished_1st_cheer) {
            ctx.current_turn += 1;
            ctx.record("add_current_turn", name(), sm.tick_index(),
                       "bIsFinished1stCheer=true current_turn=" +
                           std::to_string(ctx.current_turn));
            broadcast(sm, ctx, name(), session_events::kCoolOffFinish);
        } else {
            ctx.record("skip_secondary_flow", name(), sm.tick_index(),
                       "bIsFinished1stCheer=false -> no AddCurrentTurn/CoolOff.Finish");
        }
        // K[1] @10 TransitionToNextState.
        replace_with(sm, ctx_, StateIndex::ReduceAlcohol, StateIndex::PlayDrinkToBoard, "T15");
    }
};

// ---------------------------------------------------------------------------
// CustomDeck (T16)
// ---------------------------------------------------------------------------

class CustomDeckState final : public SessionStateBase {
public:
    explicit CustomDeckState(std::shared_ptr<SessionContext> ctx)
        : SessionStateBase(std::move(ctx), StateIndex::CustomDeck) {}

    void on_enter(StateMachine& sm) override {
        SessionContext& ctx = *ctx_;
        ctx.current_tick = sm.tick_index();
        begin_gameplay_state(ctx, StateIndex::CustomDeck, sm);
        // p87: same recovered round base cost / cache seeding as the main path.
        refresh_recovered_level_state(ctx);
        sync_reroll_baseline(ctx);
        ctx.record("variable", name(), sm.tick_index(),
                   "RerollCost=" + std::to_string(ctx.reroll_cost));
        setup_drink_deck(ctx, sm, name()); // K[2] @40 SetupDrinkDeck
        replace_with(sm, ctx_, StateIndex::CustomDeck, StateIndex::FirstCheers, "T16");
    }

protected:
    EventResult handle_game_event(StateMachine& sm, const Event& event) override {
        if (event.type == session_events::kReroll) {
            handle_reroll(*ctx_, sm, name());
            return EventResult::Consumed;
        }
        return EventResult::PassThrough;
    }
};

// ---------------------------------------------------------------------------
// 1stCheers (T17)
// ---------------------------------------------------------------------------

class FirstCheersState final : public SessionStateBase {
public:
    explicit FirstCheersState(std::shared_ptr<SessionContext> ctx)
        : SessionStateBase(std::move(ctx), StateIndex::FirstCheers) {}

    void on_enter(StateMachine& sm) override {
        SessionContext& ctx = *ctx_;
        ctx.current_tick = sm.tick_index();
        begin_gameplay_state(ctx, StateIndex::FirstCheers, sm);
        ctx.record("shuffle_drink_deck", name(), sm.tick_index(), "ShuffleDrinkDeck");
        ctx.record("add_glass_to_board", name(), sm.tick_index(), "AddGlassToBoard");
        if (ctx.presentation) {
            ctx.presentation->play_sequence("WB_PlayerAnimation");
        }
        ctx.record("sequence", name(), sm.tick_index(), "WB_PlayerAnimation");
        ctx.first_cheers_index = -1;
        ctx.record("watch_input", name(), sm.tick_index(), "CurrentIndex=-1");
        ctx.record("wait", name(), sm.tick_index(), "Glass.Selected|Menu.Confirm");
    }

protected:
    EventResult handle_game_event(StateMachine& sm, const Event& event) override {
        SessionContext& ctx = *ctx_;
        if (event.type != session_events::kGlassSelected &&
            event.type != session_events::kConfirm) {
            return EventResult::PassThrough;
        }
        GlassSelection pick;
        if (event.type == session_events::kGlassSelected && event.holds<GlassSelection>()) {
            pick = event.as<GlassSelection>();
        } else {
            pick = GlassSelection{0, 10};
        }
        ctx.first_cheers_index = pick.slot;
        ctx.b_is_finished_1st_cheer = true;
        ctx.record("select_glass", name(), sm.tick_index(),
                   "slot=" + std::to_string(pick.slot) + " CurrentIndex=" +
                       std::to_string(ctx.first_cheers_index) +
                       " bIsFinished1stCheer=true");
        replace_with(sm, ctx_, StateIndex::FirstCheers, StateIndex::SelectGlassBartender, "T17");
        return EventResult::Consumed;
    }
};

// ---------------------------------------------------------------------------
// CoinFlip (T18 / T19)
// ---------------------------------------------------------------------------

class CoinFlipState final : public SessionStateBase {
public:
    explicit CoinFlipState(std::shared_ptr<SessionContext> ctx)
        : SessionStateBase(std::move(ctx), StateIndex::CoinFlip) {}

    void on_enter(StateMachine& sm) override {
        SessionContext& ctx = *ctx_;
        ctx.current_tick = sm.tick_index();
        begin_gameplay_state(ctx, StateIndex::CoinFlip, sm);
        if (ctx.presentation) {
            ctx.presentation->show_widget("WB_CoinFlip");
            ctx.presentation->show_widget("WB_CoinFlipResult");
            ctx.presentation->play_sequence("Start CoinFlip");
        }
        ctx.record("coin_flip", name(), sm.tick_index(), "Start CoinFlip");
        broadcast(sm, ctx, name(), session_events::kCoinFlipFinish);
        // T18/T19 recovered (p05): CoinFlip @77/@188 RandResult>=4 ->
        // SelectGlassPlayer_C (T18), RandResult<4 -> SelectGlassBartender_C
        // (T19); FixResult.Front forces the player (6).
        const int rand_result = ctx.coin_flip_fix_result_front ? 6 : ctx.coin_flip_rand_result;
        ctx.record("coin_flip_result", name(), sm.tick_index(),
                   "RandResult=" + std::to_string(rand_result) +
                       " FixResult.Front=" + bool_text(ctx.coin_flip_fix_result_front));
        if (rand_result < 4) {
            replace_with(sm, ctx_, StateIndex::CoinFlip, StateIndex::SelectGlassBartender, "T19",
                         "RandResult<4 -> SelectGlassBartender_C");
        } else {
            replace_with(sm, ctx_, StateIndex::CoinFlip, StateIndex::SelectGlassPlayer, "T18",
                         "RandResult>=4 -> SelectGlassPlayer_C");
        }
    }
};

// ---------------------------------------------------------------------------
// Cheer (T20 / T21 / T22)
// ---------------------------------------------------------------------------

class CheerState final : public SessionStateBase {
public:
    explicit CheerState(std::shared_ptr<SessionContext> ctx)
        : SessionStateBase(std::move(ctx), StateIndex::Cheer) {}

    void on_enter(StateMachine& sm) override {
        SessionContext& ctx = *ctx_;
        ctx.current_tick = sm.tick_index();
        begin_gameplay_state(ctx, StateIndex::Cheer, sm);
        ctx.run_script("CS_Battle_Cheers", false); // K[217] @6248
        if (ctx.presentation) {
            ctx.presentation->show_widget("WB_MainGame_DrinkResult");
        }
        ctx.run_script("CS_Battle_Judge_Start", false); // K[337] @10199 PlayScript(Judge_Start)

        const bar::RulesCatalog& catalog = ctx.rules_catalog();
        const bar::RuleHooks& hooks = ctx.rule_hooks;
        const int player_drink = ctx.player_drink_id;
        const int fam_drink = ctx.fam_drink_id;
        const bar::RuleContext rc = make_rule_context(ctx);
        bar::GlassResolutionInput pin;
        pin.drink_id = player_drink;
        pin.actor = bar::Actor::Player;
        pin.active_fam_rule_id = ctx.active_fam_rule_id;
        bar::GlassResolutionInput fin;
        fin.drink_id = fam_drink;
        fin.actor = bar::Actor::Fam;
        fin.active_fam_rule_id = ctx.active_fam_rule_id;
        const bar::GlassResolution player_res =
            bar::resolve_glass_intoxication(catalog, pin, rc, hooks);
        const bar::GlassResolution fam_res =
            bar::resolve_glass_intoxication(catalog, fin, rc, hooks);

        // p15/p71 recovered evaluate_femme_blessing: 0x144dd55f0 comparator
        // (playerAcc <= famAcc) + 0x144deb260 max-down 10.
        const bar::FemmeBlessingResult blessing = bar::evaluate_femme_blessing(
            catalog, ctx.active_fam_rule_id, player_res.abv_after_multipliers,
            fam_res.abv_after_multipliers, ctx.player_alcohol_max, hooks);
        if (blessing.triggered) {
            ctx.player_alcohol_max = blessing.player_alcohol_max_after;
            ctx.record("femme_blessing", name(), sm.tick_index(),
                       "player_alcohol_max=" + std::to_string(ctx.player_alcohol_max));
        }

        bar::IntoxicationState state;
        state.player_intoxication = ctx.player_intoxication;
        state.player_alcohol_max = ctx.player_alcohol_max;
        state.fam_intoxication = ctx.fam_intoxication;
        state.fam_alcohol_max = ctx.fam_alcohol_max;
        const bar::DrinkApplication player_app = bar::apply_intoxication_delta(
            catalog, state, bar::Actor::Player, player_res.delta, ctx.active_fam_rule_id, hooks);
        const bar::DrinkApplication fam_app = bar::apply_intoxication_delta(
            catalog, player_app.state, bar::Actor::Fam, fam_res.delta, ctx.active_fam_rule_id,
            hooks);
        ctx.player_intoxication = fam_app.state.player_intoxication;
        ctx.player_alcohol_max = fam_app.state.player_alcohol_max;
        ctx.fam_intoxication = fam_app.state.fam_intoxication;
        ctx.fam_alcohol_max = fam_app.state.fam_alcohol_max;
        // Original IsFamOverkill 0x144df26b0 reads the live player status byte
        // (+0x120, set to 1 by drink_apply on bust), so resolve the bust flags
        // before evaluating overkill and publish them for observer callbacks.
        const bool player_busted = is_bust_outcome(player_app.outcome);
        const bool fam_busted = is_bust_outcome(fam_app.outcome);
        ctx.last_player_busted = player_busted;
        ctx.last_fam_busted = fam_busted;
        ctx.record("drink", name(), sm.tick_index(),
                   "actor=Player drink=" + std::to_string(player_drink) +
                       " delta=" + std::to_string(player_res.delta) +
                       " outcome=" + bar::bust_outcome_name(player_app.outcome) +
                       " intoxication=" + std::to_string(ctx.player_intoxication) + "/" +
                       std::to_string(ctx.player_alcohol_max));
        ctx.record("drink", name(), sm.tick_index(),
                   "actor=Fam drink=" + std::to_string(fam_drink) +
                       " delta=" + std::to_string(fam_res.delta) +
                       " outcome=" + bar::bust_outcome_name(fam_app.outcome) +
                       " intoxication=" + std::to_string(ctx.fam_intoxication) + "/" +
                       std::to_string(ctx.fam_alcohol_max));

        // p07 U08/U10 (P03-C): recovered IsFamOverkill 0x144df26b0 /
        // GetExcessAlcohol 0x144daa4d0 feed the next victory-coin calculation
        // (CalcVictoryCoinReward 0x144ded2b0 sums player+Fam alcohol and adds
        // Rule.OverkillCoinPerAlcohol (+0xf0, CDO 5) * Fam excess when the Fam
        // overflow reaches Rule.OverkillAlcoholMargin (+0xec, CDO 10)), and only
        // while the Player status byte +0x120 is 0 (not busted).
        const scoring::OverkillEvaluation overkill = scoring::evaluate_overkill(
            ctx.fam_intoxication, ctx.fam_alcohol_max, ctx.scoring_hooks,
            player_busted);
        ctx.overkill_excess = overkill.overkill ? overkill.excess : 0;
        ctx.battle_alcohol_score = ctx.player_intoxication + ctx.fam_intoxication;
        ctx.record("overkill", name(), sm.tick_index(),
                   "player=" + std::to_string(ctx.player_intoxication) + "/" +
                       std::to_string(ctx.player_alcohol_max) +
                       " fam=" + std::to_string(ctx.fam_intoxication) + "/" +
                       std::to_string(ctx.fam_alcohol_max) +
                       " excess=" + std::to_string(overkill.excess) +
                       " margin=" + std::to_string(overkill.reference_margin) +
                       " overkill=" + bool_text(overkill.overkill) +
                       " alcohol_score=" + std::to_string(ctx.battle_alcohol_score));
        if (ctx.policies.on_overkill_evaluated) {
            ctx.policies.on_overkill_evaluated(ctx);
        }

        // p15/p71 recovered bar::advance_fam_rule_gauge (AddFamRuleGauge
        // 0x144deb110 / clamp 0x144df71f0 / max 3) preserves the
        // RuleHooks::fam_rule_trigger hook.
        const bar::FamGaugeResult gauge = bar::advance_fam_rule_gauge(
            catalog, ctx.fam_rule_gauge, 1, ctx.active_fam_rule_id, hooks);
        ctx.fam_rule_gauge = gauge.progress_after;
        ctx.fam_rule_gauge_trigger_due = gauge.trigger_due;
        ctx.forced_next_turn = gauge.forced_next_turn;
        ctx.record("fam_rule_gauge", name(), sm.tick_index(),
                   "progress=" + std::to_string(ctx.fam_rule_gauge) +
                       " trigger_due=" + bool_text(ctx.fam_rule_gauge_trigger_due) +
                       " forced_next_turn=" + bool_text(ctx.forced_next_turn));

        // K[25] @881 Glass.ReturnToDeck then K[27] @979 Drank.
        broadcast(sm, ctx, name(), session_events::kGlassReturnToDeck);
        broadcast(sm, ctx, name(), session_events::kDrank);

        if (!ctx.b_is_finished_1st_cheer) {
            ctx.b_is_finished_1st_cheer = true;
            ctx.record("variable", name(), sm.tick_index(), "bIsFinished1stCheer=true");
        }
        ctx.cheer_count += 1;
        ctx.record("busted_select", name(), sm.tick_index(),
                   "isBustedPlayer=" + bool_text(player_busted) +
                       " isBustedBartender=" + bool_text(fam_busted));

        if (!player_busted && !fam_busted) {
            ctx.last_bust_outcome = "None";
            ctx.cheer_safe = true;
            ctx.record("cheer_safe", name(), sm.tick_index(),
                       "Busted=None K[462] K2_EndAbility -> pop to SelectedGlassBoth");
            sm.request_pop();
            return;
        }

        StateIndex bust = StateIndex::BustBoth;
        const char* tid = "T22";
        const char* label = "BustBoth";
        if (player_busted && !fam_busted) {
            bust = StateIndex::BustPlayer;
            tid = "T20";
            label = "BustPlayer";
        } else if (!player_busted && fam_busted) {
            bust = StateIndex::BustBartender;
            tid = "T21";
            label = "BustBartender";
        }
        ctx.last_bust_outcome = label;
        ctx.cheer_safe = false;
        // Busted K[12] @201 GiveAbilityAndActivateOnceWithEventData replaces the
        // running Cheer overlay and the underlying SelectedGlassBoth (clear+push).
        ctx.record("transition", name(), sm.tick_index(),
                   "to=" + std::string(label) + " " + tid + " (K2Node_Select Busted)");
        sm.request_clear();
        sm.request_push(make_state_impl(bust, ctx_));
    }
};

// ---------------------------------------------------------------------------
// BustPlayer (T23 / T24 / T25)
// ---------------------------------------------------------------------------

class BustPlayerState final : public SessionStateBase {
public:
    explicit BustPlayerState(std::shared_ptr<SessionContext> ctx)
        : SessionStateBase(std::move(ctx), StateIndex::BustPlayer) {}

    void on_enter(StateMachine& sm) override {
        SessionContext& ctx = *ctx_;
        ctx.current_tick = sm.tick_index();
        begin_gameplay_state(ctx, StateIndex::BustPlayer, sm);
        ctx.last_bust_outcome = "BustPlayer";

        // Bytecode truth (agent-54 CFG digest 791a876c...; 162 stmts,
        // 27/27 witness paths):
        // K2_ActivateAbility @863 -> @943 EqualEqual_IntInt(GetLP, 0) @977:
        //  LP==0 -> RunScriptAsync(CS_EVENT_020_00, empty args) @1089; bind
        //    8DE callbacks @1169..; OnCompleted @305 and OnAborted @61 ->
        //    GiveAbilityAndActivateOnce(GameOver_C) @100 + K2_EndAbility @290
        //    (T23). OnStarted @329 and OnFailed @41 are no-ops.
        //  LP!=0 -> CBS_ScriptArgs{RemainLife=GetLP} @1542/@1579;
        //    RunScriptAsync(CS_Battle_Lose) @1615; bind 6F6C callbacks;
        //    OnCompleted @403 / OnFailed @349 -> K2_EndAbility @368;
        //    OnStarted @427 / OnAborted @383 are no-ops; Activate @1951.
        // Start CoinFlip @3275 creates WB_CoinFlip_C @447, adds it to screen
        // @519 and binds OnPressed @2036; the asset has NO local caller
        // (external trigger unresolved, B_RUNTIME_CAPTURE). The host starts it
        // after activation and delivers WB_CoinFlip.OnPressed through the
        // kCoinFlipPressed session event.
        // OnPressed_Event @2078 removes WB_CoinFlip and local-calls Result
        // @26 -> @3628 (DoOnce @3633..@3699): RandomBool @3285 ->
        // CoinFlip Result @3305 -> Create WB_CoinFlipResult_C @3325, set
        // IsFront @3378, AddToPlayerScreen @3419, WaitDelay(2.0) @3466
        // (no SkipOffset) -> OnFinish_37D1 @4114 after 2.0 s.
        // OnFinish @4071 removes WB_CoinFlipResult and JumpIfNot @3921:
        //  true -> GlassPlacementHandler.Shuffle(false) @3965 -> per-glass
        //    Restart loop @2610/@2504 -> Turn.End @2857 ->
        //    GiveAbilityAndActivateOnce(ChoiseSkillItem_C) @3070 (T25) ->
        //    K2_EndAbility @3260.
        //  false -> local-call Bust @3906 -> re-read GetLP @3734:
        //    LP==0 -> DoOnce @567..@837 -> GameOver_C @633 + K2_EndAbility
        //      @823 (T23);
        //    LP!=0 -> SearchModeSubsystem::Start(false,false) @3867 +
        //      K2_EndAbility @1988 (T24) then pop back to the caller.
        const int lp = ctx.progress->get_lp();
        const bool lp_exhausted = lp == 0;
        ctx.record("lp_check", name(), sm.tick_index(),
                   "GetLP=" + std::to_string(lp) + " EqualEqual_IntInt(0)=" +
                       bool_text(lp_exhausted));
        if (lp_exhausted) {
            StateMachine* machine = &sm;
            const std::shared_ptr<SessionContext> self = ctx_;
            auto fired = std::make_shared<bool>(false);
            auto on_script_finished = [self, machine, fired]() {
                if (*fired || self->active_state != StateIndex::BustPlayer) {
                    return;
                }
                *fired = true;
                self->last_bust_transition = "T23";
                replace_with(
                    *machine, self, StateIndex::BustPlayer, StateIndex::GameOver, "T23",
                    "CS_EVENT_020_00 -> GameOver_C@100 (GiveAbilityAndActivateOnceWithEventData)");
                self->record("end_ability", "BustPlayer", machine->tick_index(),
                             "K2_EndAbility@290");
            };
            // RunScriptAsync(CS_EVENT_020_00) @1089; OnCompleted_8DE @305 and
            // OnAborted_8DE @61 share the GameOver grant; OnStarted_8DE @329
            // and OnFailed_8DE @41 are no-ops (a failed script must NOT route
            // to T23 GameOver, a54 callback table).
            ctx.run_script("CS_EVENT_020_00", true, on_script_finished, ScriptRunArgs{},
                           on_script_finished, []() {});
            return;
        }

        ScriptRunArgs lose_args; // CBS_ScriptArgs built at @1542/@1579
        lose_args.ints.emplace("RemainLife", lp);
        StateMachine* machine = &sm;
        const std::shared_ptr<SessionContext> self = ctx_;
        // 6F6C callbacks: OnCompleted @403 and OnFailed @349 -> K2_EndAbility
        // @368; OnAborted @383 is a no-op. Separate callbacks keep an abort
        // from firing the end-ability handler and a failure from being lost.
        auto on_lose_end = [self, machine]() {
            if (self->active_state != StateIndex::BustPlayer) {
                return;
            }
            self->record("end_ability", "BustPlayer", machine->tick_index(),
                         "K2_EndAbility@368");
        };
        ctx.run_script("CS_Battle_Lose", true, on_lose_end, lose_args,
                       []() {},       // OnAborted_6F6C @383 no-op
                       on_lose_end);  // OnFailed_6F6C @349 -> @368

        // Start CoinFlip @3275: Create WB_CoinFlip_C + AddToPlayerScreen(0).
        if (ctx.presentation) {
            ctx.presentation->show_widget("WB_CoinFlip");
        }
        ctx.record("coin_flip_start", name(), sm.tick_index(),
                   "StartCoinFlip@3275 WB_CoinFlip_C AddToPlayerScreen OnPressed bound");
        phase_ = Phase::WaitingPress;
    }

    EventResult handle_game_event(StateMachine& sm, const Event& event) override {
        if (event.type == session_events::kCoinFlipPressed &&
            phase_ == Phase::WaitingPress) {
            on_coin_pressed(sm);
            return EventResult::Consumed;
        }
        return EventResult::PassThrough;
    }

    void update(StateMachine& sm, const TickContext& tick) override {
        SessionStateBase::update(sm, tick);
        if (phase_ != Phase::WaitingDelay) {
            return;
        }
        if (tick.elapsed + 1e-9 < finish_elapsed_) {
            return;
        }
        on_finish(sm);
    }

private:
    enum class Phase : std::uint8_t { Idle, WaitingPress, WaitingDelay, Finished };

    void on_coin_pressed(StateMachine& sm) {
        SessionContext& ctx = *ctx_;
        if (result_done_) {
            return; // Result DoOnce @3628 already closed.
        }
        result_done_ = true;
        // OnPressed_Event @2078: RemoveFromParent(WB_CoinFlip) -> localcall
        // Result @26.
        if (ctx.presentation) {
            ctx.presentation->hide_widget("WB_CoinFlip");
            ctx.presentation->show_widget("WB_CoinFlipResult");
        }
        coin_result_ = ctx.bust_coin_flip_result;
        coin_source_ = "fixed";
        if (!ctx.bust_coin_flip_fix_result) {
            coin_result_ = (ctx.rng.next_u64() & 1u) != 0u; // RandomBool() @3285
            ctx.bust_coin_flip_result = coin_result_;
            coin_source_ = "rng";
        }
        ctx.record("coin_flip_ui", name(), sm.tick_index(),
                   "WB_CoinFlip -> OnPressed_Event -> WB_CoinFlipResult IsFront=" +
                       bool_text(coin_result_) + " source=" + coin_source_);
        // WB_CoinFlipResult AddToPlayerScreen + WaitDelay(2.0) @3466.
        ctx.record("wait_delay", name(), sm.tick_index(),
                   "WaitDelay=2.000000 IsFront=" + bool_text(coin_result_));
        ctx.record("bust_coin_flip_result", name(), sm.tick_index(),
                   "CoinFlipResult=" + bool_text(coin_result_));
        finish_elapsed_ = sm.elapsed() + 2.0;
        phase_ = Phase::WaitingDelay;
    }

    void on_finish(StateMachine& sm) {
        SessionContext& ctx = *ctx_;
        phase_ = Phase::Finished;
        // OnFinish_37D1 @4114: RemoveFromParent(WB_CoinFlipResult_C) @4071.
        if (ctx.presentation) {
            ctx.presentation->hide_widget("WB_CoinFlipResult");
        }
        ctx.record("coin_flip_finish", name(), sm.tick_index(),
                   "OnFinish_37D1@4114 RemoveFromParent(WB_CoinFlipResult) CoinFlipResult=" +
                       bool_text(coin_result_));
        if (!coin_result_) {
            bust(sm);
            return;
        }

        // True branch @3935..@3260.
        ctx.last_bust_transition = "T25";
        ctx.record("shuffle", name(), sm.tick_index(),
                   "GlassPlacementHandler.Shuffle(false)@3965 glasses=" +
                       std::to_string(ctx.board_glasses.size()));
        ctx.record("restart_glasses", name(), sm.tick_index(),
                   "RestartGlassLoop@2504 count=" +
                       std::to_string(ctx.board_glasses.size()));
        for (std::size_t i = 0; i < ctx.board_glasses.size(); ++i) {
            const bar::BuiltGlass& glass = ctx.board_glasses[i];
            ctx.record("restart_glass", name(), sm.tick_index(),
                       "index=" + std::to_string(i) + " slot=" +
                           std::to_string(glass.slot) + " final_drink=" +
                           std::to_string(glass.final_drink_id) + " Restart@2504");
        }
        broadcast(sm, ctx, name(), session_events::kTurnEnd); // @2857
        replace_with(sm, ctx_, StateIndex::BustPlayer, StateIndex::ChoiseSkillItem, "T25",
                     "ChoiseSkillItem_C@3070 after Turn.End");
        ctx.record("end_ability", name(), sm.tick_index(), "K2_EndAbility@3260");
    }

    // local-call Bust @3906 (entry @3704): re-reads GetLP @3734.
    void bust(StateMachine& sm) {
        SessionContext& ctx = *ctx_;
        const int lp = ctx.progress->get_lp();
        const bool lp_exhausted = lp == 0;
        ctx.record("lp_check", name(), sm.tick_index(),
                   "Bust@3734 GetLP=" + std::to_string(lp) +
                       " EqualEqual_IntInt(0)=" + bool_text(lp_exhausted));
        if (lp_exhausted) {
            // DoOnce @567..@837: only the first Bust() call grants GameOver.
            if (bust_done_) {
                ctx.record("bust_doonce_skip", name(), sm.tick_index(),
                           "DoOnce closed @567..@837");
                return;
            }
            bust_done_ = true;
            ctx.last_bust_transition = "T23";
            replace_with(sm, ctx_, StateIndex::BustPlayer, StateIndex::GameOver, "T23",
                         "Bust@3734 LP==0 -> GameOver_C@633 (DoOnce)");
            ctx.record("end_ability", name(), sm.tick_index(), "K2_EndAbility@823");
            return;
        }
        ctx.last_bust_transition = "T24";
        ctx.record("search_mode_start", name(), sm.tick_index(),
                   "SearchModeService::start(false, false)@3867");
        if (ctx.search_mode) {
            ctx.search_mode->start(false, false);
        }
        ctx.record("end_ability", name(), sm.tick_index(), "K2_EndAbility@1988");
        ctx.record("transition", name(), sm.tick_index(),
                   "to=SearchMode T24 (subsystem sub-loop)");
        sm.request_pop();
    }

    Phase phase_ = Phase::Idle;
    bool result_done_ = false; // Result DoOnce @3628
    bool bust_done_ = false;   // Bust DoOnce @567..@837
    bool coin_result_ = false;
    const char* coin_source_ = "fixed";
    double finish_elapsed_ = 0.0;
};

// ---------------------------------------------------------------------------
// fix12 F1/F2: recovered battle-result coin award + decoded script commands
// ---------------------------------------------------------------------------

// p86: CalcVictoryCoinReward (p07 U08, 0x144ded2b0) input assembled from the
// live session mirrors; the recovered default runs without a host override.
scoring::VictoryCoinReward evaluate_session_victory_coin(const SessionContext& ctx) {
    scoring::VictoryCoinInput input;
    input.alcohol_score = ctx.battle_alcohol_score;
    input.game_level_index = ctx.game_level_index;
    input.player_level = ctx.progress->player_level();
    input.overkill_excess = ctx.overkill_excess;
    // Live playerStatus.byte[+0x120]: a busted Player suppresses IsFamOverkill
    // in CalcVictoryCoinReward 0x144ded2b0 (0x144ded350 call site).
    input.player_busted = ctx.last_player_busted;
    input.difficulty = ctx.progress->difficulty();
    // p16 agent-12: recovered item effect magnitude (MultiplyCostCoin)
    // replaces bar::describe_fam_rule on the default session path.
    input.fam_rule_coin_multiplier =
        fam_session::fam_session_rule_coin_multiplier(ctx.active_fam_rule_id);
    input.has_miser_soul = ctx.has_miser_soul;
    return scoring::evaluate_victory_coin_reward(input, ctx.scoring_hooks);
}

// Execute the recovered AddCoin side of CalcVictoryCoinReward @1596 /
// AddCoin @1646 (GA_MainGameState_BustBartender) and of the decoded
// BP_ChobiCommand_AddCoinBattleWin_C ubergraph resume (CalcVictoryCoinReward
// @pc56 -> PlayerProgress::AddCoin @pc136). One award per decoded
// AddCoinBattleWin command; whether the script command and the state's later
// coin-UI continuation both call AddCoin in the shipped runtime (double-award)
// stays BLOCKED on live runtime capture.
int award_victory_coin(SessionContext& ctx, std::string_view state, std::uint64_t tick) {
    const scoring::VictoryCoinReward reward = evaluate_session_victory_coin(ctx);
    ctx.record("victory_coin", state, tick,
               "base=" + std::to_string(reward.coins_before_multipliers) +
                   " coins=" + std::to_string(reward.coins) +
                   " resolved=" + bool_text(reward.resolved) +
                   " unresolved=" + std::string(reward.unresolved_id));
    const int before_coin = ctx.progress->coin();
    if (reward.coins != 0) {
        ctx.progress->add_coin(reward.coins);
    }
    const int after_coin = ctx.progress->coin();
    ctx.last_coin_delta = reward.coins;
    ctx.record("add_coin", state, tick,
               "amount=" + std::to_string(reward.coins) + " coin=" +
                   std::to_string(before_coin) + "->" + std::to_string(after_coin));
    if (ctx.presentation) {
        // AddCoin updates the coin UI; the presentation service mirrors it.
        // TimelineFloat(CurveFloat_WinItemDrop) @3758 is NOT part of
        // BP_ChobiCommand_AddCoinBattleWin_C or CS_Battle_Draw: agent-46's
        // original-Kismet digest places it in the unreachable Start Select
        // Reward Item spawn block (@7302 -> @3758), so no sequence is played
        // here.
        ctx.presentation->update_coin_display(before_coin, after_coin);
    }
    return reward.coins;
}

// Decoded result-script command effects shared by the BustBartender result
// scripts (CS_Battle_Win / CS_EVENT_010_00) and CS_Battle_Draw (BustBoth).
// The command booleans come from scoring::plan_battle_coin_flow (decoded
// event_scripts.json / event_handler_contract.json), never host guesses:
//   * ShowOverkillBonus / HideOverkillBonus -> WB_OverkillBonus
//     (ShowOverkillBonus sits behind the decoded FamOverkill If, so it only
//     shows when ctx.overkill_excess > 0; HideOverkillBonus is a separate
//     unconditional top-level command in CS_Battle_Win #54 / CS_EVENT_010_00
//     #21 and is absent from CS_EVENT_110_00, hence its own plan flag).
//   * AddCoinBattleWin -> Pop Coin UI -> Delay(0.5) -> CalcVictoryCoinReward
//     -> AddCoin(reward) (awarded once, see award_victory_coin).
//   * HideCoinUI -> decoded BP_ChobiCommand_HideCoinUI_C bytecode:
//     GetAllWidgetsOfClass(WB_MainGame_C) -> Array_IsNotEmpty guard ->
//     OutCoinUI(). It invokes the WB_MainGame widget function OutCoinUI;
//     it does NOT hide the WB_MainGame widget itself (fix12_script_command_spec).
//   * ShowLevelUp -> WB_LevelUpOk result dialog.
//   * StartSearchMode(win) -> SearchModeService::start(win, false).
void apply_battle_result_script_commands(SessionContext& ctx, std::string_view state,
                                         std::uint64_t tick, std::string_view script_id,
                                         const scoring::BattleCoinFlowPlan& plan) {
    if (plan.runs_show_overkill_bonus && ctx.overkill_excess > 0) {
        ctx.record("script_command", state, tick, "ShowOverkillBonus");
        if (ctx.presentation) {
            ctx.presentation->show_widget("WB_OverkillBonus");
        }
    }
    if (scoring::battle_coin_flow_runs_add_coin(plan, ctx.overkill_excess)) {
        ctx.record("script_command", state, tick,
                   "AddCoinBattleWin PopCoinUI -> Delay(0.5) -> CalcVictoryCoinReward -> AddCoin");
        if (ctx.presentation) {
            // BP_ChobiCommand_AddCoinBattleWin_C: GetAllWidgetsOfClass(
            // WB_MainGame_C) -> Array_Get(0) @255 -> local virtual Pop Coin UI
            // @310 -> WB_MainGame pc60 -> WB_Coin.Start. The latent resume
            // @26 (after Delay 0.5) then runs CalcVictoryCoinReward/AddCoin;
            // the host grants synchronously in the same result tick.
            ctx.presentation->pop_coin_ui("WB_MainGame");
        }
        award_victory_coin(ctx, state, tick);
    }
    // CS_EVENT_010_00 runs HideCoinUI twice on its linear path (export 35 @20
    // and export 36 @41); Win/Draw run it once. Run the decoded occurrence
    // count AND placement: occurrences decoded before HideOverkillBonus run
    // here (Win export 126 @53 -> HideOverkillBonus @54; EVENT_010_00 export
    // 35 @20 -> HideOverkillBonus @21), and occurrences decoded after
    // HideOverkillBonus run below (EVENT_010_00 export 36 @41 sits between
    // HideOverkillBonus @21 and ShowLevelUp @44).
    auto emit_hide_coin_ui = [&ctx, state, tick]() {
        ctx.record("script_command", state, tick, "HideCoinUI");
        if (ctx.presentation) {
            // BP_ChobiCommand_HideCoinUI_C: enumerate WB_MainGame_C widgets
            // (non-empty guard) and call their local virtual OutCoinUI().
            ctx.presentation->out_coin_ui("WB_MainGame");
        }
    };
    const int hide_coin_ui_total =
        plan.hide_coin_ui_count > 0
            ? plan.hide_coin_ui_count
            : (plan.runs_hide_coin_ui ? 1 : 0);
    const int hide_coin_ui_after =
        std::max(0, std::min(plan.hide_coin_ui_after_overkill_count,
                             hide_coin_ui_total));
    const int hide_coin_ui_before = hide_coin_ui_total - hide_coin_ui_after;
    for (int i = 0; i < hide_coin_ui_before; ++i) {
        emit_hide_coin_ui();
    }
    if (plan.runs_hide_overkill_bonus) {
        ctx.record("script_command", state, tick, "HideOverkillBonus");
        if (ctx.presentation) {
            ctx.presentation->hide_widget("WB_OverkillBonus");
        }
    }
    for (int i = 0; i < hide_coin_ui_after; ++i) {
        emit_hide_coin_ui();
    }
    if (plan.runs_show_level_up) {
        ctx.record("script_command", state, tick, "ShowLevelUp");
        if (ctx.presentation) {
            ctx.presentation->show_widget("WB_LevelUpOk");
        }
    }
    if (plan.runs_start_search_mode) {
        ctx.record("script_command", state, tick,
                   std::string("StartSearchMode win=") +
                       bool_text(plan.start_search_mode_win));
        ctx.record("search_mode_start", state, tick,
                   "SearchModeService::start(" + bool_text(plan.start_search_mode_win) +
                       ", false) <- " + std::string(script_id) + " StartSearchMode");
        if (ctx.search_mode) {
            ctx.search_mode->start(plan.start_search_mode_win, false);
        }
    }
}

// ---------------------------------------------------------------------------
// BustBartender (T26)
// ---------------------------------------------------------------------------

class BustBartenderState final : public SessionStateBase {
public:
    explicit BustBartenderState(std::shared_ptr<SessionContext> ctx)
        : SessionStateBase(std::move(ctx), StateIndex::BustBartender) {}

    void on_enter(StateMachine& sm) override {
        SessionContext& ctx = *ctx_;
        ctx.current_tick = sm.tick_index();
        begin_gameplay_state(ctx, StateIndex::BustBartender, sm);
        ctx.last_bust_outcome = "BustBartender";

        // fix12 F2 (agent-23/agent-46 Kismet evidence, original
        // GA_MainGameState_BustBartender): K2_ActivateAbility @6117 JumpIfNot
        // bIsRecoverCoinFlip (BCS_MainGameSubsystem BoolProperty, false in the
        // original live snapshot analysis/rev/snapshots/bar_round.jsonl):
        //   * true  -> @6153 localcall Start CoinFlip -> @4963 Create
        //              WB_CoinFlip_C -> @5035 AddToViewport(0) -> @7170 bind
        //              OnPressed_Event -> Result @7282: RandomBool @6919 ->
        //              WB_CoinFlipResult_C IsFront @6959/@7012 -> Delay(2 s)
        //              @7100 resume@15. CoinFlip Result true -> @95
        //              Shuffle(false) -> glass Restart loop @150-@1293 ->
        //              @875 SendGameplayEventToAll Bacchus.Event.Turn.End ->
        //              @1088 GiveAbilityAndActivateOnceWithEventData
        //              GA_MainGameState_ChoiseSkillItem_C -> @1278
        //              K2_EndAbility (T26). CoinFlip Result false -> @830
        //              localcall Bust (same flow as below).
        //   * false -> @6168 localcall Bust -> @6909 -> @4319
        //              PlayerProgress->MarkFamWon() @4349 -> @4391 Temp_bool ->
        //              SwitchValue @4546 selects exactly ONE script:
        //              MarkFamWon()==true (bFamWon +0x1b8 was 0, first win: exe
        //              0x144e0d530 sets +0x1b8=1 and returns true) ->
        //              CS_EVENT_010_00 (@4410); false (already won, returns
        //              false) -> CS_Battle_Win (@4429) -> RunScriptAsync @4546
        //              with empty ScriptArgs -> Activate @4926 -> PopExecutionFlow
        //              @4962. WB_CoinFlip_C @4963 is NOT on this path; the four
        //              RunScriptAsync callbacks (@4239/@4259/@4279/@4299) are
        //              2-statement no-op pops.
        // The port keeps the result continuation (decoded script commands +
        // PopCoin/OnPressedAccept rows + Turn.End + ChoiseSkillItem) driven by
        // script completion so the round can advance: static CFG does not link
        // the PopCoin continuation (@1536-@1741, @6828-@2423) to @6117->Bust,
        // so those rows are a host model; the double-award question stays
        // BLOCKED (B_RUNTIME_CAPTURE).
        StateMachine* machine = &sm;
        const std::shared_ptr<SessionContext> self = ctx_;

        if (ctx.b_is_recover_coin_flip) {
            // K2_ActivateAbility @6117 falls through to @6153 Start CoinFlip.
            ctx.record("coin_flip_ui", name(), sm.tick_index(),
                       "Start CoinFlip @6153 -> WB_CoinFlip Create @4963 -> "
                       "AddToViewport(0) @5035");
            bool coin_result = ctx.recover_coin_flip_result;
            const char* coin_source = "fixed";
            if (!ctx.recover_coin_flip_fix_result) {
                coin_result = (ctx.rng.next_u64() & 1u) != 0u; // RandomBool @6919
                ctx.recover_coin_flip_result = coin_result;
                coin_source = "rng";
            }
            if (ctx.presentation) {
                ctx.presentation->show_widget("WB_CoinFlip");
                ctx.presentation->hide_widget("WB_CoinFlip");
                ctx.presentation->show_widget("WB_CoinFlipResult");
            }
            ctx.record("coin_flip_result", name(), sm.tick_index(),
                       "CoinFlipResult=" + bool_text(coin_result) +
                           " source=" + coin_source);
            // WB_CoinFlipResult IsFront @7012, WaitDelay(2.0) @7100 resume@15.
            ctx.record("wait_delay", name(), sm.tick_index(),
                       "WaitDelay=2.000000 IsFront=" + bool_text(coin_result));
            if (coin_result) {
                // resume@15 @51 JumpIfNot CoinFlip Result (true falls through):
                // Shuffle(false) @95 -> Restart loop @150-@1293 -> Turn.End @875
                // -> GA_MainGameState_ChoiseSkillItem_C @1088 -> K2_EndAbility
                // @1278. No MarkFamWon / result script on this branch.
                ctx.last_bust_transition = "T26";
                ctx.record("shuffle", name(), sm.tick_index(), "Shuffle(false)@95");
                ctx.record("restart_glasses", name(), sm.tick_index(),
                           "RestartGlassLoop@150");
                broadcast(sm, ctx, name(), session_events::kTurnEnd); // @875
                replace_with(sm, ctx_, StateIndex::BustBartender,
                             StateIndex::ChoiseSkillItem, "T26",
                             "recover coin flip true: Shuffle(false)@95 -> "
                             "Restart@150 -> Turn.End@875 -> ChoiseSkillItem_C@1088");
                return;
            }
            // CoinFlip Result false -> @830 localcall Bust (falls through).
        }

        const bool mark_fam_won_result = ctx.progress->mark_fam_won();
        ctx.record("mark_fam_won", name(), sm.tick_index(),
                   "MarkFamWon=" + bool_text(mark_fam_won_result) +
                       " fam_won=" + bool_text(ctx.progress->fam_won()) +
                       " (bHasWonAgainstFam @0x1b8)");
        const std::string script_id =
            mark_fam_won_result ? "CS_EVENT_010_00" : "CS_Battle_Win";
        ctx.record("script_select", name(), sm.tick_index(),
                   "MarkFamWon=" + bool_text(mark_fam_won_result) + " -> " +
                       script_id + " (SwitchValue @4546)");
        auto fired = std::make_shared<bool>(false);
        const scoring::BattleCoinFlowPlan plan =
            scoring::plan_battle_coin_flow(script_id, ctx.scoring_hooks);
        // Decoded CS_EVENT_010_00 / CS_Battle_Win commands execute inside the
        // script (RunScriptAsync @4546) before OnCompleted: run_script calls
        // this body before recording script_completed.
        auto execute_script_body = [self, machine, script_id, plan]() {
            if (self->active_state != StateIndex::BustBartender) {
                return;
            }
            SessionContext& c = *self;
            apply_battle_result_script_commands(c, "BustBartender",
                                                machine->tick_index(), script_id, plan);
        };
        // OnCompleted continuation: PopCoin coin-UI host model -> Delay(3.0)
        // @1687 (SkipOffset=1367) -> WB_MainGame Out Coin UI @1485 ->
        // OnPressedAccept @1521 -> fade -> Turn.End @875 -> ChoiseSkillItem
        // (T26). Host model: statically unlinked from the @6117 Bust path
        // (see above).
        auto on_script_completed = [self, machine, fired, script_id]() {
            if (*fired || self->active_state != StateIndex::BustBartender) {
                return;
            }
            *fired = true;
            SessionContext& c = *self;
            const std::uint64_t tick = machine->tick_index();
            c.record("wait_delay", "BustBartender", tick,
                     "Delay=3.000000 SkipOffset=1367");
            c.record("coin_ui", "BustBartender", tick,
                     "WB_MainGame Out Coin UI -> OnPressedAccept");
            broadcast(*machine, c, "BustBartender", session_events::kTurnEnd); // K[28] @875
            c.last_bust_transition = "T26";
            replace_with(*machine, self, StateIndex::BustBartender,
                         StateIndex::ChoiseSkillItem, "T26",
                         "after " + script_id +
                             " completion (MarkFamWon @4349 -> RunScriptAsync @4546; "
                             "port result continuation)");
        };
        // Original GA_MainGameState_BustBartender Kismet (re-probed on the
        // shipping uasset by fix12a helper agent-28, probe sha256
        // 8754a7e9012fe6b40cf592df92e971afd7b9c71e38cdd2e40416954d4e58935c):
        // OnCompleted @4279, OnAborted @4259, OnFailed @4239 and OnStarted
        // @4299 are identical stubs: EX_LetObj stores Instance then
        // EX_PopExecutionFlow. None of them runs decoded script commands,
        // awards a coin, hides coin UI, sends Turn.End or transitions. Those
        // effects belong to the CBS_ScriptAsset / widget continuation, so an
        // aborted or faulted result script (which never completes its decoded
        // command list) must leave the state active and run no continuation.
        auto on_script_aborted = [self, machine, fired, script_id]() {
            if (*fired || self->active_state != StateIndex::BustBartender) {
                return;
            }
            *fired = true;
            SessionContext& c = *self;
            c.record("script_abort_handler", "BustBartender", machine->tick_index(),
                     script_id +
                         " OnAborted @4259/OnFailed @4239 -> store Instance + "
                         "PopExecutionFlow (no continuation)");
        };
        ctx.run_script(script_id, true, on_script_completed, ScriptRunArgs{},
                       on_script_aborted, ScriptDone{}, execute_script_body);
    }
};

// ---------------------------------------------------------------------------
// BustBoth (T27: CS_Battle_Draw result -> RestartMainGame -> Start)
// ---------------------------------------------------------------------------

class BustBothState final : public SessionStateBase {
public:
    explicit BustBothState(std::shared_ptr<SessionContext> ctx)
        : SessionStateBase(std::move(ctx), StateIndex::BustBoth) {}

    void on_enter(StateMachine& sm) override {
        SessionContext& ctx = *ctx_;
        ctx.current_tick = sm.tick_index();
        begin_gameplay_state(ctx, StateIndex::BustBoth, sm);
        ctx.last_bust_outcome = "BustBoth";

        // fix12 F1/F7 (agent-23 Kismet evidence, original
        // GA_MainGameState_BustBoth): K2_ActivateAbility @604 -> @127
        // RunScriptAsync(CS_Battle_Draw), binds OnStarted (no-op) and
        // OnCompleted/OnAborted/OnFailed -> K2_EndAbility @10; no
        // WB_Ending_Kari / GameOver transition. CS_Battle_Draw executes
        // decoded commands (event_scripts.json): AddCoinBattleWin @26
        // (BP_ChobiCommand_AddCoinBattleWin_C: Pop Coin UI -> Delay(0.5) ->
        // CalcVictoryCoinReward -> AddCoin(reward)) -> HideCoinUI @30 ->
        // Wait -> RestartMainGame @45 (0x144df5ed0 -> EndGamePhase -> reset
        // slots -> StartGamePhase 0x144df8240 -> GA_MainGameState_Start,
        // T27). Everything runs from the completion callback so a deferred
        // runner never restarts or awards before script completion.
        StateMachine* machine = &sm;
        const std::shared_ptr<SessionContext> self = ctx_;
        auto fired = std::make_shared<bool>(false);
        const scoring::BattleCoinFlowPlan plan =
            scoring::plan_battle_coin_flow("CS_Battle_Draw", ctx.scoring_hooks);
        // Decoded CS_Battle_Draw commands (orders 26 AddCoinBattleWin, 30
        // HideCoinUI, 45 RestartMainGame) execute inside the script
        // (RunScriptAsync @127) before OnCompleted: run_script calls this body
        // before recording script_completed.
        auto execute_script_body = [self, machine, plan]() {
            if (self->active_state != StateIndex::BustBoth) {
                return;
            }
            SessionContext& c = *self;
            const std::uint64_t tick = machine->tick_index();
            apply_battle_result_script_commands(c, "BustBoth", tick, "CS_Battle_Draw", plan);
            if (plan.runs_restart_main_game) {
                c.record("script_command", "BustBoth", tick, "RestartMainGame");
                c.record("restart_main_game", "BustBoth", tick,
                         "CS_Battle_Draw -> RestartMainGame 0x144df5ed0 -> EndGamePhase");
                c.board_glasses.clear();
                c.board_glass_count = 0;
                c.player_glass_slot = -1;
                c.fam_glass_slot = -1;
                c.both_glass_slot = -1;
                c.fam_glass_selected = false;
                // fix12a helper agent-1: Native RestartMainGame 0x144df5ed0
                // resets BOTH actor slots {+0xb0, +0xb8} before StartGamePhase:
                // 0x144df5f05..0x144df5f5a loops over the two actors, resolves
                // status [actor+0x340], clears the busted flag with
                // `mov byte ptr [rax+0x120], 0` (0x144df5f36) and calls
                // 0x144dab010(status, 0, 0) (0x144df5f49), which sets
                // current (+0x124) = max(0, edx) = 0 and prev (+0x128) = 0
                // (0x144dab016..0x144dab03b, r8b=0). The T27 draw restart must
                // therefore start the same round with Player/Fam alcohol 0 and
                // the live player status byte +0x120 cleared, not the bust
                // values from the previous Cheer (which would poison the next
                // Cheer's IsFamOverkill/CalcVictoryCoinReward inputs).
                c.player_intoxication = 0;
                c.fam_intoxication = 0;
                c.last_player_busted = false;
                c.last_fam_busted = false;
                c.overkill_excess = 0;
                c.battle_alcohol_score = 0;
                c.start_game_phase_finished_opening = true;
                // Native RestartMainGame 0x144df5ed0 sets +0x459=1 at
                // 0x144df5ef8 around the StartGamePhase override; T27's
                // Start consumes the flag and skips round recompute.
                c.start_game_phase_restart = true;
                c.record("start_game_phase", "BustBoth", tick,
                         "StartGamePhase 0x144df8240 -> GA_MainGameState_Start");
            }
        };
        // OnCompleted continuation: RestartMainGame -> StartGamePhase ->
        // GA_MainGameState_Start (T27).
        auto on_script_completed = [self, machine, fired, plan]() {
            if (*fired || self->active_state != StateIndex::BustBoth) {
                return;
            }
            *fired = true;
            if (plan.runs_restart_main_game) {
                replace_with(*machine, self, StateIndex::BustBoth, StateIndex::Start, "T27",
                             "CS_Battle_Draw -> RestartMainGame -> StartGamePhase -> "
                             "GA_MainGameState_Start");
            }
        };
        // Original GA_MainGameState_BustBoth Kismet (re-probed on the
        // shipping uasset by fix12a helper agent-28, probe sha256
        // 8754a7e9012fe6b40cf592df92e971afd7b9c71e38cdd2e40416954d4e58935c):
        // OnCompleted @556 -> @575 -> jump @10 K2_EndAbility, but OnAborted
        // @532 -> @551 -> jump @10 and OnFailed @508 -> @527 -> jump @10 only
        // store Instance and end the ability. Only a completed CS_Battle_Draw
        // can let its decoded commands (AddCoinBattleWin @26 -> HideCoinUI @30
        // -> RestartMainGame @45) take effect; abort/failure must not award a
        // coin, hide the coin UI, restart or transition.
        auto on_script_aborted = [self, machine, fired]() {
            if (*fired || self->active_state != StateIndex::BustBoth) {
                return;
            }
            *fired = true;
            SessionContext& c = *self;
            c.record("script_abort_handler", "BustBoth", machine->tick_index(),
                     "CS_Battle_Draw OnAborted @532/OnFailed @508 -> "
                     "K2_EndAbility @10 (no script commands)");
        };
        ctx.run_script("CS_Battle_Draw", true, on_script_completed, ScriptRunArgs{},
                       on_script_aborted, ScriptDone{}, execute_script_body);
    }
};

// ---------------------------------------------------------------------------
// GameOver (G10 Retry / G11 Title)
// ---------------------------------------------------------------------------

namespace {

// fix12 agent-6 recovered ResetProgressForNewGame 0x144e106f0 retry-state
// transition (+1b0/+1b4/+1b6/+1c8 -> +1b5/+1b7/+1d4) when a RetryFrom*OnRetry
// command engaged the retry-save state, then projects the subsystem bytes read
// by GetRetryOpenLevelOptions 0x144e65a70 into the SessionContext mirrors.
// Shared by GameOverState and WB_GameOver On Retry in Ending_01/Ending_02/
// Ending: the original handler lives on the WB_GameOver widget itself, so all
// states must run the identical reset transition (fix12d integration, a33/a49).
struct RetryStateApplication {
    bool applied = false;
    bool returned_true = false;
    RetryResetBranch branch = RetryResetBranch::ClearedToNewGame;
    std::string trace_detail;
};

RetryStateApplication apply_retry_save_state(SessionContext& ctx) {
    RetryStateApplication out;
    if (!(ctx.retry_state && ctx.retry_state->engaged)) {
        return out;
    }
    RetrySaveState& rs = *ctx.retry_state;
    rs.challenge_flag_3f0 =
        ctx.challenge_choice_only ? 1 : ctx.retry_challenge_flag_3f0;
    rs.demo_build = ctx.retry_demo_build;
    const RetryResetResult retry_reset = rs.reset_progress_for_new_game();
    ctx.retry_continue_flag_1b7 = rs.byte_1b7;
    ctx.retry_block_flag_1d4 = rs.byte_1d4;
    ctx.retry_block_flag_1b5 = rs.byte_1b5;
    out.applied = true;
    out.returned_true = retry_reset.returned_true;
    out.branch = retry_reset.branch;
    out.trace_detail =
        std::string("ResetProgressForNewGame 0x144e106f0 branch=") +
        retry_reset_branch_name(retry_reset.branch) +
        " returned=" + bool_text(retry_reset.returned_true) +
        " continue_1b7=" + bool_text(rs.byte_1b7) +
        " block_1d4=" + bool_text(rs.byte_1d4) +
        " block_1b5=" + bool_text(rs.byte_1b5);
    return out;
}

// WB_GameOver UMG bytecode "On Retry" (G10) / "On Title" (G11): the handlers
// live on the WB_GameOver widget itself (analysis/ui/umg_bytecode_lift.json
// entries 3956 / 4116), not on GA_MainGameState_GameOver. They must therefore
// work both in GameOverState and when WB_Ending_Kari creates and shows
// WB_GameOver directly in Ending_01/Ending_02 (fix12 F7 removed the legacy
// T28 transition into GameOverState).
EventResult handle_wb_gameover_navigation(StateMachine& sm, SessionContext& ctx,
                                          std::string_view trace_state,
                                          const Event& event) {
    const bool retry = event.type == session_events::kGameOverRetry;
    const bool title = event.type == session_events::kGameOverTitle;
    if (!retry && !title) {
        return EventResult::PassThrough;
    }
    const scoring::ResultScreenLayout layout =
        scoring::result_screen_layout(ctx.challenge_choice_only);
    if (ctx.presentation) {
        ctx.presentation->start_camera_fade(layout.fade_out_delay_seconds);
    }
    if (retry) {
        // WB_GameOver On Retry @3956: FadeOut anim (0.5 s) -> @4276
        // WB_Choise.Fade Out() -> @4312 Delay(0.6) -> entry 1222
        // ResetProgressForNewGame @1252 -> AsyncSaveData @1324 ->
        // bStartNewGame = Not(bChallengeChoiceOnly) @1396/1425 ->
        // GetRetryOpenLevelOptions @1466 -> OpenLevelBySoftObjectPtr @1494.
        ctx.record("gameover_retry", trace_state, sm.tick_index(),
                   "On Retry WB_Choise right button fade_out_delay=" +
                       std::to_string(layout.fade_out_delay_seconds) +
                       " fade_out_choice=" +
                       std::to_string(layout.fade_out_choice_seconds) +
                       " K@3956 FadeOut K@4276 WB_Choise.FadeOut K@4312 Delay");
        // Original ResetProgressForNewGame 0x144e106f0 (called through the
        // UMG thunk 0x144d273e0) only reaches the new-game rebuild at
        // 0x144e10ca9 (DeleteOldSave 0x144e11540 at 0x144e11135, baseline
        // recompute 0x144e10cb7..0x144e111ff) on ClearedToNewGame. The
        // Challenge tail 0x144e0e970 rebuilds the save and writes
        // save+0x1b8=1 at 0x144e0ea8a. Blocked and the three retry-restore
        // branches return before 0x144e10ca9 (0x144e10773 PendingToken1b0,
        // 0x144e1082f ConsumedContinue, 0x144e10ca4 RestoredLastBattle) and
        // leave the progress baseline / fam_won untouched (fix12 helper a49;
        // see tools/parity/fix12_agent49_retry_branch_progress_audit.py).
        const RetryStateApplication retry_apply = apply_retry_save_state(ctx);
        const bool challenge_rebuilt =
            retry_apply.applied &&
            retry_apply.branch == RetryResetBranch::Challenge &&
            retry_apply.returned_true;
        const bool rebuild_progress =
            !retry_apply.applied ||
            retry_apply.branch == RetryResetBranch::ClearedToNewGame ||
            challenge_rebuilt;
        if (rebuild_progress) {
            ctx.progress->reset_progress_for_new_game();
            if (challenge_rebuilt) {
                // 0x144e0ea8a: mov BYTE PTR [save+0x1b8], 1 (bHasWonAgainstFam)
                (void)ctx.progress->mark_fam_won();
            }
        }
        ctx.record("reset_progress_for_new_game", trace_state, sm.tick_index(),
                   "K[40] @1252 lp=" + std::to_string(ctx.progress->get_lp()));
        if (retry_apply.applied) {
            ctx.record("retry_reset_state", trace_state, sm.tick_index(),
                       retry_apply.trace_detail);
        }
        ctx.progress->async_save_data();
        ctx.record("async_save_data", trace_state, sm.tick_index(),
                   "K[42] @1324 AsyncSaveData");
        // K[44] Not_PreBool(bChallengeChoiceOnly) -> K[45] set bStartNewGame.
        const bool start_new_game = !ctx.challenge_choice_only;
        ctx.progress->set_b_start_new_game(start_new_game);
        ctx.record("set_b_start_new_game", trace_state, sm.tick_index(),
                   "value=" + bool_text(start_new_game) +
                       " K[44]-K[45] Not_PreBool(bChallengeChoiceOnly)");
        std::string options;
        if (ctx.policies.retry_open_level_options) {
            options = ctx.policies.retry_open_level_options(ctx);
        }
        ctx.record("transition", trace_state, sm.tick_index(),
                   "to=LV_Sandbox_MainGame G10 options=" +
                       (options.empty() ? std::string("<empty>") : options));
        if (ctx.navigation) {
            ctx.navigation->open_level_by_soft_object_ptr(layout.retry_map, true, options);
        }
        ctx.level_exited = true;
        // OpenLevelBySoftObjectPtr unloads the ending level and destroys the
        // WB_Ending/WB_GameOver widgets; a queued decoded ending effect from
        // this run (CS_Battle_GameOver HideEnding after Wait(2.0)+WaitNext)
        // must not fire later in the next run that reuses this session.
        ctx.pending_script_effects.clear();
        sm.request_clear();
    } else {
        // WB_GameOver On Title @4116: FadeOut anim (0.5 s) -> @1710
        // WB_Choise.Fade Out() -> @1746 Delay(0.6) -> entry 1594
        // OpenLevelBySoftObjectPtr(Boot, "From=Menu?") (no reset/save).
        ctx.record("gameover_title", trace_state, sm.tick_index(),
                   "On Title WB_Choise left button fade_out_delay=" +
                       std::to_string(layout.fade_out_delay_seconds) +
                       " fade_out_choice=" +
                       std::to_string(layout.fade_out_choice_seconds) +
                       " K@4116 FadeOut K@1710 WB_Choise.FadeOut K@1746 Delay");
        ctx.record("transition", trace_state, sm.tick_index(),
                   "to=Boot G11 options=" + std::string(layout.title_option));
        if (ctx.navigation) {
            ctx.navigation->open_level_by_soft_object_ptr(layout.title_map, true,
                                                          layout.title_option);
        }
        ctx.level_exited = true;
        // OpenLevelBySoftObjectPtr(Boot) unloads the ending level; drop this
        // run's queued decoded ending effects (HideEnding).
        ctx.pending_script_effects.clear();
        sm.request_clear();
    }
    return EventResult::Consumed;
}

}  // namespace

class GameOverState final : public SessionStateBase {
public:
    explicit GameOverState(std::shared_ptr<SessionContext> ctx)
        : SessionStateBase(std::move(ctx), StateIndex::GameOver) {}

    // Per-entry lifecycle state shared with the RunScriptAsync completion
    // callbacks (one-shot across OnCompleted/OnAborted/OnFailed).
    struct Flow {
        bool script_flow_done = false;
        bool skip_available = false;
        bool paused_after_start = false;
        bool finished = false;
        bool choice_shown = false;
        std::uint64_t started_tick = 0;
        scoring::GrowthTransitionResult growth;
    };

    void on_enter(StateMachine& sm) override {
        SessionContext& ctx = *ctx_;
        ctx.current_tick = sm.tick_index();
        begin_gameplay_state(ctx, StateIndex::GameOver, sm);
        auto flow = std::make_shared<Flow>();
        flow->started_tick = sm.tick_index();
        flow_ = flow;
        auto self = ctx_;
        StateMachine* machine = &sm;
        // GA_MainGameState_GameOver K2_ActivateAbility @108
        // RunScriptAsync(CS_Battle_GameOver): OnStarted @192/215 is a no-op;
        // OnCompleted @256/279, OnAborted @320/343 and OnFailed @384/407 all
        // enter the shared completion block @508 (Create WB_GameOver_C ->
        // SetupChallengeGameOver @561 -> bPlayFadeIn=false @603 ->
        // AddToPlayerScreen(0) @636). WB_GameOver and the growth flow therefore
        // wait for the script callback (direct shipping-uasset Kismet,
        // reports/evidence/fix12/agent-23/original_kismet_lifecycle_evidence.json).
        auto on_done = [self, machine, flow]() {
            if (flow->script_flow_done) {
                return;
            }
            flow->script_flow_done = true;
            if (self->active_state != StateIndex::GameOver || self->level_exited) {
                return;
            }
            run_completion(*self, *machine, flow);
        };
        // Distinct OnCompleted @279 / OnAborted @343 / OnFailed @407 handlers
        // all converge on @508; pass on_done for both OnAborted and OnFailed
        // so a missing/faulted script records script_failed (OnFailed @384 ->
        // @489 fall-through @508) while an abort records script_aborted
        // (@688 -> @707 -> @508). The one-shot guard runs the block once.
        ctx.run_script("CS_Battle_GameOver", true, on_done, ScriptRunArgs{}, on_done,
                       on_done);
    }

    void update(StateMachine& sm, const dg::core::TickContext& tick) override {
        SessionStateBase::update(sm, tick);
        auto flow = flow_;
        if (!flow || !flow->paused_after_start || flow->finished) {
            return;
        }
        // Host seam growth_pause_after_start: the completion tick (started_tick
        // is anchored in run_completion, not at entry, so a deferred
        // CS_Battle_GameOver completion still gets a pause window) stops after
        // WB_GameOver_Gauge Start Update/bind/AsyncSaveData/ResetSkip/
        // SetSkipAvailable(true). A kGameOverSkipGrowth event is dispatched in
        // the event phase before this update, so SkipGrowth wins when
        // requested; otherwise OnFinishUpdate runs on the next tick.
        if (sm.tick_index() <= flow->started_tick) {
            return;
        }
        flow->paused_after_start = false;
        ctx_->current_tick = sm.tick_index();
        finish_growth(*ctx_, sm, flow, false);
    }

protected:
    EventResult handle_game_event(StateMachine& sm, const Event& event) override {
        SessionContext& ctx = *ctx_;
        auto flow = flow_;
        const bool skip = event.type == session_events::kGameOverSkipGrowth;
        const bool retry = event.type == session_events::kGameOverRetry;
        const bool title = event.type == session_events::kGameOverTitle;
        if (!skip && !retry && !title) {
            return EventResult::PassThrough;
        }
        if (!flow || !flow->script_flow_done) {
            // WB_GameOver_C does not exist until CS_Battle_GameOver completes
            // (GA_MainGameState_GameOver @508), so its SkipButton/WB_Choise
            // inputs cannot fire yet.
            return EventResult::PassThrough;
        }
        if (skip) {
            if (!flow->skip_available || flow->finished) {
                ctx.record("growth_skip_ignored", name(), sm.tick_index(),
                           "skip_available=" + bool_text(flow->skip_available) +
                               " growth_finished=" + bool_text(flow->finished) +
                               " (SkipButton.SetSkipAvailable(false))");
                return EventResult::Consumed;
            }
            // SkipButton OnSkipRequested @4460 -> SkipGrowth():
            // WB_GameOver_Gauge.SkipToEnd() + SkipButton.SetSkipAvailable(false).
            flow->skip_available = false;
            flow->paused_after_start = false;
            ctx.record("growth_skip", name(), sm.tick_index(),
                       "OnSkipRequested @4460 SkipGrowth -> WB_GameOver_Gauge.SkipToEnd() + "
                       "SkipButton.SetSkipAvailable(false)");
            ctx.record("skip_button", name(), sm.tick_index(),
                       "SetSkipAvailable(false) SkipGrowth skip_available=false");
            finish_growth(ctx, sm, flow, true);
            return EventResult::Consumed;
        }
        if (!flow->choice_shown) {
            // WB_Choise_C is only created by ShowChoiseUI @2771 (normal
            // completion when IsLevelUpOnly=false, or the challenge
            // bChallengeChoiceOnly branch). Without it there are no Retry/Title
            // buttons.
            return EventResult::PassThrough;
        }
        return handle_wb_gameover_navigation(sm, ctx, name(), event);
    }

private:
    // Shared completion block @508 (RunScriptAsync OnCompleted/OnAborted/
    // OnFailed) + WB_GameOver Construct @2338 -> AddToPlayerScreen(0) @636.
    static void run_completion(SessionContext& ctx, StateMachine& sm,
                               const std::shared_ptr<Flow>& flow) {
        ctx.current_tick = sm.tick_index();
        const scoring::ScoringCatalog& catalog = ctx.scoring_catalog();
        const scoring::ResultScreenLayout layout =
            scoring::result_screen_layout(ctx.challenge_choice_only);

        // @508 Create WB_GameOver_C -> @561 SetupChallengeGameOver (native
        // 0x144e65fd0: challenge check false -> unchanged; true -> widget
        // byte +0x341=1 + post actions; port mirror challenge_choice_only) ->
        // @603 EX_False store WB_GameOver.bPlayFadeIn=false (direct shipping
        // uasset; the legacy scoring.json/scoring.md bPlayFadeIn=true claim is
        // stale) -> @636 AddToPlayerScreen(0).
        ctx.record("wb_gameover_create", "GameOver", sm.tick_index(),
                   "K@508 Create WB_GameOver_C SetupChallengeGameOver@561 changed=" +
                       bool_text(ctx.challenge_choice_only) + " widget_byte_0x341=" +
                       (ctx.challenge_choice_only ? "1" : "0") +
                       " bPlayFadeIn=false K@603 EX_False AddToPlayerScreen(0) @636");
        if (ctx.presentation) {
            ctx.presentation->show_widget("WB_GameOver");
        }

        // WB_GameOver Construct entry @2338: SkipButton.SetSkipAvailable(false).
        ctx.record("skip_button", "GameOver", sm.tick_index(),
                   "SetSkipAvailable(false) K@2338 skip_available=false");

        if (ctx.challenge_choice_only) {
            // Construct @2371 JumpIfNot bChallengeChoiceOnly: true falls
            // through -> VerticalBox_67.SetVisibility(Collapsed) @2385 +
            // SkipButton.SetVisibility(Collapsed) @2423 -> L15 Delay(self,0.2)
            // skip(70) -> L70 ShowChoiseUI. Init/Gauge/GetLevelParams/
            // AddBattleXP/AsyncSaveData/ResetSkip are bypassed.
            ctx.record("growth_controls_hidden", "GameOver", sm.tick_index(),
                       "K@2371 bChallengeChoiceOnly=true JumpIfNot fallthrough "
                       "VerticalBox_67.SetVisibility(Collapsed) @2385 "
                       "SkipButton.SetVisibility(Collapsed) @2423");
            ctx.record("delay", "GameOver", sm.tick_index(),
                       "L15 Delay(self,0.2) skip(70) -> L70 ShowChoiseUI "
                       "(challenge_choice_only bypasses Init/GetLevelParams/AddBattleXP/AsyncSaveData)");
            std::string override_key;
            if (ctx.policies.retry_text_override_key) {
                override_key = ctx.policies.retry_text_override_key(ctx);
            }
            const bool hide_retry =
                ctx.policies.retry_text_hidden && ctx.policies.retry_text_hidden(ctx);
            const scoring::ChoiceDialogModel choice =
                scoring::build_choice_dialog(catalog, override_key, ctx.scoring_hooks, hide_retry);
            emit_choice_ui(ctx, sm, choice);
            flow->choice_shown = true;
            flow->finished = true;
            record_growth_layout(ctx, sm, layout);
            return;
        }

        // Construct @2371 JumpIfNot: bChallengeChoiceOnly=false -> Init():
        // Gauge.Init(GetTotalXP(), GetPlayerLevel()) L2466-2471; bPlayFadeIn is
        // false (@603) so the FadeIn proxy is skipped and L2660
        // Delay(self,0.2) leads to main flow entry 85.
        const int total_xp_before = ctx.progress->total_xp();
        const int level_before = ctx.progress->player_level();
        ctx.record("gauge_init", "GameOver", sm.tick_index(),
                   "WB_GameOver_Gauge.Init(GetTotalXP()=" + std::to_string(total_xp_before) +
                       ", GetPlayerLevel()=" + std::to_string(level_before) +
                       ") L2466-2471 bPlayFadeIn=false @603");
        ctx.record("delay", "GameOver", sm.tick_index(),
                   "K@2660 Delay(self,0.2) -> main flow entry 85");

        // Main flow entry 85, loop @108/@131: GetLevelParams(GetPlayerLevel())
        // -> Add Status Up Item(DisplayName, OldValue, NewValue) @611 BEFORE
        // AddBattleXP. Recovered MakeLevelParamsFromRow 0x144e03bd0 (flag=0,
        // H4/U04) emits all 4 descriptors with OldValue == NewValue == current
        // value, so the initial rows are created with old==new (no arrow/SE).
        const std::vector<scoring::LevelStatRow> initial_rows =
            scoring::level_stat_rows(catalog, level_before, ctx.scoring_hooks);
        for (const scoring::LevelStatRow& row : initial_rows) {
            const std::string category =
                std::string(row.display_key.empty() ? row.parameter_name : row.display_key);
            const scoring::StatusUpUpdate upd =
                scoring::evaluate_status_up_update(row.value, row.value);
            ctx.record("status_up_item", "GameOver", sm.tick_index(),
                       "phase=GetLevelParams@131 AddStatusUpItem@611 category=" + category +
                           " param=" + std::string(row.parameter_name) +
                           " old=" + std::to_string(row.value) +
                           " new=" + std::to_string(row.value) +
                           " arrow=" + bool_text(upd.arrow_visible) +
                           " new_visible=" + bool_text(upd.new_visible));
        }

        scoring::GrowthTransitionInput input;
        input.difficulty = ctx.progress->difficulty();
        input.total_xp_before = total_xp_before;
        input.player_level_before = level_before;
        input.run_alcohol_consumed = ctx.progress->get_run_alcohol_consumed();
        input.skip = false;
        input.challenge_choice_only = false;
        if (ctx.policies.retry_text_override_key) {
            input.retry_text_override_key = ctx.policies.retry_text_override_key(ctx);
        }
        input.hide_retry_button =
            ctx.policies.retry_text_hidden && ctx.policies.retry_text_hidden(ctx);
        flow->growth = scoring::simulate_growth_transition(catalog, input, ctx.scoring_hooks);
        const scoring::GrowthTransitionResult& growth = flow->growth;
        if (growth.ok) {
            ctx.record("growth_transition", "GameOver", sm.tick_index(),
                       "xp_granted=" + std::to_string(growth.battle_xp.xp_granted) +
                           " total_xp=" + std::to_string(growth.battle_xp.total_xp_before) +
                           "->" + std::to_string(growth.battle_xp.total_xp_after) +
                           " level=" + std::to_string(growth.battle_xp.level_before) + "->" +
                           std::to_string(growth.battle_xp.level_after) +
                           " ticks=" + std::to_string(growth.ticks_executed) +
                           " finished=" + bool_text(growth.finished));
            // @680/@710 GetRunAlcoholConsumed() -> @760 AddBattleXP(...) ->
            // @819 Status Up Param.
            const int new_total = ctx.progress->add_battle_xp(growth.battle_xp.xp_granted);
            ctx.last_xp_granted = growth.battle_xp.xp_granted;
            ctx.record("add_battle_xp", "GameOver", sm.tick_index(),
                       "xp=" + std::to_string(growth.battle_xp.xp_granted) +
                           " total_xp=" + std::to_string(new_total) +
                           " level=" + std::to_string(ctx.progress->player_level()));
            // @846 WB_GameOver_Gauge.Start Update(); @882/905 bind
            // OnFinishUpdate; @946/969 bind OnLevelUp.
            ctx.record("gauge_update", "GameOver", sm.tick_index(),
                       "Start Update() @846 BindDelegate OnFinishUpdate @882/905 "
                       "BindDelegate OnLevelUp @946/969");
        } else {
            ctx.record("growth_failed", "GameOver", sm.tick_index(), growth.error);
        }

        // K[1010]/K[1040] AsyncSaveData runs after binding the gauge delegates
        // and BEFORE OnFinishUpdate / ShowChoiseUI.
        ctx.progress->async_save_data();
        ctx.record("async_save_data", "GameOver", sm.tick_index(), "K[32] AsyncSaveData");

        if (!growth.ok) {
            flow->finished = true;
            record_growth_layout(ctx, sm, layout);
            return;
        }

        // @1082 SkipButton.ResetSkip() -> @1114 SkipButton.SetSkipAvailable(true).
        ctx.record("skip_button", "GameOver", sm.tick_index(),
                   "ResetSkip @1082 SetSkipAvailable(true) @1114 skip_available=true");
        flow->skip_available = true;
        if (ctx.growth_pause_after_start) {
            // The pause window starts at completion, not at GameOver entry: a
            // deferred RunScriptAsync callback can complete several ticks after
            // on_enter and must still hold OnFinishUpdate until the following
            // update tick (a kGameOverSkipGrowth event may arrive first).
            flow->started_tick = sm.tick_index();
            flow->paused_after_start = true;
        } else {
            finish_growth(ctx, sm, flow, false);
        }
        record_growth_layout(ctx, sm, layout);
    }

    // ShowChoiseUI @2771: Create WB_Choise_C; Text_Left = SYS_05BTN_END_000;
    // Text_Right = ResolveRetryButtonText(MakeLiteralText("SYS_05BTN_TTL_000"));
    // UseMoney=false @3095; bind OnPressedLeftFast->On Title,
    // OnPressedRightFast->On Retry; AddToPlayerScreen(0) @3275.
    static void emit_choice_ui(SessionContext& ctx, StateMachine& sm,
                               const scoring::ChoiceDialogModel& dialog) {
        ctx.record("choice_ui", "GameOver", sm.tick_index(),
                   "K@1695 ShowChoiseUI @2771 Create WB_Choise_C Text_Left=" +
                       dialog.left_text_key +
                       " Text_Right=ResolveRetryButtonText(\"SYS_05BTN_TTL_000\")=" +
                       dialog.right_text_key +
                       " UseMoney=" + bool_text(dialog.use_money) +
                       " K@3095 AddToPlayerScreen(0) @3275");
        if (ctx.presentation) {
            ctx.presentation->show_choice_dialog(dialog);
        }
        ctx.record("choice_dialog", "GameOver", sm.tick_index(), choice_dialog_detail(dialog));
    }

    // Gauge tick collection + On Finish Update entry 4367: SkipButton
    // SetSkipAvailable(false); Delay(self,0.2) @4400 -> entry 1650
    // IsLevelUpOnly -> NotifyGrowthFinished @1684 (true, no choice UI) or
    // ShowChoiseUI @1695 (false). via_skip models SkipGrowth -> Gauge.SkipToEnd
    // @4088 (snap CurrentXP/CurrentLevel To target, optional OnLevelUp).
    static void finish_growth(SessionContext& ctx, StateMachine& sm,
                              const std::shared_ptr<Flow>& flow, bool via_skip) {
        if (flow->finished) {
            return;
        }
        flow->finished = true;
        flow->skip_available = false;
        const scoring::GrowthTransitionResult& growth = flow->growth;
        if (!growth.ok) {
            return;
        }
        if (via_skip) {
            const scoring::BattleXpResult& bx = growth.battle_xp;
            ctx.record("gauge_skip_to_end", "GameOver", sm.tick_index(),
                       "WB_GameOver_Gauge.SkipToEnd @4088 snap total_xp=" +
                           std::to_string(bx.total_xp_after) + " level=" +
                           std::to_string(bx.level_after) + " leveled_up=" +
                           bool_text(bx.level_before != bx.level_after));
        }
        // OnLevelUp entry 4455 -> goto L2715 -> L2101
        // GetLevelUpParamDiff(Old_Level, New_Level) -> Add Status Up Item @1963.
        // A tick-driven level-up has per-tick diffs in growth.level_up_diffs;
        // SkipToEnd snaps directly to the target level and fires OnLevelUp
        // once (skip_start_level -> target level), so compute that single
        // GetLevelUpParamDiff(old, new) from the same recovered builder.
        std::vector<scoring::LevelParamDiff> diffs;
        if (via_skip) {
            const scoring::BattleXpResult& bx = growth.battle_xp;
            if (bx.level_before != bx.level_after) {
                diffs = scoring::level_up_param_diff(ctx.scoring_catalog(), bx.level_before,
                                                     bx.level_after, ctx.scoring_hooks);
            }
        } else {
            diffs = growth.level_up_diffs;
        }
        for (const scoring::LevelParamDiff& diff : diffs) {
            const std::string category =
                std::string(diff.display_key.empty() ? diff.parameter_name : diff.display_key);
            const scoring::StatusUpUpdate upd =
                scoring::evaluate_status_up_update(diff.old_value, diff.new_value);
            ctx.record("status_up_item", "GameOver", sm.tick_index(),
                       "phase=OnLevelUp@4455 GetLevelUpParamDiff@2101 AddStatusUpItem@1963 "
                       "category=" + category + " param=" + std::string(diff.parameter_name) +
                           " old=" + std::to_string(diff.old_value) +
                           " new=" + std::to_string(diff.new_value) +
                           " arrow=" + bool_text(upd.arrow_visible) +
                           " new_visible=" + bool_text(upd.new_visible));
        }
        ctx.record("finish_update", "GameOver", sm.tick_index(),
                   "OnFinishUpdate @4367 SkipButton.SetSkipAvailable(false) @4367");
        ctx.record("delay", "GameOver", sm.tick_index(),
                   "OnFinishUpdate Delay(self,0.2) @4400 -> entry 1650 IsLevelUpOnly");
        if (ctx.growth_is_level_up_only) {
            ctx.record("notify_growth_finished", "GameOver", sm.tick_index(),
                       "K@1650 IsLevelUpOnly=true K@1684 NotifyGrowthFinished notified=true "
                       "no_WB_Choise no_choice_dialog");
            return;
        }
        emit_choice_ui(ctx, sm, growth.choice);
        flow->choice_shown = true;
    }

    static void record_growth_layout(SessionContext& ctx, StateMachine& sm,
                                     const scoring::ResultScreenLayout& layout) {
        // Legacy substring prefix kept stable for existing trace checks; the
        // extra fields record both fade phases (0.5 choice FadeOut + 0.6
        // Delay), the @603 bPlayFadeIn=false and the @2371 layout flags.
        // scoring::result_screen_layout keeps b_play_fade_in=true for its own
        // tests (cross-agent contract); GameOver overrides it from the direct
        // shipping-uasset Kismet (EX_False @603).
        ctx.record("growth_layout", "GameOver", sm.tick_index(),
                   "retry_map=" + std::string(layout.retry_map) +
                       " title_map=" + std::string(layout.title_map) +
                       " title_option=" + std::string(layout.title_option) +
                       " fade_out_delay=" + std::to_string(layout.fade_out_delay_seconds) +
                       " fade_out_choice=" + std::to_string(layout.fade_out_choice_seconds) +
                       " init_delay=" + std::to_string(layout.init_delay_seconds) +
                       " b_play_fade_in=false bPlayFadeIn_source=K@603_EX_False"
                       " growth_controls_hidden=" + bool_text(layout.growth_controls_hidden) +
                       " skip_button_available=" + bool_text(layout.skip_button_available) +
                       " challenge_choice_only=" + bool_text(layout.challenge_choice_only));
    }

    std::shared_ptr<Flow> flow_;
};

// ---------------------------------------------------------------------------
// Ending family (Q2: ending trigger/selection unobserved)
// ---------------------------------------------------------------------------

class EndingState final : public SessionStateBase {
public:
    explicit EndingState(std::shared_ptr<SessionContext> ctx)
        : SessionStateBase(std::move(ctx), StateIndex::Ending) {}

    void on_enter(StateMachine& sm) override {
        SessionContext& ctx = *ctx_;
        ctx.current_tick = sm.tick_index();
        begin_gameplay_state(ctx, StateIndex::Ending, sm);
        ctx.last_ending_id = state_spec(StateIndex::Ending).ending_id; // -1
        ctx.record("ending_template", name(), sm.tick_index(),
                   "Ending ID=-1 GetDisplayText formats Name/ID; no transition observed (Q2)");
    }
};

void run_ending_family(StateMachine& sm, const std::shared_ptr<SessionContext>& ctx_ptr,
                       StateIndex index, int ending_id, std::string_view note) {
    SessionContext& ctx = *ctx_ptr;
    const std::string_view trace_state = state_id(index);
    ctx.last_ending_id = ending_id;
    // GA_MainGameState_Ending_01 @10 Create WB_Ending_Kari_C -> @63 set Ending
    // ID -> @104/@235 Message text -> @276 AddToPlayerScreen(0).
    // Evidence: analysis/gameplay/p15_agent34_ending_closure.json
    // (blueprint_ending_assets.Ending_01.ubergraph).
    if (ctx.presentation) {
        ctx.presentation->show_widget("WB_Ending_Kari");
        ctx.presentation->set_text("WB_Ending_Kari.EndingID",
                                   std::to_string(ending_id));
    }
    if (ending_id == 1) {
        // Formatted localized text key D7C4F3C04187C6B2839848BE2A35306E:
        // source string from the original game's text table (CRLF matches
        // WB_Ending_Kari TextBlock_EndingMessage layout key
        // FC3AE0394E9E2485770CACB7705C3FAB source_string).
        ctx.ending_message_key = "D7C4F3C04187C6B2839848BE2A35306E";
        ctx.ending_message =
            "アハハハハ！　死は救い！　死は救い！\r\n"
            "まったくもって、死は救いだねえ！";
    } else {
        // Ending_02 is a CDO-only package (2 exports, no functions, Q2); no
        // localized message asset exists. Keep the formatted ID as fallback.
        ctx.ending_message_key.clear();
        ctx.ending_message = "Ending ID " + std::to_string(ending_id);
    }
    if (ctx.presentation) {
        ctx.presentation->set_text("WB_Ending_Kari.Message", ctx.ending_message);
    }
    ctx.record("ending_message", trace_state, sm.tick_index(),
               escape_trace_detail(ctx.ending_message));
    const scoring::EndingPresentation presentation =
        scoring::resolve_ending_presentation(ctx.scoring_catalog(), ending_id);
    ctx.record("ending_presentation", trace_state, sm.tick_index(),
               "ending_id=" + std::to_string(ending_id) +
                   " growth_screen=" + bool_text(presentation.show_growth_screen) +
                   " growth_left_only=" + bool_text(presentation.growth_left_only) +
                   " growth_retry_key=" + std::string(presentation.growth_retry_text_key) +
                   " command_none=" + bool_text(presentation.growth_command_none));
    // WB_Ending_Kari Construct @244: RunScript(CS_Battle_GameOver) synchronous,
    // exactly once. The decoded script itself runs AchieveEnding(1),
    // ShowEnding(T_ENDING_000/END_HEADING_BAD/END_000_VOICE/END_000), FadeIn
    // and HideEnding (story_bundle.json cs_battle_gameover; agent-23 Kismet).
    // Ending_02 is CDO-only (2 exports, no functions, Q2): it keeps the
    // inherited-family sync call record, but CS_Battle_GameOver's decoded
    // effects describe Ending_01 (id 1 / END_HEADING_BAD) and must not be
    // applied to ending id 2. This keeps StoryScriptRunner consistent with
    // MemoryScriptRunner (achieved=[2], no defeat WB_Ending overlay).
    const bool previous_suppress = ctx.suppress_decoded_ending_script_effects;
    ctx.suppress_decoded_ending_script_effects = ending_id != 1;
    ctx.run_script("CS_Battle_GameOver", false);
    ctx.suppress_decoded_ending_script_effects = previous_suppress;
    // @563 Format 'Ending ID {ID}' (key A277EB524F4944BE08AEC28EB59328A1)
    // -> @654/@699 SetText.
    ctx.ending_id_text = "Ending ID " + std::to_string(ending_id);
    if (ctx.presentation) {
        ctx.presentation->set_text("WB_Ending_Kari.TextBlock_EndingID",
                                   ctx.ending_id_text);
    }
    ctx.record("ending_id_text", trace_state, sm.tick_index(), ctx.ending_id_text);
    // @744 Delay(5.0) SkipOffset=30 -> @829 AchieveEnding -> @45 Create
    // WB_GameOver_C -> @98 AddToPlayerScreen(0) -> @15 RemoveFromParent.
    // The WB_GameOver widget is created directly: the original Ending_01 path
    // has no GA_MainGameState_GameOver state transition and never runs
    // CS_Battle_GameOver a second time (agent-23 F7 correction).
    ctx.record("delay", trace_state, sm.tick_index(),
               "WB_Ending_Kari Delay(5.0) before AchieveEnding");
    ctx.progress->achieve_ending(ending_id);
    ctx.record("achieve_ending", trace_state, sm.tick_index(),
               "ending_id=" + std::to_string(ending_id));
    if (ctx.presentation) {
        ctx.presentation->show_widget("WB_GameOver");
    }
    std::string detail = "WB_GameOver direct create (@45/@98; no GameOver state)";
    if (!note.empty()) {
        detail += " " + std::string(note);
    }
    ctx.record("ending_gameover_widget", trace_state, sm.tick_index(),
               std::move(detail));
    if (ctx.presentation) {
        ctx.presentation->hide_widget("WB_Ending_Kari");
    }
    ctx.record("ending_remove_from_parent", trace_state, sm.tick_index(),
               "WB_Ending_Kari RemoveFromParent @15");
    // Deliberately no sm.request_replace(GameOverState): Ending_01 stays the
    // active state (top=Ending_01, depth unchanged), matching the shipped
    // WB_Ending_Kari -> WB_GameOver widget path.
}

class Ending01State final : public SessionStateBase {
public:
    explicit Ending01State(std::shared_ptr<SessionContext> ctx)
        : SessionStateBase(std::move(ctx), StateIndex::Ending_01) {}

    void on_enter(StateMachine& sm) override {
        ctx_->current_tick = sm.tick_index();
        begin_gameplay_state(*ctx_, StateIndex::Ending_01, sm);
        run_ending_family(sm, ctx_, StateIndex::Ending_01, 1, "no state transition; direct WB_GameOver widget");
    }

protected:
    // Ending_01 shows WB_GameOver directly (WB_Ending_Kari @45/@98), so the
    // widget's On Retry / On Title handlers remain live even though the state
    // no longer transitions to GameOverState (fix12 F7).
    EventResult handle_game_event(StateMachine& sm, const Event& event) override {
        return handle_wb_gameover_navigation(sm, *ctx_, name(), event);
    }
};

class Ending02State final : public SessionStateBase {
public:
    explicit Ending02State(std::shared_ptr<SessionContext> ctx)
        : SessionStateBase(std::move(ctx), StateIndex::Ending_02) {}

    void on_enter(StateMachine& sm) override {
        ctx_->current_tick = sm.tick_index();
        begin_gameplay_state(*ctx_, StateIndex::Ending_02, sm);
        // Ending_02 is a CDO-only package (2 exports); inherited ending-family
        // behavior is hypothesized in b05 (Q2).
        run_ending_family(sm, ctx_, StateIndex::Ending_02, 2,
                          "inherited ending family hypothesis (Q2; no state transition)");
    }

protected:
    EventResult handle_game_event(StateMachine& sm, const Event& event) override {
        return handle_wb_gameover_navigation(sm, *ctx_, name(), event);
    }
};

std::unique_ptr<State> make_state_impl(StateIndex index, std::shared_ptr<SessionContext> context) {
    switch (index) {
    case StateIndex::Start:
        return std::make_unique<StartState>(std::move(context));
    case StateIndex::PlayDrinkToBoard:
        return std::make_unique<PlayDrinkToBoardState>(std::move(context));
    case StateIndex::ShuffleDrinksOnBoard:
        return std::make_unique<ShuffleDrinksOnBoardState>(std::move(context));
    case StateIndex::SelectTrickCard:
        return std::make_unique<SelectTrickCardState>(std::move(context));
    case StateIndex::SelectGlassPlayer:
        return std::make_unique<SelectGlassPlayerState>(std::move(context));
    case StateIndex::SelectGlassBartender:
        return std::make_unique<SelectGlassBartenderState>(std::move(context));
    case StateIndex::SelectedGlassBoth:
        return std::make_unique<SelectedGlassBothState>(std::move(context));
    case StateIndex::DrawCard:
        return std::make_unique<DrawCardState>(std::move(context));
    case StateIndex::SuggestChangeRules:
        return std::make_unique<SuggestChangeRulesState>(std::move(context));
    case StateIndex::ChoiseSkillItem:
        return std::make_unique<ChoiseSkillItemState>(std::move(context));
    case StateIndex::ReduceAlcohol:
        return std::make_unique<ReduceAlcoholState>(std::move(context));
    case StateIndex::CustomDeck:
        return std::make_unique<CustomDeckState>(std::move(context));
    case StateIndex::FirstCheers:
        return std::make_unique<FirstCheersState>(std::move(context));
    case StateIndex::CoinFlip:
        return std::make_unique<CoinFlipState>(std::move(context));
    case StateIndex::Cheer:
        return std::make_unique<CheerState>(std::move(context));
    case StateIndex::BustPlayer:
        return std::make_unique<BustPlayerState>(std::move(context));
    case StateIndex::BustBartender:
        return std::make_unique<BustBartenderState>(std::move(context));
    case StateIndex::BustBoth:
        return std::make_unique<BustBothState>(std::move(context));
    case StateIndex::GameOver:
        return std::make_unique<GameOverState>(std::move(context));
    case StateIndex::Ending:
        return std::make_unique<EndingState>(std::move(context));
    case StateIndex::Ending_01:
        return std::make_unique<Ending01State>(std::move(context));
    case StateIndex::Ending_02:
        return std::make_unique<Ending02State>(std::move(context));
    case StateIndex::Count:
        break;
    }
    return nullptr;
}

} // namespace

int recovered_next_reroll_cost(const SessionContext& context) {
    fam_level::LevelRuntimeState st = make_level_runtime_state(context);
    const fam_level::RerollCostResult quote =
        fam_level::preview_reroll_cost(st, context.reroll_count + 1);
    // Recovered MultiplyCostCoin rule magnitude through CostScaler 0x144decd20
    // (rule 0001 x2 / rule 0002 x3; SYS_01RUL_01_01/02_01).
    return fam_session_a37::fam_session_spend_cost(quote.cost, context.active_fam_rule_id);
}

std::unique_ptr<dg::core::State> make_state(StateIndex index,
                                            std::shared_ptr<SessionContext> context) {
    return make_state_impl(index, std::move(context));
}

std::unique_ptr<dg::core::State> make_map_entry_state(std::shared_ptr<SessionContext> context,
                                                      std::string options_string) {
    return std::make_unique<MapEntryState>(std::move(context), std::move(options_string));
}

void maybe_start_game_phase(SessionContext& context, dg::core::StateMachine& machine,
                            const std::shared_ptr<SessionContext>& self) {
    if (!context.awaiting_start_game_phase || context.running_scripts > 0 ||
        context.start_game_phase_started) {
        return;
    }
    context.awaiting_start_game_phase = false;
    context.start_game_phase_started = true;
    // G09 recovered (Q1): BCS_MainGameSubsystem::StartGamePhase 0x144dd6b90
    // early-outs if [+0x58]!=0, sets +0x58=1, calls EndGamePhase on peer
    // subsystems, broadcasts OnStartGamePhase (+0x38); BP_Drinker_Player grants
    // GA_MainGameState_Start with Level=Conv_BoolToInt(FinishedOpening).
    context.record("start_game_phase", kMapEntryStateName, machine.tick_index(),
                   "BCS_MainGameSubsystem::StartGamePhase 0x144dd6b90 -> OnStartGamePhase(+0x38) -> GA_MainGameState_Start Level=" +
                       std::to_string(context.start_game_phase_finished_opening ? 1 : 0));
    machine.request_replace(make_state_impl(StateIndex::Start, self));
}

std::string begin_new_game_from_title(SessionContext& context, scoring::Difficulty difficulty) {
    context.progress->start_new_game_with_difficulty(difficulty);
    context.progress->set_b_start_new_game(true);
    context.record("title_new_game", "Title", context.current_tick,
                   std::string("StartNewGameWithDifficulty difficulty=") +
                       (difficulty == scoring::Difficulty::Hard ? "Hard" : "Normal") +
                       " bStartNewGame=true");
    return "From=NewGame?";
}

std::string begin_continue_from_title(SessionContext& context) {
    context.progress->prepare_normal_continue_from_title();
    context.record("title_continue", "Title", context.current_tick,
                   "PrepareNormalContinueFromTitle");
    return "From=Continue?";
}

// ---------------------------------------------------------------------------
// MainGameSession
// ---------------------------------------------------------------------------

MainGameSession::MainGameSession(SessionDependencies dependencies) {
    context_ = std::make_shared<SessionContext>();
    context_->rng_seed = dependencies.rng_seed;
    context_->rng = bar::DeterministicRng(dependencies.rng_seed);
    context_->bar_catalog_override = dependencies.bar_catalog;
    context_->scoring_catalog_override = dependencies.scoring_catalog;
    context_->rule_hooks = std::move(dependencies.rule_hooks);
    context_->scoring_hooks = std::move(dependencies.scoring_hooks);

    // Merge policy overrides onto the defaults.
    const SessionPolicies defaults = default_session_policies();
    SessionPolicies& p = context_->policies;
    p = std::move(dependencies.policies);
    if (!p.suggest_rules_fast_path) p.suggest_rules_fast_path = defaults.suggest_rules_fast_path;
    if (!p.accept_fam_rule_suggestion) {
        p.accept_fam_rule_suggestion = defaults.accept_fam_rule_suggestion;
    }
    if (!p.retry_open_level_options) p.retry_open_level_options = defaults.retry_open_level_options;
    if (!p.retry_text_override_key) p.retry_text_override_key = defaults.retry_text_override_key;
    if (!p.retry_text_hidden) p.retry_text_hidden = defaults.retry_text_hidden;

    // Services: caller adapters win, deterministic memory adapters otherwise.
    if (dependencies.scripts) {
        context_->scripts = std::move(dependencies.scripts);
    } else {
        context_->scripts =
            std::make_shared<MemoryScriptRunner>(dependencies.complete_async_scripts_immediately);
    }
    context_->progress = dependencies.progress
                             ? std::move(dependencies.progress)
                             : std::make_shared<MemoryProgressService>();
    context_->presentation = dependencies.presentation
                                 ? std::move(dependencies.presentation)
                                 : std::make_shared<MemoryPresentationService>();
    context_->search_mode = dependencies.search_mode
                                ? std::move(dependencies.search_mode)
                                : std::make_shared<MemorySearchModeService>();
    context_->navigation = dependencies.navigation
                               ? std::move(dependencies.navigation)
                               : std::make_shared<MemoryMapNavigationService>();
    context_->game_menu = dependencies.game_menu
                              ? std::move(dependencies.game_menu)
                              : std::make_shared<MemoryGameMenuService>();

    if (context_->unlocked_drinks.empty()) {
        context_->unlocked_drinks =
            scoring::initial_unlocked_drinks(context_->scoring_catalog());
    }
}

MainGameSession::~MainGameSession() = default;

void MainGameSession::enter_from_map(dg::core::StateMachine& machine,
                                     std::string_view options_string) {
    context_->active_state = StateIndex::Count;
    machine.request_push(make_map_entry_state(context_, std::string(options_string)));
    installed_ = true;
}

void MainGameSession::install(dg::core::StateMachine& machine) {
    context_->map_active = true;
    context_->start_game_phase_started = true;
    context_->awaiting_start_game_phase = false;
    machine.request_push(make_state_impl(StateIndex::Start, context_));
    installed_ = true;
}

void MainGameSession::enter_state(dg::core::StateMachine& machine, StateIndex index) {
    machine.request_push(make_state_impl(index, context_));
    installed_ = true;
}

void MainGameSession::pump(dg::core::StateMachine& machine) {
    context_->current_tick = machine.tick_index();
    context_->current_seconds = machine.elapsed();
    if (context_->scripts) {
        context_->scripts->pump();
        context_->apply_script_execution_effects();
    }
    maybe_start_game_phase(*context_, machine, context_);
}

std::string MainGameSession::format_trace(const std::vector<SessionTraceEntry>& trace) {
    std::string out;
    for (const SessionTraceEntry& entry : trace) {
        if (!out.empty()) {
            out.push_back('\n');
        }
        out += std::to_string(entry.sequence);
        out.push_back('|');
        out += std::to_string(entry.tick);
        out.push_back('|');
        out += entry.action;
        out.push_back('|');
        out += entry.state;
        if (!entry.detail.empty()) {
            out.push_back('|');
            out += entry.detail;
        }
    }
    return out;
}

std::string MainGameSession::hash_trace(const std::vector<SessionTraceEntry>& trace) {
    const std::string text = format_trace(trace);
    std::uint64_t hash = 14695981039346656037ULL;
    for (const unsigned char ch : text) {
        hash ^= static_cast<std::uint64_t>(ch);
        hash *= 1099511628211ULL;
    }
    std::ostringstream oss;
    oss << std::hex << std::setw(16) << std::setfill('0') << hash;
    return oss.str();
}

// ---------------------------------------------------------------------------
// Deterministic full-round headless scenario
// ---------------------------------------------------------------------------

namespace {

class ScenarioDriver {
public:
    ScenarioDriver(std::uint64_t seed, SessionDependencies deps)
        : deps_(std::move(deps)), machine_(), session_(make_session(seed, deps_)) {}

    SessionContext& ctx() { return *session_.context(); }
    std::shared_ptr<SessionContext> ctx_ptr() const { return session_.context(); }
    dg::core::StateMachine& machine() { return machine_; }
    MainGameSession& session() { return session_; }
    std::uint64_t ticks() const { return ticks_; }

    void step(int count = 1) {
        for (int i = 0; i < count; ++i) {
            machine_.step(1.0 / 60.0);
            ++ticks_;
        }
    }

    void push(dg::core::EventType type) { (void)machine_.events().push(type); }

    template <typename T>
    void push_payload(dg::core::EventType type, const T& payload) {
        (void)machine_.events().push(dg::core::Event::make(type, payload));
    }

private:
    static MainGameSession make_session(std::uint64_t seed, SessionDependencies& deps) {
        deps.rng_seed = seed;
        return MainGameSession(std::move(deps));
    }

    SessionDependencies deps_;
    dg::core::StateMachine machine_;
    MainGameSession session_;
    std::uint64_t ticks_ = 0;
};

} // namespace

ScenarioResult run_full_round_scenario(std::uint64_t rng_seed) {
    return run_full_round_scenario(rng_seed, std::shared_ptr<ScriptRunner>{}, SessionPolicies{});
}

ScenarioResult run_full_round_scenario(std::uint64_t rng_seed, SessionPolicies policies) {
    return run_full_round_scenario(rng_seed, std::shared_ptr<ScriptRunner>{}, std::move(policies));
}

ScenarioResult run_full_round_scenario(std::uint64_t rng_seed,
                                       std::shared_ptr<ScriptRunner> script_runner) {
    return run_full_round_scenario(rng_seed, std::move(script_runner), SessionPolicies{});
}

ScenarioResult run_full_round_scenario(std::uint64_t rng_seed,
                                       std::shared_ptr<ScriptRunner> script_runner,
                                       SessionPolicies policies) {
    return run_full_round_scenario(rng_seed, std::move(script_runner), std::move(policies),
                                   std::shared_ptr<MemoryProgressService>{});
}

ScenarioResult run_full_round_scenario(std::uint64_t rng_seed,
                                       std::shared_ptr<ScriptRunner> script_runner,
                                       SessionPolicies policies,
                                       std::shared_ptr<MemoryProgressService> progress) {
    using namespace session_events;

    SessionDependencies deps;
    deps.policies = std::move(policies);
    if (!progress) {
        progress = std::make_shared<MemoryProgressService>();
    }
    // Host deterministic LP setup of the synthetic round (unchanged from the
    // original 3-argument form; saved-progress callers keep fam_won /
    // achieved_endings restored by restore_saved_progress()).
    progress->set_lp(1); // LP remains for the first player bust; set to 0 before the final one.
    deps.progress = progress;
    std::shared_ptr<StoryScriptRunner> story_retry_runner =
        std::dynamic_pointer_cast<StoryScriptRunner>(script_runner);
    if (script_runner) {
        deps.scripts = std::move(script_runner);
    } else {
        deps.scripts = std::make_shared<MemoryScriptRunner>(true);
    }
    // P03-C: the decoded EventScript runner evaluates BCS_ChobiCondition_*
    // predicates (for example BCS_ChobiCondition_FamOverkill in CS_Battle_Win
    // If@25 and CS_EVENT_010_00 If@7) over its RuntimeState snapshot. In the
    // original game those conditions read the live subsystem, so push each
    // Cheer's recovered overkill evaluation into the StoryScriptRunner state
    // before the victory/win scripts run (the MemoryScriptRunner has no
    // decoded predicates and is left untouched). Existing caller observers
    // (RuntimeEngine::launch_gameplay -> apply_battle_overkill/status) still
    // run afterwards and remain idempotent.
    if (auto story_runner =
            std::dynamic_pointer_cast<StoryScriptRunner>(deps.scripts)) {
        auto previous = deps.policies.on_overkill_evaluated;
        deps.policies.on_overkill_evaluated =
            [story_runner, previous = std::move(previous)](
                const SessionContext& ctx) {
                dg::event_runtime::apply_fam_overkill(
                    story_runner->condition_state(), ctx.fam_intoxication,
                    ctx.fam_alcohol_max, ctx.scoring_hooks,
                    ctx.last_player_busted);
                if (previous) {
                    previous(ctx);
                }
            };
    }
    deps.presentation = std::make_shared<MemoryPresentationService>();
    deps.search_mode = std::make_shared<MemorySearchModeService>();
    deps.navigation = std::make_shared<MemoryMapNavigationService>();
    deps.game_menu = std::make_shared<MemoryGameMenuService>();

    // U01 strong/weak classification is recovered (Alcohol >= 4); no hook needed.
    // p86: no host coin override hook. BustBartender uses the recovered
    // p07 U08 CalcVictoryCoinReward default (evaluate_victory_coin_reward,
    // level multiplier 2, overkill +5/excess). P03-C wires Cheer's recovered
    // overkill/alcohol-score evaluation into ctx, so the turn-4 BustBartender
    // reward comes from real round state (Fam 118/6 => excess 112 >= margin 10,
    // alcohol score 120) instead of a host-invented coin base.
    // Host policy for the unresolved T12/T13 predicate: suggest a Fam rule
    // change (T13 main path) on every third completed Cheer, fast path (T12)
    // otherwise. See default_session_policies() for the ResetFamRuleGauge note.
    deps.policies.suggest_rules_fast_path = [](const SessionContext& ctx) {
        return ctx.cheer_count % 3 != 0;
    };

    ScenarioDriver driver(rng_seed, std::move(deps));
    MainGameSession& session = driver.session();
    SessionContext& ctx = driver.ctx();
    if (story_retry_runner) {
        // fix12 agent-6: RetryFrom*OnRetry commands executed by the script
        // runner update the same recovered retry-save state the session's
        // GameOver Retry handler consumes.
        story_retry_runner->set_retry_state(ctx.retry_state);
    }
    auto accept_bottles = [&]() {
        driver.push(kConfirm); // PlayDrinkToBoard Accept -> Shuffle -> SelectTrickCard
        driver.step();
    };
    auto pick_trick = [&]() {
        driver.push_payload(kSkillItemSelected, 1);
        driver.step();
    };
    auto pick_player_glass = [&](int slot, int drink) {
        driver.push_payload(kGlassSelected, GlassSelection{slot, drink});
        driver.step();
    };
    auto pick_fam_glass = [&](int slot, int drink) {
        driver.push_payload(kGlassSelectedFam, GlassSelection{slot, drink});
        driver.step();
    };
    auto forward_turn_end = [&]() {
        driver.push(kTurnEnd); // Q3: external source of the Turn.End awaited by SelectedGlassBoth.
        driver.step();
    };

    // Map entry G06 (From=NewGame): CS_EVENT_000_00 -> StartGamePhase -> Start -> PlayDrinkToBoard.
    session.enter_from_map(driver.machine(), "From=NewGame?");
    driver.step();

    // ---- Turn 1-3: safe rounds, drinking the weak 10 (alcohol 1) on both sides. ----
    for (int turn = 0; turn < 3; ++turn) {
        accept_bottles();
        pick_trick();
        pick_player_glass(0, 10);
        pick_fam_glass(1, 10);
        forward_turn_end();
    }
    // Turn 1/2 SuggestChangeRules take the T12 fast path; after the third Cheer
    // the scenario policy selects the T13 main path (Fam rule suggestion +
    // activation) before returning to PlayDrinkToBoard.

    // ---- Turn 4: BustBartender (Fam busted, Player safe) -> ChoiseSkillItem. ----
    ctx.fam_intoxication = 100; // host setup: put Fam near bust to exercise T21/T26 deterministically
    ctx.player_intoxication = 0;
    accept_bottles();
    pick_trick();
    pick_player_glass(0, 10);
    pick_fam_glass(1, 40); // strong drink (alcohol 9) busts Fam; lands on ChoiseSkillItem
    driver.push_payload(kSkillItemHovered, 1);
    driver.step();
    driver.push_payload(kSkillItemSelected, 1);
    driver.step(); // T14 -> SuggestChangeRules (fast) -> PlayDrinkToBoard

    // ---- Turn 5: BustPlayer with LP remaining -> ChoiseSkillItem (T25). ----
    progress->set_lp(1);
    // Host-deterministic WB_CoinFlipResult.IsFront=true (T25); the RNG-driven
    // path and the T24 false outcome are covered by r15_bust_player tests.
    ctx.bust_coin_flip_fix_result = true;
    ctx.bust_coin_flip_result = true;
    ctx.player_intoxication = 100;
    ctx.player_alcohol_max = 14;
    ctx.fam_intoxication = 0;
    accept_bottles();
    pick_trick();
    pick_player_glass(0, 40); // strong drink busts Player
    pick_fam_glass(1, 10); // Cheer resolves -> BustPlayer, Start CoinFlip -> WB_CoinFlip
    // WB_CoinFlip OnPressed -> Result (IsFront=true + WB_CoinFlipResult + WaitDelay 2.0).
    driver.push(kCoinFlipPressed);
    driver.step();
    driver.step(120); // WaitDelay(2.0) -> OnFinish_37D1 -> Shuffle/Restart/Turn.End -> T25
    driver.push(kConfirm); // ChoiseSkillItem break path (K[129]) -> T14 -> fast T12
    driver.step();

    // ---- Turn 6: BustPlayer with LP exhausted -> GameOver (T23) -> Retry (G10). ----
    progress->set_lp(0);
    ctx.player_intoxication = 100;
    ctx.player_alcohol_max = 14;
    ctx.fam_intoxication = 0;
    accept_bottles();
    pick_trick();
    pick_player_glass(0, 40);
    pick_fam_glass(1, 10); // BustPlayer LP==0 -> GameOver growth/choice/save
    driver.push(kGameOverRetry); // WB_GameOver Retry -> reset/save/OpenLevel(LV_Sandbox_MainGame)
    driver.step();

    ScenarioResult result;
    result.name = "full_round";
    result.trace = ctx.trace;
    result.trace_text = MainGameSession::format_trace(result.trace);
    result.trace_hash = MainGameSession::hash_trace(result.trace);
    result.ticks = driver.ticks();
    for (const SessionTraceEntry& entry : result.trace) {
        if (entry.action != "enter" && entry.action != "map_enter") {
            continue;
        }
        if (std::find(result.visited_states.begin(), result.visited_states.end(), entry.state) ==
            result.visited_states.end()) {
            result.visited_states.push_back(entry.state);
        }
    }
    return result;
}

} // namespace dg::gameplay::session
