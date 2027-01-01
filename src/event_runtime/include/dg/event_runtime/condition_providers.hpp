// EventScript runtime condition providers (task r14, clean-room).
//
// The r02 ScriptVm evaluates the three core CBS_Condition_* classes natively
// and delegates every BCS_ChobiCondition_* predicate to
// ConditionContext::evaluator (the VM applies the common bNegate flag after
// the evaluator returns). This module supplies that evaluator:
//
//   * RuntimeState joins the completed gameplay modules used by the runtime:
//       - g03 dg::gameplay::search::SearchState  (search / level / challenge)
//       - r28 dg::save::ProfileSave             (collection / flags)
//       - r28 dg::save::ChallengeSave           (challenge persistence)
//       - BattleConditionState                  (battle-round snapshot overlay)
//   * RuntimeStateConditionProvider implements all 38 decoded
//     BCS_ChobiCondition_* predicates observed in analysis/gameplay/
//     story_bundle.json (367 condition exports / 41 classes total).
//   * ConditionEvaluator chains pluggable providers (mocks or overrides first,
//     then the RuntimeState provider) and returns a ConditionContext::evaluator
//     callback for ScriptVm.
//
// Helper functions bridge the done r03 / g01 / g02 / g04 modules into the
// runtime snapshot (level win advance checks, fam skill cut-in categories,
// FamRuleDef alcohol requirement and g02 overkill evaluation) so the
// predicates are exercised with real data.
#pragma once

#include <cstdint>
#include <functional>
#include <map>
#include <memory>
#include <optional>
#include <string>
#include <string_view>
#include <vector>

#include "dg/save/gameplay.hpp"
#include "dg/story/vm.hpp"
#include "gameplay/growth_widget_state.h"
#include "gameplay/scoring.h"
#include "gameplay/search_collection.h"

namespace dg::gameplay::data {
struct GameLevelData;
struct GameplayBundle;
}  // namespace dg::gameplay::data

namespace dg::gameplay::fam {
struct FamManifest;
}  // namespace dg::gameplay::fam

namespace dg::gameplay::bar {
struct RulesCatalog;
}  // namespace dg::gameplay::bar

namespace dg::event_runtime {

using Json = story::Json;

// Battle-round / presentation snapshot not stored in the r28 save schema.
// Each flag corresponds to one decoded Chobi predicate; see
// evaluate_runtime_condition() for the exact mapping.
struct BattleConditionState {
  bool after_retry = false;                  // AfterRetry
  bool level_advanced = false;               // LevelAdvanced
  bool advance_condition_met_on_win = false; // AdvanceConditionMetOnWin
  bool fam_overkill = false;                 // FamOverkill
  bool fam_retreat_on_win = false;           // FamRetreatOnWin
  bool key_item_spit_on_win = false;         // KeyItemSpitOnWin
  bool key_items_return_on_win = false;      // KeyItemsReturnOnWin
  bool fam_defeat_sealed_on_cheer = false;   // FamDefeatSealedOnCheer
  bool trick_overuse = false;                // TrickOveruse
  bool soul_endures_recall = false;          // SoulEnduresRecall
  bool has_escape_special_soul = false;      // HasEscapeSpecialSoul
  bool current_turn = false;                 // CurrentTurn
  int current_phase = 0;                     // CurrentPhase (0..4)
  int fam_alcohol_percent = 0;               // FamAlcoholPercent numerator
  // [inferred] The only extracted RequiredFamAlcoholPercent value is 50 on
  // DA_FamSkillItem_0006 (r03 bundle); the native default threshold was not
  // decoded, so it is an explicit configurable runtime field.
  int fam_alcohol_percent_threshold = 50;
  // Normalized EBCS_FamTrickCutIn category ("Bottle", "Rule", "Card", double
  // variants, or "" / "None" when no cut-in is pending). Derived with
  // apply_fam_skill_cutin() from the r03 bundle or g04 manifest.
  std::string fam_trick_cut_in;
};

// Transient audio playback snapshot updated by RuntimeAudioService from the
// decoded PlayBGM/StopBGM/PlaySE/SetBGMVolume command events (VM payloads in
// src/story/src/vm.cpp handle_play_bgm/stop_bgm/play_se/set_bgm_volume).
// Not part of the r28 save schema; has_bgm_volume distinguishes an explicit
// decoded Volume property from an omitted one (the SetBGMVolume CDO default
// was not decoded). RuntimeAudioService still applies set_challenge_bgm_level
// to RuntimeState.search/challenge as before.
struct RuntimeAudioState {
  std::string current_bgm;  // last play_bgm sound_path; cleared by stop_bgm
  bool has_bgm_volume = false;
  double bgm_volume = 0.0;  // last explicit set_bgm_volume volume
  std::string last_se;      // last play_se sound_path
  int bgm_plays = 0;
  int bgm_stops = 0;
  int se_plays = 0;
  int bgm_volume_sets = 0;
};

// Transient presentation snapshot updated by RuntimePresentationService from
// the decoded ShowEnding/HideEnding commands (BCS_ChobiCommand_ShowEnding
// 0x144d86610 / HideEnding 0x144d7f010; EndingPresentation and HideEndingSpec
// in gameplay/native_script_effects.h), FadeIn/FadeOut events, the three
// decoded growth-widget commands (ShowGrowthScreen 0x144d86f30 /
// ShowGrowthScreenLeftOnly virtual slot +0x2e8 0x144d872c0 / ShowLevelUp
// 0x144d890b0 -> gameplay::GrowthWidgetState, fresh WB_GameOver_C per command),
// and the four decoded BP_ChobiCommand_*_C command classes (fix12 P03-C
// B_BP_BYTECODE). Not part of the r28 save schema.
//
// BP command wiring: the typed bp_addcoinbattlewin / bp_hidecoinui /
// bp_showselectglassguide / bp_hideselectglassguide events emitted by
// ScriptVm::emit_bp_event carry the recovered Kismet execution result for the
// BpExecutionContext (src/story/src/recovered_core_handlers.cpp). Widget
// visibility changes only when widget_action_invoked is true and the action
// name matches the decoded ubergraph call:
//   * AddCoinBattleWin: sync path calls WB_MainGame_C[0].Pop Coin UI
//     (pc 310) then schedules Delay(0.5) at pc 346 and suspends; the latent
//     resume (pc 26..136) calls CalcVictoryCoinReward then AddCoin(reward).
//     The resume event carries latent_resume_ran=true and the reward fields.
//   * HideCoinUI: Array_IsNotEmpty guard (pc 88/139) then Out Coin UI
//     (pc 208); empty path skips the call.
//   * Show/HideSelectGlassGuide: same guard then SelectGlassGuide.StartIn()
//     / StartOut() (pc 208); no widgets or null SelectGlassGuide skips it.
struct RuntimePresentationState {
  bool ending_visible = false;
  int ending_shows = 0;
  int ending_hides = 0;
  std::string ending_heading_key;
  std::string ending_name_key;
  std::string ending_voice_key;
  std::string ending_image_path;
  // ShowEnding FadeSeconds and HideEnding FadeSeconds are separate decoded
  // properties (BCS_ChobiCommand_ShowEnding 0x144d86610 /
  // BCS_ChobiCommand_HideEnding 0x144d7f010). Keeping them in distinct fields
  // prevents HideEnding from overwriting the show fade when a script uses
  // different values (fix12 helper agent-49, from agent-20 R2-3 review).
  double ending_fade_seconds = 0.0;       // ShowEnding FadeSeconds
  double ending_hide_fade_seconds = 0.0;  // HideEnding FadeSeconds
  double ending_keep_back_seconds = 0.0;
  bool faded_out = false;
  int fade_ins = 0;
  int fade_outs = 0;
  double last_fade_seconds = 0.0;

  // BP_ChobiCommand_*_C widget command state (transient).
  bool coin_ui_visible = false;
  int coin_ui_pops = 0;       // Pop Coin UI invoked (pc 310)
  int coin_ui_pop_skips = 0;  // no WB_MainGame_C widget / OOB Array_Get
  int coin_ui_outs = 0;       // Out Coin UI invoked (pc 208)
  int coin_ui_out_skips = 0;  // Array_IsNotEmpty false / empty path
  bool select_glass_guide_visible = false;
  int select_glass_guide_shows = 0;  // SelectGlassGuide.StartIn invoked
  int select_glass_guide_hides = 0;  // SelectGlassGuide.StartOut invoked
  int select_glass_guide_skips = 0;  // no widget or null SelectGlassGuide

  // AddCoinBattleWin latent lifecycle: Delay(0.5) suspension is pending
  // until the latent_resume_ran event runs CalcVictoryCoinReward / AddCoin.
  // Rewards are recorded here only; search/profile coin balances are owned
  // by RuntimeGameplayService (typed add_coin) and MainGameSession
  // (award_victory_coin), so applying them again here would double-award.
  bool victory_coin_pending = false;
  double victory_coin_delay_seconds = 0.0;
  int victory_coin_resumes = 0;
  int victory_coin_reward_computes = 0;
  int victory_coin_add_invocations = 0;
  int64_t last_victory_coin_reward = 0;
  int64_t victory_coin_reward_total = 0;

  // fix12 P03-C decoded growth-widget command state (ShowGrowthScreen /
  // ShowGrowthScreenLeftOnly / ShowLevelUp). Each decoded command creates a
  // fresh WB_GameOver_C, so is_level_up_only (+0x328), retry_override_key
  // (+0x330) and retry_hidden (+0x340) are reconfigured from scratch on every
  // command; resolve_retry_text_key() applies ResolveRetryButtonText
  // 0x144e65ec0 (hidden -> "", non-empty override -> override, else default).
  gameplay::GrowthWidgetState growth_widget;
};

// Transient snapshot of decoded BCS_ChobiCommand_StartSearchMode routing.
// Original wrapper 0x144d74b00 reads cmd+0x98 Win -> arg1 and cmd+0x99
// EventScene -> arg2 (ctor 0x144d74ad0 defaults Win=true, EventScene=false;
// analysis/rev/p15_agent52_startsearchmode_q3.json). SearchMode::Start
// 0x144e200f0 returns RejectedAlreadyActive when [0x1f1] != 0 at entry and
// RejectedArg2 when arg2 != 0, before resolving the subsystem
// (gameplay/native_script_effects.h NativeScriptEffects::start_search_mode).
// `search_active` is the [0x1f1] mirror used by the guard; an EventScene=true
// request (CS_EVENT_000_00 export 29) must not set search_active /
// profile.search.in_progress. Not part of the r28 save schema.
struct RuntimeSearchCommandState {
  int start_requests = 0;
  int started = 0;
  int rejected_already_active = 0;
  int rejected_event_scene = 0;
  bool last_win = true;           // decoded Win (arg1), default true
  bool last_event_scene = false;  // decoded EventScene (arg2), default false
  std::string last_outcome;       // started / rejected_already_active /
                                  // rejected_event_scene
};

// Transient bar-board snapshot updated by the bound runtime services from the
// decoded result-script board/glass commands. Not part of the r28 save schema.
//
// BCS_ChobiCommand_TiltBoard Execute 0x144d74c60 reads cmd byte +0x98 (Reset,
// ctor 0x144d74c30 default 0; schema BoolProperty @0x98 in
// analysis/gameplay/p17_agent36_bcs_state_handlers.json) and calls the board
// actor effect 0x144e42f40 when Reset != 0, else 0x144e428b0:
//   * 0x144e428b0 (Reset=false): when byte [actor+0x6ac] == 0, copies the
//     baseline transform (24 bytes from [[actor+0x3b0]+0x160..0x178], the
//     transform at actor+0x690..0x6a8) and sets [actor+0x6ac] = 1; then
//     zeroes dword [actor+0x6a8], sets [actor+0x6ad] = 1 and applies the
//     saved transform (call 0x14270a4c0 + virtual slot +0x488(1)). A repeated
//     Reset=false while [actor+0x6ac] != 0 does NOT overwrite the baseline.
//   * 0x144e42f40 (Reset=true): only when [actor+0x6ac] != 0 restores the
//     saved transform, clears the word at [actor+0x6ac] (+0x6ac and +0x6ad)
//     and calls virtual slot +0x488(0x144e440d0(actor)); when +0x6ac == 0 the
//     command is a no-op.
// RemoveAllGlasses Execute 0x144d6d3d0 resolves the board object through
// ctx+0x1e8, snapshots the glass TArray at +0x310/+0x318 and destroys every
// valid entry through 0x144dc6a40 (the live array is emptied).
struct RuntimeBoardState {
  bool baseline_saved = false;  // board actor +0x6ac (baseline kept)
  bool tilted = false;          // board actor +0x6ad (tilt applied)
  int tilt_commands = 0;        // Reset=false commands applied
  int baseline_saves = 0;       // tilts that saved the baseline (+0x6ac 0->1)
  int reset_commands = 0;       // Reset=true commands received
  int resets_applied = 0;       // Reset=true with +0x6ac != 0 (restored)
  int reset_noops = 0;          // Reset=true with +0x6ac == 0 (no-op)
  int remove_all_glasses_commands = 0;  // 0x144d6d3d0 executions
  // ShowBoard Execute 0x144d74790 / HideBoard Execute 0x144d72f90: ctors
  // 0x144d74760 / 0x144d72f60 store float Speed (+0x98) = 1.0f
  // (0x3f800000); Execute resolves the board actor [ctx+0x2a8] and invokes
  // its ChobiShowBoard / ChobiHideBoard function (0x144ccbfe0 /
  // 0x144ccbfa0) with that float. An export without an explicit Speed
  // property keeps the ctor 1.0f default.
  int show_board_commands = 0;           // 0x144d74790 executions
  int hide_board_commands = 0;           // 0x144d72f90 executions
  bool visibility_known = false;         // show/hide seen at least once
  bool visible = false;                  // last requested board visibility
  double last_show_board_speed = 0.0;    // effective float passed to ChobiShowBoard
  double last_hide_board_speed = 0.0;    // effective float passed to ChobiHideBoard
};

// Transient dialogue/wait snapshot updated by RuntimeDialogueService from the
// decoded Dialogue (text_key/auto) and Wait-category (wait_next,
// wait_script_time, ...; timed wait_* payloads expose seconds/duration)
// command events. Not part of the r28 save schema.
struct RuntimeDialogueState {
  std::string last_text_key;
  bool last_auto = false;
  int dialogue_lines = 0;
  std::string last_wait_kind;
  double last_wait_seconds = 0.0;
  double total_wait_seconds = 0.0;
  int wait_events = 0;
};

// Live runtime state shared by the condition providers and the concrete
// event services. search carries run/search/challenge/level counters; profile
// carries the canonical collection strings, tips and persisted flags;
// challenge mirrors the r28 challenge save; battle carries the transient
// battle-round snapshot; dialogue/audio/presentation carry transient
// dialogue/wait, playback and ending/fade state applied from decoded script
// events; board carries the transient bar-board tilt/glass command state.
struct RuntimeState {
  gameplay::search::SearchState search;
  save::ProfileSave profile = save::default_profile_save();
  save::ChallengeSave challenge = save::default_challenge_save();
  BattleConditionState battle;
  RuntimeDialogueState dialogue;
  RuntimeAudioState audio;
  RuntimePresentationState presentation;
  RuntimeSearchCommandState search_command;
  RuntimeBoardState board;
  // [inferred] MainGameRule.OneNightEndingCount was not present in the
  // extracted data (analysis/gameplay/scoring.json lists it as unresolved);
  // the runtime treats profile.one_night_count >= threshold as OneNightEnding.
  int one_night_ending_threshold = 1;
  // Bookkeeping for services/tests.
  int challenge_rounds_advanced = 0;
  std::string active_script;
};

// Creates a state with the g03 initial search state (default field values
// when catalog is null; with a catalog, initial state via make_initial_state).
RuntimeState make_runtime_state(const gameplay::search::Catalog* catalog = nullptr);

// r28 save bridges.
void import_profile_save(RuntimeState& state, const save::ProfileSave& profile,
                         const save::ChallengeSave& challenge);
save::ProfileSave export_profile_save(const RuntimeState& state);
save::ChallengeSave export_challenge_save(const RuntimeState& state);
gameplay::search::SearchState export_search_state(const RuntimeState& state);

// Identifier matching used for key item / tip / ending predicates and save
// updates. Matches exact strings, basenames after '/' or '.', enum suffixes
// after ':' and trailing decimal digits for numeric ending identifiers.
bool identifier_matches(std::string_view candidate, std::string_view expected);
bool identifier_list_contains(const std::vector<std::string>& entries,
                              std::string_view expected);
bool identifier_view_list_contains(const std::vector<std::string_view>& entries,
                                   std::string_view expected);
bool ending_list_contains(const std::vector<std::string>& entries, int ending_id);

// r03 / g01 / g02 / g04 bridge helpers exercising the real data modules.
//
// Finds the GameLevelData for 1-based runtime game_level: matches LevelIndex
// when present, else falls back to the asset basename suffix "_NN".
const gameplay::data::GameLevelData* find_runtime_level(
    const gameplay::data::GameplayBundle& bundle, int game_level);

// Recomputes key_items_return_on_win (r03 level_win_returned_key_items) and
// advance_condition_met_on_win (r03 check_level_advance with the runtime owned
// key items, search.level_win_count and script_approved).
bool apply_level_win_rules(RuntimeState& state,
                           const gameplay::data::GameplayBundle& bundle,
                           bool script_approved = false);

// Sets battle.fam_trick_cut_in from the fam skill's cut-in category using the
// r03 bundle or g04 fam manifest. Returns true when the skill was found.
bool apply_fam_skill_cutin(RuntimeState& state,
                           const gameplay::data::GameplayBundle& bundle,
                           int fam_skill_id);
bool apply_fam_skill_cutin(RuntimeState& state,
                           const gameplay::fam::FamManifest& manifest,
                           int fam_skill_id);
#ifdef DG_EVENT_RUNTIME_HAVE_BAR_RULES
// Same cut-in map from the g01 bar rules catalog (FamRuleDef::cut_in_category).
bool apply_fam_skill_cutin(RuntimeState& state,
                           const gameplay::bar::RulesCatalog& catalog,
                           int fam_skill_id);
// Copies g01 FamRuleDef::required_fam_alcohol_percent into
// battle.fam_alcohol_percent_threshold. Returns false (leaving the threshold
// unchanged) when the rule is unknown or declares no RequiredFamAlcoholPercent.
bool apply_fam_rule_alcohol_requirement(RuntimeState& state,
                                        const gameplay::bar::RulesCatalog& catalog,
                                        int fam_rule_id);
#endif

// Evaluates g02 overkill for the Fam actor and stores battle.fam_overkill.
// player_busted is the player's BCS_MainGameStatus byte +0x120 (bBusted):
// IsFamOverkill 0x144df26b0 requires it to be 0, so true forces false.
bool apply_fam_overkill(RuntimeState& state, int fam_intoxication,
                        int fam_alcohol_max,
                        const gameplay::scoring::ScoringHooks& hooks = {},
                        bool player_busted = false);

// Computes integer fam alcohol percent and optional required threshold.
void apply_fam_alcohol_percent(RuntimeState& state, int fam_intoxication,
                               int fam_alcohol_max, int required_percent = 50);

// One condition provider query: full decoded class name + decoded property
// object (may include bNegate; providers MUST return the raw predicate and
// never apply bNegate - the VM does that after the evaluator returns).
struct ConditionQuery {
  std::string_view class_name;
  const Json& properties;
};

class ConditionProvider {
 public:
  virtual ~ConditionProvider() = default;
  virtual const char* name() const = 0;
  // std::nullopt lets the next provider (or VM fallback) handle the class.
  virtual std::optional<bool> evaluate(const ConditionQuery& query) const = 0;
};

// Evaluates one condition class against RuntimeState. Returns std::nullopt for
// classes it does not own (core CBS_Condition_* and unknown names).
std::optional<bool> evaluate_runtime_condition(const RuntimeState& state,
                                               std::string_view class_name,
                                               const Json& properties);

class RuntimeStateConditionProvider final : public ConditionProvider {
 public:
  explicit RuntimeStateConditionProvider(const RuntimeState* state)
      : state_(state) {}
  const char* name() const override { return "runtime_state"; }
  std::optional<bool> evaluate(const ConditionQuery& query) const override;

 private:
  const RuntimeState* state_;
};

// Small mock provider for tests/host overrides: answers configured classes and
// records every queried class name.
class MockConditionProvider final : public ConditionProvider {
 public:
  explicit MockConditionProvider(std::string provider_name = "mock")
      : name_(std::move(provider_name)) {}
  const char* name() const override { return name_.c_str(); }
  void set_answer(std::string class_name, bool answer) {
    answers_[std::move(class_name)] = answer;
  }
  void clear() {
    answers_.clear();
    queries_.clear();
  }
  const std::vector<std::string>& queries() const { return queries_; }
  std::optional<bool> evaluate(const ConditionQuery& query) const override;

 private:
  std::string name_;
  std::map<std::string, bool, std::less<>> answers_;
  mutable std::vector<std::string> queries_;
};

// Returns the 38 BCS_ChobiCondition_* class names implemented by the runtime
// provider (sorted, deterministic).
const std::vector<std::string>& runtime_condition_classes();

// Callback type matching ConditionContext::evaluator in dg/story/vm.hpp.
using ConditionCallback =
    std::function<std::optional<bool>(const std::string&, const Json&)>;

class ConditionEvaluator {
 public:
  struct Stats {
    int handled = 0;
    int unhandled = 0;
    std::map<std::string, int> handled_by_class;
  };

  void add_provider(std::shared_ptr<ConditionProvider> provider);
  // Convenience: append the RuntimeState-backed provider for `state`.
  void set_state(RuntimeState& state);
  std::optional<bool> evaluate(std::string_view class_name,
                               const Json& properties) const;
  // Returns the callback to install on ConditionContext::evaluator.
  ConditionCallback callback();
  const Stats& stats() const { return stats_; }
  void reset_stats() { stats_ = Stats{}; }
  const std::vector<std::shared_ptr<ConditionProvider>>& providers() const {
    return providers_;
  }

 private:
  std::vector<std::shared_ptr<ConditionProvider>> providers_;
  mutable Stats stats_;
};

}  // namespace dg::event_runtime
