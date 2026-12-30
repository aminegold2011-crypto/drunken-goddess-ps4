#include "gameplay/rule_contract.h"

#include <array>

namespace dg::gameplay {
namespace {

constexpr std::array<const char*, 4> kStatusNames = {
    "native_resolved", "data_resolved", "partially_resolved", "unresolved"};

void append_json_string(std::string& out, std::string_view value) {
  out.push_back('"');
  for (char ch : value) {
    switch (ch) {
      case '"':
        out += "\\\"";
        break;
      case '\\':
        out += "\\\\";
        break;
      case '\b':
        out += "\\b";
        break;
      case '\f':
        out += "\\f";
        break;
      case '\n':
        out += "\\n";
        break;
      case '\r':
        out += "\\r";
        break;
      case '\t':
        out += "\\t";
        break;
      default:
        if (static_cast<unsigned char>(ch) < 0x20) {
          constexpr char kHex[] = "0123456789abcdef";
          out += "\\u00";
          out.push_back(kHex[(static_cast<unsigned char>(ch) >> 4) & 0xF]);
          out.push_back(kHex[static_cast<unsigned char>(ch) & 0xF]);
        } else {
          out.push_back(ch);
        }
        break;
    }
  }
  out.push_back('"');
}

constexpr const char* kScoringUnresolvedEvidence =
    "docs/gameplay/scoring.md unresolved table; analysis/gameplay/scoring.json "
    "hypotheses; src/gameplay/scoring.cpp unresolved_mechanics()";
constexpr const char* kSearchUnresolvedEvidence =
    "docs/gameplay/search_mode.md unresolved table; "
    "src/gameplay/search_collection.cpp unresolved_mechanics()";

const std::vector<RuleContract>& build_contracts() {
  static const std::vector<RuleContract> contracts = {
      // ---------------------------------------------------------------------
      // Fam trick cut-in flow (CS_Battle_FamRule_CutIn)
      // ---------------------------------------------------------------------
      {"fam.cutin.combiner", "fam",
       "Fam skill item category pair -> EBCS_FamTrickCutIn",
       RuleStatus::NativeResolved, "0x144DCE340",
       "dg::gameplay::fam::combine_fam_trick_cutin_categories "
       "(src/gameplay/fam_trick_rules.cpp)",
       "direct disassembly 0x144DCE340 (first two non-null item bytes at "
       "+0x154; 2-item exactly-one-None => None; unsigned min/max pair table; "
       "single/missing slot generic path); tools/gameplay/fam_b17_probe.py; "
       "docs/gameplay/fam_runtime.md#22",
       ""},
      {"fam.cutin.entry_condition", "fam",
       "BCS_ChobiCondition_FamTrickCutIn evaluation",
       RuleStatus::NativeResolved, "0x144D91840; 0x144D61630",
       "dg::gameplay::fam::eval_fam_trick_cutin_condition "
       "(src/gameplay/fam_trick_rules.cpp)",
       "direct disassembly 0x144D91840 (call 0x144DCE340, Value byte +0x39, Op "
       "byte +0x38, comparator 0x144D61630 jump table ops 0..5 = "
       "Equal/NotEqual/Less/LessOrEqual/Greater/GreaterOrEqual, out-of-range "
       "false); ctor 0x144D91800 defaults Op=Equal, Value=None; script export "
       "31 serializes no condition properties; tools/gameplay/fam_b17_probe.py",
       ""},
      {"fam.cutin.table_level_condition", "fam",
       "BCS_ChobiCondition_FamTableLevel evaluation",
       RuleStatus::NativeResolved, "0x144D91720; 0x14448D300",
       "dg::gameplay::fam::eval_fam_table_level_condition "
       "(src/gameplay/fam_trick_rules.cpp)",
       "direct disassembly 0x144D91720 (compare subsystem table level with "
       "Value dword +0x3c via 0x14448D300 signed 32-bit ops 0..5); ctor "
       "0x144D916e0 default Op=Equal with serialized Value=4 for the trailing "
       "root If; switch default combo If serializes Op=GreaterOrEqual Value=4; "
       "tools/gameplay/fam_b17_probe.py",
       ""},
      {"fam.cutin.sound_select", "fam",
       "Cut-in switch sound selection",
       RuleStatus::DataResolved, "-",
       "FamTrickFlow::select_sound; "
       "dg::gameplay::fam::select_fam_trick_cutin_sound",
       "analysis/gameplay/event_scripts_decoded.json "
       "/Game/Bacchus/EventScript/Battle/CS_Battle_FamRule_CutIn exports 3-7, "
       "14-17, 32 (cases Bottle/Rule/Card -> single SE; default case combo If "
       "FamTableLevel >= 4 -> FemmeTrick_Combo2 else Combo1)",
       ""},
      {"fam.cutin.sequence", "fam", "Trick cut-in sequence construction",
       RuleStatus::DataResolved, "-",
       "dg::gameplay::fam::build_trick_cutin_sequence "
       "(src/gameplay/fam_runtime.cpp)",
       "CS_Battle_FamRule_CutIn exports 36 (root order), 35 (Wait 0.33 s), 31 "
       "(entry If: Then PlayFullscreenMovie, Else Switch + PlayFamTrickCutIn), "
       "34/17 (switch), 33 (trailing If -> PlayFamAnim Idle_C_06_Loop "
       "wait=false); native condition rules above",
       ""},
      {"fam.cutin.inputs", "fam",
       "Runtime inputs to the cut-in conditions (selected items, table level)",
       RuleStatus::Unresolved, "-",
       "FamTrickCutInRequest{selected_categories, table_level}",
       "tools/gameplay/fam_b17_probe.py and docs/gameplay/fam_runtime.md "
       "gaps: computed EBCS_FamTrickCutIn and current FamTableLevel callers "
       "not traced through gameplay/save-data paths",
       "Locate PlayFamTrickCutIn / table-level callers and verify which "
       "selected skill items (and null slots) feed the combiner in each "
       "battle flow."},
      {"fam.deck.runtime_composition", "fam",
       "DA_FamSkillItem_Deck runtime composition",
       RuleStatus::Unresolved, "-", "-",
       "fam_runtime_manifest gaps; DA_FamSkillItem_Deck has 20 empty slots",
       "Runtime deck composition/draw source is not present in the cooked "
       "template asset."},
      {"fam.sequence.playback_semantics", "fam",
       "Blueprint animation playback/interrupt/loop semantics",
       RuleStatus::Unresolved, "-",
       "FamSequencePlayer deterministic reconstruction",
       "fam_runtime_manifest gaps; Blueprint bytecode is not decompiled",
       "Decompile animation object Blueprints and verify replay/interrupt/loop "
       "priority order against the original runtime."},

      // ---------------------------------------------------------------------
      // Scoring / result
      // ---------------------------------------------------------------------
      {"scoring.U01", "scoring", "GetCumulativeXPTable arithmetic",
       RuleStatus::NativeResolved, "0x144D1EAC0; 0x144E0A7B0",
       "dg::gameplay::scoring::native_cumulative_xp_table; "
       "resolve_cumulative_xp_table (src/gameplay/scoring.cpp)",
       "direct disassembly 0x144E0A7B0: loops level 1..GetMaxPlayerLevel, "
       "fetches each DT_PlayerLevelStatus row, reads row+0x8 normal or row+0xc "
       "for Hard when >=0 else row+0x8, accumulates running prefix sum into "
       "the returned array; matches H1 arrays (Normal max 1372, Hard max 1934); "
       "thunk 0x144D1EAC0",
       ""},
      {"scoring.U02", "scoring", "GetMaxPlayerLevel",
       RuleStatus::NativeResolved, "0x144D20150; 0x144E0B670; CDO 0x144D0F1C0",
       "dg::gameplay::scoring::native_max_player_level; max_player_level; "
       "GrowthGauge(..., max_level_override)",
       "direct disassembly 0x144E0B670: base = PlayerLevelDataTable row count "
       "(RowMap at +0x30 via 0x1427e04a0/0x142196250), fallback 20 when "
       "subsystem+0x2d8 is null; clamp base >= 1; if rule+0x180 >= 1 return "
       "min(base, override); agent-25 p07 CDO dump 0x144D0F1C0 identifies "
       "+0x180 as MainGameRuleDataAsset.MaxPlayerLevelOverride with CDO 0; "
       "thunk 0x144D20150",
       ""},
      {"scoring.U03", "scoring", "Battle XP grant and Hard XPMultiplier",
       RuleStatus::Unresolved, "-", "ScoringHooks::xp_multiplier; battle_xp_grant",
       kScoringUnresolvedEvidence,
       "AddBattleXP result and whether un-serialized XPMultiplier applies."},
      {"scoring.U04", "scoring", "Level param rows and diff contents",
       RuleStatus::Unresolved, "-",
       "ScoringHooks::level_params; level_up_param_diff; "
       "level_param_display_key",
       kScoringUnresolvedEvidence,
       "GetLevelParams / GetLevelUpParamDiff native return contents."},
      {"scoring.U05", "scoring", "LP column interpretation",
       RuleStatus::Unresolved, "-", "ScoringHooks::resolve_lp",
       kScoringUnresolvedEvidence,
       "Decide whether raw LP column is additive delta or absolute value."},
      {"scoring.U06", "scoring", "Difficulty preview and invalid raw enum",
       RuleStatus::Unresolved, "-", "ScoringHooks::difficulty_preview",
       kScoringUnresolvedEvidence,
       "BCS_DifficultySelectDialog preview arithmetic and invalid enum "
       "fallback."},
      {"scoring.U07", "scoring", "Seven un-serialized HardModifiers fields",
       RuleStatus::Unresolved, "-", "ScoringHooks::hard_modifier_value",
       kScoringUnresolvedEvidence,
       "CDO defaults for the seven un-serialized HardModifiers fields."},
      {"scoring.U08", "scoring", "Victory coin reward and AddCoin multipliers",
       RuleStatus::Unresolved, "-",
       "ScoringHooks::victory_coin_reward; apply_coin_multipliers",
       kScoringUnresolvedEvidence,
       "CalcVictoryCoinReward composition and AddCoin/FamRule multipliers."},
      {"scoring.U09", "scoring", "CalcDrinkDeckBonus OutBonusResult",
       RuleStatus::Unresolved, "-", "ScoringHooks::deck_bonus_result",
       kScoringUnresolvedEvidence,
       "Native composition of OutSumAlcohol/OutSpecialDrinkCount/factor."},
      {"scoring.U10", "scoring", "Overkill predicate and OverkillBonus widget",
       RuleStatus::Unresolved, "-", "ScoringHooks::overkill_predicate",
       kScoringUnresolvedEvidence,
       "FamOverkill threshold strictness and WB_OverkillBonus runtime."},
      {"scoring.U11", "scoring", "Un-serialized MainGameRule/GameLevel fields",
       RuleStatus::Unresolved, "-", "-", kScoringUnresolvedEvidence,
       "CDO defaults of declared but un-serialized rule/level properties."},
      {"scoring.U12", "scoring", "WB_Coin tick clamp and End animation",
       RuleStatus::Unresolved, "-", "ScoringHooks::coin_tick",
       kScoringUnresolvedEvidence,
       "Clamp argument order and PingPong 2x End intent."},
      {"scoring.U13", "scoring", "Board score CountUpPlayRate algebra",
       RuleStatus::Unresolved, "-", "ScoringHooks::board_play_rate",
       kScoringUnresolvedEvidence,
       "Exact play-rate formula and AlcoholUpdateEffectDuration."},
      {"scoring.U14", "scoring", "AddCoinBattleWin / HideCoinUI draw-lose flow",
       RuleStatus::Unresolved, "-", "-", kScoringUnresolvedEvidence,
       "Blueprint command graphs and draw/lose coin consequences."},
      {"scoring.U15", "scoring", "Game level index and AdvanceCondition",
       RuleStatus::Unresolved, "-", "ScoringHooks::level_advance",
       kScoringUnresolvedEvidence,
       "Missing LevelIndex and exact advance-condition semantics."},
      {"scoring.U16", "scoring", "ResolveRetryButtonText and IsLevelUpOnly",
       RuleStatus::Unresolved, "-", "ScoringHooks::resolve_retry_text",
       kScoringUnresolvedEvidence,
       "Native retry-label resolver and IsLevelUpOnly semantics."},
      {"scoring.U17", "scoring", "Difficulty save-field discrepancy",
       RuleStatus::Unresolved, "-", "-", kScoringUnresolvedEvidence,
       "Reconcile save_schema.json vs native Difficulty property."},
      {"scoring.U18", "scoring", "Signed number and coin change label format",
       RuleStatus::Unresolved, "-", "ScoringHooks::format_signed_number",
       kScoringUnresolvedEvidence,
       "MakeSignedNumberText and zero/negative coin label selection."},
      {"scoring.U19", "scoring", "Trick rank threshold evaluation",
       RuleStatus::Unresolved, "-",
       "ScoringHooks::trick_rank_thresholds; trick_rank",
       kScoringUnresolvedEvidence,
       "OffsetFromAlcoholMax thresholds and active-rank selection."},
      {"scoring.U20", "scoring", "Runtime audio/order confirmation",
       RuleStatus::Unresolved, "-", "-", kScoringUnresolvedEvidence,
       "Broadcast/SE stop ordering and skip-path playback confirmation."},

      // ---------------------------------------------------------------------
      // Search mode / collection
      // ---------------------------------------------------------------------
      {"search.U01", "search", "CanResumeSearch/SearchResumed state semantics",
       RuleStatus::Unresolved, "0x144D1CD00; 0x144E181A0",
       "search::RuleHooks::can_resume_search",
       "direct disassembly 0x144E181A0: getter 0x144E1A2A0 -> object+0x3d8 -> "
       "int+0x28 >= 7 and byte+0x280 != 0; fields not yet mapped to save/search "
       "state; docs/gameplay/search_mode.md unresolved table; "
       "src/gameplay/search_collection.cpp unresolved_mechanics()",
       "Map object+0x3d8 / +0x28 / +0x280 to SearchState or SaveGame fields and "
       "verify pause/resume transitions."},
      {"search.U02", "search", "Soul draw RNG and weight formula",
       RuleStatus::Unresolved, "-",
       "search::RuleHooks::soul_draw_weight; sample_souls",
       kSearchUnresolvedEvidence,
       "DrawSeriesID/DrawWeight weighted sampling without replacement."},
      {"search.U03", "search", "Omitted AppearOn default and fixed spots",
       RuleStatus::Unresolved, "-", "search::RuleHooks::soul_eligible",
       kSearchUnresolvedEvidence,
       "EBCS_SoulSearchResult enum default and soul mount wiring."},
      {"search.U04", "search", "RequiredSoulIDs and special-drink condition",
       RuleStatus::Unresolved, "-",
       "search::RuleHooks::required_soul_satisfied",
       kSearchUnresolvedEvidence,
       "Ownership vs ever-acquired chain semantics and special-drink count."},
      {"search.U05", "search", "Rabbit once-per-rabbit reward/memo gating",
       RuleStatus::Unresolved, "-",
       "search::RuleHooks::rabbit_reward_allowed; rabbit_has_memo",
       kSearchUnresolvedEvidence,
       "RabbitHasMemo source and repeated-execution behavior."},
      {"search.U06", "search", "SetFamInRoom/SetPlayerInFamRoom commands",
       RuleStatus::Unresolved, "-", "-", kSearchUnresolvedEvidence,
       "Argumentless command semantics and call sites."},
      {"search.U07", "search", "IMC input modifier parameters",
       RuleStatus::Unresolved, "-", "-", kSearchUnresolvedEvidence,
       "DeadZone/Scalar/LookSettings modifier property values."},
      {"search.U08", "search", "Targeting geometry and front/side/occlusion",
       RuleStatus::Unresolved, "-", "search::RuleHooks::front_facing_ok",
       kSearchUnresolvedEvidence,
       "Targeting filter task bodies, trace geometry and 50 deg front yaw."},
      {"search.U09", "search", "Search availability counter semantics",
       RuleStatus::Unresolved, "-", "-", kSearchUnresolvedEvidence,
       "MaxSearchAvailableCount/Denominator consumer and count updates."},
      {"search.U10", "search", "AdvanceChallengeRounds count and coin cost",
       RuleStatus::Unresolved, "-", "search::RuleHooks::challenge_advance",
       kSearchUnresolvedEvidence,
       "Rounds advanced and coin deduction for 5/10-ahead branches."},
      {"search.U11", "search", "SelfDestruct/EscapeSpecialSouls/CheckSkillItem",
       RuleStatus::Unresolved, "-", "-", kSearchUnresolvedEvidence,
       "Consumers of MainGameRule fields and effect aggregation."},
      {"search.U12", "search", "Blueprint Kismet bytecode not disassembled",
       RuleStatus::Unresolved, "-", "-", kSearchUnresolvedEvidence,
       "BP_Player_Search/InteractObjectReward/Rabbit/GASearchMode bytecode "
       "bodies."},
      {"search.U13", "search", "Data_PlayerSearch float payload",
       RuleStatus::Unresolved, "-", "-", kSearchUnresolvedEvidence,
       "Decode PropertyBag MoveSpeed/CameraRotationSpeedRate values."},
      {"search.U14", "search", "Missing CS_EVENT_060_00 and T_SRS_G_NoGradient",
       RuleStatus::Unresolved, "0x144d90f80 -> 0x144480680", "-",
       "direct disassembly 0x144d90f80 (DemoBuild Evaluate) is a jmp to "
       "0x144480680 (xor al,al; ret) so DemoBuild() is always false in the "
       "shipping build; T_SRS_G_NoGradient is a shipped 512x1 white Texture2D "
       "(bundle[1371]) bound to all 14 gradient slots of "
       "MI_PP_SRSOutline_Search and MI_PP_SRSOutline; CS_EVENT_060_00 is "
       "absent from the IoStore package catalogue, the real script is "
       "CS_EVENT_060_01, and the dangling gated reference exists only in "
       "CS_Serach_ConfirmFinishSearch case0 (DemoBuild + HasKey(KEY_GOLD)); "
       "docs/gameplay/search_mode.md U14; #p59/#p40 findings",
       "SearchState::demo_build and StoolBranch::Event060DemoGoldMissing are "
       "still exposed as synthetic branch inputs in search_collection and "
       "event_runtime condition providers; replace them with the native "
       "constant-false DemoBuild predicate and drop the unreachable missing "
       "CS_EVENT_060_00 path in the search asset/branch refactor (p59/p40)."},
      {"search.U15", "search", "Level 3 bRequireScriptApproval gate",
       RuleStatus::Unresolved, "-",
       "search::RuleHooks::level_script_approved",
       kSearchUnresolvedEvidence,
       "Locate approval-state writer in EVENT_120/EVENT_200/Blueprints."},
      {"search.U16", "search", "Unresolved Base FText placeholders",
       RuleStatus::Unresolved, "-", "-", kSearchUnresolvedEvidence,
       "Whether placeholder tokens are resolved at runtime by localization."},
      {"search.U17", "search", "ResultIndex and propertyless defaults",
       RuleStatus::Unresolved, "-", "-", kSearchUnresolvedEvidence,
       "Condition class defaults for ResultIndex/GameLevel/RemainLife."},
      {"search.U18", "search", "No-DataAsset Reward actors / Rabbit sharing",
       RuleStatus::Unresolved, "-", "-", kSearchUnresolvedEvidence,
       "Native/Blueprint handling for the 9 reward actors without data assets."},
      {"search.U19", "search", "GrantOnFamDefeatedBy key-item hook",
       RuleStatus::Unresolved, "-", "-", kSearchUnresolvedEvidence,
       "Battle reward handler wiring for skill 9 key-item grant."},
      {"search.U20", "search", "Level-start key loss / win-count key return",
       RuleStatus::Unresolved, "-", "-", kSearchUnresolvedEvidence,
       "GameMode transition timing for key item loss and return."},
      {"search.U21", "search", "Bar talk dialogue lines and localization",
       RuleStatus::Unresolved, "-", "-", kSearchUnresolvedEvidence,
       "Per-line dialogue table generation and non-en/ja localization."},
  };
  return contracts;
}

}  // namespace

const char* rule_status_name(RuleStatus status) {
  const auto index = static_cast<std::size_t>(status);
  return index < kStatusNames.size() ? kStatusNames[index] : "unknown";
}

const std::vector<RuleContract>& rule_contracts() { return build_contracts(); }

const RuleContract* find_rule_contract(std::string_view id) {
  for (const RuleContract& contract : rule_contracts()) {
    if (contract.id == id) {
      return &contract;
    }
  }
  return nullptr;
}

std::string rule_contracts_json() {
  std::string out = "{\"schema\":\"dgps4.rule-contracts.v1\",\"rules\":[";
  bool first = true;
  for (const RuleContract& contract : rule_contracts()) {
    if (!first) {
      out.push_back(',');
    }
    first = false;
    out.push_back('{');
    out += "\"id\":";
    append_json_string(out, contract.id);
    out += ",\"module\":";
    append_json_string(out, contract.module);
    out += ",\"title\":";
    append_json_string(out, contract.title);
    out += ",\"status\":";
    append_json_string(out, rule_status_name(contract.status));
    out += ",\"native_va\":";
    append_json_string(out, contract.native_va);
    out += ",\"implementation\":";
    append_json_string(out, contract.implementation);
    out += ",\"evidence\":";
    append_json_string(out, contract.evidence);
    out += ",\"remaining_unknown\":";
    append_json_string(out, contract.remaining_unknown);
    out.push_back('}');
  }
  out += "]}";
  return out;
}

std::vector<std::size_t> rule_contract_status_counts() {
  std::vector<std::size_t> counts(kStatusNames.size(), 0);
  for (const RuleContract& contract : rule_contracts()) {
    const auto index = static_cast<std::size_t>(contract.status);
    if (index < counts.size()) {
      ++counts[index];
    }
  }
  return counts;
}

}  // namespace dg::gameplay
