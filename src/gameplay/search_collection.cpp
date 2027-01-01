// Drunken Goddess Reflux PS4 port - recovered search-mode and collection rules
// (p06 U01-U21; originally scaffolded as task g03). See search_collection.h
// for the public contract.
#include "search_collection.h"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <limits>
#include <map>
#include <set>
#include <string>
#include <utility>

namespace dg::gameplay::search {

namespace {

// ---------------------------------------------------------------------------
// Rule ids (shared with evidence_table() and unresolved_mechanics())
// ---------------------------------------------------------------------------
constexpr std::string_view kRuleContinue = "g03.session.continue";
constexpr std::string_view kRuleStartLose = "g03.session.start_lose";
constexpr std::string_view kRuleStartWin = "g03.session.start_win";
constexpr std::string_view kRuleTargeting = "g03.targeting.select";
constexpr std::string_view kRuleInteractAvail = "g03.interact.availability";
constexpr std::string_view kRuleInteractDispatch = "g03.interact.dispatch";
constexpr std::string_view kRuleStool = "g03.flow.stool";
constexpr std::string_view kRuleFamRoomDoor = "g03.flow.fam_room_door";
constexpr std::string_view kRuleFamRoomExit = "g03.flow.fam_room_exit";
constexpr std::string_view kRuleFamRoomMemo = "g03.flow.fam_room_memo";
constexpr std::string_view kRuleFamRoomDocs = "g03.flow.fam_room_documents";
constexpr std::string_view kRuleDoorToilet = "g03.flow.door_to_toilet";
constexpr std::string_view kRuleTips = "g03.flow.tips";
constexpr std::string_view kRuleKeySpot = "g03.flow.key_item_spot";
constexpr std::string_view kRuleDoorToBar = "g03.flow.door_to_bar";
constexpr std::string_view kRuleRabbit = "g03.flow.rabbit";
constexpr std::string_view kRulePainting = "g03.flow.painting";
constexpr std::string_view kRuleKeyAcquire = "g03.flow.key_acquire";
constexpr std::string_view kRuleBarDrink = "g03.flow.bar_drink";
constexpr std::string_view kRuleBarTalk = "g03.flow.bar_talk";
constexpr std::string_view kRuleBarVoice = "g03.flow.bar_voice";
constexpr std::string_view kRuleFamTalkBgm = "g03.flow.fam_talk_bgm";
constexpr std::string_view kRuleFamTalkChoices = "g03.flow.fam_talk_choices";
constexpr std::string_view kRuleFamTalkChoice = "g03.flow.fam_talk_choice";
constexpr std::string_view kRuleMood = "g03.flow.challenge_mood";
constexpr std::string_view kRuleSoulAvail = "g03.soul.availability";
constexpr std::string_view kRuleSoulPool = "g03.soul.pool";
constexpr std::string_view kRuleSoulAcquire = "g03.soul.acquire";
constexpr std::string_view kRuleSoulReject = "g03.soul.reject";
constexpr std::string_view kRuleKeyGrant = "g03.key_item.grant";
constexpr std::string_view kRuleKeyLost = "g03.key_item.lost";
constexpr std::string_view kRuleKeyReturned = "g03.key_item.returned";
constexpr std::string_view kRuleLevel = "g03.level.advance";

#include "search_collection_data.inc"

bool contains_str(const std::vector<std::string_view>& values, std::string_view needle) {
  return std::find(values.begin(), values.end(), needle) != values.end();
}

template <typename T>
bool contains_value(const std::vector<T>& values, const T& needle) {
  return std::find(values.begin(), values.end(), needle) != values.end();
}

template <typename T>
void add_unique(std::vector<T>& values, const T& value) {
  if (!contains_value(values, value)) {
    values.push_back(value);
  }
}

bool is_lose_state(const SearchState& state) {
  return state.lose_search || state.last_result == SearchResult::Lose;
}

const char* active_result_name(const SearchState& state) {
  return is_lose_state(state) ? "Lose" : "Win";
}

int spot_index(const Catalog& catalog, std::string_view spot_short) {
  for (std::size_t i = 0; i < catalog.spots.size(); ++i) {
    if (catalog.spots[i].spot_short == spot_short) {
      return static_cast<int>(i);
    }
  }
  return -1;
}

int soul_index(const Catalog& catalog, std::string_view soul_id) {
  for (std::size_t i = 0; i < catalog.souls.size(); ++i) {
    if (catalog.souls[i].soul_id == soul_id) {
      return static_cast<int>(i);
    }
  }
  return -1;
}

int key_index(const Catalog& catalog, std::string_view key_item_id) {
  for (std::size_t i = 0; i < catalog.key_items.size(); ++i) {
    if (catalog.key_items[i].key_item_id == key_item_id) {
      return static_cast<int>(i);
    }
  }
  return -1;
}

int tip_index(const Catalog& catalog, std::string_view id) {
  for (std::size_t i = 0; i < catalog.tips.size(); ++i) {
    if (catalog.tips[i].id == id) {
      return static_cast<int>(i);
    }
  }
  return -1;
}

void add_event(std::vector<SearchEvent>& events, EventType type, std::string_view rule_id,
               int a = 0, int b = 0, int c = 0) {
  events.push_back(make_event(type, rule_id, a, b, c));
}

// Painting code used in events: 1 = FamRoomPainting / FEMMEART_01 /
// PaintingMemo01, 2 = ToiletPainting / FEMMEART_02 / PaintingMemo02,
// 3 = BarPainting / FEMMEART_03 / PaintingMemo03.
int painting_code(std::string_view spot) {
  if (spot == "FamRoomPainting") return 1;
  if (spot == "ToiletPainting") return 2;
  if (spot == "BarPainting") return 3;
  return 0;
}

std::string_view key_spot_texture(std::string_view key_item_id) {
  if (key_item_id == "KEY_SILVER") return "T_KEY_I_00_SilverKey";
  if (key_item_id == "KEY_GOLD") return "T_KEY_I_01_GoldKey";
  if (key_item_id == "KEY_GODDESS_FRAGMENT") return "T_KEY_I_02_GoddessKey";
  return "";
}

std::string_view key_spot_title_token(std::string_view key_item_id) {
  if (key_item_id == "KEY_SILVER") return "@text:DA_LocalizeTextData_Item:SYS_00KEY_01_00";
  if (key_item_id == "KEY_GOLD") return "@text:DA_LocalizeTextData_Item:SYS_00KEY_02_00";
  if (key_item_id == "KEY_GODDESS_FRAGMENT") return "@text:DA_LocalizeTextData_Item:SYS_00KEY_03_00";
  return "";
}

std::string_view key_spot_description_token(std::string_view key_item_id) {
  if (key_item_id == "KEY_SILVER") return "@text:DA_LocalizeTextData_Item:SYS_00KEY_01_01";
  if (key_item_id == "KEY_GOLD") return "@text:DA_LocalizeTextData_Item:SYS_00KEY_02_01";
  if (key_item_id == "KEY_GODDESS_FRAGMENT") return "@text:DA_LocalizeTextData_Item:SYS_00KEY_03_01";
  return "";
}

bool key_spot_matches_script(std::string_view script, std::string_view key_item_id) {
  if (key_item_id == "KEY_SILVER") return script == "CS_Search_KeyItem_Silver";
  if (key_item_id == "KEY_GOLD") return script == "CS_Search_KeyItem_Gold";
  if (key_item_id == "KEY_GODDESS_FRAGMENT") return script == "CS_Search_KeyItem_GoddessFragment";
  return false;
}

const char* const kBarTalkDialogues = "dialogue prefix only; 356 Dialogue commands / 200 BAR_TALK_* keys are localization-bound";

}  // namespace

// ---------------------------------------------------------------------------
// Enumerations / names
// ---------------------------------------------------------------------------

const char* confidence_name(Confidence value) {
  switch (value) {
    case Confidence::Confirmed: return "Confirmed";
    case Confidence::High: return "High";
    case Confidence::Medium: return "Medium";
    case Confidence::Low: return "Low";
    case Confidence::Blocked: return "Blocked";
  }
  return "Unknown";
}

const char* soul_category_name(SoulCategory value) {
  switch (value) {
    case SoulCategory::Unknown: return "Unknown";
    case SoulCategory::Common: return "Common";
    case SoulCategory::Special: return "Special";
    case SoulCategory::Unique: return "Unique";
  }
  return "Unknown";
}

const char* interact_actor_class_name(InteractActorClass value) {
  switch (value) {
    case InteractActorClass::Unknown: return "Unknown";
    case InteractActorClass::Reward: return "Reward";
    case InteractActorClass::Rabbit: return "Rabbit";
    case InteractActorClass::ApproachMessage: return "ApproachMessage";
  }
  return "Unknown";
}

const char* search_result_name(SearchResult value) {
  switch (value) {
    case SearchResult::None: return "None";
    case SearchResult::Win: return "Win";
    case SearchResult::Lose: return "Lose";
  }
  return "None";
}

const char* interact_deny_reason_name(InteractDenyReason value) {
  switch (value) {
    case InteractDenyReason::None: return "None";
    case InteractDenyReason::UnknownSpot: return "UnknownSpot";
    case InteractDenyReason::SearchInactive: return "SearchInactive";
    case InteractDenyReason::DataAssetDisabled: return "DataAssetDisabled";
    case InteractDenyReason::AppearOnMismatch: return "AppearOnMismatch";
    case InteractDenyReason::LoseNotAllowed: return "LoseNotAllowed";
    case InteractDenyReason::InsideFamRoomRequired: return "InsideFamRoomRequired";
    case InteractDenyReason::MissingRequiredKeyItem: return "MissingRequiredKeyItem";
  }
  return "Unknown";
}

const char* acquire_error_name(AcquireError value) {
  switch (value) {
    case AcquireError::None: return "None";
    case AcquireError::UnknownSoul: return "UnknownSoul";
    case AcquireError::AlreadyOwned: return "AlreadyOwned";
    case AcquireError::NotAvailable: return "NotAvailable";
    case AcquireError::InsufficientCoins: return "InsufficientCoins";
    case AcquireError::SpotNotAllowed: return "SpotNotAllowed";
  }
  return "Unknown";
}

const char* stool_branch_name(StoolBranch value) {
  switch (value) {
    case StoolBranch::FamInRoomBlocked: return "FamInRoomBlocked";
    case StoolBranch::Event060DemoGoldMissing: return "Event060DemoGoldMissing";
    case StoolBranch::Event040SilverLevel1: return "Event040SilverLevel1";
    case StoolBranch::Event070GoldLevel2: return "Event070GoldLevel2";
    case StoolBranch::Event120Level3BothKeys: return "Event120Level3BothKeys";
    case StoolBranch::FamTalkNormal: return "FamTalkNormal";
  }
  return "Unknown";
}

const char* fam_talk_choice_name(FamTalkChoice value) {
  switch (value) {
    case FamTalkChoice::None: return "None";
    case FamTalkChoice::ChallengeFemme: return "ChallengeFemme";
    case FamTalkChoice::ChallengeNextRound: return "ChallengeNextRound";
    case FamTalkChoice::ChallengeAdvance5: return "ChallengeAdvance5";
    case FamTalkChoice::ChallengeAdvance10: return "ChallengeAdvance10";
    case FamTalkChoice::ContinueExploring: return "ContinueExploring";
    case FamTalkChoice::OneDrinkOneChat: return "OneDrinkOneChat";
    case FamTalkChoice::ChangeMood: return "ChangeMood";
  }
  return "Unknown";
}

const char* flow_action_name(FlowAction value) {
  switch (value) {
    case FlowAction::None: return "None";
    case FlowAction::StartMainGame: return "StartMainGame";
    case FlowAction::ContinueExploring: return "ContinueExploring";
    case FlowAction::RunBarDrink: return "RunBarDrink";
    case FlowAction::ChangeMoodPrompt: return "ChangeMoodPrompt";
    case FlowAction::AdvanceRounds: return "AdvanceRounds";
  }
  return "Unknown";
}

const char* interaction_flow_name(InteractionFlow value) {
  switch (value) {
    case InteractionFlow::None: return "None";
    case InteractionFlow::Stool: return "Stool";
    case InteractionFlow::Painting: return "Painting";
    case InteractionFlow::Rabbit: return "Rabbit";
    case InteractionFlow::FamRoomDoor: return "FamRoomDoor";
    case InteractionFlow::FamRoomExit: return "FamRoomExit";
    case InteractionFlow::FamRoomMemo: return "FamRoomMemo";
    case InteractionFlow::FamRoomDocuments: return "FamRoomDocuments";
    case InteractionFlow::DoorToBar: return "DoorToBar";
    case InteractionFlow::DoorToToilet: return "DoorToToilet";
    case InteractionFlow::Tips: return "Tips";
    case InteractionFlow::KeySpot: return "KeySpot";
    case InteractionFlow::BlueprintOnly: return "BlueprintOnly";
  }
  return "Unknown";
}

const char* level_advance_deny_name(LevelAdvanceDeny value) {
  switch (value) {
    case LevelAdvanceDeny::None: return "None";
    case LevelAdvanceDeny::UnknownLevel: return "UnknownLevel";
    case LevelAdvanceDeny::MaxLevel: return "MaxLevel";
    case LevelAdvanceDeny::ConditionDisabled: return "ConditionDisabled";
    case LevelAdvanceDeny::MissingKeyItem: return "MissingKeyItem";
    case LevelAdvanceDeny::InsufficientLevelWins: return "InsufficientLevelWins";
    case LevelAdvanceDeny::ScriptApprovalRequired: return "ScriptApprovalRequired";
  }
  return "Unknown";
}

const char* event_type_name(EventType value) {
  switch (value) {
    case EventType::Unknown: return "Unknown";
    case EventType::SearchModeStarted: return "SearchModeStarted";
    case EventType::SearchModeResumed: return "SearchModeResumed";
    case EventType::SearchModeSuspended: return "SearchModeSuspended";
    case EventType::StartMainGameRequested: return "StartMainGameRequested";
    case EventType::TargetAcquired: return "TargetAcquired";
    case EventType::TargetCleared: return "TargetCleared";
    case EventType::InteractDenied: return "InteractDenied";
    case EventType::InteractResolved: return "InteractResolved";
    case EventType::InteractBlueprintUnhandled: return "InteractBlueprintUnhandled";
    case EventType::UiMessageShown: return "UiMessageShown";
    case EventType::TutorialShown: return "TutorialShown";
    case EventType::EventScriptTriggered: return "EventScriptTriggered";
    case EventType::EventScriptMissing: return "EventScriptMissing";
    case EventType::SoulIneligible: return "SoulIneligible";
    case EventType::SoulPoolBuilt: return "SoulPoolBuilt";
    case EventType::SoulOffered: return "SoulOffered";
    case EventType::SoulDrawn: return "SoulDrawn";
    case EventType::SoulAcquired: return "SoulAcquired";
    case EventType::SoulAcquireDenied: return "SoulAcquireDenied";
    case EventType::SoulRejected: return "SoulRejected";
    case EventType::KeyItemGranted: return "KeyItemGranted";
    case EventType::KeyItemLost: return "KeyItemLost";
    case EventType::KeyItemReturned: return "KeyItemReturned";
    case EventType::DrinkUnlocked: return "DrinkUnlocked";
    case EventType::SkillRanked: return "SkillRanked";
    case EventType::TipAcquired: return "TipAcquired";
    case EventType::PaintingSeen: return "PaintingSeen";
    case EventType::RabbitFound: return "RabbitFound";
    case EventType::RabbitRewardSkipped: return "RabbitRewardSkipped";
    case EventType::RabbitMemoShown: return "RabbitMemoShown";
    case EventType::CoinAdded: return "CoinAdded";
    case EventType::CoinSpent: return "CoinSpent";
    case EventType::AchievementUnlocked: return "AchievementUnlocked";
    case EventType::ItemGetShown: return "ItemGetShown";
    case EventType::TipsListShown: return "TipsListShown";
    case EventType::StoolBranchChosen: return "StoolBranchChosen";
    case EventType::FamTalkBgmSelected: return "FamTalkBgmSelected";
    case EventType::FamTalkChoiceMade: return "FamTalkChoiceMade";
    case EventType::ChallengeMoodChanged: return "ChallengeMoodChanged";
    case EventType::ChallengeRoundsAdvanced: return "ChallengeRoundsAdvanced";
    case EventType::BarDrinkConsumed: return "BarDrinkConsumed";
    case EventType::BarTalkCaseSelected: return "BarTalkCaseSelected";
    case EventType::FamRoomDoorLocked: return "FamRoomDoorLocked";
    case EventType::FamRoomDoorPrompted: return "FamRoomDoorPrompted";
    case EventType::FamRoomDoorChoice: return "FamRoomDoorChoice";
    case EventType::FamRoomExitResolved: return "FamRoomExitResolved";
    case EventType::FamRoomExitIgnored: return "FamRoomExitIgnored";
    case EventType::FamRoomDocumentsChoice: return "FamRoomDocumentsChoice";
    case EventType::DoorToBarResolved: return "DoorToBarResolved";
    case EventType::KeyAcquireFlowSelected: return "KeyAcquireFlowSelected";
    case EventType::PaintingFlowResolved: return "PaintingFlowResolved";
    case EventType::LevelAdvanced: return "LevelAdvanced";
    case EventType::LevelWinRecorded: return "LevelWinRecorded";
    case EventType::LevelAdvanceBlocked: return "LevelAdvanceBlocked";
  }
  return "Unknown";
}

// ---------------------------------------------------------------------------
// Evidence and unresolved mechanics
// ---------------------------------------------------------------------------

const std::vector<EvidenceRef>& evidence_table() {
  static const std::vector<EvidenceRef> table = {
      {kRuleContinue, "b10 search_mode.md", "§8.1 CS_Search_Continue command tree", Confidence::Confirmed,
       "CanResumeSearch branch resumes search and hides Fam sublevel; else StartMainGame."},
      {kRuleStartLose, "b10 search_mode.md", "§8.1 CS_Search_StartFromLose command tree", Confidence::Confirmed,
       "Fresh (not SearchResumed) branch swaps lights/fog, plays LS_PukePlayer, ShowLevelUp, FadeIn; Fog_Seach_Lose always."},
      {kRuleStartWin, "b10 search_mode.md", "§8.1 CS_Search_StartFromWin command tree", Confidence::Confirmed,
       "Only ResetDepthOfField(0.1)."},
      {kRuleTargeting, "b10 search_mode.md", "§4 DT_TargetPreset_Interact", Confidence::High,
       "Five serialized tasks; trace geometry and front/side booleans supplied by caller."},
      {kRuleInteractAvail, "b10 search_mode.md", "§3.2 interact point/actor tables + §8.2 flags", Confidence::High,
       "Serialized flags bIsEnabled/AppearOn/bCanInteractWhenLose/bInsideFamRoom/RequiredKeyItemID projected to availability."},
      {kRuleInteractDispatch, "b10 search_mode.md", "§8.2 exploration loop; §3.2 InteractPoint Script links", Confidence::High,
       "Dispatches spot script to recovered event-script flow; reward actors without a DA script use the shared BlueprintOnly path (U12/U18)."},
      {kRuleStool, "b10 search_mode.md", "§8.5 CS_Serach_ConfirmFinishSearch tree", Confidence::Confirmed,
       "FamInRoom block message and 5-branch switch; DemoBuild is always false so Gold case 0 is dead, Silver L1, Gold L2, L3 both keys, default (U14)."},
      {kRuleFamRoomDoor, "analysis/gameplay/event_scripts_decoded.json", "CS_Search_FamRoomDoor (U06/U17)", Confidence::Confirmed,
       "FamInRoom (negated) gates locked message vs prompt; ResultIndex default=1/2/3 cases; case 1 calls propertyless SetFamInRoom -> false (U06)."},
      {kRuleFamRoomExit, "analysis/gameplay/event_scripts_decoded.json", "CS_Search_FamRoomExit (U06/U17)", Confidence::Confirmed,
       "Choice 1 exits, calls propertyless SetPlayerInFamRoom -> false and runs EVENT_090_01 (propertyless SetFamInRoom -> false) when FamRoomMorningTalk(); no branch for choice 2."},
      {kRuleFamRoomMemo, "b10 search_mode.md", "§8.5 CS_Search_FamRoomMemo tree", Confidence::Confirmed,
       "ShowTutorial SYS_MEMO_130_TITLE/SYS_MEMO_130_TEXT."},
      {kRuleFamRoomDocs, "b10 search_mode.md", "§8.5 CS_Search_FamRoomDocuments tree", Confidence::Confirmed,
       "Choice Read/Cancel; default/first result index runs EVENT_END07_00."},
      {kRuleDoorToilet, "b10 search_mode.md", "§8.8 CS_Search_DoorToToilet tree", Confidence::Confirmed,
       "ShowBlackBelt SYS_BAR_TOILET_DOOR."},
      {kRuleTips, "b10 search_mode.md", "§8.8 CS_Search_Tips tree", Confidence::Confirmed,
       "Book_Open SE then ShowTipsList(WB_TipsList); 17 DA_Tips entries."},
      {kRuleKeySpot, "b10 search_mode.md", "§8.3 CS_Search_KeyItem_* trees", Confidence::Confirmed,
       "ShowItemGet title/text/image for Silver, Gold, Goddess Fragment."},
      {kRuleDoorToBar, "analysis/gameplay/event_scripts_decoded.json", "CS_Search_DoorToBar (U17)", Confidence::Confirmed,
       "EVENT_END05 when NOT DemoBuild AND TripDeath; camera Z 50 if LoseSearch else 10; RemainLife cases ==0, propertyless default ==1, >=2 (U17)."},
      {kRuleRabbit, "b10 search_mode.md", "§8.8 CS_Search_Rabbit tree", Confidence::High,
       "TROPHY_32, +50 coins unconditional; memo only when NOT ChallengeMode AND RabbitHasMemo() (0x144d92640 -> 0x144e1a340, host entry hook default false); no once-per-rabbit guard in script (C04, U05)."},
      {kRulePainting, "b10 search_mode.md", "§8.7 CS_Search_Painting_* trees", Confidence::Confirmed,
       "Comic lines, tip/seen/tutorial branches, per-painting BGM and Bar-only EVENT_END07_01."},
      {kRuleKeyAcquire, "b10 search_mode.md", "§8.3 CS_Search_GetKey_Gold/Silver trees", Confidence::Confirmed,
       "Gold DemoBuild branch selects CRIME vs PUNISHMENT; Silver always CRIME; texture and follow script."},
      {kRuleBarDrink, "analysis/gameplay/event_scripts_decoded.json", "CS_Search_BarDrink export 31 (U16)", Confidence::Confirmed,
       "AddGlass(10), SetGlassLabel(10, literal \"1\" from sole Base FText source_string), WaitSelectGlass, restores camera (90,-60,10)."},
      {kRuleBarTalk, "b10 search_mode.md", "§8.4 CS_Search_BarDrinkTalk 12-case switch", Confidence::Confirmed,
       "Cases keyed on ChallengeMode/FamTableLevel/TipAcquired/GameLevel/EverAcquiredKey; case 12 empty fallback."},
      {kRuleBarVoice, "b10 search_mode.md", "§8.4 CheersVoice/DrinkVoice trees", Confidence::Confirmed,
       "3 cases each; DrinkVoice wait 3.18 s for NOT ChallengeMode AND GameLevel==4 else 1.98 s."},
      {kRuleFamTalkBgm, "b10 search_mode.md", "§8.6 CS_Search_FamTalk_Normal BGM switch", Confidence::Confirmed,
       "5 cases: ChallengeBGMLevel 4 -> bgm180, 1..3 -> bgm150_2, ChallengeMode -> bgm120, GameLevel 4 -> bgm180, default bgm150_2."},
      {kRuleFamTalkChoices, "b10 search_mode.md", "§8.6 mode-choice switch", Confidence::Confirmed,
       "5 branches; One Drink, One Chat omitted when BarDrinkUsed(); help kind BarDrink only for that option."},
      {kRuleFamTalkChoice, "analysis/gameplay/search_rules_recovered.json", "U10 / CS_Search_FamTalk_Normal + 0x144e08170/0x144e13590", Confidence::Confirmed,
       "Choice mapping verified; skipped challenge rounds use ctor skip table (5,400)/(10,800), CanAdvanceChallenge gates and cost-checked AdvanceChallengeRounds mutation (U10)."},
      {kRuleMood, "b10 search_mode.md", "§8.6 Change the Mood label", Confidence::Confirmed,
       "SYS_05BTN_CHO_99_LEVEL1..5 -> SetChallengeBGMLevel(1..5)."},
      {kRuleSoulAvail, "analysis/gameplay/extracted/data/souls.json", "AppearOn/AppearCondition/fixed spots/RequiredCoin", Confidence::Confirmed,
       "AppearOn omitted selects the normal pass-2 pool (U03); eligibility 0x144e2f600 incl. RequiredSoulIDs and challenge shortcut recovered (U04)."},
      {kRuleSoulPool, "analysis/gameplay/search_rules_recovered.json", "U02 / DrawSearchAssignments 0x144e2c080 + BuildSearchAssignments 0x144e2a3f0", Confidence::Confirmed,
       "Native LCG, pass1 AppearOn matrix, forward Fisher-Yates, grouped/weighted pools and draw records recovered (U02); process CRT seed source remains C09/B03."},
      {kRuleSoulAcquire, "analysis/gameplay/search_rules_recovered.json", "U04 / AcquireSoul 0x144e293e0 + soul effect data", Confidence::Confirmed,
       "Native AcquireSoul recovered: coin clamp, acquired count, recent cap 5, pending-list gate 0x144e36370, key grants, skill rank-up (U04); battle-side effect aggregation caveat C05 (U11)."},
      {kRuleSoulReject, "b10 search_mode.md", "§8.3 BP_InteractObjectReward.OnReject", Confidence::Low,
       "Reject handled by Blueprint function with no exported script body."},
      {kRuleKeyGrant, "analysis/gameplay/extracted/data/key_items.json", "KeyItemID/UnlockDrinksOnFirstGrant/GrantOnFamDefeatedBy", Confidence::High,
       "First grant unlocks DA_Drink_0120 for Goddess Fragment; NotifyFamDefeatedBySkillItem 0x144e2f190 scans the TSet and OR-accumulates GrantKeyItem (U19); battle caller wiring external."},
      {kRuleKeyLost, "analysis/gameplay/search_rules_recovered.json", "U20 / TryAdvanceGameLevelOnRoundStart 0x144e35b20 + DA_GameLevel_03.KeyItemsLostOnLevelStart", Confidence::Confirmed,
       "Silver and Gold stripped on entry to L3 by TryAdvanceGameLevelOnRoundStart 0x144e35b20 (U20)."},
      {kRuleKeyReturned, "analysis/gameplay/search_rules_recovered.json", "U20 / GatherReturnKeys 0x144e2b060 + ReturnKeyItemOnCurrentWin 0x144e35a30", Confidence::Confirmed,
       "Silver and Gold returned when win count reaches 3; target = win_count + (ClearedRound < CurrentRound), queued in transient soul+0xe8 (U20)."},
      {kRuleLevel, "analysis/gameplay/search_rules_recovered.json", "U15/U20 / LevelAdvanceGate 0x144e2e820 + ApproveLevelAdvance 0x144e29b80", Confidence::Confirmed,
       "LevelAdvanceGate 0x144e2e820 approval/win-count gate, ApproveLevelAdvance 0x144e29b80 and TryAdvanceGameLevelOnRoundStart 0x144e35b20 key stripping recovered (U15/U20)."},
  };
  return table;
}

const EvidenceRef* find_evidence(std::string_view rule_id) {
  for (const auto& entry : evidence_table()) {
    if (entry.rule_id == rule_id) {
      return &entry;
    }
  }
  return nullptr;
}

const std::vector<UnresolvedMechanic>& unresolved_mechanics() {
  // Only genuine residual blockers remain here (10 of the original 21 slots).
  // Every resolved slot moved to resolved_mechanics() with its evidence trail.
  static const std::vector<UnresolvedMechanic> table = {
      {"U01", "Search resume from save and session entry state",
       "C12: Start wrapper 0x144e200f0 session-init order versus the rollback virtual [vt+0x2e8] is not covered by shipped vectors.",
       "native_can_resume_from_save implements 0x144e181a0; SearchState carries search_active/suspended_search/search_resumed and start/continue outcomes with RuleHooks::can_resume_search.",
       "Unicorn-trace Start 0x144e200f0 through session init and the [vt+0x2e8] rollback call with a mock vtable; compare against ResumeFromSave 0x144e1e040 ordering.",
       {kRuleContinue, kRuleStartLose, kRuleStartWin}},
      {"U02", "Soul draw RNG, pass 1, pass 2 and weighted selection",
       "C09: process-wide CRT rand() call order and whether packaged config enables the FixedSeed branch (srand(0) at 0x144468869 is proven for the fixed path).",
       "Native LCG, pass1 AppearOn matrix, forward Fisher-Yates, grouped/weighted pools and native_draw_search_assignments/native_build_search_assignments implement 0x144e2c080/0x144e2a3f0; callers pass observed crt_rand_value.",
       "Instrument UCRT rand call sites during a hosted draw from 0x144e2a3f0 and 0x144e2c080; confirm the packaged FixedSeed config source into r15d.",
       {kRuleSoulPool, kRuleSoulAvail}},
      {"U05", "Rabbit once-per-rabbit reward/memo gating and RabbitHasMemo source",
       "C04: runtime population of the sm+0x200 entry list and whether the reward flow consumes the rabbit interact point on repeat interaction.",
       "native_rabbit_has_memo implements 0x144e1a340; resolve_rabbit executes the script literal +50 with no once-per-rabbit guard; RuleHooks::rabbit_has_memo can bind the native lookup; memo shows only when not ChallengeMode.",
       "Trace 0x144e1a340 callers (0x144d926aa, 0x144d748df) and run CS_Search_Rabbit twice on the same rabbit in the original runtime to observe entry population and interact consumption.",
       {kRuleRabbit}},
      {"U07", "IMC input modifier parameters",
       "C01 caveat: runtime path populating LookSettings sensitivity TArrays +0xd8/+0xe8 is not covered; CDO arrays are empty so index lookup returns 1.0f with invert false, while configured fixtures are marked configured_test_only.",
       "apply_input_modifier/apply_input_modifiers and catalog modifier_defs implement the recovered CDO defaults and ModifyRawValue math (probe 174/174, 30 vectors; agent-52).",
       "Trace object construction of BCS_GameUserSettings and writes to +0xd8/+0xe8 in the original runtime; verify whether user settings save data loads those arrays.",
       {kRuleTargeting}},
      {"U08", "Targeting trace geometry, interact-side/occlusion filters and front yaw",
       "C10: ignore flag bits +0x170 & 4 are a high-confidence projection and the full collision-channel matrix and world actor transforms are not emulated.",
       "Targeting pipeline order Trace -> ActorClass -> InteractSide -> Occluded -> SortByDistance, trace geometry 0x144c78390 (radius 5, length 100, offset 0,0,80), ActorClass 0x144c7d870 and preset flags are implemented; callers supply per-candidate trace_hit/occluded/side_ok/front_ok.",
       "Emulate the 0x144c78390 trace task with flag bits and collision channel matrix for one actor, then compare candidate ordering against the original runtime.",
       {kRuleTargeting, kRuleInteractAvail}},
      {"U11", "SelfDestructTrick, EscapeSpecialSouls, CheckSkillItem and effect combination",
       "C05: battle/drink effect combination and consumption math for SelfDestructTrick (3 uses), EscapeSpecialSouls and CheckSkillItem is not covered; the p06 oracle has_escape_special_soul model and vectors also diverge from the exe all-entries AND loop with one key per entry.",
       "native_soul_endures_recall and native_has_escape_special_soul implement 0x144d92950/0x144d91a70; state/catalog wrappers expose soul_endures_recall and has_escape_special_soul; catalog carries SelfDestructUseCount=3, SelfDestructTrick=V2_0003, CheckSkillItem=V2_0001 and escape IDs Ice01..03.",
       "Disassemble battle/drink consumers of SelfDestructUseCount/EscapeSpecialSouls/CheckSkillItem with Unicorn vectors; correct the oracle escape-soul model and vectors to the exe loop.",
       {kRuleSoulAcquire, kRuleSoulAvail}},
      {"U12", "Search Blueprint K2 bytecode flow",
       "C14: raw K2 dump is temp-only and not committed; the summary/listing lives on agent-2/help-p06 and depth is expression listing rather than full Kismet VM emulation.",
       "Script-less reward actors dispatch BlueprintOnly with InteractBlueprintUnhandled; the p06 oracle carries bp_reward_interaction; 11 packages / 74 functions / 1228 expressions were listed.",
       "Re-run the agent-2 K2 extractor, commit a compact package/function/expression manifest, then wire selected reward functions into the host runtime.",
       {kRuleInteractAvail, kRuleInteractDispatch, kRuleSoulReject, kRuleRabbit, kRuleContinue}},
      {"U18", "No-DataAsset Reward actors and shared Blueprint reward flow",
       "C06: native reward effect bodies are only partly mapped (10 slot-to-address entries); deeper effect execution vectors and runtime reward wiring are pending.",
       "execute_interaction keeps script-less reward actors BlueprintOnly with InteractBlueprintUnhandled; catalog marks 9 Reward actors with no DA_InteractPoint script; oracle bp_reward_interaction models grant/reject/cleanup decisions.",
       "Map the remaining native reward effect slots (agent-35/50/54 slices), add effect execution vectors, and connect the effect runner into the runtime reward flow.",
       {kRuleInteractDispatch, kRuleInteractAvail}},
      {"U19", "GrantOnFamDefeatedBy key-item hook",
       "C08: reflection-name binding +0x34 to SkillItemID and +0x2c to KeyItemID is a high-confidence projection; the battle caller DA_SkillItemV2_0009 path into wrapper 0x144d24ba0 is not traced.",
       "native_notify_fam_defeated_by_skill_item implements 0x144e2f190 scan/skip/match/OR-accumulate; notify_fam_defeated_by_skill_item projects catalog GrantOnFamDefeatedBy=9 (KEY_GODDESS_FRAGMENT); grant_key_item implements current/ever grant and drink unlock.",
       "Verify reflected property definitions for SkillItemID/KeyItemID in cooked class schemas and trace DA_SkillItemV2_0009 through 0x144d24ba0 in the original battle flow.",
       {kRuleKeyGrant}},
      {"U21", "Bar talk dialogue lines and localization breadth",
       "C07: hidden CBS_Command_Weight weighted random distribution over 178 candidates is not executed; the oracle uses explicit candidate index.",
       "The module encodes the 12-case predicate switch, candidate counts [13,12,27,26,19,15,14,14,13,13,12,0] and 200 dialogue keys across 15 languages from DA_LocalizeTextData_BarTalk.json.",
       "Emulate CBS_Command_Weight selection with the recovered Random handler 0x14448f6a0 distribution, add vectors, and verify weighted picks against a runtime trace.",
       {kRuleBarTalk}},
  };
  return table;
}

const std::vector<ResolvedMechanic>& resolved_mechanics() {
  // Full U01-U21 ledger. The 11 "resolved" slots no longer appear in
  // unresolved_mechanics(); the 10 "resolved_with_residual" slots keep only
  // their open residual blocker there. Each line is prefixed with the type
  // name so the cleanroom audit regex for {"Uxx", ...} does not treat this
  // ledger as a second unresolved table.
  static const std::vector<ResolvedMechanic> table = {
      ResolvedMechanic{"U01", "Search resume from save and session entry state", "resolved_with_residual",
       "CanResumeSearch 0x144d909e0 -> CanResumeFromSave 0x144e181a0 (save present, version >= 7, byte+0x280 in-progress); SearchResumed 0x144d92880 reads byte[sm+0x1f0]; ResumeFromSave 0x144e1e040; native_can_resume_from_save and SearchState flow implement the predicate and save mapping.",
       "C12: Start wrapper 0x144e200f0 session-init order versus rollback virtual [vt+0x2e8] pending Unicorn trace.",
       {kRuleContinue, kRuleStartLose, kRuleStartWin}},
      ResolvedMechanic{"U02", "Soul draw RNG, pass 1, pass 2 and weighted selection", "resolved_with_residual",
       "DrawSearchAssignments 0x144e2c080, BuildSearchAssignments 0x144e2a3f0; FixedSeed branch at 0x144468869 proven 0 -> srand(0), global [0x14880857c]=0; NativeLcg32, pass1 AppearOn matrix, forward Fisher-Yates, grouped/weighted pools implemented by native_draw_search_assignments/native_build_search_assignments.",
       "C09: process-wide CRT rand() call order and packaged FixedSeed config enablement pending; callers pass observed crt_rand_value.",
       {kRuleSoulPool, kRuleSoulAvail}},
      ResolvedMechanic{"U03", "Omitted Soul AppearOn default and fixed-spot wiring", "resolved",
       "Omitted AppearOn serializes no restriction (obj+0x140 == 0) and enters the ordinary pass-2 pool; only Ice01..03 set AppearOn=Lose; guaranteed Gold01/Silver01 -> WallMirror, Ice01..03 fixed spots; enum table 0x144d10460 / global 0x148afdaf0.",
       "None; fixed-spot enum-to-slot table 0x144d10460/0x148afdaf0 is covered by placement tests (agent-39/agent-2).",
       {kRuleSoulAvail, kRuleSoulPool, kRuleInteractAvail}},
      ResolvedMechanic{"U04", "Eligibility 0x144e2f600 and AcquireSoul 0x144e293e0", "resolved",
       "C02/B01 closed by agent-46: SoulEligibility 0x144e2f600, AcquireSoul 0x144e293e0, special-drink counter 0x144dcdac0, challenge shortcut 0x144e0c540; native_soul_eligibility/native_acquire_soul and catalog wrappers implement 89 eligibility + 10 dedup vectors; agent-29 strict conformance 73/73.",
       "None; legacy host aliases final_level_flag/is_challenge_mode remain for existing callers.",
       {kRuleSoulAvail}},
      ResolvedMechanic{"U05", "Rabbit once-per-rabbit reward/memo gating and RabbitHasMemo source", "resolved_with_residual",
       "RabbitHasMemo 0x144d92640 -> 0x144d56780 -> 0x144e1a340 scans sm+0x200/+0x208 stride 0x20: non-null query key matches entry+0x14 (key 0 never matches), byte[entry+0x1c]==0, returns qword[entry+4]; RabbitMemoAcquired 0x144d92700 -> 0x144e0bdb0; MarkRabbitMemoAcquired 0x144d73100 -> 0x144e0d9c0; native_rabbit_has_memo implemented; CS_Search_Rabbit adds +50 unconditionally.",
       "C04: runtime population of sm+0x200 entries and repeat-interaction reward cleanup pending; trace 0x144e1a340 callers and CS_Search_Rabbit repeat run.",
       {kRuleRabbit}},
      ResolvedMechanic{"U06", "SetFamInRoom/SetPlayerInFamRoom argument semantics", "resolved",
       "Both commands read byte[cmd+0x98] (default false when propertyless); SetFamInRoom 0x144e12aa0 compares progress+0x25c and returns at 0x144e12aaa when unchanged (no write, no +0x41a dirty/+0xb0 broadcast); SetPlayerInFamRoom writes sm+0x210; native_propertyless_bool_default/native_set_fam_in_room/native_set_player_in_fam_room implement recovered semantics and door/exit flows use them.",
       "None for command semantics; door choice 1 physical entry flag versus script SetPlayerInFamRoom projection documented.",
       {kRuleFamRoomDoor, kRuleFamRoomExit, kRuleInteractAvail}},
      ResolvedMechanic{"U07", "IMC input modifier parameters", "resolved_with_residual",
       "Agent-52 abcb06db: IMC_Search exports carry no serialized modifier parameters; CDO defaults from ctors DeadZone 0x1444bfe90 (Lower=0.2f/Upper=1.0f/Type=1), Scalar 0x1444bffe0 (1,1,1), SwizzleAxis 0x1444c0130 (Order=0 YXZ), Negate 0x1444bff10 (bX/bY/bZ=true), LookSettings 0x144d0ea10 (Device=0 Mouse); probe 174/174, 30 vectors, apply_input_modifier/apply_input_modifiers implemented.",
       "C01 caveat: runtime path populating LookSettings sensitivity TArrays +0xd8/+0xe8 pending; CDO-empty lookup returns 1.0f.",
       {kRuleTargeting}},
      ResolvedMechanic{"U08", "Targeting trace geometry, interact-side/occlusion filters and front yaw", "resolved_with_residual",
       "DT_TargetPreset_Interact order Trace -> ActorClass -> InteractSide -> Occluded -> SortByDistance; trace 0x144c78390 (radius 5, length 100, offset 0,0,80); ActorClass 0x144c7d870; side/occlusion/sort tasks; serialized 5-task order and flags in catalog; RuleHooks::front_facing_ok covers front yaw.",
       "C10: ignore flag bits +0x170 & 4 projection and full collision-channel fallback matrix/world transforms pending; emulate trace task with flags.",
       {kRuleTargeting, kRuleInteractAvail}},
      ResolvedMechanic{"U09", "Search availability counter semantics", "resolved",
       "OnUpdateAlcohol 0x144e20da0 computes clamp((alcohol idiv denominator)+1, 1, max); ReduceSearchCount 0x144e1b8d0 decrements with no lower clamp and honors sm+0x159; ForceEndSearch 0x144e1a020 clears count and broadcasts +0x80/+0xa0; native_on_update_alcohol/native_reduce_search_count/native_clear_search_count implemented; catalog seeds MaxSearchAvailableCount=4, denominator=5.",
       "None; broadcast listeners OnSearchCountChanged/OnMaxSearchCountChanged/OnSearchExhausted are event hooks outside this module.",
       {kRuleSoulPool, kRuleSoulAvail}},
      ResolvedMechanic{"U10", "Challenge skip/advance rounds, coin costs, and gates", "resolved",
       "BCS_GameLevelDataAsset ctor 0x144de6870 hard-codes skip pairs (5,400),(10,800) at +0x40; GetSkipCost 0x144e0a690; CanAdvanceChallenge 0x144e08170 gates; AdvanceChallengeRounds 0x144e13590 -> coins broadcast +0x40 {old,new} only when changed, SetLevelWinCount 0x144e12a30 (clamp, early return, +0x274, +0x1a0=(current_round%10==0), +0x41a/+0xb0 latch), clear +0x1dc/+0x1e0, 0x144e0d290; natives extended and 26 vectors cover all gates/boundaries.",
       "None; 26 U10 vectors pass including boundary 93+5=98<=99 and zero-cost/multiple-round cases.",
       {kRuleFamTalkChoice, kRuleFamTalkChoices}},
      ResolvedMechanic{"U11", "SelfDestructTrick, EscapeSpecialSouls, CheckSkillItem and effect combination", "resolved_with_residual",
       "SoulEnduresRecall 0x144d92950 builds FName KEY_GODDESS_FRAGMENT (0x147939960) and calls HasKeyItem 0x144e2e7e0, a linear scan of the current key array +0xc8/+0xd0 (qword compare, false when empty); HasEscapeSpecialSoul 0x144d91a70 returns false when count+0x240==0, scans +0x238 stride 0x28, requires every entry to resolve (0x1414ae5b0), match class 0x144d063e0, carry qword[obj+0x34]!=0, and pass IsSoulAcquired 0x144e2ea20 (count>0, negatives 0); natives and state/catalog wrappers implemented; DA_MainGameRule SelfDestructUseCount=3, SelfDestructTrick=V2_0003, EscapeSpecialSouls=Ice01..03, CheckSkillItem=V2_0001.",
       "C05: battle/drink effect combination and consumption math pending; oracle has_escape_special_soul/vector shape diverges from exe all-entries AND loop (single key per entry).",
       {kRuleSoulAcquire, kRuleSoulAvail}},
      ResolvedMechanic{"U12", "Search Blueprint K2 bytecode flow", "resolved_with_residual",
       "Agent-2 K2 extraction covers 11 cooked packages / 74 functions / 1228 expressions (BP_InteractObjectReward ExecuteUbergraph, BP_Player_Search, GA_SearchMode_Player_*); script-less reward actors dispatch BlueprintOnly + InteractBlueprintUnhandled; oracle bp_reward_interaction models the reward decision.",
       "C14: raw K2 dump temp-only/not committed; summary/listing on agent-2/help-p06; re-extract before host BP K2 execution.",
       {kRuleInteractAvail, kRuleInteractDispatch, kRuleSoulReject, kRuleRabbit, kRuleContinue}},
      ResolvedMechanic{"U13", "Data_PlayerSearch values and search movement speed quantization", "resolved",
       "Data_PlayerSearch is a 502-byte BCS_SearchModeCharacterDataAsset with MoveSpeed=280.0f (0x438c0000) and CameraRotationSpeedRate=1.5f (0x3fc00000); native ctor 0x144dc2450 defaults 150/1.0; quantizer 0x144db7d20; speed form 0x144dc229d; native_quantize_search_speed/native_search_speed implemented; catalog emits 280/1.5 and preserves max_walk_speed=105, camera_relative_z=65.",
       "None; caller applies user percent (+0x1e4) when calling native_search_speed.",
       {kRuleTargeting}},
      ResolvedMechanic{"U14", "CS_EVENT_060_00 dead branch and T_SRS_G_NoGradient texture", "resolved",
       "DemoBuild 0x144480680 bytes 32 c0 c3 cc return false; stool case 0 targets CS_EVENT_060_00 which is absent from 126 scripts / 6547 exports and all packaged data; T_SRS_G_NoGradient is a 99-byte PNG sha256 11d671d5d086cae69529b514cf18059b3986ce21e9cc0e1b23d977989b2d424e; resolve_stool_flow/key_acquire_flow implement shipped behavior.",
       "None; re-check case 0 only if a pre-release demo build is obtained.",
       {kRuleStool}},
      ResolvedMechanic{"U15", "Level 3 bRequireScriptApproval gate", "resolved",
       "LevelAdvanceGate 0x144e2e820 requires approval byte soul+0x31a when level+0x91 is set and skips the win-count threshold; ApproveLevelAdvance wrapper 0x144d72660 -> 0x144e29b80 sets byte[soul+0x31a]=1; TryAdvanceGameLevelOnRoundStart 0x144e35b20 strips lost keys; approve_level_advance/check_level_advance/advance_level implemented.",
       "None for gate semantics; EVENT_120/EVENT_200 ApproveLevelAdvance call ordering trace optional.",
       {kRuleLevel}},
      ResolvedMechanic{"U16", "Base FText placeholders resolved", "resolved",
       "Exactly one Base-history FText across 126 decoded scripts / 6547 exports: CS_Search_BarDrink export 31 SetGlassLabel key c4ca4238a0b923820dcc509a6f75849b (MD5 of \"1\") with source_string \"1\"; preserved verbatim as BarDrinkResult::glass_label \"1\".",
       "None; preserve literal \"1\" verbatim.",
       {kRuleBarDrink, kRuleInteractAvail}},
      ResolvedMechanic{"U17", "ResultIndex condition and propertyless condition defaults", "resolved",
       "C03 resolved by agent-52: compare helper 0x14448d300 ops 0..5 (invalid false); condition ctors GameLevel 0x144d91930, RemainLife 0x144d92740, ChallengeBGMLevel 0x144d90a20, ResultIndex 0x14448f6f0 bytes c6 43 38 00 c7 43 3c 01 00 00 00 (Op=0, Value=1); 0x144479600 is the UClass registration thunk; native_compare_op/native_cond_default_compare and wrappers implemented.",
       "None; C03 closed.",
       {kRuleFamRoomDoor, kRuleFamRoomExit, kRuleFamRoomDocs, kRuleStool, kRuleBarTalk, kRuleDoorToBar}},
      ResolvedMechanic{"U18", "No-DataAsset Reward actors and shared Blueprint reward flow", "resolved_with_residual",
       "9 Reward map actors have no DA_InteractPoint script but share BP_InteractObjectReward flow: 0 effects -> no grant/reject; all ended && bIsSpendSearch -> grant/broadcast/ReduceSearchCount/cleanup; else rejected broadcast; execute_interaction keeps script-less reward actors BlueprintOnly with InteractBlueprintUnhandled; oracle bp_reward_interaction covers the decision.",
       "C06: native reward effect bodies only partly mapped (10 slot->address entries); agent-35/50/54 effect vectors and runtime wiring pending.",
       {kRuleInteractDispatch, kRuleInteractAvail}},
      ResolvedMechanic{"U19", "GrantOnFamDefeatedBy key-item hook", "resolved_with_residual",
       "NotifyFamDefeatedBySkillItem wrapper 0x144d24ba0 -> 0x144e2f190: null item or dword[item+0x34]==0 returns false; lazily refreshes TSet this+0x370 via 0x144e29da0 when byte[this+0x3c0]==0 or byte[this+0x3c1]!=DemoBuild; scans TSet (element stride 0x18), skips null object, qword[obj+0x80]==0 and unresolved weak object at obj+0x78 (0x144df29e0), matches dword[obj+0x34]==item+0x34 (0x144e2f37c), collects element[0] keys, calls GrantKeyItem 0x144e2e240 for every match with OR accumulate (no short-circuit); native_notify_fam_defeated_by_skill_item and catalog wrapper implemented; catalog GrantOnFamDefeatedBy=9 on KEY_GODDESS_FRAGMENT.",
       "C08: reflection-name binding +0x34 SkillItemID / +0x2c KeyItemID projection; battle caller DA_SkillItemV2_0009 -> wrapper 0x144d24ba0 wiring pending.",
       {kRuleKeyGrant}},
      ResolvedMechanic{"U20", "Level-start key loss and win-count key return timing", "resolved",
       "GatherReturnKeys 0x144e2b060 target = win_count + (ClearedRound < CurrentRound ? 1 : 0); ReturnKeyItemOnCurrentWin 0x144e35a30 grants and queues +0xe8; TryAdvanceGameLevelOnRoundStart 0x144e35b20 strips KeyItemsLostOnLevelStart; record_level_win implements the target formula, appends key_items_returned_this_win and broadcasts KeyItemReturned.",
       "None; persistence excludes transient returned keys from saved owned keys.",
       {kRuleKeyLost, kRuleKeyReturned, kRuleLevel}},
      ResolvedMechanic{"U21", "Bar talk dialogue lines and localization breadth", "resolved_with_residual",
       "BarDrinkTalk holds 178 Weight candidates / 356 Dialogue commands / 200 unique BAR_TALK_* keys across 15 languages (DA_LocalizeTextData_BarTalk.json 257369 bytes sha256 73c19b6b63e549d44ec86c9e7e4f4c8c97c6899fe0832f0c9d8399afb6c0e721, 0 empty cells); 12 cases with candidate counts [13,12,27,26,19,15,14,14,13,13,12,0]; Random handler 0x14448f6a0 (rand() & 0x7fff) * 3.05185e-5f; module encodes predicates/counts/prefix.",
       "C07: hidden CBS_Command_Weight weighted selection over 178 candidates pending; emulate Weight RNG and add vectors.",
       {kRuleBarTalk}},
  };
  return table;
}

const ResolvedMechanic* find_resolved(std::string_view id) {
  for (const auto& entry : resolved_mechanics()) {
    if (entry.id == id) {
      return &entry;
    }
  }
  return nullptr;
}

const UnresolvedMechanic* find_unresolved(std::string_view id) {
  for (const auto& entry : unresolved_mechanics()) {
    if (entry.id == id) {
      return &entry;
    }
  }
  return nullptr;
}

// ---------------------------------------------------------------------------
// Catalog
// ---------------------------------------------------------------------------

const GameLevelDef* Catalog::find_level(int level_index) const {
  for (const auto& level : levels) {
    if (level.level_index == level_index) return &level;
  }
  return nullptr;
}

const InteractPointDef* Catalog::find_interact_point(std::string_view spot_short_or_spot_id) const {
  for (const auto& point : interact_points) {
    if (point.spot_short == spot_short_or_spot_id || point.spot_id == spot_short_or_spot_id) {
      return &point;
    }
  }
  return nullptr;
}

const InteractSpotDef* Catalog::find_spot(std::string_view spot_short) const {
  for (const auto& spot : spots) {
    if (spot.spot_short == spot_short) return &spot;
  }
  return nullptr;
}

const KeyItemDef* Catalog::find_key_item(std::string_view key_item_id) const {
  for (const auto& item : key_items) {
    if (item.key_item_id == key_item_id) return &item;
  }
  return nullptr;
}

const KeyItemDef* Catalog::find_key_item_by_asset(std::string_view asset_name) const {
  for (const auto& item : key_items) {
    if (item.asset_name == asset_name) return &item;
  }
  return nullptr;
}

const TipDef* Catalog::find_tip(std::string_view id) const {
  for (const auto& tip : tips) {
    if (tip.id == id) return &tip;
  }
  return nullptr;
}

const SoulDef* Catalog::find_soul(std::string_view soul_id) const {
  for (const auto& soul : souls) {
    if (soul.soul_id == soul_id) return &soul;
  }
  return nullptr;
}

const SoulDef* Catalog::find_soul_by_asset(std::string_view asset_name) const {
  for (const auto& soul : souls) {
    if (soul.asset_name == asset_name) return &soul;
  }
  return nullptr;
}

const DrinkDef* Catalog::find_drink(int drink_id) const {
  for (const auto& drink : drinks) {
    if (drink.drink_id == drink_id) return &drink;
  }
  return nullptr;
}

const Catalog& default_catalog() {
  static const Catalog catalog = [] {
    Catalog value;
    populate_generated_catalog(value);
    return value;
  }();
  return catalog;
}

// ---------------------------------------------------------------------------
// State helpers
// ---------------------------------------------------------------------------

bool SearchState::has_tip(std::string_view id) const { return contains_str(acquired_tips, id); }

bool SearchState::owns_key_item(std::string_view key_item_id) const {
  return contains_str(owned_key_items, key_item_id);
}

bool SearchState::ever_had_key_item(std::string_view key_item_id) const {
  return contains_str(ever_acquired_key_items, key_item_id);
}

int SearchState::acquired_soul_count(std::string_view soul_id) const {
  for (const auto& entry : acquired_soul_counts) {
    if (entry.first == soul_id) return entry.second;
  }
  // Legacy host snapshots/tests may populate owned_souls directly.
  return contains_str(owned_souls, soul_id) ? 1 : 0;
}

void SearchState::set_acquired_soul_count(std::string_view soul_id, int count) {
  bool found = false;
  for (auto& entry : acquired_soul_counts) {
    if (entry.first == soul_id) {
      entry.second = count;
      found = true;
      break;
    }
  }
  if (!found) acquired_soul_counts.emplace_back(soul_id, count);
  if (count > 0) {
    add_unique(owned_souls, soul_id);
    add_unique(ever_acquired_souls, soul_id);
  } else {
    owned_souls.erase(std::remove(owned_souls.begin(), owned_souls.end(), soul_id),
                      owned_souls.end());
  }
}

bool SearchState::owns_soul(std::string_view soul_id) const {
  if (acquired_soul_count(soul_id) > 0) return true;
  return contains_str(owned_souls, soul_id);
}

bool SearchState::ever_had_soul(std::string_view soul_id) const {
  return contains_str(ever_acquired_souls, soul_id) || owns_soul(soul_id);
}

bool SearchState::owns_drink(int drink_id) const {
  return contains_value(unlocked_drinks, drink_id);
}

bool SearchState::has_ending(int ending_id) const {
  return contains_value(endings_achieved, ending_id);
}

int SearchState::skill_rank(int skill_id) const {
  for (const auto& entry : skill_ranks) {
    if (entry.first == skill_id) return entry.second;
  }
  return 0;
}

int SearchState::count_unlocked_special_drinks(const Catalog& catalog) const {
  // Mirrors 0x144dcdac0: unlocked drinks are the TArray built from owned
  // catalog Drinks; element filter + low-32-bit dedupe is shared with the
  // recovered native counter.
  std::vector<NativeDrinkElement> elements;
  for (const auto& drink : catalog.drinks) {
    if (!owns_drink(drink.drink_id)) continue;
    NativeDrinkElement element;
    element.present = true;
    element.drink_id = drink.drink_id;
    element.enabled = drink.enabled;
    element.is_special = drink.is_special;
    element.draw_only_by_transform = drink.draw_only_by_transform;
    elements.push_back(element);
  }
  return native_count_unique_special_drinks(elements);
}

SearchState make_initial_state(const Catalog& catalog) {
  SearchState state;
  state.search_active = false;
  state.suspended_search = false;
  state.search_resumed = false;
  state.last_result = SearchResult::None;
  state.is_won = true; // BP_Player_Search CDO "Is Won" default
  state.lose_search = false;
  state.trip_death = false;
  state.demo_build = false;
  state.fam_in_room = false;
  state.player_in_fam_room = false;
  state.fam_room_morning_talk = false;
  state.bar_drink_used = false;
  state.bar_drink_count = 0;
  state.challenge_mode = false;
  state.challenge_bgm_level = 1;
  state.challenge_can_advance5 = false;
  state.challenge_can_advance10 = false;
  state.challenge_rounds_advanced = 0;
  state.game_level = 1;
  state.current_round_index = 0;
  state.fam_table_level = 0;
  if (const auto* level = catalog.find_level(1); level && !level->rounds.empty()) {
    state.fam_table_level = level->rounds[0].fam_table_level;
  }
  state.level_win_count = 0;
  state.remain_life = 0;
  state.coins = 0;
  state.total_rabbit_coins = 0;
  state.search_available_count = 0;
  state.unlocked_drinks = catalog.main.initial_unlocked_drinks;
  return state;
}

// ---------------------------------------------------------------------------
// Events / trace hashing / RNG
// ---------------------------------------------------------------------------

SearchEvent make_event(EventType type, std::string_view rule_id, int a, int b, int c,
                       Confidence confidence) {
  SearchEvent event;
  event.type = type;
  event.rule_id = rule_id;
  event.a = a;
  event.b = b;
  event.c = c;
  if (const auto* ref = find_evidence(rule_id); ref != nullptr) {
    event.confidence = ref->confidence;
  } else {
    event.confidence = confidence;
  }
  return event;
}

std::string describe_event(const SearchEvent& event) {
  return std::string(event_type_name(event.type)) + ":" + std::string(event.rule_id) + "(" +
         std::to_string(event.a) + "," + std::to_string(event.b) + "," + std::to_string(event.c) + ")";
}

std::string describe_events(const std::vector<SearchEvent>& events) {
  std::string out;
  for (std::size_t i = 0; i < events.size(); ++i) {
    if (i != 0) out.push_back('\n');
    out += describe_event(events[i]);
  }
  return out;
}

std::uint64_t hash_event_log(const std::vector<SearchEvent>& events) {
  std::uint64_t hash = 14695981039346656037ull;
  auto feed = [&hash](std::uint8_t byte) {
    hash ^= static_cast<std::uint64_t>(byte);
    hash *= 1099511628211ull;
  };
  auto feed_u32 = [&feed](std::uint32_t value) {
    feed(static_cast<std::uint8_t>(value & 0xFFu));
    feed(static_cast<std::uint8_t>((value >> 8) & 0xFFu));
    feed(static_cast<std::uint8_t>((value >> 16) & 0xFFu));
    feed(static_cast<std::uint8_t>((value >> 24) & 0xFFu));
  };
  for (const auto& event : events) {
    const auto type = static_cast<std::uint16_t>(event.type);
    feed(static_cast<std::uint8_t>(type & 0xFFu));
    feed(static_cast<std::uint8_t>((type >> 8) & 0xFFu));
    for (char ch : event.rule_id) {
      feed(static_cast<std::uint8_t>(ch));
    }
    feed(0);
    feed_u32(static_cast<std::uint32_t>(event.a));
    feed_u32(static_cast<std::uint32_t>(event.b));
    feed_u32(static_cast<std::uint32_t>(event.c));
  }
  return hash;
}

// ---------------------------------------------------------------------------
// Native RNG (p06 U02 / DrawSearchAssignments 0x144e2c080)
// ---------------------------------------------------------------------------

std::uint32_t NativeLcg32::index(std::uint32_t bound) {
  if (bound == 0) return 0;
  state_ = state_ * 0x0BB38435u + 0x3619636Bu;
  const std::uint32_t bits = (state_ >> 9) | 0x3F800000u;
  float unit = 0.0f;
  std::memcpy(&unit, &bits, sizeof(unit));
  const float frac = unit - 1.0f;
  const float scaled = frac * static_cast<float>(bound);
  if (!(scaled > 0.0f)) return 0;
  return static_cast<std::uint32_t>(scaled); // trunc toward zero (cvttss2si)
}

DeterministicRng::DeterministicRng(std::uint64_t seed)
    : lcg_(static_cast<std::uint32_t>(seed)), split_state_(seed) {}

std::uint64_t DeterministicRng::next_u64() {
  // SplitMix64 - host-only test stream retained for legacy callers; no
  // recovered native rule uses it (assignment/draw use the native LCG).
  split_state_ += 0x9E3779B97F4A7C15ull;
  std::uint64_t z = split_state_;
  z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ull;
  z = (z ^ (z >> 27)) * 0x94D049BB133111EBull;
  return z ^ (z >> 31);
}

std::uint32_t DeterministicRng::uniform(std::uint32_t bound) { return lcg_.index(bound); }

// ---------------------------------------------------------------------------
// Native eligibility / acquire / draw / build / counter rules (p06)
// ---------------------------------------------------------------------------

bool NativeAcquireGate::suppresses_pending() const {
  // 0x144e36370: |f32 - 1.0| within epsilon, +4/+8/+0xc zero, +0x10 <= 0,
  // +0x30 zero. Epsilon exact constant not extracted; vectors separate 1.0f
  // from zero/nonzero +4, so 1e-6 is vector-compatible.
  return std::fabs(static_cast<double>(f0) - 1.0) <= 1e-6 && d4 == 0 && d8 == 0 && d12 == 0 &&
         d16 <= 0 && d48 == 0;
}

int native_required_coin(int required_coin_field, double multiplier) {
  double rate = multiplier;
  if (!std::isfinite(rate) || rate < 0.0) rate = 1.0;
  const int base = std::max(0, required_coin_field);
  const double product = static_cast<double>(base) * rate;
  const double floored = std::floor(product);
  if (!(floored > 0.0)) return 0;
  if (floored >= static_cast<double>(kNativeIntMax)) return kNativeIntMax;
  return static_cast<int>(floored);
}

NativeAcquireOutput native_acquire_soul(const NativeAcquireInput& input) {
  NativeAcquireOutput out;
  out.coins_after = input.coins_before;
  if (!input.soul_present) return out;
  if (!input.soul_enabled) return out;
  if (input.category != 1 && input.acquired_count_before > 0) return out;
  const int required = native_required_coin(input.required_coin_field, input.multiplier);
  if (input.coins_before < required) return out;

  out.ok = true;
  out.required_coin = required;
  out.coins_after = input.coins_before - required;
  out.map_count_after = input.acquired_count_before + 1;
  out.recent_ids_after = input.recent_before;
  out.recent_ids_after.push_back(input.soul_id);
  if (static_cast<int>(out.recent_ids_after.size()) > kNativeRecentSoulCap) {
    out.recent_ids_after.erase(
        out.recent_ids_after.begin(),
        out.recent_ids_after.end() - kNativeRecentSoulCap);
  }
  if (!input.gate.suppresses_pending()) out.spawn_ids_after.push_back(input.soul_id);
  out.broadcast_calls = 1;
  if (required > 0) {
    out.set_coin_called = true;
    out.set_coin_old = input.coins_before;
    out.set_coin_arg = out.coins_after;
    out.set_coin_new = out.coins_after;
  }
  return out;
}

int native_count_unique_special_drinks(const std::vector<NativeDrinkElement>& drinks) {
  // 0x144dcdac0: null elements and elements with bIsEnabled==0 (+0x30),
  // bIsSpecial==0 (+0x48) or bDrawOnlyByTransform!=0 (+0x49) are skipped.
  // The TSet insert reads a 32-bit key at +0x34 (DrinkID), so keys that only
  // differ in their upper 32 bits collide.
  std::set<std::uint32_t> unique_ids;
  for (const auto& drink : drinks) {
    if (!drink.present) continue;
    if (!drink.enabled) continue;
    if (!drink.is_special) continue;
    if (drink.draw_only_by_transform) continue;
    unique_ids.insert(static_cast<std::uint32_t>(drink.drink_id));
  }
  return static_cast<int>(unique_ids.size());
}

NativeEligibilityOutcome native_soul_eligibility(const NativeEligibilityObject* object,
                                                 const NativeEligibilityInput& input) {
  NativeEligibilityOutcome out;
  // 0x144e2f630 test rdx, rdx / 0x144e2f639 cmp byte [obj+0x30], 0.
  if (object == nullptr) {
    out.deny = "null_object";
    return out;
  }
  if (!object->enabled) {
    out.deny = "disabled";
    return out;
  }
  // 0x144e2f643: only exact byte [obj+0x3c] == 1 bypasses the owned-count
  // lookup; non-null count clamps negative to 0, then > 0 rejects.
  if (object->category != 1 && input.acquired_value > 0) {
    out.deny = "already_owned";
    return out;
  }
  // 0x144e2f667..0x144e2f68e + shared jne at 0x144e2f797: when progress is
  // non-null and IsChallengeMode(progress) is true, reject if
  // GrantKeyItems.Num() (soul+0x198) != 0; otherwise skip min level, allowed
  // stages, RequiredLevelWinCount, +0x124 and RequiredTipID and jump to
  // RequiredSoulIDs (r15b = 1).
  const bool challenge_mode =
      input.progress_present && (input.is_challenge_mode || input.final_level_flag);
  const int grant_key_items_num =
      object->grant_key_items_num != 0
          ? object->grant_key_items_num
          : (object->final_gate ? 1 : 0);
  bool challenge_shortcut = false;
  if (challenge_mode) {
    if (grant_key_items_num != 0) {
      out.deny = "challenge_grant_key_items";
      return out;
    }
    challenge_shortcut = true;
    out.challenge_shortcut = true;
  }
  if (!challenge_shortcut) {
    // Normal gates: MinGameLevel, AllowedGameLevels, RequiredLevelWinCount.
    if (input.level < object->min_level) {
      out.deny = "min_level";
      return out;
    }
    if (!object->stage_list.empty() &&
        !contains_value(object->stage_list, input.level)) {
      out.deny = "stage_list";
      return out;
    }
    if (input.phase < object->min_phase) {
      out.deny = "min_phase";
      return out;
    }
    // 0x144e2f6e4: if [obj+0x124] <= 0 skip the branch entirely; otherwise
    // require non-null progress, copy progress UnlockedDrinks (+0x2e0/+0x2e8)
    // and compare the 0x144dcdac0 unique count against the requirement.
    int required_special = object->required_unlocked_special_drink_count;
    if (required_special == 0 && object->challenge_gate) required_special = 1;
    if (required_special > 0) {
      if (!input.progress_present) {
        out.deny = "required_unlocked_special_drink_count";
        return out;
      }
      out.unique_special_drink_count =
          native_count_unique_special_drinks(input.unlocked_drinks);
      if (out.unique_special_drink_count < required_special) {
        out.deny = "required_unlocked_special_drink_count";
        return out;
      }
    }
  }
  // RequiredSoulIDs: missing map entry, 0 and negative counts all reject.
  for (const std::uint64_t required_id : object->required_soul_ids) {
    auto it = input.required_soul_counts.find(required_id);
    const int count = it == input.required_soul_counts.end() ? 0 : it->second;
    if (count <= 0) {
      out.deny = "required_soul";
      return out;
    }
  }
  // Flag gate only when not in the challenge shortcut: qword [obj+0x138]
  // (RequiredTipID) != 0 requires non-null progress and predicate true.
  if (!challenge_shortcut) {
    const bool needs_tip = object->required_tip_id != 0 || object->required_flag;
    if (needs_tip) {
      if (!input.progress_present || !input.flag_satisfied) {
        out.deny = "required_tip_id";
        return out;
      }
    }
  }
  out.eligible = true;
  return out;
}

NativeEligibilityOutcome native_soul_eligibility(const NativeEligibilityObject& object,
                                                 const NativeEligibilityInput& input) {
  return native_soul_eligibility(&object, input);
}

NativeDrawOutput native_draw_search_assignments(const NativeDrawInput& input) {
  NativeDrawOutput out;
  NativeLcg32 rng(input.seed_state);
  const std::uint8_t param3 = input.param3_byte;
  std::set<std::uint8_t> assigned_bytes;

  // Pass 1: AppearOn objects (runs for any param3; returns for param3 == 0).
  for (const auto& spot : input.spots) {
    if (spot.appear_on.empty()) continue;
    const int mode = spot.mode;
    const bool accepted = param3 == 0 ? (mode == 1 || mode == 2) : (mode == 0 || mode == 2);
    if (!accepted) continue;
    std::vector<std::uint8_t> distinct;
    for (const std::uint8_t raw : spot.appear_on) {
      if (raw != 0 && std::find(distinct.begin(), distinct.end(), raw) == distinct.end()) {
        distinct.push_back(raw);
      }
    }
    if (distinct.empty()) continue;
    std::uint8_t choice = distinct[0];
    if (distinct.size() > 1) {
      choice = distinct[rng.index(static_cast<std::uint32_t>(distinct.size()))];
    }
    out.records.push_back(NativeDrawRecord{choice, spot.id});
    assigned_bytes.insert(choice);
  }
  if (param3 == 0) {
    out.final_state = rng.state();
    return out;
  }

  // Pass 2: filter/dedupe level bytes, forward Fisher-Yates, category pools.
  std::vector<std::uint8_t> level_bytes;
  for (const std::uint8_t raw : input.level_data.bytes) {
    if (raw == 0) continue;
    if (assigned_bytes.count(raw) != 0) continue;
    if (std::find(level_bytes.begin(), level_bytes.end(), raw) != level_bytes.end()) continue;
    level_bytes.push_back(raw);
  }
  const std::size_t n = level_bytes.size();
  for (std::size_t i = 0; i + 1 < n; ++i) {
    const std::uint32_t offset =
        rng.index(static_cast<std::uint32_t>(n - i));
    const std::size_t j = i + static_cast<std::size_t>(offset);
    std::swap(level_bytes[i], level_bytes[j]);
  }
  const int limit = std::max(0, std::min(input.level_data.limit, static_cast<int>(n)));
  int cap = input.level_data.weight_cap;
  if (cap < 0) cap = 0;
  if (cap > 100) cap = 100;

  std::vector<std::size_t> pool_a;
  std::vector<std::size_t> pool_b;
  for (std::size_t index = 0; index < input.spots.size(); ++index) {
    const NativeDrawSpot& spot = input.spots[index];
    if (spot.appearon_flag != 0) continue;
    if (!spot.appear_on.empty()) continue;
    if (spot.weight <= 0) continue;
    if (spot.mode != 0 && spot.mode != 2) continue;

    NativeEligibilityObject object;
    object.enabled = spot.enabled;
    object.category = spot.category;
    object.min_level = spot.min_level;
    object.stage_list = spot.stage_list;
    object.min_phase = spot.min_phase;
    object.required_soul_ids = spot.required_soul_ids;
    object.required_flag = spot.required_flag;
    object.required_tip_id = spot.required_tip_id;
    object.final_gate = spot.final_gate;
    object.grant_key_items_num = spot.grant_key_items_num;
    object.challenge_gate = spot.challenge_gate;
    object.required_unlocked_special_drink_count =
        spot.required_unlocked_special_drink_count;
    NativeEligibilityInput elig_input;
    elig_input.level = input.level;
    elig_input.phase = input.phase;
    elig_input.final_level_flag = input.final_level_flag;
    elig_input.flag_satisfied = input.flag_satisfied;
    elig_input.acquired_value = spot.acquired_count;
    elig_input.required_soul_counts = input.acquired_soul_counts;
    elig_input.progress_present = input.progress_present;
    elig_input.is_challenge_mode = input.is_challenge_mode;
    elig_input.unlocked_drinks = input.unlocked_drinks;
    const NativeEligibilityOutcome eligibility = native_soul_eligibility(object, elig_input);
    if (!eligibility.eligible) continue;
    if (spot.category == 0) {
      pool_a.push_back(index);
    } else {
      pool_b.push_back(index);
    }
  }

  for (int slot = 0; slot < limit; ++slot) {
    if (pool_a.empty() && pool_b.empty()) break;
    const std::uint32_t roll = rng.index(100);
    const bool want_a = static_cast<int>(roll) < cap;
    const bool choose_a = pool_a.empty() ? false : (pool_b.empty() ? true : want_a);
    std::size_t chosen_index = 0;
    if (choose_a) {
      struct Group {
        std::vector<std::size_t> members; // indices into input.spots
        int weight = 0;
      };
      std::vector<Group> groups;
      std::map<std::uint64_t, std::size_t> group_index;
      for (const std::size_t spot_index : pool_a) {
        const std::uint64_t key = input.spots[spot_index].group_key;
        if (key == 0) {
          Group group;
          group.members.push_back(spot_index);
          groups.push_back(std::move(group));
        } else {
          auto it = group_index.find(key);
          if (it == group_index.end()) {
            const std::size_t new_index = groups.size();
            group_index.emplace(key, new_index);
            Group group;
            group.members.push_back(spot_index);
            groups.push_back(std::move(group));
          } else {
            groups[it->second].members.push_back(spot_index);
          }
        }
      }
      int total_weight = 0;
      for (auto& group : groups) {
        int max_weight = 0;
        for (const std::size_t spot_index : group.members) {
          max_weight = std::max(max_weight, input.spots[spot_index].weight);
        }
        group.weight = max_weight;
        total_weight += max_weight;
      }
      const std::uint32_t roll_group =
          total_weight > 0 ? rng.index(static_cast<std::uint32_t>(total_weight)) : 0;
      int accum = 0;
      std::size_t group_idx = groups.size() - 1;
      for (std::size_t idx = 0; idx < groups.size(); ++idx) {
        accum += groups[idx].weight;
        if (static_cast<int>(roll_group) < accum) {
          group_idx = idx;
          break;
        }
      }
      const auto& members = groups[group_idx].members;
      const std::uint32_t member_idx =
          rng.index(static_cast<std::uint32_t>(members.size()));
      chosen_index = members[member_idx % members.size()];
      pool_a.erase(std::find(pool_a.begin(), pool_a.end(), chosen_index));
    } else {
      int total_weight = 0;
      for (const std::size_t spot_index : pool_b) {
        total_weight += std::max(0, input.spots[spot_index].weight);
      }
      const std::uint32_t roll_pick =
          total_weight > 0 ? rng.index(static_cast<std::uint32_t>(total_weight)) : 0;
      int accum = 0;
      std::size_t chosen_pos = pool_b.size() - 1;
      for (std::size_t pos = 0; pos < pool_b.size(); ++pos) {
        accum += std::max(0, input.spots[pool_b[pos]].weight);
        if (static_cast<int>(roll_pick) < accum) {
          chosen_pos = pos;
          break;
        }
      }
      chosen_index = pool_b[chosen_pos];
      pool_b.erase(pool_b.begin() + static_cast<std::ptrdiff_t>(chosen_pos));
    }
    out.records.push_back(
        NativeDrawRecord{static_cast<std::uint32_t>(level_bytes[static_cast<std::size_t>(slot)]),
                         input.spots[chosen_index].id});
  }
  out.final_state = rng.state();
  return out;
}

NativeBuildOutput native_build_search_assignments(
    const NativeDrawInput& input, const std::map<std::uint64_t, std::uint64_t>& slot_values) {
  NativeBuildOutput out;
  // 0x144e2a418 calls CRT rand() once; eax seeds both dwords of the seed pair
  // and Draw consumes the evolving pair. When the caller supplies that rand
  // result, use it as the draw LCG seed state.
  NativeDrawInput draw_input = input;
  if (input.crt_rand_value_valid) {
    draw_input.seed_state = input.crt_rand_value;
  }
  const NativeDrawOutput draw = native_draw_search_assignments(draw_input);
  out.records = draw.records;
  out.final_state = draw.final_state;
  for (const auto& record : draw.records) {
    auto it = slot_values.find(record.id);
    if (it == slot_values.end()) continue;
    if (it->second == 0) continue;
    out.mapped_values.push_back(it->second);
  }
  // 0x144e2a418 calls CRT rand() once; eax is stored to both seed-pair dwords
  // at [rsp+0x90] and [rsp+0x94].
  out.seed_pair_equal = true;
  out.rand_calls = 1;
  if (input.crt_rand_value_valid) {
    out.seed_pair_from_crt_rand = true;
    out.seed_pair_dword0 = input.crt_rand_value;
    out.seed_pair_dword1 = input.crt_rand_value;
  }
  return out;
}

NativeSeedInitOutput native_seed_init(const NativeSeedInitInput& input) {
  NativeSeedInitOutput out;
  // 0x144468824: -Deterministic jumps to fixed branch; 0x144468826 compares
  // dead byte 0x1488140b9 (stored 0 at 0x14446874a) with dil=0 and never
  // branches; 0x144468845: -FixedSeed jumps to fixed branch.
  out.fixed_time_step_config = input.deterministic || input.use_fixed_time_step;
  out.fixed_branch = input.deterministic || input.fixed_seed;
  if (out.fixed_branch) {
    // 0x144468869: mov byte [0x1488140b8], 1; r15d must-zero over the
    // reachable 0x1444679b0 body (agent-28 probe 81/81) -> ebx=edi=0.
    out.fixed_flag_byte = 1;
    out.crt_srand_seed = 0;
    out.float_stream_seed = 0;
  } else {
    // 0x14446884b: mov byte [0x1488140b8], al (0); two QPC low dwords seed
    // CRT srand (ebx) and the float stream (edi).
    out.fixed_flag_byte = 0;
    out.crt_srand_seed = input.qpc1_low32;
    out.float_stream_seed = input.qpc2_low32;
  }
  return out;
}

NativeGuardedRunSeedOutcome native_guarded_run_seed(std::uint8_t fixed_flag_byte,
                                                    std::uint32_t prior_srand_seed,
                                                    std::uint32_t qpc_low32) {
  NativeGuardedRunSeedOutcome out;
  // 0x14132d516: cmp byte [0x1488140b8], 0; jne skips QPC + srand reseed.
  if (fixed_flag_byte != 0) {
    out.qpc_srand_called = false;
    out.crt_srand_seed = prior_srand_seed;
  } else {
    out.qpc_srand_called = true;
    out.crt_srand_seed = qpc_low32;
  }
  return out;
}

NativeFloatStream::NativeFloatStream(std::uint32_t seed) : state_(seed) {}

std::uint32_t NativeFloatStream::next_state() {
  // 0x1411a4074..0x1411a4088: state = state * 0x0BB38435 + 0x3619636B.
  state_ = state_ * 0x0BB38435u + 0x3619636Bu;
  return state_;
}

float native_float_stream_fraction(std::uint32_t state) {
  // 0x1411a408e..0x1411a40ab: (state & 0x7FFFFF) | 0x3F800000, then
  // v - truncf(v) -> [0, 1).
  const std::uint32_t bits = (state & 0x7FFFFFu) | 0x3F800000u;
  float value = 0.0f;
  std::memcpy(&value, &bits, sizeof(value));
  return value - std::trunc(value);
}

float NativeFloatStream::next_float() {
  return native_float_stream_fraction(next_state());
}

NativeCrtRand::NativeCrtRand(std::uint32_t seed) : state_(seed) {}

std::uint32_t NativeCrtRand::next() {
  // Windows UCRT rand(): state = state * 214013 + 2531011; (state >> 16) & 0x7FFF.
  state_ = state_ * 214013u + 2531011u;
  return (state_ >> 16) & 0x7FFFu;
}

NativeCounterOutcome native_on_update_alcohol(const NativeAlcoholRule& rule, int& max_search_count,
                                              int& current_search_count, bool flag_1f2,
                                              bool flag_213, bool drinker_ready) {
  NativeCounterOutcome out;
  out.old_max = max_search_count;
  out.old_current = current_search_count;
  out.new_max = max_search_count;
  out.new_current = current_search_count;
  if (flag_1f2 || flag_213 || !drinker_ready || rule.denominator == 0) {
    out.skipped = true;
    return out;
  }
  int value = rule.alcohol_current / rule.denominator; // signed idiv truncates toward zero
  value += 1;
  if (value < 1) value = 1;
  if (value > rule.max_search_count) value = rule.max_search_count;
  out.skipped = false;
  out.new_max = value;
  out.new_current = value;
  out.max_changed = value != max_search_count;
  out.current_changed = value != current_search_count;
  out.changed = out.max_changed || out.current_changed;
  max_search_count = value;
  current_search_count = value;
  return out;
}

NativeCounterOutcome native_reduce_search_count(int& current_search_count,
                                                bool& skip_next_cost_reduction) {
  NativeCounterOutcome out;
  out.old_max = current_search_count;
  out.new_max = current_search_count;
  out.old_current = current_search_count;
  out.new_current = current_search_count;
  if (skip_next_cost_reduction) {
    skip_next_cost_reduction = false;
    out.skipped = true;
    return out;
  }
  const int old = current_search_count;
  const int next = old - 1; // no lower clamp (0 -> -1)
  current_search_count = next;
  out.new_current = next;
  out.current_changed = next != old;
  out.changed = out.current_changed;
  return out;
}

NativeCounterOutcome native_clear_search_count(int& current_search_count) {
  NativeCounterOutcome out;
  out.old_max = current_search_count;
  out.new_max = current_search_count;
  out.old_current = current_search_count;
  out.new_current = current_search_count;
  if (current_search_count <= 0) {
    out.skipped = true;
    return out;
  }
  const int old = current_search_count;
  current_search_count = 0;
  out.new_current = 0;
  out.current_changed = true;
  out.exhausted_changed = true; // broadcasts +0x80 then +0xa0
  out.changed = true;
  (void)old;
  return out;
}

bool native_can_resume_from_save(bool save_present, int save_version, bool in_progress) {
  return save_present && save_version >= 7 && in_progress;
}

void approve_level_advance(SearchState& state, int level) {
  if (!contains_value(state.script_approved_levels, level)) {
    state.script_approved_levels.push_back(level);
  }
}

// ---------------------------------------------------------------------------
// Recovered native slices (U06/U10/U13/U16/U17)
// ---------------------------------------------------------------------------

int native_quantize_search_speed(double q, int min_value, int max_value, int interval) {
  // 0x144db7d20: clamp q to [min, min+steps*I]; x = 2*(c-min)/I + 0.5;
  // n = round_half_even(x); step = min(n >> 1, steps); result = min + step*I.
  const int I = std::max(1, interval);
  const int steps = std::max(1, (max_value - min_value) / I);
  const int upper = min_value + steps * I;
  const double clamped =
      std::min(std::max(q, static_cast<double>(min_value)), static_cast<double>(upper));
  const double x = 2.0 * (clamped - static_cast<double>(min_value)) / static_cast<double>(I) + 0.5;
  const long long n = static_cast<long long>(std::nearbyint(x));
  long long step = n >> 1;
  if (step > steps) step = steps;
  if (step < 0) step = 0;
  return min_value + static_cast<int>(step) * I;
}

NativeSearchSpeedOutcome native_search_speed(double base, int pct) {
  // 0x144dc229d: MaxWalkSpeed = 1.0f * base * (float32(pct) * 0.01f), all f32 ops.
  NativeSearchSpeedOutcome out;
  const float base_f = static_cast<float>(base);
  const float pct_f = static_cast<float>(pct);
  const float mult = static_cast<float>(pct_f * 0.01f);
  const float scaled = static_cast<float>(1.0f * base_f);
  out.value = static_cast<float>(scaled * mult);
  std::memcpy(&out.bits, &out.value, sizeof(out.bits));
  return out;
}

bool native_compare_op(int op, int a, int b) {
  // 0x14448d300 dispatch ops 0..5; invalid ops return false.
  switch (op) {
    case 0: return a == b;
    case 1: return a != b;
    case 2: return a < b;
    case 3: return a <= b;
    case 4: return a > b;
    case 5: return a >= b;
    default: return false;
  }
}

bool native_cond_default_compare(int current, int op, int value) {
  // Propertyless conditions use ctor defaults Op=0 (Equal), Value=1.
  return native_compare_op(op, current, value);
}

bool native_cond_game_level(int current_level, int op, int value) {
  // 0x144d91930 ctor writes Op=0, Value=1.
  return native_cond_default_compare(current_level, op, value);
}

bool native_cond_remain_life(int current, int op, int value) {
  // 0x144d92740 ctor writes Op=0, Value=1.
  return native_cond_default_compare(current, op, value);
}

bool native_cond_result_index(int current_index, int op, int value) {
  // 0x14448f730 Execute compares 1-based index via 0x14448d300. Defaults
  // Op=0/Value=1 are proven by ctor 0x14448f6f0 (c6 43 38 00 / c7 43 3c 01 00
  // 00 00); 0x144479600 is only the UClass registration thunk (C03 resolved).
  return native_cond_default_compare(current_index, op, value);
}

bool native_cond_challenge_bgm_level(int current, int op, int value) {
  // 0x144d90a20 ctor writes Op=0, Value=1.
  return native_cond_default_compare(current, op, value);
}

bool native_propertyless_bool_default() {
  // 0x144d73c80/0x144d74720 read byte[cmd+0x98]; propertyless instance uses ctor 0/false.
  return false;
}

NativeBoolWriteOutcome native_set_fam_in_room(bool prev, bool new_value) {
  // 0x144e12aa0: cmp byte[rcx+0x25c], dl; je ret at 0x144e12aaa. Unchanged
  // values skip the write, the +0x41a mark and the +0xb0 broadcast entirely.
  // On change the byte is written; only when byte[rcx+0x41a] == 0 does it set
  // +0x41a = 1 and broadcast 0x142302eb0(rcx+0xb0, &{1}). From an initially
  // clean (+0x41a == 0) state: changed -> mark_dirty/broadcast, unchanged -> none.
  NativeBoolWriteOutcome out;
  out.value = new_value;
  const bool changed = prev != new_value;
  out.mark_dirty = changed;
  out.broadcast = changed;
  return out;
}

NativePlayerInFamRoomOutcome native_set_player_in_fam_room(bool new_value) {
  // 0x144e200d0: writes byte[sm+0x210] directly.
  NativePlayerInFamRoomOutcome out;
  out.value = new_value;
  return out;
}

namespace {

bool find_skip_cost_impl(const NativeChallengeRecord& record, int rounds, int& cost) {
  if (!record.has_skip_options) {
    // 0x144de6870 ctor hard-codes (5,400),(10,800) at record+0x40.
    if (rounds == 5) {
      cost = 400;
      return true;
    }
    if (rounds == 10) {
      cost = 800;
      return true;
    }
    return false;
  }
  for (const auto& option : record.skip_options) {
    if (option.rounds == rounds) {
      cost = option.cost;
      return true;
    }
  }
  return false;
}

}  // namespace

int native_get_skip_cost(const NativeChallengeRecord& record, int rounds) {
  int cost = 0;
  return find_skip_cost_impl(record, rounds, cost) ? cost : -1;
}

int native_challenge_lookup_cost(const NativeChallengeData* data, int rounds) {
  if (data == nullptr || data->max_level <= 0) return -1;
  const int key = data->has_cur_level ? data->cur_level : data->max_level;
  const auto it = data->records.find(key);
  if (it == data->records.end()) return -1;
  int cost = 0;
  return find_skip_cost_impl(it->second, rounds, cost) ? cost : -1;
}

bool native_can_advance_challenge(const NativeChallengePlayer& player,
                                  const NativeChallengeData* data, int rounds) {
  // 0x144e08170 gates: max_level>1, level==max_level, record exists, skip cost
  // exists and >=0, record enabled, win+1>=1, N>0, coins>=cost, required_wins>0,
  // (win+1)+N <= required_wins.
  if (data == nullptr) return false;
  if (data->max_level <= 1) return false;
  if (player.level != data->max_level) return false;
  const auto it = data->records.find(data->max_level);
  if (it == data->records.end()) return false;
  int cost = 0;
  if (!find_skip_cost_impl(it->second, rounds, cost)) return false;
  if (cost < 0) return false;
  if (!it->second.enabled) return false;
  const int win = player.win_count;
  if (win + 1 < 1) return false;
  if (rounds <= 0) return false;
  if (player.coins < cost) return false;
  if (it->second.required_wins <= 0) return false;
  if ((win + 1) + rounds > it->second.required_wins) return false;
  return true;
}

NativeSetWinCountOutcome native_set_level_win_count(NativeChallengePlayer& player,
                                                    int new_win_count) {
  // 0x144e12a30: clamp negative to 0 (0x144e12a36-38); unchanged value hits
  // the early return at 0x144e12a41 (no write, no +0x1a0 update, no +0x41a
  // latch/broadcast). Otherwise write +0x274, byte+0x1a0 = (round % 10 == 0)
  // via the signed magic 0x66666667, then latch +0x41a and broadcast +0xb0.
  NativeSetWinCountOutcome out;
  out.win_count = player.win_count;
  out.current_round = player.current_round;
  out.level_win_record_1a0 = player.level_win_record_1a0;
  if (new_win_count < 0) new_win_count = 0;
  if (player.win_count == new_win_count) {
    return out;
  }
  const int quotient = player.current_round / 10;  // C++ truncates toward zero
  const bool record_flag = player.current_round == quotient * 10;
  player.win_count = new_win_count;
  player.level_win_record_1a0 = record_flag;
  out.changed = true;
  out.win_count = player.win_count;
  out.level_win_record_1a0 = record_flag;
  if (!player.dirty_41a) {
    player.dirty_41a = true;
    out.marked_dirty_41a = true;
  }
  return out;
}

NativeAdvanceRoundsOutcome native_advance_challenge_rounds(NativeChallengePlayer& player,
                                                            const NativeChallengeData* data,
                                                            int rounds, int cost_arg) {
  // 0x144e13590: inlines the challenge gates before mutating. Every failure
  // returns al=0 with no state change and an explicit reason:
  //   0x144e135ad call 0x144480680 (DemoBuild: xor al,al; ret -> dead gate)
  //   0x144e135ba data != null; 0x144e135ca data->max_level > 1
  //   0x144e135d9 player.level == max_level; record lookup 0x144e0aec0
  //   0x144e135fb record.enabled; 0x144e1360d GetSkipCost(N) == cost_arg
  //   0x144e1362b win+1 >= 1 (32-bit inc); 0x144e13633 N > 0
  //   0x144e13637 cost_arg >= 0; 0x144e1363c coins >= cost_arg
  //   0x144e13647 required_wins > 0
  //   0x144e1364f (int64)(win+1) + (int64)N <= (int64)required_wins
  // Mutation (0x144e13654-0x144e136a3): coins -= cost_arg; broadcast
  // player+0x40 {old,new} only when coins changed; SetLevelWinCount(win+N)
  // at 0x144e12a30; clear +0x1dc dword and +0x1e0 byte; call 0x144e0d290
  // (+0x41a latch / +0xb0 broadcast when still clear); return al=1.
  NativeAdvanceRoundsOutcome out;
  const bool dirty_before = player.dirty_41a;
  out.coins = player.coins;
  out.coins_before = player.coins;
  out.win_count = player.win_count;
  out.level = player.level;
  out.touched_41a = dirty_before ? 1 : 0;
  out.level_win_record_1a0 = player.level_win_record_1a0;
  if (data == nullptr) {
    out.reason = "no_data";
    return out;
  }
  if (data->max_level <= 1) {
    out.reason = "max_level_le_1";
    return out;
  }
  if (player.level != data->max_level) {
    out.reason = "not_max_level";
    return out;
  }
  const auto it = data->records.find(data->max_level);
  if (it == data->records.end()) {
    out.reason = "record_missing";
    return out;
  }
  const NativeChallengeRecord& record = it->second;
  if (!record.enabled) {
    out.reason = "disabled";
    return out;
  }
  if (native_get_skip_cost(record, rounds) != cost_arg) {
    out.reason = "cost_mismatch";
    return out;
  }
  const std::uint32_t win_plus_one_bits =
      static_cast<std::uint32_t>(player.win_count) + 1u;
  int win_plus_one = 0;
  std::memcpy(&win_plus_one, &win_plus_one_bits, sizeof(win_plus_one));
  if (win_plus_one < 1) {
    out.reason = "win_plus_one_nonpositive";
    return out;
  }
  if (rounds <= 0) {
    out.reason = "nonpositive_rounds";
    return out;
  }
  if (cost_arg < 0) {
    out.reason = "negative_cost";
    return out;
  }
  if (player.coins < cost_arg) {
    out.reason = "insufficient_coins";
    return out;
  }
  if (record.required_wins <= 0) {
    out.reason = "required_wins_nonpositive";
    return out;
  }
  const long long win_sum =
      static_cast<long long>(win_plus_one) + static_cast<long long>(rounds);
  if (win_sum > static_cast<long long>(record.required_wins)) {
    out.reason = "exceeds_required_wins";
    return out;
  }
  const int old_coins = player.coins;
  player.coins -= cost_arg;
  // 0x144e13663-0x144e1367a: broadcast +0x40 {old,new} only if changed.
  out.broadcast_40_coins = player.coins != old_coins;
  // 0x144e1367f: lea edx, [edi - 1] where edi = (win+1) + N -> win + N.
  const int new_win = static_cast<int>(
      static_cast<long long>(player.win_count) + static_cast<long long>(rounds));
  const NativeSetWinCountOutcome set_out =
      native_set_level_win_count(player, new_win);
  out.set_win_count_changed = set_out.changed;
  out.level_win_record_1a0 = player.level_win_record_1a0;
  // 0x144e1368d-0x144e13697: clear +0x1dc dword and +0x1e0 byte.
  out.cleared_1dc = 0;
  out.cleared_1e0 = 0;
  // 0x144e1369e call 0x144e0d290: checks +0x41a and broadcasts +0xb0 byte 1
  // only when the latch is still clear. SetLevelWinCount (0x144e12a30) already
  // performs the same latch+broadcast, so across both calls +0xb0 fires exactly
  // once iff +0x41a was clear before the advance (whether or not the win count
  // changed).
  out.broadcast_b0_41a = !dirty_before;
  if (!player.dirty_41a) player.dirty_41a = true;
  out.ok = true;
  out.reason = "";
  out.coins = player.coins;
  out.win_count = player.win_count;
  out.level = player.level;
  out.touched_41a = 1;
  return out;
}

NativeChallengeData make_native_challenge_data(const Catalog& catalog) {
  NativeChallengeData data;
  for (const auto& level : catalog.levels) {
    if (level.level_index > data.max_level) data.max_level = level.level_index;
    NativeChallengeRecord record;
    record.enabled = level.advance.enabled;
    record.required_wins = level.advance.required_level_win_count;
    record.has_skip_options = false; // ctor-injected default (5,400),(10,800)
    data.records[level.level_index] = record;
  }
  return data;
}

NativeChallengePlayer make_native_challenge_player(const SearchState& state) {
  NativeChallengePlayer player;
  player.level = state.game_level;
  player.win_count = state.level_win_count;
  player.coins = state.coins;
  player.current_round = state.current_round_index; // progress+0x26c
  return player;
}

// ---------------------------------------------------------------------------
// U05 / U11 / U19 native predicates
// ---------------------------------------------------------------------------

std::optional<std::uint64_t> native_rabbit_has_memo(
    const std::vector<NativeRabbitMemoEntry>& entries, int rabbit_key) {
  // 0x144e1a375 tests the query key; a zero key jumps to the next entry for
  // every element, so a null query never matches.
  if (rabbit_key == 0) return std::nullopt;
  for (const auto& entry : entries) {
    // 0x144e1a37a-0x144e1a386: resolved entry key (+0x14) equals query.
    if (entry.rabbit != rabbit_key) continue;
    // 0x144e1a388-0x144e1a38c: byte[entry+0x1c] must be 0.
    if (entry.flag_1c) continue;
    // 0x144e1a3b5: yield qword[entry+0x04] through the out slot.
    return entry.value_4;
  }
  return std::nullopt;
}

bool native_soul_endures_recall(const std::vector<std::string_view>& current_keys) {
  // 0x144d92950 -> 0x144e2e7e0 HasKeyItem linear scan of the current key
  // array (+0xc8/+0xd0) for FName KEY_GODDESS_FRAGMENT (0x147939960).
  for (const auto key : current_keys) {
    if (key == "KEY_GODDESS_FRAGMENT") return true;
  }
  return false;
}

bool native_has_escape_special_soul(
    const std::vector<NativeEscapeSpecialSoulEntry>& entries,
    const std::map<std::uint64_t, int>& acquired_counts) {
  // 0x144d91b34: count at +0x240 == 0 returns false.
  if (entries.empty()) return false;
  // Loop 1 (0x144d91b60-0x144d91bd3): every element must resolve, match the
  // class descriptor 0x144d063e0 and carry nonzero qword[obj+0x34].
  for (const auto& entry : entries) {
    if (!entry.resolved || !entry.class_ok) return false;
    if (entry.soul_key_34 == 0) return false;
  }
  // Loop 2 (0x144d91bf0-0x144d91c3e): every key must satisfy IsSoulAcquired
  // 0x144e2ea20: map find at +0x78; missing/negative count -> 0; true iff
  // count > 0. All entries AND.
  for (const auto& entry : entries) {
    const auto it = acquired_counts.find(entry.soul_key_34);
    const int count = it == acquired_counts.end() ? 0 : it->second;
    if (count <= 0) return false;
  }
  return true;
}

NativeFamDefeatGrantOutcome native_notify_fam_defeated_by_skill_item(
    int item_id, const std::vector<NativeFamDefeatGrantEntry>& entries,
    const std::function<bool(std::string_view)>& grant_fn) {
  NativeFamDefeatGrantOutcome out;
  // 0x144e2f1a9-0x144e2f1b6: null item or dword[item+0x34] == 0 -> false.
  if (item_id == 0) return out;
  // TSet iteration (0x144e2f350-0x144e2f3e4): skip null object, qword[obj+0x80]
  // == 0 and unresolved weak object; match dword[obj+0x34] to item_id.
  for (const auto& entry : entries) {
    if (entry.obj_null || !entry.soft_flag_80 || !entry.resolved) continue;
    if (entry.resolved_item_id != item_id) continue;
    out.matched.push_back(entry.key);
  }
  // 0x144e2f3fc-0x144e2f42c: call 0x144e2e240 for every matched key in
  // order and OR-accumulate without short-circuit.
  for (const auto key : out.matched) {
    out.calls.push_back(key);
    const bool granted = grant_fn ? grant_fn(key) : false;
    if (granted) out.result = true;
  }
  return out;
}

// ---------------------------------------------------------------------------
// Script references / UI message tokens
// ---------------------------------------------------------------------------

const char* script_ref_name(ScriptRef value) {
  switch (value) {
    case ScriptRef::Unknown: return "";
    case ScriptRef::CS_Search_Continue: return "CS_Search_Continue";
    case ScriptRef::CS_Search_StartFromLose: return "CS_Search_StartFromLose";
    case ScriptRef::CS_Search_StartFromWin: return "CS_Search_StartFromWin";
    case ScriptRef::CS_Search_InteractSoul: return "CS_Search_InteractSoul";
    case ScriptRef::CS_Search_AcquireSoul: return "CS_Search_AcquireSoul";
    case ScriptRef::CS_Search_Rabbit: return "CS_Search_Rabbit";
    case ScriptRef::CS_Serach_ConfirmFinishSearch: return "CS_Serach_ConfirmFinishSearch";
    case ScriptRef::CS_Search_Tips: return "CS_Search_Tips";
    case ScriptRef::CS_Search_FamRoomDoor: return "CS_Search_FamRoomDoor";
    case ScriptRef::CS_Search_FamRoomExit: return "CS_Search_FamRoomExit";
    case ScriptRef::CS_Search_FamRoomMemo: return "CS_Search_FamRoomMemo";
    case ScriptRef::CS_Search_FamRoomDocuments: return "CS_Search_FamRoomDocuments";
    case ScriptRef::CS_Search_DoorToBar: return "CS_Search_DoorToBar";
    case ScriptRef::CS_Search_DoorToToilet: return "CS_Search_DoorToToilet";
    case ScriptRef::CS_Search_BarDrink: return "CS_Search_BarDrink";
    case ScriptRef::CS_Search_BarDrinkTalk: return "CS_Search_BarDrinkTalk";
    case ScriptRef::CS_Search_BarDrink_CheersVoice: return "CS_Search_BarDrink_CheersVoice";
    case ScriptRef::CS_Search_BarDrink_DrinkVoice: return "CS_Search_BarDrink_DrinkVoice";
    case ScriptRef::CS_Search_FamTalk_Normal: return "CS_Search_FamTalk_Normal";
    case ScriptRef::CS_Search_Painting_Bar: return "CS_Search_Painting_Bar";
    case ScriptRef::CS_Search_Painting_FamRoom: return "CS_Search_Painting_FamRoom";
    case ScriptRef::CS_Search_Painting_Toilet: return "CS_Search_Painting_Toilet";
    case ScriptRef::CS_Search_GetKey_Gold: return "CS_Search_GetKey_Gold";
    case ScriptRef::CS_Search_GetKey_Silver: return "CS_Search_GetKey_Silver";
    case ScriptRef::CS_Search_KeyItem_Gold: return "CS_Search_KeyItem_Gold";
    case ScriptRef::CS_Search_KeyItem_Silver: return "CS_Search_KeyItem_Silver";
    case ScriptRef::CS_Search_KeyItem_GoddessFragment: return "CS_Search_KeyItem_GoddessFragment";
    case ScriptRef::CS_EVENT_030_00: return "CS_EVENT_030_00";
    case ScriptRef::CS_EVENT_040_00: return "CS_EVENT_040_00";
    case ScriptRef::CS_EVENT_050_00: return "CS_EVENT_050_00";
    case ScriptRef::CS_EVENT_060_00: return "CS_EVENT_060_00";
    case ScriptRef::CS_EVENT_060_01: return "CS_EVENT_060_01";
    case ScriptRef::CS_EVENT_070_00: return "CS_EVENT_070_00";
    case ScriptRef::CS_EVENT_090_00: return "CS_EVENT_090_00";
    case ScriptRef::CS_EVENT_090_01: return "CS_EVENT_090_01";
    case ScriptRef::CS_EVENT_120_00: return "CS_EVENT_120_00";
    case ScriptRef::CS_EVENT_200_00: return "CS_EVENT_200_00";
    case ScriptRef::CS_EVENT_END05_00: return "CS_EVENT_END05_00";
    case ScriptRef::CS_EVENT_END07_00: return "CS_EVENT_END07_00";
    case ScriptRef::CS_EVENT_END07_01: return "CS_EVENT_END07_01";
  }
  return "";
}

ScriptRef script_ref_from_name(std::string_view name) {
  static const ScriptRef all[] = {
      ScriptRef::CS_Search_Continue,          ScriptRef::CS_Search_StartFromLose,
      ScriptRef::CS_Search_StartFromWin,      ScriptRef::CS_Search_InteractSoul,
      ScriptRef::CS_Search_AcquireSoul,       ScriptRef::CS_Search_Rabbit,
      ScriptRef::CS_Serach_ConfirmFinishSearch, ScriptRef::CS_Search_Tips,
      ScriptRef::CS_Search_FamRoomDoor,       ScriptRef::CS_Search_FamRoomExit,
      ScriptRef::CS_Search_FamRoomMemo,       ScriptRef::CS_Search_FamRoomDocuments,
      ScriptRef::CS_Search_DoorToBar,         ScriptRef::CS_Search_DoorToToilet,
      ScriptRef::CS_Search_BarDrink,          ScriptRef::CS_Search_BarDrinkTalk,
      ScriptRef::CS_Search_BarDrink_CheersVoice, ScriptRef::CS_Search_BarDrink_DrinkVoice,
      ScriptRef::CS_Search_FamTalk_Normal,    ScriptRef::CS_Search_Painting_Bar,
      ScriptRef::CS_Search_Painting_FamRoom,  ScriptRef::CS_Search_Painting_Toilet,
      ScriptRef::CS_Search_GetKey_Gold,       ScriptRef::CS_Search_GetKey_Silver,
      ScriptRef::CS_Search_KeyItem_Gold,      ScriptRef::CS_Search_KeyItem_Silver,
      ScriptRef::CS_Search_KeyItem_GoddessFragment, ScriptRef::CS_EVENT_030_00,
      ScriptRef::CS_EVENT_040_00,             ScriptRef::CS_EVENT_050_00,
      ScriptRef::CS_EVENT_060_00,             ScriptRef::CS_EVENT_060_01,
      ScriptRef::CS_EVENT_070_00,             ScriptRef::CS_EVENT_090_00,
      ScriptRef::CS_EVENT_090_01,             ScriptRef::CS_EVENT_120_00,
      ScriptRef::CS_EVENT_200_00,             ScriptRef::CS_EVENT_END05_00,
      ScriptRef::CS_EVENT_END07_00,           ScriptRef::CS_EVENT_END07_01,
  };
  for (const auto ref : all) {
    if (name == script_ref_name(ref)) return ref;
  }
  return ScriptRef::Unknown;
}

const char* ui_message_name(UiMessage value) {
  switch (value) {
    case UiMessage::None: return "None";
    case UiMessage::ToiletDoorLocked: return "ToiletDoorLocked";
    case UiMessage::FamRoomDoorLocked: return "FamRoomDoorLocked";
    case UiMessage::FamRoomStoolBlocked: return "FamRoomStoolBlocked";
    case UiMessage::RabbitMemoDiscovery: return "RabbitMemoDiscovery";
  }
  return "None";
}

const char* ui_message_token(UiMessage value) {
  switch (value) {
    case UiMessage::None: return "";
    case UiMessage::ToiletDoorLocked: return "@text:DA_LocalizeTextData_UI:SYS_BAR_TOILET_DOOR";
    case UiMessage::FamRoomDoorLocked: return "@text:DA_LocalizeTextData_UI:SYS_BAR_FAMROOM_DOOR";
    case UiMessage::FamRoomStoolBlocked: return "@text:DA_LocalizeTextData_UI:SYS_BAR_FAMROOM_STOOL";
    case UiMessage::RabbitMemoDiscovery: return "@text:DA_LocalizeTextData_UI:SYS_BAR_DISCOVERYUSAGI";
  }
  return "";
}

// ---------------------------------------------------------------------------
// SearchControls evaluation and targeting
// ---------------------------------------------------------------------------

namespace {

// SSE MAXSS/MINSS semantics: a NaN in either operand (or an unordered compare)
// selects the source operand b; equality also selects b.
float x86_maxss(float a, float b) {
  if (std::isnan(a) || std::isnan(b)) return b;
  return (a > b) ? a : b;
}

float x86_minss(float a, float b) {
  if (std::isnan(a) || std::isnan(b)) return b;
  return (a < b) ? a : b;
}

// comiss ref,0; ja keep positive, jae zero, else xor sign mask.
float sign_finish(float value, float ref) {
  if (ref > 0.0f) return value;
  if (ref == 0.0f) return 0.0f;
  return -value;
}

// InputModifierDeadZone 0x1444cf350 helpers (exact float32 op order).
float dz_axial_component(float cf, float lower, float inv_range) {
  const float abs_cf = std::fabs(cf);
  const float m = abs_cf - lower;
  const float clamped = x86_maxss(m, 0.0f);
  float scale = clamped * inv_range;
  scale = x86_minss(scale, 1.0f);
  return sign_finish(scale, cf);
}

float dz_radial_scale(float len_f, float lower, float upper) {
  const float range = upper - lower;
  float d = len_f - lower;
  d = x86_maxss(d, 0.0f);
  float scale = d / range;
  scale = x86_minss(scale, 1.0f);
  return sign_finish(scale, len_f);
}

float dz_unscaled_scale(float len_f, float lower, float upper) {
  if (!(len_f >= lower)) return 0.0f;
  float scale = x86_minss(upper, len_f);
  return sign_finish(scale, len_f);
}

float dz_unscaled_scalar(float cf, float lower, float upper) {
  const float abs_cf = std::fabs(cf);
  if (!(abs_cf >= lower)) return 0.0f;
  float scale = x86_minss(upper, abs_cf);
  return sign_finish(scale, cf);
}

// Normalized direction for Radial/UnscaledRadial (double precision, matching
// the sqrtsd/divsd sequence at 0x1444cf5f6 / 0x1444cf6fa).
void normalized_dir(const double in[3], double out[3], int dims) {
  double norm2 = in[0] * in[0] + in[1] * in[1];
  if (dims == 3) norm2 += in[2] * in[2];
  if (norm2 == 1.0) {
    for (int i = 0; i < 3; ++i) out[i] = in[i];
    return;
  }
  if (norm2 >= 1e-8) {
    const double inv = 1.0 / std::sqrt(norm2);
    for (int i = 0; i < 3; ++i) out[i] = in[i] * inv;
    return;
  }
  for (int i = 0; i < 3; ++i) out[i] = 0.0;
}

InputModifierDef default_modifier_for_name(std::string_view name) {
  InputModifierDef modifier;
  if (name == "InputModifierScalar") {
    modifier.kind = InputModifierKind::Scalar;
  } else if (name == "InputModifierSwizzleAxis") {
    modifier.kind = InputModifierKind::SwizzleAxis;
  } else if (name == "InputModifierNegate") {
    modifier.kind = InputModifierKind::Negate;
  } else if (name == "BCS_InputModifier_LookSettings") {
    modifier.kind = InputModifierKind::LookSettings;
  } else {
    modifier.kind = InputModifierKind::DeadZone;
  }
  return modifier;
}

InputActionValue apply_dead_zone(const InputModifierDef& modifier, const InputActionValue& input) {
  if (input.tag == 0) return input;
  const float lower = modifier.dead_zone_lower;
  const float upper = modifier.dead_zone_upper;
  const double in[3] = {input.x, input.y, input.z};
  if (modifier.dead_zone_type == 0) {
    // Axial: each component independently remapped; z and y are computed even
    // for narrower tags. Reciprocal computed once (divss at 0x1444cf88c).
    const float inv_range = 1.0f / (upper - lower);
    InputActionValue out;
    out.x = static_cast<double>(
        dz_axial_component(static_cast<float>(input.x), lower, inv_range));
    out.y = static_cast<double>(
        dz_axial_component(static_cast<float>(input.y), lower, inv_range));
    out.z = static_cast<double>(
        dz_axial_component(static_cast<float>(input.z), lower, inv_range));
    out.tag = 3;
    return out;
  }
  if (modifier.dead_zone_type == 1 || modifier.dead_zone_type == 2) {
    const bool radial = modifier.dead_zone_type == 1;
    InputActionValue out;
    if (input.tag == 3) {
      double dir[3];
      normalized_dir(in, dir, 3);
      const float len_f = static_cast<float>(std::sqrt(
          input.x * input.x + input.y * input.y + input.z * input.z));
      const float scale = radial ? dz_radial_scale(len_f, lower, upper)
                                 : dz_unscaled_scale(len_f, lower, upper);
      const double scale_d = static_cast<double>(scale);
      out.x = dir[0] * scale_d;
      out.y = dir[1] * scale_d;
      out.z = dir[2] * scale_d;
      out.tag = 3;
      return out;
    }
    if (input.tag == 2) {
      double dir[3];
      normalized_dir(in, dir, 2);
      const float len_f = static_cast<float>(std::sqrt(input.x * input.x + input.y * input.y));
      const float scale = radial ? dz_radial_scale(len_f, lower, upper)
                                 : dz_unscaled_scale(len_f, lower, upper);
      out.x = dir[0] * static_cast<double>(scale);
      out.y = dir[1] * static_cast<double>(scale);
      out.z = 0.0;
      out.tag = 3;
      return out;
    }
    // Axis1D / other tags: scalar remap of X only, Y and Z preserved.
    const float cf = static_cast<float>(input.x);
    const float scale = radial ? [&]() {
      const float abs_cf = std::fabs(cf);
      const float range = upper - lower;
      float d = abs_cf - lower;
      d = x86_maxss(d, 0.0f);
      float s = d / range;
      s = x86_minss(s, 1.0f);
      return sign_finish(s, cf);
    }() : dz_unscaled_scalar(cf, lower, upper);
    out.x = static_cast<double>(scale);
    out.y = input.y;
    out.z = input.z;
    out.tag = 3;
    return out;
  }
  // Type > 2: passthrough values with tag=3.
  InputActionValue out = input;
  out.tag = 3;
  return out;
}

InputActionValue apply_scalar(const InputModifierDef& modifier, const InputActionValue& input) {
  if (input.tag == 0) return input;
  InputActionValue out;
  out.x = input.x * modifier.scalar_x;
  out.y = input.y * modifier.scalar_y;
  out.z = input.z * modifier.scalar_z;
  out.tag = 3;
  return out;
}

InputActionValue apply_swizzle(const InputModifierDef& modifier, const InputActionValue& input) {
  InputActionValue out;
  switch (modifier.swizzle_order) {
    case 0: out.x = input.y; out.y = input.x; out.z = input.z; break;  // YXZ
    case 1: out.x = input.z; out.y = input.y; out.z = input.x; break;  // ZYX
    case 2: out.x = input.x; out.y = input.z; out.z = input.y; break;  // XZY
    case 3: out.x = input.y; out.y = input.z; out.z = input.x; break;  // YZX
    case 4: out.x = input.z; out.y = input.x; out.z = input.y; break;  // ZXY
    default: out.x = input.x; out.y = input.y; out.z = input.z; break;
  }
  if (input.tag == 0 || input.tag == 1) {
    out.y = 0.0;
    out.z = 0.0;
  } else if (input.tag == 2) {
    out.z = 0.0;
  }
  out.tag = input.tag;
  return out;
}

InputActionValue apply_negate(const InputModifierDef& modifier, const InputActionValue& input) {
  InputActionValue out;
  out.x = input.x * (modifier.negate_x ? -1.0 : 1.0);
  out.y = input.y * (modifier.negate_y ? -1.0 : 1.0);
  out.z = input.z * (modifier.negate_z ? -1.0 : 1.0);
  out.tag = 3;
  return out;
}

InputActionValue apply_look_settings(const InputModifierDef& modifier,
                                     const InputActionValue& input,
                                     const LookSettingsState& settings) {
  if (!settings.available) return input;
  const bool gamepad = modifier.look_device == 1;
  const float sensitivity = look_sensitivity_value(settings, gamepad);
  const bool invert = gamepad ? settings.gamepad_invert : settings.mouse_invert;
  const float factor = invert ? -1.0f : 1.0f;
  InputActionValue out;
  out.x = input.x * static_cast<double>(sensitivity);
  out.y = input.y * static_cast<double>(factor * sensitivity);
  out.z = input.z;
  if (input.tag == 0 || input.tag == 1) {
    out.y = 0.0;
    out.z = 0.0;
  } else if (input.tag == 2) {
    out.z = 0.0;
  }
  out.tag = input.tag;
  return out;
}

}  // namespace

float look_sensitivity_value(const LookSettingsState& settings, bool gamepad) {
  const std::vector<float>& values = gamepad ? settings.gamepad_sensitivity_values
                                              : settings.mouse_sensitivity_values;
  int index = gamepad ? settings.gamepad_sensitivity_index
                      : settings.mouse_sensitivity_index;
  if (index > kLookSensitivityCount) index = kLookSensitivityCount;
  if (index < 1) index = 1;
  const int element = index - 1;
  if (element >= static_cast<int>(values.size())) return 1.0f;
  return values[static_cast<std::size_t>(element)];
}

InputActionValue apply_input_modifier(const InputModifierDef& modifier,
                                      const InputActionValue& input,
                                      const LookSettingsState& look_settings) {
  switch (modifier.kind) {
    case InputModifierKind::DeadZone: return apply_dead_zone(modifier, input);
    case InputModifierKind::Scalar: return apply_scalar(modifier, input);
    case InputModifierKind::SwizzleAxis: return apply_swizzle(modifier, input);
    case InputModifierKind::Negate: return apply_negate(modifier, input);
    case InputModifierKind::LookSettings: return apply_look_settings(modifier, input, look_settings);
  }
  return input;
}

InputActionValue apply_input_modifiers(const InputMappingDef& mapping, InputActionValue raw,
                                       const LookSettingsState& look_settings) {
  InputActionValue value = raw;
  if (!mapping.modifier_defs.empty()) {
    for (const auto& modifier : mapping.modifier_defs) {
      value = apply_input_modifier(modifier, value, look_settings);
    }
    return value;
  }
  // Hand-built mappings without recovered modifier_defs: apply CDO defaults.
  for (const auto name : mapping.modifiers) {
    value = apply_input_modifier(default_modifier_for_name(name), value, look_settings);
  }
  return value;
}

Vec2 apply_mapping_modifiers(const InputMappingDef& mapping, Vec2 raw) {
  InputActionValue input;
  input.x = raw.x;
  input.y = raw.y;
  input.z = 0.0;
  input.tag = 2;  // IA_Move / IA_Look ValueType Axis2D
  const InputActionValue out = apply_input_modifiers(mapping, input);
  return Vec2{out.x, out.y};
}

ControlsFrame evaluate_controls(const Catalog& catalog, const InputSnapshot& input,
                                const ControlContext& context, bool previous_interact_held) {
  ControlsFrame frame;
  if (!context.search_active || context.ui_modal_open) {
    return frame;
  }
  frame.controls_active = true;

  // Raw FInputActionValue for IA_Move / IA_Look mappings: UInputAction
  // ValueType is Axis2D (tag 2) for both actions (U07).
  auto axis2d = [](double x, double y) {
    InputActionValue value;
    value.x = x;
    value.y = y;
    value.z = 0.0;
    value.tag = 2;
    return value;
  };

  auto key_raw = [&input, &axis2d](std::string_view key) -> std::pair<bool, InputActionValue> {
    if (key == "W") return {true, axis2d(input.move_w ? 1.0 : 0.0, 0.0)};
    if (key == "S") return {true, axis2d(input.move_s ? 1.0 : 0.0, 0.0)};
    if (key == "A") return {true, axis2d(input.move_a ? 1.0 : 0.0, 0.0)};
    if (key == "D") return {true, axis2d(input.move_d ? 1.0 : 0.0, 0.0)};
    if (key == "Up") return {true, axis2d(input.move_up ? 1.0 : 0.0, 0.0)};
    if (key == "Down") return {true, axis2d(input.move_down ? 1.0 : 0.0, 0.0)};
    if (key == "Right") return {true, axis2d(input.move_right ? 1.0 : 0.0, 0.0)};
    if (key == "Left") return {true, axis2d(input.move_left ? 1.0 : 0.0, 0.0)};
    if (key == "Gamepad_Left2D") return {true, axis2d(input.left_stick_x, input.left_stick_y)};
    return {false, InputActionValue{}};
  };

  auto look_raw = [&input, &axis2d](std::string_view key) -> std::pair<bool, InputActionValue> {
    if (key == "Mouse2D") return {true, axis2d(input.mouse_x, input.mouse_y)};
    if (key == "Gamepad_Right2D") return {true, axis2d(input.right_stick_x, input.right_stick_y)};
    return {false, InputActionValue{}};
  };

  auto interact_active = [&input](std::string_view key) -> bool {
    if (key == "E") return input.interact_e;
    if (key == "SpaceBar") return input.interact_space;
    if (key == "Enter") return input.interact_enter;
    if (key == "Gamepad_FaceButton_Bottom") return input.interact_gamepad_south;
    return false;
  };

  for (const auto& mapping : catalog.input_mappings) {
    if (mapping.action == "IA_Move") {
      auto [known, raw] = key_raw(mapping.key);
      if (known) {
        const InputActionValue value = apply_input_modifiers(mapping, raw);
        frame.move_x += value.x;
        frame.move_y += value.y;
      }
    } else if (mapping.action == "IA_Look") {
      auto [known, raw] = look_raw(mapping.key);
      if (known) {
        const InputActionValue value = apply_input_modifiers(mapping, raw);
        frame.look_x += value.x;
        frame.look_y += value.y;
      }
    } else if (mapping.action == "IA_Interact") {
      if (interact_active(mapping.key)) {
        frame.interact_held = true;
      }
    }
  }
  frame.interact_pressed = frame.interact_held && !previous_interact_held;
  return frame;
}

TargetSelection select_target(const Catalog& catalog,
                              const std::vector<TargetCandidate>& candidates,
                              const RuleHooks& hooks) {
  TargetSelection selection;
  selection.considered = static_cast<int>(candidates.size());

  auto class_allowed = [&catalog](std::string_view actor_class) {
    for (const auto filter : catalog.targeting.actor_class_filters) {
      const auto slash = filter.rfind('/');
      const std::string_view base = slash == std::string_view::npos ? filter : filter.substr(slash + 1);
      if (actor_class == base) return true;
      if (actor_class.size() == base.size() + 2 && actor_class.substr(0, base.size()) == base &&
          actor_class.substr(base.size()) == "_C") {
        return true;
      }
    }
    return false;
  };

  struct Passing {
    double distance = 0.0;
    std::size_t order = 0;
    int index = -1;
    std::string_view spot;
  };
  std::vector<Passing> passing;
  for (std::size_t i = 0; i < candidates.size(); ++i) {
    const auto& candidate = candidates[i];
    bool ok = class_allowed(candidate.actor_class) && candidate.trace_hit && !candidate.occluded &&
              candidate.side_ok;
    if (ok) {
      const auto* spot = catalog.find_spot(candidate.spot);
      if (spot != nullptr && spot->only_from_front) {
        const bool reference = candidate.front_ok;
        ok = hooks.front_facing_ok ? hooks.front_facing_ok(candidate, *spot, reference) : reference;
      }
    }
    if (!ok) {
      ++selection.filtered_out;
      continue;
    }
    passing.push_back(Passing{candidate.distance, i, static_cast<int>(i), candidate.spot});
  }
  std::stable_sort(passing.begin(), passing.end(), [](const Passing& lhs, const Passing& rhs) {
    return lhs.distance < rhs.distance;
  });
  for (const auto& item : passing) {
    selection.filtered_spots.push_back(item.spot);
  }
  if (!passing.empty()) {
    selection.found = true;
    selection.spot = passing.front().spot;
    selection.candidate_index = passing.front().index;
  }
  return selection;
}

// ---------------------------------------------------------------------------
// Session flows
// ---------------------------------------------------------------------------

ContinueSearchResult continue_search(const Catalog& catalog, SearchState& state,
                                     const RuleHooks& hooks) {
  (void)catalog;
  ContinueSearchResult result;
  const bool reference = state.suspended_search || state.search_active;
  const bool can_resume = hooks.can_resume_search ? hooks.can_resume_search(state, reference) : reference;
  if (can_resume) {
    result.resumed = true;
    state.suspended_search = false;
    state.search_resumed = true;
    state.search_active = true;
    add_event(result.events, EventType::SearchModeResumed, kRuleContinue, state.fam_in_room ? 1 : 0);
  } else {
    result.start_main_game = true;
    state.search_active = false;
    state.suspended_search = false;
    state.search_resumed = false;
    add_event(result.events, EventType::StartMainGameRequested, kRuleContinue, 0);
  }
  return result;
}

StartSearchOutcome start_search_from_lose(const Catalog& catalog, SearchState& state) {
  (void)catalog;
  StartSearchOutcome outcome;
  outcome.ok = true;
  outcome.result = SearchResult::Lose;
  const bool resumed = state.search_resumed;
  outcome.resumed = resumed;
  outcome.fog_lose = true;
  if (!resumed) {
    outcome.light_swap = true;
    outcome.puke_sequence = true;
    outcome.level_up_banner = true;
    outcome.fade_in = true;
  }
  state.last_result = SearchResult::Lose;
  state.is_won = false;
  state.lose_search = true;
  state.search_active = true;
  add_event(outcome.events, EventType::SearchModeStarted, kRuleStartLose,
            static_cast<int>(SearchResult::Lose), resumed ? 1 : 0,
            (outcome.light_swap ? 1 : 0) | (outcome.fog_lose ? 2 : 0));
  return outcome;
}

StartSearchOutcome start_search_from_win(const Catalog& catalog, SearchState& state) {
  (void)catalog;
  StartSearchOutcome outcome;
  outcome.ok = true;
  outcome.result = SearchResult::Win;
  outcome.resumed = state.search_resumed;
  state.last_result = SearchResult::Win;
  state.is_won = true;
  state.lose_search = false;
  state.search_active = true;
  add_event(outcome.events, EventType::SearchModeStarted, kRuleStartWin,
            static_cast<int>(SearchResult::Win), outcome.resumed ? 1 : 0, 0);
  return outcome;
}

void suspend_search(SearchState& state) {
  state.suspended_search = true;
  state.search_active = false;
}

// ---------------------------------------------------------------------------
// Interact availability
// ---------------------------------------------------------------------------


InteractAvailability evaluate_spot_availability(const Catalog& catalog, const SearchState& state,
                                                std::string_view spot_short) {
  InteractAvailability out;
  // Most interactables are backed by a placed map actor (Catalog::spots), but
  // FamRoomMemo / FamRoomDocuments only exist as DataAssets in the export
  // (disabled until an event enables them). Fall back to the interact-point
  // table so enabled_spots_override can activate them by their short name.
  const InteractSpotDef* spot = catalog.find_spot(spot_short);
  InteractSpotDef interact_point_fallback;
  if (spot == nullptr) {
    const InteractPointDef* point = catalog.find_interact_point(spot_short);
    if (point == nullptr || point->spot_short != spot_short) {
      out.reason = InteractDenyReason::UnknownSpot;
      return out;
    }
    interact_point_fallback.spot_short = point->spot_short;
    interact_point_fallback.script = point->script;
    interact_point_fallback.asset_name = point->asset_name;
    interact_point_fallback.default_enabled = point->enabled;
    interact_point_fallback.appear_on = point->appear_on;
    spot = &interact_point_fallback;
  }
  out.script = spot->script;
  out.focusing_text = spot->focusing_text;
  out.action_text = (state.fam_in_room && !spot->action_text_while_fam_in_room.empty())
                        ? spot->action_text_while_fam_in_room
                        : spot->action_text;

  bool enabled = spot->default_enabled;
  if (contains_str(state.disabled_spots_override, spot_short)) {
    enabled = false;
  }
  if (contains_str(state.enabled_spots_override, spot_short)) {
    enabled = true;
  }
  out.da_enabled = enabled;

  const std::string_view active = active_result_name(state);
  out.appear_ok = spot->appear_on.empty() || spot->appear_on == active;

  const bool lose = is_lose_state(state);
  out.lose_ok = !lose || spot->can_interact_when_lose || spot->appear_on == "Lose";
  out.room_ok = !spot->inside_fam_room || state.player_in_fam_room;
  out.key_ok = spot->required_key_item.empty() || state.owns_key_item(spot->required_key_item);

  if (!state.search_active) {
    out.reason = InteractDenyReason::SearchInactive;
  } else if (!out.da_enabled) {
    out.reason = InteractDenyReason::DataAssetDisabled;
  } else if (!out.appear_ok) {
    out.reason = InteractDenyReason::AppearOnMismatch;
  } else if (!out.lose_ok) {
    out.reason = InteractDenyReason::LoseNotAllowed;
  } else if (!out.room_ok) {
    out.reason = InteractDenyReason::InsideFamRoomRequired;
  } else if (!out.key_ok) {
    out.reason = InteractDenyReason::MissingRequiredKeyItem;
  } else {
    out.reason = InteractDenyReason::None;
    out.available = true;
  }
  return out;
}

// ---------------------------------------------------------------------------
// Souls: availability, offers, pool, draw, acquire, reject, effects
// ---------------------------------------------------------------------------

namespace {

double effective_soul_cost_rate(const SearchState& state, const RuleHooks& hooks) {
  const double reference = 1.0;
  double rate = hooks.soul_cost_multiplier ? hooks.soul_cost_multiplier(state, reference)
                                           : reference;
  if (!std::isfinite(rate) || rate < 0.0) rate = 1.0;
  return rate;
}

int effective_required_coin(const SearchState& state, const SoulDef& soul,
                            const RuleHooks& hooks) {
  return native_required_coin(soul.has_required_coin ? soul.required_coin : 0,
                              effective_soul_cost_rate(state, hooks));
}

}  // namespace

SoulAvailability evaluate_soul_availability(const Catalog& catalog, const SearchState& state,
                                            const SoulDef& soul, const RuleHooks& hooks) {
  SoulAvailability out;
  const int acquired_count = state.acquired_soul_count(soul.soul_id);
  const bool unique = soul.category == SoulCategory::Unique;
  out.already_owned = state.owns_soul(soul.soul_id);
  // Native eligibility 0x144e2f600: disabled rejects; only category 1
  // (Unique) ignores the acquired count; other categories with count > 0 are
  // ineligible (negative counts clamp to 0 and pass).
  if (!soul.enabled) {
    out.reasons.push_back("disabled");
  }
  if (!unique && acquired_count > 0) {
    out.reasons.push_back("already_owned");
  }
  // AppearOn is consumed by Draw pass 1 and interact scripts, not by
  // 0x144e2f600. In challenge mode (IsChallengeMode(progress), host exposes
  // state.challenge_mode) the normal gates are skipped; a non-empty
  // AcquireEffect.GrantKeyItems rejects; RequiredSoulIDs still applies.
  const bool challenge_shortcut = state.challenge_mode;
  if (challenge_shortcut && !soul.acquire_effect.grant_key_items.empty()) {
    out.reasons.push_back("challenge_grant_key_items");
  }
  if (soul.appear_condition.present) {
    const auto& cond = soul.appear_condition;
    if (!challenge_shortcut) {
      if (cond.min_game_level > 0 && state.game_level < cond.min_game_level) {
        out.reasons.push_back("min_game_level");
      }
      if (!cond.allowed_game_levels.empty() &&
          !contains_value(cond.allowed_game_levels, state.game_level)) {
        out.reasons.push_back("allowed_game_levels");
      }
      // Recovered +0x120 is RequiredLevelWinCount compared to the phase arg
      // (progress+0x274 CurrentLevelWinCount; host state.level_win_count).
      if (cond.required_level_win_count > 0 &&
          state.level_win_count < cond.required_level_win_count) {
        out.reasons.push_back("required_level_win_count");
      }
      if (cond.min_phase > 0 && state.level_win_count < cond.min_phase) {
        out.reasons.push_back("min_phase");
      }
      if (cond.required_unlocked_special_drink_count > 0 &&
          state.count_unlocked_special_drinks(catalog) <
              cond.required_unlocked_special_drink_count) {
        out.reasons.push_back("required_unlocked_special_drink_count");
      }
      if (!cond.required_tip_id.empty() && !state.has_tip(cond.required_tip_id)) {
        out.reasons.push_back("required_tip_id");
      }
      if (cond.required_flag && !state.final_flag_satisfied) {
        out.reasons.push_back("required_flag");
      }
      if (state.final_level_flag && cond.final_level_gate) {
        out.reasons.push_back("final_level_gate");
      }
    }
    for (const auto required : cond.required_soul_ids) {
      const bool owned = state.acquired_soul_count(required) >= 1;
      const bool ever = state.ever_had_soul(required);
      const bool reference = owned;
      const bool satisfied = hooks.required_soul_satisfied
                                 ? hooks.required_soul_satisfied(required, owned, ever, reference)
                                 : reference;
      if (!satisfied) {
        out.reasons.push_back("required_soul");
      }
    }
  }
  const bool reference = out.reasons.empty();
  bool eligible = reference;
  if (hooks.soul_eligible) {
    eligible = hooks.soul_eligible(soul, state, reference);
    if (!eligible && reference) {
      out.reasons.push_back("custom");
    }
  }
  out.eligible = eligible;
  out.affordable = state.coins >= effective_required_coin(state, soul, hooks);
  if (!out.affordable) {
    out.reasons.push_back("insufficient_coins");
  }
  out.available = out.eligible && out.affordable;
  return out;
}

SoulSpotOffers souls_available_at_spot(const Catalog& catalog, const SearchState& state,
                                       std::string_view spot_short, const RuleHooks& hooks) {
  SoulSpotOffers out;
  out.spot = spot_short;
  if (catalog.find_spot(spot_short) == nullptr) {
    out.ok = false;
    out.error = "unknown spot";
    return out;
  }
  out.ok = true;
  std::vector<int> offered_indices;
  for (std::size_t i = 0; i < catalog.souls.size(); ++i) {
    const SoulDef& soul = catalog.souls[i];
    if (!contains_str(soul.fixed_spots, spot_short)) continue;
    const SoulAvailability availability = evaluate_soul_availability(catalog, state, soul, hooks);
    if (availability.available) {
      out.soul_ids.push_back(soul.soul_id);
      offered_indices.push_back(static_cast<int>(i));
    }
  }
  add_event(out.events, EventType::SoulPoolBuilt, kRuleSoulAvail,
            static_cast<int>(out.soul_ids.size()), 0, 1);
  for (std::size_t i = 0; i < out.soul_ids.size(); ++i) {
    add_event(out.events, EventType::SoulOffered, kRuleSoulAvail, offered_indices[i],
              static_cast<int>(i), 0);
  }
  return out;
}

SoulPoolResult build_soul_draw_pool(const Catalog& catalog, const SearchState& state,
                                    const RuleHooks& hooks) {
  SoulPoolResult out;
  for (const SoulDef& soul : catalog.souls) {
    if (soul.draw_weight <= 0) continue;
    const SoulAvailability availability = evaluate_soul_availability(catalog, state, soul, hooks);
    if (!availability.available) continue;
    const double reference = static_cast<double>(soul.draw_weight);
    const double weight =
        hooks.soul_draw_weight ? hooks.soul_draw_weight(soul, state, reference) : reference;
    if (weight <= 0.0) continue;
    out.entries.push_back(SoulPoolEntry{soul.soul_id, weight});
  }
  add_event(out.events, EventType::SoulPoolBuilt, kRuleSoulPool,
            static_cast<int>(out.entries.size()));
  return out;
}

SoulDrawResult draw_souls(const Catalog& catalog, const SearchState& state, int count,
                          RandomSource& rng, const RuleHooks& hooks) {
  SoulDrawResult out;
  const SoulPoolResult pool = build_soul_draw_pool(catalog, state, hooks);
  out.events = pool.events;

  const int wanted = std::max(0, count);
  std::vector<std::string_view> reference;
  std::vector<SoulPoolEntry> remaining = pool.entries;
  while (static_cast<int>(reference.size()) < wanted && !remaining.empty()) {
    double total = 0.0;
    for (const auto& entry : remaining) total += entry.weight;
    if (total <= 0.0) break;
    const double roll =
        (static_cast<double>(rng.uniform(1000000u)) / 1000000.0) * total;
    std::size_t chosen = remaining.size() - 1;
    double accum = 0.0;
    for (std::size_t i = 0; i < remaining.size(); ++i) {
      accum += remaining[i].weight;
      if (roll < accum) {
        chosen = i;
        break;
      }
    }
    reference.push_back(remaining[chosen].soul_id);
    remaining.erase(remaining.begin() + static_cast<std::ptrdiff_t>(chosen));
  }

  out.picked = hooks.sample_souls ? hooks.sample_souls(pool.entries, wanted, rng, reference)
                                  : reference;
  for (std::size_t i = 0; i < out.picked.size(); ++i) {
    add_event(out.events, EventType::SoulDrawn, kRuleSoulPool,
              soul_index(catalog, out.picked[i]), static_cast<int>(i), 0);
  }
  return out;
}

KeyGrantResult grant_key_item(const Catalog& catalog, SearchState& state,
                              std::string_view key_item_id) {
  KeyGrantResult result;
  const KeyItemDef* item = catalog.find_key_item(key_item_id);
  if (item == nullptr || state.owns_key_item(key_item_id)) {
    return result;
  }
  const bool first = !state.ever_had_key_item(key_item_id);
  state.owned_key_items.push_back(key_item_id);
  result.granted = true;
  result.first_grant = first;
  result.key_items.push_back(key_item_id);
  add_event(result.events, EventType::KeyItemGranted, kRuleKeyGrant,
            key_index(catalog, key_item_id), first ? 1 : 0);
  if (first) {
    add_unique(state.ever_acquired_key_items, key_item_id);
    for (const int drink_id : item->unlock_drinks_on_first_grant) {
      if (!state.owns_drink(drink_id)) {
        state.unlocked_drinks.push_back(drink_id);
        add_event(result.events, EventType::DrinkUnlocked, kRuleKeyGrant, drink_id, 1);
      }
    }
  }
  return result;
}


bool soul_endures_recall(const SearchState& state) {
  return native_soul_endures_recall(state.owned_key_items);
}

bool has_escape_special_soul(const Catalog& catalog, const SearchState& state) {
  // Project DA_MainGameRule.EscapeSpecialSouls (catalog.main.escape_special_soul_ids)
  // onto native_has_escape_special_soul: each listed catalog soul is one
  // +0x238 entry; a missing catalog soul models an unresolved object.
  std::vector<NativeEscapeSpecialSoulEntry> entries;
  std::map<std::uint64_t, int> acquired;
  std::uint64_t key = 0;
  for (const auto soul_id : catalog.main.escape_special_soul_ids) {
    ++key;
    NativeEscapeSpecialSoulEntry entry;
    const SoulDef* soul = catalog.find_soul(soul_id);
    entry.resolved = soul != nullptr;
    entry.class_ok = soul != nullptr;
    entry.soul_key_34 = soul != nullptr ? key : 0;
    entries.push_back(entry);
    if (soul != nullptr) acquired[key] = state.acquired_soul_count(soul_id);
  }
  return native_has_escape_special_soul(entries, acquired);
}

NativeFamDefeatGrantOutcome notify_fam_defeated_by_skill_item(
    const Catalog& catalog, SearchState& state, int item_id) {
  std::vector<NativeFamDefeatGrantEntry> entries;
  for (const auto& item : catalog.key_items) {
    if (item.grant_on_fam_defeated_by_skill == 0) continue;
    NativeFamDefeatGrantEntry entry;
    entry.key = item.key_item_id;
    entry.resolved_item_id = item.grant_on_fam_defeated_by_skill;
    entries.push_back(entry);
  }
  return native_notify_fam_defeated_by_skill_item(
      item_id, entries,
      [&](std::string_view key) {
        return grant_key_item(catalog, state, key).granted;
      });
}

AcquireSoulResult acquire_soul(const Catalog& catalog, SearchState& state,
                               std::string_view soul_id, const RuleHooks& hooks) {
  AcquireSoulResult result;
  const int index = soul_index(catalog, soul_id);
  if (index < 0) {
    result.error = AcquireError::UnknownSoul;
    add_event(result.events, EventType::SoulAcquireDenied, kRuleSoulAvail,
              static_cast<int>(AcquireError::UnknownSoul), -1);
    return result;
  }
  const SoulDef& soul = catalog.souls[static_cast<std::size_t>(index)];
  // AcquireSoul 0x144e293e0 checks only: soul found + enabled byte, non-unique
  // acquired-count > 0, scaled cost <= coins. It never evaluates AppearOn,
  // level/phase, required souls/flags, drinks or tips.
  if (!soul.enabled) {
    result.error = AcquireError::NotAvailable;
    add_event(result.events, EventType::SoulAcquireDenied, kRuleSoulAvail,
              static_cast<int>(AcquireError::NotAvailable), index);
    return result;
  }
  const int acquired_before = state.acquired_soul_count(soul_id);
  if (soul.category != SoulCategory::Unique && acquired_before > 0) {
    result.error = AcquireError::AlreadyOwned;
    add_event(result.events, EventType::SoulAcquireDenied, kRuleSoulAvail,
              static_cast<int>(AcquireError::AlreadyOwned), index);
    return result;
  }
  const int coin = effective_required_coin(state, soul, hooks);
  if (state.coins < coin) {
    result.error = AcquireError::InsufficientCoins;
    add_event(result.events, EventType::SoulAcquireDenied, kRuleSoulAvail,
              static_cast<int>(AcquireError::InsufficientCoins), index);
    return result;
  }

  result.ok = true;
  if (coin > 0) {
    state.coins -= coin;
  }
  result.coin_spent = coin;
  state.set_acquired_soul_count(soul_id, acquired_before + 1);
  // Recent soul history (+0x118): append soul id, cap 5 dropping oldest.
  state.recent_acquired_soul_ids.push_back(soul_id);
  while (static_cast<int>(state.recent_acquired_soul_ids.size()) > kNativeRecentSoulCap) {
    state.recent_acquired_soul_ids.erase(state.recent_acquired_soul_ids.begin());
  }
  // Pending-next-round spawn list (+0x108): appended when gate 0x144e36370 is false.
  if (!soul.suppress_pending_next_round) {
    state.pending_next_round_soul_ids.push_back(soul_id);
  }
  add_event(result.events, EventType::SoulAcquired, kRuleSoulAcquire, index, coin);
  if (coin > 0) {
    add_event(result.events, EventType::CoinSpent, kRuleSoulAcquire, coin, state.coins);
  }

  if (soul.acquire_effect.present) {
    const auto& effect = soul.acquire_effect;
    for (const auto key_id : effect.grant_key_items) {
      KeyGrantResult grant = grant_key_item(catalog, state, key_id);
      if (grant.granted) {
        result.key_items_granted.push_back(key_id);
        result.first_key_grant = result.first_key_grant || grant.first_grant;
      }
      result.events.insert(result.events.end(), grant.events.begin(), grant.events.end());
    }
    for (const int drink_id : effect.unlock_drinks) {
      if (!state.owns_drink(drink_id)) {
        state.unlocked_drinks.push_back(drink_id);
        add_event(result.events, EventType::DrinkUnlocked, kRuleSoulAcquire, drink_id, 0);
      }
    }
    if (effect.rank_up_to > 0) {
      for (const int skill_id : effect.rank_up_skill_items) {
        const int old_rank = state.skill_rank(skill_id);
        if (effect.rank_up_to <= old_rank) continue;
        bool found = false;
        for (auto& entry : state.skill_ranks) {
          if (entry.first == skill_id) {
            entry.second = effect.rank_up_to;
            found = true;
            break;
          }
        }
        if (!found) {
          state.skill_ranks.emplace_back(skill_id, effect.rank_up_to);
        }
        add_event(result.events, EventType::SkillRanked, kRuleSoulAcquire, skill_id,
                  effect.rank_up_to, old_rank);
      }
    }
  }
  result.acquire_script = soul.acquire_script;
  return result;
}

AcquireSoulResult collect_soul_at_spot(const Catalog& catalog, SearchState& state,
                                       std::string_view spot_short, std::string_view soul_id,
                                       const RuleHooks& hooks) {
  AcquireSoulResult result;
  const int index = soul_index(catalog, soul_id);
  if (index < 0) {
    result.error = AcquireError::UnknownSoul;
    add_event(result.events, EventType::SoulAcquireDenied, kRuleSoulAvail,
              static_cast<int>(AcquireError::UnknownSoul), -1);
    return result;
  }
  const SoulDef& soul = catalog.souls[static_cast<std::size_t>(index)];
  const bool spot_known = catalog.find_spot(spot_short) != nullptr;
  const bool allowed =
      spot_known && (soul.fixed_spots.empty() || contains_str(soul.fixed_spots, spot_short));
  if (!allowed) {
    result.error = AcquireError::SpotNotAllowed;
    add_event(result.events, EventType::SoulAcquireDenied, kRuleSoulAvail,
              static_cast<int>(AcquireError::SpotNotAllowed), index);
    return result;
  }
  return acquire_soul(catalog, state, soul_id, hooks);
}

std::vector<SearchEvent> reject_soul(const Catalog& catalog, SearchState& state,
                                     std::string_view soul_id) {
  (void)state;
  std::vector<SearchEvent> events;
  add_event(events, EventType::SoulRejected, kRuleSoulReject, soul_index(catalog, soul_id), 0);
  return events;
}

PassiveTotals sum_passive_bonuses(const Catalog& catalog, const SearchState& state) {
  PassiveTotals totals;
  for (const SoulDef& soul : catalog.souls) {
    if (!state.owns_soul(soul.soul_id) || !soul.passive_effect.present) continue;
    totals.alcohol_max_bonus += soul.passive_effect.alcohol_max_bonus;
    totals.hand_limit_bonus += soul.passive_effect.hand_limit_bonus;
    totals.free_change_count_bonus += soul.passive_effect.free_change_count_bonus;
  }
  return totals;
}

NextRoundTotals sum_next_round_effects(const Catalog& catalog, const SearchState& state) {
  NextRoundTotals totals;
  for (const SoulDef& soul : catalog.souls) {
    if (!state.owns_soul(soul.soul_id) || !soul.next_round_effect.present) continue;
    const auto& effect = soul.next_round_effect;
    totals.required_alcohol_offset += effect.required_alcohol_offset;
    totals.alcohol_max_bonus += effect.alcohol_max_bonus;
    totals.free_change_count_bonus += effect.free_change_count_bonus;
    totals.draw_skill_item_count += effect.draw_skill_item_count;
    if (effect.has_coin_gained_multiplier) {
      totals.coin_gained_multiplier *= effect.coin_gained_multiplier;
    }
    totals.draw_skill_item_candidates.insert(totals.draw_skill_item_candidates.end(),
                                             effect.draw_skill_item_candidates.begin(),
                                             effect.draw_skill_item_candidates.end());
    totals.special_drink_rate_boosts.insert(totals.special_drink_rate_boosts.end(),
                                            effect.special_drink_rate_boosts.begin(),
                                            effect.special_drink_rate_boosts.end());
  }
  return totals;
}

KeyAcquireFlowResult key_acquire_flow(const Catalog& catalog, const SearchState& state,
                                      std::string_view soul_id) {
  KeyAcquireFlowResult result;
  result.soul_id = soul_id;
  const SoulDef* soul = catalog.find_soul(soul_id);
  if (soul == nullptr) {
    result.valid = false;
    result.error = "unknown soul";
    return result;
  }
  (void)state; // DemoBuild() 0x144480680 is constant false (bytes 32 c0 c3 cc)
  if (soul->acquire_script == "CS_Search_GetKey_Gold") {
    result.valid = true;
    result.script = ScriptRef::CS_Search_GetKey_Gold;
    result.demo_branch = true; // script contains a DemoBuild branch...
    result.used_demo_branch = false; // ...but DemoBuild() is always false
    result.prerender = "T_PRERENDER_PUNISHMENT";
    result.prerender_se = "T_PRERENDER_PUNISHMENT";
    result.key_texture = "T_KEY_I_01_GoldKey";
    result.follow_event_script = ScriptRef::CS_EVENT_050_00;
    result.key_item_id = "KEY_GOLD";
  } else if (soul->acquire_script == "CS_Search_GetKey_Silver") {
    result.valid = true;
    result.script = ScriptRef::CS_Search_GetKey_Silver;
    result.demo_branch = false;
    result.used_demo_branch = false;
    result.prerender = "T_PRERENDER_CRIME";
    result.prerender_se = "CRIME";
    result.key_texture = "T_KEY_I_00_SilverKey";
    result.follow_event_script = ScriptRef::CS_EVENT_030_00;
    result.key_item_id = "KEY_SILVER";
  } else {
    result.valid = false;
    result.error = "soul has no key acquisition script";
    return result;
  }
  result.image_x = 57.8;
  result.image_y = 44.4;
  result.image_height = 93.4;
  result.image_angle = 45.0;
  add_event(result.events, EventType::KeyAcquireFlowSelected, kRuleKeyAcquire,
            static_cast<int>(result.script), result.used_demo_branch ? 1 : 0,
            static_cast<int>(result.follow_event_script));
  return result;
}

// ---------------------------------------------------------------------------
// Level progression and completion
// ---------------------------------------------------------------------------

bool sync_round_from_level(const Catalog& catalog, SearchState& state, int round_index) {
  const GameLevelDef* level = catalog.find_level(state.game_level);
  if (level == nullptr || round_index < 0 ||
      static_cast<std::size_t>(round_index) >= level->rounds.size()) {
    return false;
  }
  state.current_round_index = round_index;
  state.fam_table_level = level->rounds[static_cast<std::size_t>(round_index)].fam_table_level;
  return true;
}

LevelAdvanceCheck check_level_advance(const Catalog& catalog, const SearchState& state,
                                      const RuleHooks& hooks) {
  LevelAdvanceCheck check;
  const GameLevelDef* level = catalog.find_level(state.game_level);
  if (level == nullptr) {
    check.reason = LevelAdvanceDeny::UnknownLevel;
    return check;
  }
  // LevelAdvanceGate 0x144e2e820: enabled, approval-skips-win-threshold,
  // otherwise win + add >= required, required keys owned.
  if (!level->advance.enabled) {
    check.reason = LevelAdvanceDeny::ConditionDisabled;
    return check;
  }
  for (const auto key_id : level->advance.required_key_items) {
    if (!state.owns_key_item(key_id)) {
      check.missing_key_items.push_back(key_id);
    }
  }
  if (!check.missing_key_items.empty()) {
    check.reason = LevelAdvanceDeny::MissingKeyItem;
    return check;
  }
  if (level->advance.require_script_approval) {
    const bool reference = contains_value(state.script_approved_levels, level->level_index);
    const bool approved = hooks.level_script_approved
                              ? hooks.level_script_approved(state, level->level_index, reference)
                              : reference;
    if (!approved) {
      check.reason = LevelAdvanceDeny::ScriptApprovalRequired;
      return check;
    }
    // bRequireScriptApproval skips the win-count threshold.
  } else {
    const int add = state.cleared_round_index < state.current_round_index ? 1 : 0;
    if (state.level_win_count + add < level->advance.required_level_win_count) {
      check.reason = LevelAdvanceDeny::InsufficientLevelWins;
      return check;
    }
  }
  const GameLevelDef* next = catalog.find_level(level->level_index + 1);
  if (next == nullptr) {
    check.reason = LevelAdvanceDeny::MaxLevel;
    return check;
  }
  check.can_advance = true;
  check.reason = LevelAdvanceDeny::None;
  check.next_level = next->level_index;
  return check;
}

LevelAdvanceResult advance_level(const Catalog& catalog, SearchState& state,
                                 const RuleHooks& hooks) {
  LevelAdvanceResult result;
  result.from_level = state.game_level;
  const LevelAdvanceCheck check = check_level_advance(catalog, state, hooks);
  // TryAdvanceGameLevelOnRoundStart clears soul+0x31a (approval) on success
  // and failure.
  const int attempted_level = state.game_level;
  state.script_approved_levels.erase(
      std::remove(state.script_approved_levels.begin(), state.script_approved_levels.end(),
                  attempted_level),
      state.script_approved_levels.end());
  if (!check.can_advance) {
    result.ok = false;
    result.deny = check.reason;
    add_event(result.events, EventType::LevelAdvanceBlocked, kRuleLevel,
              static_cast<int>(check.reason), state.game_level,
              static_cast<int>(check.missing_key_items.size()));
    return result;
  }
  result.ok = true;
  result.deny = LevelAdvanceDeny::None;
  result.to_level = check.next_level;
  state.game_level = check.next_level;
  state.level_win_count = 0;
  state.current_round_index = 0;
  state.cleared_round_index = 0;
  state.fam_table_level = 0;
  const GameLevelDef* target = catalog.find_level(check.next_level);
  if (target != nullptr && !target->rounds.empty()) {
    state.fam_table_level = target->rounds[0].fam_table_level;
  }
  add_event(result.events, EventType::LevelAdvanced, kRuleLevel, result.from_level,
            result.to_level);
  if (target != nullptr) {
    for (const auto key_id : target->key_items_lost_on_level_start) {
      auto it = std::find(state.owned_key_items.begin(), state.owned_key_items.end(), key_id);
      if (it != state.owned_key_items.end()) {
        state.owned_key_items.erase(it);
        result.lost_key_items.push_back(key_id);
        add_event(result.events, EventType::KeyItemLost, kRuleKeyLost,
                  key_index(catalog, key_id), result.to_level);
      }
    }
  }
  return result;
}

LevelWinResult record_level_win(const Catalog& catalog, SearchState& state) {
  LevelWinResult result;
  result.level = state.game_level;
  const GameLevelDef* level = catalog.find_level(state.game_level);
  if (level == nullptr) {
    add_event(result.events, EventType::LevelWinRecorded, kRuleLevel, state.game_level,
              state.level_win_count, 0);
    result.level_win_count = state.level_win_count;
    return result;
  }
  state.level_win_count += 1;
  result.level_win_count = state.level_win_count;
  add_event(result.events, EventType::LevelWinRecorded, kRuleLevel, state.game_level,
            state.level_win_count, 0);
  // GatherReturnKeys 0x144e2b060: target = win_count +
  // (ClearedRound < CurrentRound ? 1 : 0). Returned keys are appended to the
  // transient KeyItemsReturnedThisWin list (soul+0xe8).
  const int target = state.level_win_count +
                     (state.cleared_round_index < state.current_round_index ? 1 : 0);
  state.key_items_returned_this_win.clear();
  for (const auto& returned : level->key_items_returned_on_win) {
    if (returned.level_win_count != target) continue;
    for (const auto key_id : returned.key_items) {
      if (state.owns_key_item(key_id)) continue;
      state.owned_key_items.push_back(key_id);
      add_unique(state.ever_acquired_key_items, key_id);
      state.key_items_returned_this_win.push_back(key_id);
      result.returned_key_items.push_back(key_id);
      add_event(result.events, EventType::KeyItemReturned, kRuleKeyReturned,
                key_index(catalog, key_id), state.game_level);
    }
  }
  return result;
}

CompletionStatus compute_completion(const Catalog& catalog, const SearchState& state) {
  CompletionStatus status;
  std::set<std::string_view> unique;
  for (const auto& tip : catalog.tips) {
    if (contains_str(state.acquired_tips, tip.id)) {
      ++status.tips_acquired;
    }
  }
  status.tips_total = static_cast<int>(catalog.tips.size());

  for (const auto painting : {std::string_view("FamRoomPainting"), std::string_view("ToiletPainting"),
                              std::string_view("BarPainting")}) {
    unique.clear();
    if (contains_str(state.seen_paintings, painting)) {
      ++status.paintings_seen;
    }
  }
  status.paintings_total = 3;

  for (const SoulDef& soul : catalog.souls) {
    if (!state.owns_soul(soul.soul_id)) continue;
    ++status.souls_owned;
    switch (soul.category) {
      case SoulCategory::Common: ++status.common_owned; break;
      case SoulCategory::Special: ++status.special_owned; break;
      case SoulCategory::Unique: ++status.unique_owned; break;
      case SoulCategory::Unknown: break;
    }
  }
  status.souls_total = static_cast<int>(catalog.souls.size());

  for (const KeyItemDef& item : catalog.key_items) {
    if (state.owns_key_item(item.key_item_id)) ++status.key_items_owned;
    if (state.ever_had_key_item(item.key_item_id)) ++status.key_items_ever;
  }
  status.key_items_total = static_cast<int>(catalog.key_items.size());

  for (const DrinkDef& drink : catalog.drinks) {
    if (state.owns_drink(drink.drink_id)) {
      ++status.drinks_unlocked;
      if (drink.is_special) ++status.special_drinks_unlocked;
    }
  }

  unique.clear();
  for (const auto& spot : catalog.spots) {
    if (spot.is_rabbit && contains_str(state.visited_rabbits, spot.spot_short)) {
      ++status.rabbits_visited;
    }
  }
  for (const auto& spot : catalog.spots) {
    if (spot.is_rabbit) ++status.rabbits_total;
  }
  return status;
}

// ---------------------------------------------------------------------------
// Stool / fam talk / challenge mood
// ---------------------------------------------------------------------------

StoolOutcome resolve_stool_flow(const Catalog& catalog, const SearchState& state) {
  StoolOutcome out;
  if (state.fam_in_room) {
    out.branch = StoolBranch::FamInRoomBlocked;
    out.fam_room_blocked = true;
    out.blocking_message = UiMessage::FamRoomStoolBlocked;
    add_event(out.events, EventType::StoolBranchChosen, kRuleStool,
              static_cast<int>(out.branch), 1, 0);
    add_event(out.events, EventType::UiMessageShown, kRuleStool,
              static_cast<int>(UiMessage::FamRoomStoolBlocked), 0, 1);
    return out;
  }

  auto select_script = [&out](StoolBranch branch, ScriptRef ref) {
    out.branch = branch;
    out.script_ref = ref;
    // Header contract: event_script stays empty for blocked / fam talk; the
    // normal conversation is identified by script_ref only.
    out.event_script = branch == StoolBranch::FamTalkNormal
                           ? std::string_view{}
                           : std::string_view(script_ref_name(ref));
  };

  // Switch order mirrors CS_Serach_ConfirmFinishSearch §8.5. Case 0 requires
  // DemoBuild() (0x144480680 = constant false) and targets CS_EVENT_060_00
  // which is absent from the shipped build; it is dead as shipped and never
  // emitted here (p06 D11 / U14).
  if (state.owns_key_item("KEY_SILVER") && state.game_level == 1) {
    select_script(StoolBranch::Event040SilverLevel1, ScriptRef::CS_EVENT_040_00);
  } else if (state.owns_key_item("KEY_GOLD") && state.game_level == 2) {
    select_script(StoolBranch::Event070GoldLevel2, ScriptRef::CS_EVENT_070_00);
  } else if (state.game_level == 3 && state.owns_key_item("KEY_SILVER") &&
             state.owns_key_item("KEY_GOLD")) {
    select_script(StoolBranch::Event120Level3BothKeys, ScriptRef::CS_EVENT_120_00);
  } else {
    select_script(StoolBranch::FamTalkNormal, ScriptRef::CS_Search_FamTalk_Normal);
  }

  add_event(out.events, EventType::StoolBranchChosen, kRuleStool,
            static_cast<int>(out.branch), 0, out.missing_asset ? 1 : 0);
  if (out.missing_asset) {
    add_event(out.events, EventType::EventScriptMissing, kRuleStool,
              static_cast<int>(out.script_ref), state.game_level, 0);
  } else {
    add_event(out.events, EventType::EventScriptTriggered, kRuleStool,
              static_cast<int>(out.script_ref), state.game_level,
              static_cast<int>(out.branch));
  }
  (void)catalog;
  return out;
}

std::string_view select_fam_talk_bgm(const SearchState& state) {
  if (state.challenge_bgm_level == 4) return "bgm180";
  if (state.challenge_bgm_level >= 1 && state.challenge_bgm_level <= 3) {
    return "bgm150_2";
  }
  if (state.challenge_mode) return "bgm120";
  if (state.game_level == 4) return "bgm180";
  return "bgm150_2";
}

std::vector<FamTalkChoiceOption> build_fam_talk_choices(const SearchState& state) {
  using namespace std::string_view_literals;
  constexpr std::string_view kChoice01 =
      "@text:DA_LocalizeTextData_UI:SYS_DIALOGUE_99inHELL_CHOICE01";
  constexpr std::string_view kChoice02 =
      "@text:DA_LocalizeTextData_UI:SYS_DIALOGUE_99inHELL_CHOICE02";
  constexpr std::string_view kChoice03 =
      "@text:DA_LocalizeTextData_UI:SYS_DIALOGUE_99inHELL_CHOICE03";
  constexpr std::string_view kExplore =
      "@text:DA_LocalizeTextData_UI:SYS_05BTN_CHO_010";
  constexpr std::string_view kOneDrink =
      "@text:DA_LocalizeTextData_UI:SYS_05BTN_CHO_020";
  constexpr std::string_view kMood =
      "@text:DA_LocalizeTextData_UI:SYS_05BTN_CHO_99";
  constexpr std::string_view kFemme =
      "@text:DA_LocalizeTextData_UI:SYS_05BTN_CHO_000";

  std::vector<FamTalkChoiceOption> choices;
  auto add = [&choices](FamTalkChoice choice, std::string_view token, bool help) {
    FamTalkChoiceOption option;
    option.choice = choice;
    option.label_token = token;
    option.has_help = help;
    option.help_kind = help ? "EBCS_HelpKind::BarDrink" : "";
    choices.push_back(option);
  };

  if (state.challenge_mode) {
    add(FamTalkChoice::ChallengeNextRound, kChoice01, false);
    if (state.challenge_can_advance5) {
      add(FamTalkChoice::ChallengeAdvance5, kChoice02, false);
    }
    if (state.challenge_can_advance10) {
      add(FamTalkChoice::ChallengeAdvance10, kChoice03, false);
    }
    add(FamTalkChoice::ContinueExploring, kExplore, false);
    if (!state.bar_drink_used) {
      add(FamTalkChoice::OneDrinkOneChat, kOneDrink, true);
    }
    add(FamTalkChoice::ChangeMood, kMood, false);
  } else {
    add(FamTalkChoice::ChallengeFemme, kFemme, false);
    add(FamTalkChoice::ContinueExploring, kExplore, false);
    if (!state.bar_drink_used) {
      add(FamTalkChoice::OneDrinkOneChat, kOneDrink, true);
    }
  }
  return choices;
}

FamTalkChoiceResult execute_fam_talk_choice(const Catalog& catalog, SearchState& state,
                                            FamTalkChoice choice, const RuleHooks& hooks) {
  FamTalkChoiceResult result;
  if (choice == FamTalkChoice::None) {
    result.error = "invalid fam talk choice";
    return result;
  }

  FlowAction action = FlowAction::None;
  int requested_rounds = 0;
  bool use_advance_policy = false;
  switch (choice) {
    case FamTalkChoice::ChallengeFemme:
      if (state.challenge_mode) {
        result.error = "challenge femme is only available in normal mode";
        return result;
      }
      action = FlowAction::StartMainGame;
      break;
    case FamTalkChoice::ChallengeNextRound:
      if (!state.challenge_mode) {
        result.error = "challenge next round requires challenge mode";
        return result;
      }
      action = FlowAction::StartMainGame;
      requested_rounds = 0;  // U10: next-round hand-off; no serialized advance command
      use_advance_policy = true;
      break;
    case FamTalkChoice::ChallengeAdvance5:
      if (!state.challenge_mode || !state.challenge_can_advance5) {
        result.error = "challenge advance 5 is not available";
        return result;
      }
      action = FlowAction::AdvanceRounds;
      requested_rounds = 5;
      use_advance_policy = true;
      break;
    case FamTalkChoice::ChallengeAdvance10:
      if (!state.challenge_mode || !state.challenge_can_advance10) {
        result.error = "challenge advance 10 is not available";
        return result;
      }
      action = FlowAction::AdvanceRounds;
      requested_rounds = 10;
      use_advance_policy = true;
      break;
    case FamTalkChoice::ContinueExploring:
      action = FlowAction::ContinueExploring;
      break;
    case FamTalkChoice::OneDrinkOneChat:
      if (state.bar_drink_used) {
        result.error = "one drink one chat already used";
        return result;
      }
      action = FlowAction::RunBarDrink;
      break;
    case FamTalkChoice::ChangeMood:
      if (!state.challenge_mode) {
        result.error = "change the mood requires challenge mode";
        return result;
      }
      action = FlowAction::ChangeMoodPrompt;
      break;
    case FamTalkChoice::None:
      result.error = "invalid fam talk choice";
      return result;
  }

  const NativeChallengeData challenge_data = make_native_challenge_data(catalog);
  ChallengeAdvancePolicy policy;
  if (use_advance_policy) {
    // U10: the recovered BCS_GameLevelDataAsset ctor skip table (5 -> 400,
    // 10 -> 800) supplies the reference cost; AdvanceChallengeRounds verifies
    // GetSkipCost(N) == costArg and performs the mutation. RuleHooks::
    // challenge_advance hook still overrides the default policy when set.
    ChallengeAdvancePolicy reference;
    reference.rounds = requested_rounds;  // 0 for next-round hand-off
    if (requested_rounds == 5 || requested_rounds == 10) {
      const int lookup = native_challenge_lookup_cost(&challenge_data, requested_rounds);
      reference.coin_cost = lookup >= 0 ? lookup : 0;
    } else {
      reference.coin_cost = 0;
    }
    policy = hooks.challenge_advance
                 ? hooks.challenge_advance(state, requested_rounds, reference)
                 : reference;
    policy.rounds = std::max(0, policy.rounds);
    policy.coin_cost = std::max(0, policy.coin_cost);
    if (state.coins < policy.coin_cost) {
      result.action = action;
      result.error = "insufficient coins for challenge advance";
      return result;
    }
  }

  result.action = action;
  result.ok = true;
  add_event(result.events, EventType::FamTalkChoiceMade, kRuleFamTalkChoice,
            static_cast<int>(choice), static_cast<int>(action), 0);

  switch (action) {
    case FlowAction::StartMainGame: {
      // U10 hook override may attach rounds/coins to the next-round hand-off;
      // the serialized reference policy leaves both at zero.
      if (use_advance_policy && policy.coin_cost > 0) {
        state.coins -= policy.coin_cost;
        result.coins_spent = policy.coin_cost;
        add_event(result.events, EventType::CoinSpent, kRuleFamTalkChoice,
                  policy.coin_cost, state.coins, 0);
      }
      if (use_advance_policy && policy.rounds > 0) {
        state.challenge_rounds_advanced += policy.rounds;
        result.rounds_advanced = policy.rounds;
        add_event(result.events, EventType::ChallengeRoundsAdvanced, kRuleFamTalkChoice,
                  policy.rounds, state.challenge_rounds_advanced, policy.coin_cost);
      }
      state.search_active = false;
      state.suspended_search = false;
      state.search_resumed = false;
      add_event(result.events, EventType::StartMainGameRequested, kRuleFamTalkChoice,
                static_cast<int>(choice), requested_rounds, 0);
      break;
    }
    case FlowAction::AdvanceRounds: {
      if (use_advance_policy && requested_rounds > 0 && !hooks.challenge_advance) {
        // Recovered 0x144e13590 body: inline gates (data/max_level/level/
        // record/enabled/cost/win/N/cost>=0/coins/required_wins/sum), then
        // deduct cost, add N wins, clear +0x1dc/+0x1e0 and mark +0x41a=1.
        NativeChallengePlayer player = make_native_challenge_player(state);
        NativeAdvanceRoundsOutcome outcome = native_advance_challenge_rounds(
            player, &challenge_data, requested_rounds, policy.coin_cost);
        if (!outcome.ok) {
          result.ok = false;
          result.events.clear();
          result.error = "challenge advance rejected: " + std::string(outcome.reason);
          return result;
        }
        const int spent = state.coins - outcome.coins;
        state.coins = outcome.coins;
        state.level_win_count = outcome.win_count;
        if (spent > 0) {
          result.coins_spent = spent;
          add_event(result.events, EventType::CoinSpent, kRuleFamTalkChoice,
                    spent, state.coins, 0);
        }
        state.challenge_rounds_advanced += requested_rounds;
        result.rounds_advanced = requested_rounds;
        add_event(result.events, EventType::ChallengeRoundsAdvanced, kRuleFamTalkChoice,
                  requested_rounds, state.challenge_rounds_advanced, spent);
      } else {
        // Host hook override (or next-round hand-off with zero policy).
        if (policy.coin_cost > 0) {
          state.coins -= policy.coin_cost;
          result.coins_spent = policy.coin_cost;
          add_event(result.events, EventType::CoinSpent, kRuleFamTalkChoice,
                    policy.coin_cost, state.coins, 0);
        }
        state.challenge_rounds_advanced += policy.rounds;
        result.rounds_advanced = policy.rounds;
        add_event(result.events, EventType::ChallengeRoundsAdvanced, kRuleFamTalkChoice,
                  policy.rounds, state.challenge_rounds_advanced, policy.coin_cost);
      }
      state.search_active = false;
      state.suspended_search = false;
      state.search_resumed = false;
      add_event(result.events, EventType::StartMainGameRequested, kRuleFamTalkChoice,
                static_cast<int>(choice), result.rounds_advanced, 0);
      break;
    }
    case FlowAction::ContinueExploring:
      break;
    case FlowAction::RunBarDrink: {
      const BarDrinkResult drink = perform_bar_drink(catalog, state);
      result.events.insert(result.events.end(), drink.events.begin(), drink.events.end());
      break;
    }
    case FlowAction::ChangeMoodPrompt:
      // Selection of mood 1..5 is applied by apply_challenge_mood.
      break;
    case FlowAction::None:
      break;
  }
  return result;
}

bool apply_challenge_mood(const Catalog& catalog, SearchState& state, int level) {
  (void)catalog;
  if (level < 1 || level > 5) return false;
  // SetChallengeBGMLevel(Level = 1..5) only writes ChallengeBGMLevel; the
  // challenge-mode switch itself is owned by the caller/state.
  state.challenge_bgm_level = level;
  return true;
}

// ---------------------------------------------------------------------------
// Bar drink, talk-case selection and voice selection
// ---------------------------------------------------------------------------

BarDrinkResult perform_bar_drink(const Catalog& catalog, SearchState& state) {
  BarDrinkResult result;
  result.glass_drink_id = 10;
  result.already_used_before = state.bar_drink_used;
  state.bar_drink_used = true;
  state.bar_drink_count += 1;
  result.bar_drink_count = state.bar_drink_count;
  // U16: CS_Search_BarDrink export 31 SetGlassLabel Text is the sole Base-history
  // FText (key c4ca... = MD5("1")) with source_string "1"; preserve verbatim.
  result.glass_label = "1";

  add_event(result.events, EventType::BarDrinkConsumed, kRuleBarDrink,
            result.glass_drink_id, result.already_used_before ? 1 : 0,
            result.bar_drink_count);
  const int case_index = select_bar_talk_case(catalog, state);
  const BarTalkCase& info = bar_talk_case_info(case_index);
  add_event(result.events, EventType::BarTalkCaseSelected, kRuleBarTalk, case_index,
            info.line_count, info.requires_lust_tip ? 1 : 0);
  return result;
}

const BarTalkCase& bar_talk_case_info(int case_index) {
  (void)kBarTalkDialogues;
  static const BarTalkCase kEmpty{};
  // Case predicates, dialogue families and line counts from b10 §8.4
  // (356 total Dialogue commands across 200 BAR_TALK_* keys, U21).
  static const BarTalkCase kCases[13] = {
      BarTalkCase{},  // 0: empty entry for invalid index
      BarTalkCase{1,
                  "ChallengeMode && FamTableLevel >= 4 && TipAcquired(LustSoul)",
                  "BAR_TALK_PHASE030", 26, true},
      BarTalkCase{2,
                  "ChallengeMode && FamTableLevel >= 4 && !TipAcquired(LustSoul)",
                  "BAR_TALK_PHASE030", 24, false},
      BarTalkCase{3, "ChallengeMode", "BAR_TALK_CHALLENGE", 54, false},
      BarTalkCase{4, "GameLevel == 1", "BAR_TALK_PHASE000", 52, false},
      BarTalkCase{5, "GameLevel == 2", "BAR_TALK_PHASE010", 38, false},
      BarTalkCase{6,
                  "GameLevel == 3 && TipAcquired(Memo010) && "
                  "EverAcquiredKey(KEY_SILVER)",
                  "BAR_TALK_PHASE020", 30, false},
      BarTalkCase{7,
                  "GameLevel == 3 && !TipAcquired(Memo010) && "
                  "EverAcquiredKey(KEY_SILVER)",
                  "BAR_TALK_PHASE020", 28, false},
      BarTalkCase{8,
                  "GameLevel == 3 && TipAcquired(Memo010) && "
                  "!EverAcquiredKey(KEY_SILVER)",
                  "BAR_TALK_PHASE020", 28, false},
      BarTalkCase{9,
                  "GameLevel == 3 && !TipAcquired(Memo010) && "
                  "!EverAcquiredKey(KEY_SILVER)",
                  "BAR_TALK_PHASE020", 26, false},
      BarTalkCase{10, "GameLevel == 4 && TipAcquired(LustSoul)",
                  "BAR_TALK_PHASE030", 26, true},
      BarTalkCase{11, "GameLevel == 4 && !TipAcquired(LustSoul)",
                  "BAR_TALK_PHASE030", 24, false},
      BarTalkCase{12, "unconditional fallback (empty)", "", 0, false},
  };
  if (case_index < 1 || case_index > 12) return kEmpty;
  return kCases[case_index];
}

int select_bar_talk_case(const Catalog& catalog, const SearchState& state) {
  (void)catalog;
  if (state.challenge_mode) {
    if (state.fam_table_level >= 4) {
      return state.has_tip("LustSoul") ? 1 : 2;
    }
    return 3;
  }
  if (state.game_level == 1) return 4;
  if (state.game_level == 2) return 5;
  if (state.game_level == 3) {
    const bool memo = state.has_tip("Memo010");
    const bool ever_silver = state.ever_had_key_item("KEY_SILVER");
    if (memo && ever_silver) return 6;
    if (!memo && ever_silver) return 7;
    if (memo && !ever_silver) return 8;
    return 9;
  }
  if (state.game_level == 4) {
    return state.has_tip("LustSoul") ? 10 : 11;
  }
  // Level 5 (and unknown levels) fall through the script switch to case 12.
  return 12;
}

BarDrinkVoiceInfo bar_drink_voice_info(const SearchState& state) {
  constexpr std::string_view kCheers040_040 =
      "@text:DA_LocalizeTextData_Battle:BATTLE_CHEERS_PHASE040_040";
  constexpr std::string_view kCheers040_050 =
      "@text:DA_LocalizeTextData_Battle:BATTLE_CHEERS_PHASE040_050";
  constexpr std::string_view kCheers000_000 =
      "@text:DA_LocalizeTextData_Battle:BATTLE_CHEERS_PHASE000_000";
  constexpr std::string_view kCheers000_010 =
      "@text:DA_LocalizeTextData_Battle:BATTLE_CHEERS_PHASE000_010";
  constexpr std::string_view kCheers000_020 =
      "@text:DA_LocalizeTextData_Battle:BATTLE_CHEERS_PHASE000_020";
  constexpr std::string_view kDrinkHigh020 =
      "@text:DA_LocalizeTextData_Battle:BATTLE_D-HIGH_PHASE040_020";
  constexpr std::string_view kDrinkHigh030 =
      "@text:DA_LocalizeTextData_Battle:BATTLE_D-HIGH_PHASE040_030";
  constexpr std::string_view kDrinkLow020 =
      "@text:DA_LocalizeTextData_Battle:BATTLE_D-HIGH_PHASE000_020";
  constexpr std::string_view kDrinkLow030 =
      "@text:DA_LocalizeTextData_Battle:BATTLE_D-HIGH_PHASE000_030";

  BarDrinkVoiceInfo info;
  const bool challenge_high = state.challenge_mode && state.fam_table_level >= 4;
  const bool normal_level4 = !state.challenge_mode && state.game_level == 4;
  if (challenge_high) {
    info.cheers_case = 1;
    info.drink_voice_case = 1;
  } else if (normal_level4) {
    info.cheers_case = 2;
    info.drink_voice_case = 2;
  } else {
    info.cheers_case = 3;
    info.drink_voice_case = 3;
  }

  if (info.cheers_case == 3) {
    info.cheers_keys = {kCheers000_000, kCheers000_010, kCheers000_020};
  } else {
    info.cheers_keys = {kCheers040_040, kCheers040_050};
  }
  if (info.drink_voice_case == 3) {
    info.drink_keys = {kDrinkLow020, kDrinkLow030};
  } else {
    info.drink_keys = {kDrinkHigh020, kDrinkHigh030};
  }
  info.drink_log_delay_seconds = normal_level4 ? 3.18 : 1.98;
  return info;
}

// ---------------------------------------------------------------------------
// Paintings and rabbits
// ---------------------------------------------------------------------------

PaintingResult resolve_painting(const Catalog& catalog, SearchState& state,
                                std::string_view spot_short) {
  PaintingResult result;
  const InteractSpotDef* spot = catalog.find_spot(spot_short);
  const int code = painting_code(spot_short);
  if (code == 0 || spot == nullptr) {
    result.ok = false;
    result.error = "unknown painting spot";
    return result;
  }
  const std::string_view canonical_spot = spot->spot_short;
  result.spot = canonical_spot;

  result.ok = true;
  result.bgm = "bgm160";
  result.bgm_started = true;
  result.bgm_stopped = false;
  result.post_bgm = "";
  switch (code) {
    case 1:  // FamRoomPainting
      result.comic_movie = "DA_ComicMovie_SpecialArt000";
      result.movie = "T_SPECIALART_000";
      result.line_count = 9;
      result.tip_id = "PaintingMemo01";
      result.tutorial_key = "FEMMEART_01";
      result.post_bgm = "bgm110";
      break;
    case 2:  // ToiletPainting
      result.comic_movie = "DA_ComicMovie_SpecialArt010";
      result.movie = "T_SPECIALART_010";
      result.line_count = 10;
      result.tip_id = "PaintingMemo02";
      result.tutorial_key = "FEMMEART_02";
      // Both PlayBGM(bgm160) and post-comic StopBGM are inside IF !LoseSearch.
      result.bgm_started = !is_lose_state(state);
      result.bgm_stopped = !is_lose_state(state);
      break;
    case 3:  // BarPainting
      result.comic_movie = "DA_ComicMovie_SpecialArt020";
      result.movie = "T_SPECIALART_020";
      result.line_count = 7;
      result.tip_id = "PaintingMemo03";
      result.tutorial_key = "FEMMEART_03";
      result.bgm_stopped = true;
      break;
    default:
      break;
  }

  if (!state.challenge_mode && !contains_str(state.acquired_tips, result.tip_id)) {
    state.acquired_tips.push_back(result.tip_id);
    result.tip_added = true;
    add_event(result.events, EventType::TipAcquired, kRulePainting,
              tip_index(catalog, result.tip_id), code, 0);
  }
  if (!contains_str(state.seen_paintings, canonical_spot)) {
    state.seen_paintings.push_back(canonical_spot);
    result.newly_seen = true;
    add_event(result.events, EventType::PaintingSeen, kRulePainting, code, 0, 0);
  }
  result.tutorial_shown = !state.challenge_mode && !state.has_ending(7);
  if (result.tutorial_shown) {
    add_event(result.events, EventType::TutorialShown, kRulePainting, code, 0, 0);
  }
  if (code == 3 && result.tutorial_shown) {
    result.event_end07 = true;
    result.end07_script = "CS_EVENT_END07_01";
    add_event(result.events, EventType::EventScriptTriggered, kRulePainting,
              static_cast<int>(ScriptRef::CS_EVENT_END07_01), code, 0);
  }
  const int flags = (result.tip_added ? 1 : 0) | (result.newly_seen ? 2 : 0) |
                    (result.tutorial_shown ? 4 : 0) | (result.event_end07 ? 8 : 0);
  add_event(result.events, EventType::PaintingFlowResolved, kRulePainting, code, flags,
            result.line_count);
  return result;
}

RabbitResult resolve_rabbit(const Catalog& catalog, SearchState& state,
                            std::string_view spot_short, const RuleHooks& hooks) {
  RabbitResult result;
  result.coins_after = state.coins;
  const int index = spot_index(catalog, spot_short);
  const InteractSpotDef* spot = index >= 0 ? &catalog.spots[static_cast<std::size_t>(index)]
                                           : nullptr;
  if (spot == nullptr) {
    result.ok = false;
    result.error = "unknown rabbit spot";
    return result;
  }
  if (!spot->is_rabbit) {
    result.ok = false;
    result.error = "spot is not a rabbit";
    return result;
  }
  result.ok = true;
  result.rabbit_spot_index = index;
  const std::string_view canonical_spot = spot->spot_short;

  const bool reference_reward = true;
  const bool reward_allowed = hooks.rabbit_reward_allowed
                                  ? hooks.rabbit_reward_allowed(*spot, state, reference_reward)
                                  : reference_reward;
  const bool reference_memo = false;
  const bool has_memo = hooks.rabbit_has_memo
                            ? hooks.rabbit_has_memo(*spot, state, reference_memo)
                            : reference_memo;
  const bool memo_shown = !state.challenge_mode && has_memo;

  result.reward_skipped = !reward_allowed;
  result.memo_shown = memo_shown;
  add_unique(state.visited_rabbits, canonical_spot);

  add_event(result.events, EventType::RabbitFound, kRuleRabbit, index,
            reward_allowed ? 1 : 0, memo_shown ? 1 : 0);
  // Script order: Achievement(TROPHY_32) then AddCoin(50) panel, then memo IF.
  add_event(result.events, EventType::AchievementUnlocked, kRuleRabbit, 32, index, 0);
  if (reward_allowed) {
    result.coin_awarded = 50;
    state.coins += 50;
    state.total_rabbit_coins += 50;
    result.coins_after = state.coins;
    add_event(result.events, EventType::CoinAdded, kRuleRabbit, 50, state.coins, index);
  } else {
    add_event(result.events, EventType::RabbitRewardSkipped, kRuleRabbit, index, 0, 0);
  }
  if (memo_shown) {
    add_event(result.events, EventType::UiMessageShown, kRuleRabbit,
              static_cast<int>(UiMessage::RabbitMemoDiscovery), index, 0);
    add_event(result.events, EventType::RabbitMemoShown, kRuleRabbit, index, 0, 0);
  }
  return result;
}

// ---------------------------------------------------------------------------
// Fam room: door, exit, memo, documents, and toilet door / tips / key spots
// ---------------------------------------------------------------------------

FamRoomDoorResult interact_back_room_door(const Catalog& catalog,
                                          const SearchState& state) {
  (void)catalog;
  FamRoomDoorResult result;
  result.ok = true;
  if (!state.fam_in_room) {
    result.locked = true;
    add_event(result.events, EventType::FamRoomDoorLocked, kRuleFamRoomDoor, 0, 0, 0);
    add_event(result.events, EventType::UiMessageShown, kRuleFamRoomDoor,
              static_cast<int>(UiMessage::FamRoomDoorLocked), 0, 1);
    return result;
  }
  result.prompted = true;
  add_event(result.events, EventType::FamRoomDoorPrompted, kRuleFamRoomDoor, 0, 0, 0);
  return result;
}

FamRoomDoorResult choose_fam_room_door(const Catalog& catalog, SearchState& state,
                                       int choice) {
  // Validate the selected switch case first (default ResultIndex 1, explicit 2/3).
  if (choice < 1 || choice > 3) {
    FamRoomDoorResult result;
    result.ok = false;
    result.error = "invalid fam room door choice";
    return result;
  }
  if (!state.fam_in_room) {
    return interact_back_room_door(catalog, state);
  }
  FamRoomDoorResult result;
  result.prompted = true;
  result.ok = true;
  if (choice == 1) {
    // U06: CS_Search_FamRoomDoor case 1 calls propertyless SetFamInRoom, which
    // resolves to false (progress+0x25c cleared, dirty marked, broadcast on
    // change). Flow projection: the case also shows LV_Sandbox_SearchMode_Fam
    // and moves the player inside, so player_in_fam_room is projected true for
    // the physical entry (the SetPlayerInFamRoom command itself is only
    // explicit in CS_EVENT_090_00).
    const NativeBoolWriteOutcome write = native_set_fam_in_room(state.fam_in_room, false);
    state.fam_in_room = write.value;
    state.player_in_fam_room = true;
    result.entered_room = true;
    add_event(result.events, EventType::FamRoomDoorChoice, kRuleFamRoomDoor, 1, 1, 0);
  } else if (choice == 2) {
    add_event(result.events, EventType::FamRoomDoorChoice, kRuleFamRoomDoor, 2, 0, 0);
  } else {
    // U06: case 3 runs CS_EVENT_090_00, whose explicit SetPlayerInFamRoom
    // bInRoom=true writes sm+0x210.
    state.player_in_fam_room = native_set_player_in_fam_room(true).value;
    result.ran_event = true;
    result.event_script = "CS_EVENT_090_00";
    add_event(result.events, EventType::FamRoomDoorChoice, kRuleFamRoomDoor, 3, 2, 0);
    add_event(result.events, EventType::EventScriptTriggered, kRuleFamRoomDoor,
              static_cast<int>(ScriptRef::CS_EVENT_090_00), 3, 0);
  }
  return result;
}

FamRoomExitResult choose_fam_room_exit(const Catalog& catalog, SearchState& state,
                                       int choice) {
  (void)catalog;
  FamRoomExitResult result;
  if (choice == 1) {
    result.ok = true;
    result.exited = true;
    // U06: CS_Search_FamRoomExit calls propertyless SetPlayerInFamRoom -> false.
    state.player_in_fam_room = native_set_player_in_fam_room(false).value;
    if (state.fam_room_morning_talk) {
      // CS_EVENT_090_01 calls propertyless SetFamInRoom -> false as well.
      state.fam_in_room = native_set_fam_in_room(state.fam_in_room, false).value;
      result.ran_morning_event = true;
      result.event_script = "CS_EVENT_090_01";
      add_event(result.events, EventType::FamRoomExitResolved, kRuleFamRoomExit, 1, 1, 1);
      add_event(result.events, EventType::EventScriptTriggered, kRuleFamRoomExit,
                static_cast<int>(ScriptRef::CS_EVENT_090_01), 1, 0);
    } else {
      add_event(result.events, EventType::FamRoomExitResolved, kRuleFamRoomExit, 1, 1, 0);
    }
  } else if (choice == 2) {
    // The exit branch is guarded by ResultIndex == 1 (propertyless condition
    // defaults to Op=0 Equal, Value=1, U17); the second choice has no branch.
    result.ok = true;
    add_event(result.events, EventType::FamRoomExitIgnored, kRuleFamRoomExit, 2, 0, 0);
  } else {
    result.ok = false;
    result.error = "invalid fam room exit choice";
  }
  return result;
}

TutorialResult resolve_fam_room_memo(const Catalog& catalog, SearchState& state) {
  (void)catalog;
  (void)state;
  TutorialResult result;
  result.ok = true;
  result.title_key = "@text:DA_LocalizeTextData_Item:SYS_MEMO_130_TITLE";
  result.text_key = "@text:DA_LocalizeTextData_Item:SYS_MEMO_130_TEXT";
  add_event(result.events, EventType::TutorialShown, kRuleFamRoomMemo, 130, 0, 0);
  return result;
}

std::vector<SearchEvent> resolve_fam_room_documents(const Catalog& catalog,
                                                    SearchState& state, int choice) {
  (void)catalog;
  (void)state;
  std::vector<SearchEvent> events;
  // Read branch is ResultIndex == 1 (propertyless default Value=1, U17).
  const bool read = native_cond_result_index(choice);
  add_event(events, EventType::FamRoomDocumentsChoice, kRuleFamRoomDocs, choice,
            read ? 1 : 0, 0);
  if (read) {
    add_event(events, EventType::EventScriptTriggered, kRuleFamRoomDocs,
              static_cast<int>(ScriptRef::CS_EVENT_END07_00), 1, 0);
  }
  return events;
}

std::vector<SearchEvent> resolve_door_to_toilet(const Catalog& catalog,
                                                SearchState& state) {
  (void)catalog;
  (void)state;
  std::vector<SearchEvent> events;
  add_event(events, EventType::UiMessageShown, kRuleDoorToilet,
            static_cast<int>(UiMessage::ToiletDoorLocked), 0, 1);
  return events;
}

std::vector<SearchEvent> resolve_tips_spot(const Catalog& catalog, SearchState& state) {
  std::vector<SearchEvent> events;
  add_event(events, EventType::TipsListShown, kRuleTips,
            static_cast<int>(catalog.tips.size()),
            static_cast<int>(state.acquired_tips.size()), 0);
  return events;
}

ItemGetResult resolve_key_spot(const Catalog& catalog, const SearchState& state,
                               std::string_view key_item_id) {
  ItemGetResult result;
  if (catalog.find_key_item(key_item_id) == nullptr ||
      key_spot_texture(key_item_id).empty()) {
    result.error = "unknown key item";
    return result;
  }
  result.ok = true;
  result.key_item_id = key_item_id;
  result.image_texture = key_spot_texture(key_item_id);
  result.title_key = key_spot_title_token(key_item_id);
  result.description_key = key_spot_description_token(key_item_id);
  add_event(result.events, EventType::ItemGetShown, kRuleKeySpot,
            key_index(catalog, key_item_id),
            state.owns_key_item(key_item_id) ? 1 : 0,
            state.ever_had_key_item(key_item_id) ? 1 : 0);
  return result;
}

// ---------------------------------------------------------------------------
// Door to bar
// ---------------------------------------------------------------------------

DoorToBarResult resolve_door_to_bar(const Catalog& catalog, SearchState& state) {
  (void)catalog;
  DoorToBarResult result;
  // U17 recovered CS_Search_DoorToBar cases:
  //   case 0: RemainLife Value=0 (Op default 0 Equal)
  //   case 1: propertyless RemainLife (Op=0 Equal, Value=1 default)
  //   case 2: RemainLife GreaterOrEqual (op 5) Value=2
  if (native_compare_op(0, state.remain_life, 0)) {
    result.remain_life_case = 0;
  } else if (native_cond_remain_life(state.remain_life)) {
    result.remain_life_case = 1;
  } else if (native_compare_op(5, state.remain_life, 2)) {
    result.remain_life_case = 2;
  } else {
    result.remain_life_case = 2; // no case matched (negative); emit last bucket
  }

  result.end05_script = state.trip_death; // DemoBuild() constant false (p06 D11)
  result.end05_script_name = result.end05_script ? "CS_EVENT_END05_00" : "";
  result.camera_offset_x = 90.0;
  result.camera_offset_y = -60.0;
  const bool lose = is_lose_state(state);
  result.camera_offset_z = lose ? 50.0 : 10.0;
  result.prerender = "T_PRERENDER_TOILET_STAIRS";
  result.bgm = "bgm070";
  result.start_main_game = true;

  if (result.remain_life_case == 0) {
    result.fam_anim_tags = {"DA_FamAnim_STANDBY_A_TYPEA_05",
                            "DA_FamAnim_STANDBY_A_TYPEA_02",
                            "DA_FamAnim_STANDBY_A_TYPEA_03"};
    result.dialogue_keys = {"@text:DA_LocalizeTextData_Event:EVE_021_020",
                            "@text:DA_LocalizeTextData_Event:EVE_021_030",
                            "@text:DA_LocalizeTextData_Event:EVE_021_040"};
  } else if (result.remain_life_case == 1) {
    result.fam_anim_tags = {"DA_FamAnim_STANDBY_A_TYPEA_02",
                            "DA_FamAnim_STANDBY_A_TYPEA_03"};
    result.dialogue_keys = {"@text:DA_LocalizeTextData_Event:EVE_022_020",
                            "@text:DA_LocalizeTextData_Event:EVE_022_030"};
  } else {
    result.fam_anim_tags = {"DA_FamAnim_STANDBY_A_TYPEA_05",
                            "DA_FamAnim_STANDBY_A_TYPEA_02",
                            "DA_FamAnim_STANDBY_A_TYPEA_03"};
    result.dialogue_keys = {"@text:DA_LocalizeTextData_Event:EVE_023_030",
                            "@text:DA_LocalizeTextData_Event:EVE_023_040",
                            "@text:DA_LocalizeTextData_Event:EVE_023_050"};
  }

  if (result.end05_script) {
    add_event(result.events, EventType::EventScriptTriggered, kRuleDoorToBar,
              static_cast<int>(ScriptRef::CS_EVENT_END05_00), result.remain_life_case,
              lose ? 1 : 0);
  }
  add_event(result.events, EventType::DoorToBarResolved, kRuleDoorToBar,
            result.remain_life_case, lose ? 1 : 0,
            static_cast<int>(result.dialogue_keys.size()));
  state.search_active = false;
  state.suspended_search = false;
  state.search_resumed = false;
  add_event(result.events, EventType::StartMainGameRequested, kRuleDoorToBar, 1,
            result.remain_life_case, 0);
  result.ok = true;
  return result;
}

// ---------------------------------------------------------------------------
// Generic interaction dispatch
// ---------------------------------------------------------------------------

InteractionOutcome execute_interaction(const Catalog& catalog, SearchState& state,
                                       std::string_view spot_short,
                                       const RuleHooks& hooks) {
  InteractionOutcome out;
  out.spot = spot_short;
  const InteractAvailability availability =
      evaluate_spot_availability(catalog, state, spot_short);
  out.script = availability.script;

  if (!availability.available) {
    out.ok = false;
    out.deny = availability.reason;
    out.flow = InteractionFlow::None;
    out.error = interact_deny_reason_name(availability.reason);
    add_event(out.events, EventType::InteractDenied, kRuleInteractAvail,
              static_cast<int>(availability.reason), spot_index(catalog, spot_short), 0);
    return out;
  }

  out.deny = InteractDenyReason::None;
  const InteractSpotDef* spot = catalog.find_spot(spot_short);
  const std::string_view script = availability.script;
  std::vector<SearchEvent> flow_events;
  std::string error;

  if (spot != nullptr && spot->is_rabbit) {
    out.flow = InteractionFlow::Rabbit;
    RabbitResult rabbit = resolve_rabbit(catalog, state, spot_short, hooks);
    flow_events = std::move(rabbit.events);
    if (!rabbit.ok) error = rabbit.error;
  } else if (script == "CS_Serach_ConfirmFinishSearch") {
    out.flow = InteractionFlow::Stool;
    StoolOutcome stool = resolve_stool_flow(catalog, state);
    flow_events = std::move(stool.events);
  } else if (script == "CS_Search_Painting_Bar" ||
             script == "CS_Search_Painting_FamRoom" ||
             script == "CS_Search_Painting_Toilet") {
    out.flow = InteractionFlow::Painting;
    PaintingResult painting = resolve_painting(catalog, state, spot_short);
    flow_events = std::move(painting.events);
    if (!painting.ok) error = painting.error;
  } else if (script == "CS_Search_FamRoomDoor") {
    out.flow = InteractionFlow::FamRoomDoor;
    FamRoomDoorResult door = interact_back_room_door(catalog, state);
    flow_events = std::move(door.events);
    if (!door.ok) error = door.error;
  } else if (script == "CS_Search_FamRoomExit") {
    out.flow = InteractionFlow::FamRoomExit;
    // Parameterless dispatch uses the default/first choice (ResultIndex
    // propertyless default Value=1, U17).
    FamRoomExitResult exit = choose_fam_room_exit(catalog, state, 1);
    flow_events = std::move(exit.events);
    if (!exit.ok) error = exit.error;
  } else if (script == "CS_Search_FamRoomMemo") {
    out.flow = InteractionFlow::FamRoomMemo;
    TutorialResult memo = resolve_fam_room_memo(catalog, state);
    flow_events = std::move(memo.events);
    if (!memo.ok) error = memo.error;
  } else if (script == "CS_Search_FamRoomDocuments") {
    out.flow = InteractionFlow::FamRoomDocuments;
    // Parameterless dispatch uses the default/first choice (Read = ResultIndex
    // 1 via propertyless default Value=1, U17).
    flow_events = resolve_fam_room_documents(catalog, state, 1);
  } else if (script == "CS_Search_DoorToBar") {
    out.flow = InteractionFlow::DoorToBar;
    DoorToBarResult bar = resolve_door_to_bar(catalog, state);
    flow_events = std::move(bar.events);
    if (!bar.ok) error = bar.error;
  } else if (script == "CS_Search_DoorToToilet") {
    out.flow = InteractionFlow::DoorToToilet;
    flow_events = resolve_door_to_toilet(catalog, state);
  } else if (script == "CS_Search_Tips") {
    out.flow = InteractionFlow::Tips;
    flow_events = resolve_tips_spot(catalog, state);
  } else if (key_spot_matches_script(script, "KEY_SILVER")) {
    out.flow = InteractionFlow::KeySpot;
    ItemGetResult item = resolve_key_spot(catalog, state, "KEY_SILVER");
    flow_events = std::move(item.events);
    if (!item.ok) error = item.error;
  } else if (key_spot_matches_script(script, "KEY_GOLD")) {
    out.flow = InteractionFlow::KeySpot;
    ItemGetResult item = resolve_key_spot(catalog, state, "KEY_GOLD");
    flow_events = std::move(item.events);
    if (!item.ok) error = item.error;
  } else if (key_spot_matches_script(script, "KEY_GODDESS_FRAGMENT")) {
    out.flow = InteractionFlow::KeySpot;
    ItemGetResult item = resolve_key_spot(catalog, state, "KEY_GODDESS_FRAGMENT");
    flow_events = std::move(item.events);
    if (!item.ok) error = item.error;
  } else if (script.empty()) {
    // Reward actors without a DA_InteractPoint script fall to Blueprint code
    // (U18/U12).
    out.flow = InteractionFlow::BlueprintOnly;
    add_event(flow_events, EventType::InteractBlueprintUnhandled, kRuleInteractDispatch,
              spot_index(catalog, spot_short),
              spot != nullptr ? static_cast<int>(spot->actor_class) : 0, 0);
  } else {
    out.flow = InteractionFlow::None;
    error = "unsupported interact script: " + std::string(script);
  }

  out.events = std::move(flow_events);
  out.ok = error.empty();
  if (!out.ok) {
    out.error = error;
  }
  add_event(out.events, EventType::InteractResolved, kRuleInteractDispatch,
            static_cast<int>(out.flow), spot_index(catalog, spot_short),
            out.ok ? 1 : 0);
  return out;
}

}  // namespace dg::gameplay::search
