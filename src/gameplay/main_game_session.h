// Drunken Goddess Reflux PS4 port - recovered main-game session controller
// (p86 owner conformance pass; originally r15).
//
// Implements the main-game state machine recovered from the shipping build
// (analysis/gameplay/state_machine.json + docs/gameplay/state_machine.md and
// docs/gameplay/session_controller.md): 22 BCS_MainGameStateAbility states
// installed on the d08 StateMachine, plus the LV_Sandbox_MainGame map entry
// flow (G06-G08) and the StartGamePhase -> Start link (G09).
//
// Design boundaries (task r15 / p86):
//   * This module does NOT re-implement the r14 story/script VM.  Scripts named
//     by the recovered scripts (CS_Battle_*, CS_EVENT_*, CS_Search_Continue, ...)
//     are dispatched through the ScriptRunner service so r14's ScriptVm adapter
//     can run them.
//   * This module does NOT own the r11 title/boot flow.  WB_Title actions are
//     summarized by begin_new_game_from_title() / begin_continue_from_title()
//     and the map-entry parser parse_map_entry_options().
//   * Recovered p07/p16 scoring/result logic comes from scoring.{h,cpp} and
//     scoring_recovered.{h,cpp} (victory coin U08, growth/retry U16, FX/XP);
//     this module never re-derives those formulas.
//   * Remaining policy-gated branches are isolated behind SessionPolicies or a
//     service interface with explicit confidence and policy names. The only
//     remaining hypotheses are: T06 player_glass_reselect, T08 both_glass_selected
//     dynamic-class policy, T10 should_launch_cheer, T19 coin_flip_bartender_first,
//     T23-T25 bust_player_decision LP==0 branch, T27 BustBoth terminal resume,
//     T29 ending trigger, G09 start_game_phase and G13 debug shortcut; T12/T13
//     fast-path/accept predicates remain policy-gated until probed.
//   * Pure drink rules come from the g01 bar/drink module (bar_rules.h) and the
//     recovered scoring module (scoring.h); no formulas are re-derived here.
//
// Subsystem mirrors (BCS_MainGameSubsystem fields, analysis I5) live in
// SessionContext so UI/r14 adapters can observe them without touching state
// internals.
#pragma once

#include <array>
#include <cstddef>
#include <cstdint>
#include <functional>
#include <map>
#include <memory>
#include <optional>
#include <string>
#include <string_view>
#include <vector>

#include "core/event.h"
#include "core/state_machine.h"
#include "gameplay/bar_rules.h"
#include "gameplay/growth_widget_state.h"
#include "gameplay/retry_save_state.h"
#include "gameplay/scoring.h"

namespace dg::gameplay::session {

// ---------------------------------------------------------------------------
// Event ids (gameplay range 1000+, d08 event.h; core menu events reused)
// ---------------------------------------------------------------------------

namespace session_events {

// Gameplay tags broadcast by the recovered abilities (b05 evidence).
inline constexpr dg::core::EventType kShuffleStart = 1000;      // ShuffleDrinksOnBoard K[76] @2893
inline constexpr dg::core::EventType kShuffleEnd = 1001;        // ShuffleDrinksOnBoard K[5] @130
inline constexpr dg::core::EventType kSkillMovieEnd = 1002;     // SelectTrickCard K[224] @5709
inline constexpr dg::core::EventType kGlassSelected = 1003;     // SelectGlassPlayer K[61] @2256
inline constexpr dg::core::EventType kGlassSelectedFam = 1004;  // SelectGlassBartender K[28] @711
inline constexpr dg::core::EventType kGlassReturnToDeck = 1005; // Cheer K[25] @881
inline constexpr dg::core::EventType kTurnEnd = 1006;           // SelectedGlassBoth/BustPlayer/BustBartender
inline constexpr dg::core::EventType kDrank = 1007;             // Cheer K[27] @979
inline constexpr dg::core::EventType kCoinFlipFinish = 1008;    // CoinFlip K[69] @2182
inline constexpr dg::core::EventType kCoolOffFinish = 1009;     // SuggestChangeRules K[178] / ReduceAlcohol K[17]
inline constexpr dg::core::EventType kSkillItemHovered = 1010;  // ChoiseSkillItem K[27] / BustBartender K[228]
inline constexpr dg::core::EventType kSkillItemUnHovered = 1011; // BustBartender K[100] @2840
inline constexpr dg::core::EventType kSkillItemSelected = 1012; // ChoiseSkillItem K[132] / BustBartender K[283]

// BP_PlayerController_MainGame forwarded input messages (b05 map_entry step 2).
inline constexpr dg::core::EventType kInputNext = 1013;
inline constexpr dg::core::EventType kInputDown = 1014;
inline constexpr dg::core::EventType kInputUp = 1015;
inline constexpr dg::core::EventType kInputRight = 1016;
inline constexpr dg::core::EventType kInputLeft = 1017;
inline constexpr dg::core::EventType kInputInteract = 1018;

// Session-level choices (WB_GameOver choice dialog buttons G10/G11).
inline constexpr dg::core::EventType kGameOverRetry = 1019;
inline constexpr dg::core::EventType kGameOverTitle = 1020;

// Bottle reroll action (PlayDrinkToBoard RerollCost=10; CustomDeck RerollCost=10).
inline constexpr dg::core::EventType kReroll = 1021;

// BustPlayer WB_CoinFlip OnPressed (GA_MainGameState_BustPlayer OnPressed_Event
// @2078 -> Result @3628). The Kismet asset has no local caller of Start
// CoinFlip (@3275), so the host delivers the widget press as an explicit
// session event; the 2.0 s WaitDelay is driven by StateMachine ticks/elapsed.
// 1023 (not 1022): F5's kGameOverSkipGrowth (GameOver.SkipGrowth, a18
// 8898db4e) allocates 1022; keep session event ids unique across branches so
// a merged tree cannot alias a coin-flip press with SkipGrowth.
inline constexpr dg::core::EventType kCoinFlipPressed = 1023;
// F5: WB_GameOver SkipButton OnSkipRequested @4460 -> SkipGrowth()
// (WB_GameOver_Gauge.SkipToEnd() + SkipButton.SetSkipAvailable(false)).
inline constexpr dg::core::EventType kGameOverSkipGrowth = 1022;

// Core menu events reused so d07/r01 keep one mapping (d08 event.h).
inline constexpr dg::core::EventType kConfirm = dg::core::event_type::kMenuConfirm;
inline constexpr dg::core::EventType kCancel = dg::core::event_type::kMenuCancel;
inline constexpr dg::core::EventType kPause = dg::core::event_type::kMenuPause;
inline constexpr dg::core::EventType kQuit = dg::core::event_type::kAppQuit;

} // namespace session_events

// Human-readable event tag (used in traces/tests).
std::string_view event_type_name(dg::core::EventType type);

// ---------------------------------------------------------------------------
// State / phase enums and evidence tables
// ---------------------------------------------------------------------------

enum class StateIndex : std::uint8_t {
    Start = 0,
    PlayDrinkToBoard,
    ShuffleDrinksOnBoard,
    SelectTrickCard,
    SelectGlassPlayer,
    SelectGlassBartender,
    SelectedGlassBoth,
    DrawCard,
    SuggestChangeRules,
    ChoiseSkillItem,
    ReduceAlcohol,
    CustomDeck,
    FirstCheers, // b05 id "1stCheers" (GA_MainGameState_1stCheers)
    CoinFlip,
    Cheer,
    BustPlayer,
    BustBartender,
    BustBoth,
    GameOver,
    Ending,
    Ending_01,
    Ending_02,
    Count,
};

inline constexpr std::size_t kStateCount = static_cast<std::size_t>(StateIndex::Count);
inline constexpr std::string_view kMapEntryStateName = "MapEntry";
inline constexpr int kNoEndingId = -99;

const char* state_id(StateIndex index); // b05 JSON id ("1stCheers" for FirstCheers)
StateIndex state_index_from_id(std::string_view id);
const char* state_name(StateIndex index); // C++ enumerator name ("FirstCheers")

enum class GamePhase : std::uint8_t {
    MainGameEntry = 0,
    MainGameTurn,
    MainGameReward,
    MainGameFirstRound,
    MainGameResult,
    GameOver,
    Ending,
};
const char* game_phase_name(GamePhase phase);

// EBCS_StatusCheckPhase values declared by the CDO dump (HandCheck=3 is
// declared but never assigned by the 22 state CDOs).
enum class StatusCheckPhase : std::uint8_t { None = 0, CardSelect = 1, GlassSelect = 2, HandCheck = 3 };
const char* status_check_phase_name(StatusCheckPhase phase);

enum class TransitionConfidence : std::uint8_t {
    Confirmed = 0,
    // Legacy b05 names retained for API compatibility; p05 rows use the
    // recovered statuses below.
    ConfirmedCallHypothesizedCondition = 1,
    Hypothesized = 2,
    ConfirmedCallPartialGuard = 3, // p05 T12: call/action confirmed, guard partial
    BlockedReclassified = 4,       // p05 T29: no inbound Blueprint ending trigger observed
    ConfirmedDevPath = 5,          // p05 G13: DevelopmentBuild InpActEvt_Two shortcut
};
const char* transition_confidence_name(TransitionConfidence value);

struct StateSpec {
    StateIndex index = StateIndex::Count;
    std::string_view id;
    std::string_view asset;
    std::string_view class_path;
    std::string_view state_name_ja; // b05 state name_ja (CDO StateName; Ending Name for ending states)
    std::string_view next_state_class; // CDO NextStateAbilityClass ("" absent)
    StateIndex next_state = StateIndex::Count;
    int b05_index = 0; // 1..22 in analysis/gameplay/state_machine.json
    GamePhase phase = GamePhase::MainGameEntry;
    StatusCheckPhase status_check_phase = StatusCheckPhase::None;
    bool blocks_game_menu = false;      // CDO bBlocksGameMenu
    bool ends_fam_skill_on_begin = false; // CDO bEndsFamSkillOnBegin
    bool terminal = false;              // no successor activation in b05
    std::string_view achievement_stat;  // CDO AchievementStatOnActivate ("FAM_LOSE"/"FAM_WIN")
    int reroll_cost = 0;                // CDO RerollCost (PlayDrinkToBoard, CustomDeck = 10)
    std::vector<std::string_view> owned_tags; // CDO ActivationOwnedTags
    int ending_id = kNoEndingId;        // -99 non-ending, -1 Ending template, 1/2 concrete endings
    std::string_view evidence;          // b05 bytecode/CDO citation
};

const std::array<StateSpec, kStateCount>& state_specs();
const StateSpec& state_spec(StateIndex index);

struct TransitionSpec {
    std::string_view id; // T01..T29, G01..G13 (b05)
    std::string_view from;
    std::string_view to;
    StateIndex from_state = StateIndex::Count; // Count when not one of the 22 states
    StateIndex to_state = StateIndex::Count;   // Count when not one of the 22 states
    TransitionConfidence confidence = TransitionConfidence::Hypothesized;
    std::string_view trigger;
    std::string_view condition;
    std::string_view evidence;
    // Owning mechanism/policy: the b05 mechanism for confirmed transitions,
    // the SessionPolicies member for hypothesized branches, or the owner module
    // ("r11 title flow", "boot flow", "not wired").
    std::string_view hook;
};

const std::array<TransitionSpec, 42>& transition_specs();
const TransitionSpec* find_transition(std::string_view id);

// ---------------------------------------------------------------------------
// Event payloads
// ---------------------------------------------------------------------------

// Optional payload for Glass.Selected / Glass.Selected.Fam and 1stCheers picks.
// Bare events without payload fall back to the deterministic defaults in
// SessionContext (slot 0/1, drink 10).
struct GlassSelection {
    int slot = 0;
    int drink_id = 10;
};

// ---------------------------------------------------------------------------
// Map entry (LV_Sandbox_MainGame G06-G08)
// ---------------------------------------------------------------------------

enum class MapEntryMode : std::uint8_t { NewGame = 0, Continue = 1, Direct = 2 };
const char* map_entry_mode_name(MapEntryMode mode);

struct MapEntryPlan {
    std::string from_option; // parsed 'From' value ("" when absent)
    MapEntryMode mode = MapEntryMode::Direct;
    std::string script; // CS_EVENT_000_00 / CS_Search_Continue / ""
    bool script_async = false;
};
MapEntryPlan parse_map_entry_options(std::string_view options_string);

// ---------------------------------------------------------------------------
// Service interfaces (mocked for host tests; adapter seams for r11/r14/r01)
// ---------------------------------------------------------------------------

using ScriptDone = std::function<void()>;

// Decoded CBS_ScriptArgs passed to RunScript/RunScriptAsync. The recovered
// call sites build a name -> value map (e.g. BustPlayer K[65]
// RunScriptAsync(CS_Battle_Lose) with RemainLife=GetLP()). Integer args are the
// only value kind observed in the main-game scripts; the map is ordered for
// deterministic trace output.
struct ScriptRunArgs {
    std::map<std::string, int, std::less<>> ints;

    bool empty() const { return ints.empty(); }
    // Compact deterministic form used in session traces: "RemainLife=3".
    std::string describe() const;
};

// One script invocation (script id + async flag + decoded args).
struct ScriptRequest {
    std::string script_id;
    bool async = false;
    ScriptRunArgs args;
};

// Executes story scripts. r14's ScriptVm adapter (StoryScriptRunner in
// story_script_runner.h) implements this; the memory adapter records calls and
// completes immediately (or on pump() when deferred).
class ScriptRunner {
public:
    virtual ~ScriptRunner() = default;
    virtual void run_script(std::string_view script_id, bool async, ScriptDone done) = 0;
    // Full invocation with decoded CBS_ScriptArgs and the OnAborted
    // continuation (original blueprint RunScriptAsync OnCompleted/OnAborted).
    // Runners that predate args/abort keep working through the default
    // forwarding to the 3-argument entry (on_aborted falls back to done).
    virtual void run_script(const ScriptRequest& request, ScriptDone done,
                            ScriptDone on_aborted) {
        (void)on_aborted;
        run_script(request.script_id, request.async, std::move(done));
    }
    // Full invocation with a distinct OnFailed continuation. Blueprint
    // RunScriptAsync exposes OnCompleted / OnAborted / OnFailed separately
    // (e.g. BustPlayer 8DE OnFailed@41 is a no-op while 6F6C OnFailed@349 ->
    // K2_EndAbility@368). Runners that cannot separate failure from abort
    // forward to the 3-callback entry (on_failed falls back to on_aborted).
    virtual void run_script(const ScriptRequest& request, ScriptDone done,
                            ScriptDone on_aborted, ScriptDone on_failed) {
        (void)on_failed;
        run_script(request, std::move(done), std::move(on_aborted));
    }
    // Completes deferred async scripts, if any (host loop calls via MainGameSession::pump).
    virtual void pump() {}
    // True when a deferred async script is still pending (used by callers that
    // must wait for OnCompleted/OnAborted before transitioning).
    virtual bool has_pending() const { return false; }
};

class MemoryScriptRunner final : public ScriptRunner {
public:
    struct Call {
        std::string script;
        bool async = false;
        ScriptRunArgs args;
    };

    explicit MemoryScriptRunner(bool complete_async_immediately = true)
        : complete_immediately_(complete_async_immediately) {}

    void run_script(std::string_view script_id, bool async, ScriptDone done) override;
    void run_script(const ScriptRequest& request, ScriptDone done,
                    ScriptDone on_aborted) override;
    // The memory double never reports a script failure; on_failed is unused.
    void run_script(const ScriptRequest& request, ScriptDone done,
                    ScriptDone on_aborted, ScriptDone on_failed) override;
    void pump() override;
    bool has_pending() const override { return !pending_.empty(); }

    // Completes deferred async scripts through their OnAborted continuation
    // (or done when the caller supplied no separate abort handler).
    void abort_pending();

    const std::vector<Call>& calls() const { return calls_; }
    std::size_t pending_count() const { return pending_.size(); }
    bool has_call(std::string_view script_id) const;
    const std::vector<std::string>& completed() const { return completed_; }
    const std::vector<std::string>& aborted() const { return aborted_; }

private:
    struct Pending {
        std::string script;
        bool async = false;
        ScriptRunArgs args;
        ScriptDone done;
        ScriptDone on_aborted;
    };
    bool complete_immediately_ = true;
    std::vector<Call> calls_;
    std::vector<Pending> pending_;
    std::vector<std::string> completed_;
    std::vector<std::string> aborted_;
};

// BCS_PlayerProgressSubsystem + BCS_SaveGame mirrors used by b05 states.
class ProgressService {
public:
    virtual ~ProgressService() = default;
    virtual int get_lp() const = 0;
    virtual void add_coin(int amount) = 0;
    virtual int coin() const = 0;
    // Original BCS_PlayerProgressSubsystem::MarkFamWon 0x144e0d530: returns
    // true only when the saved bFamWon byte (+0x1b8) was 0 and is now set to
    // 1; returns false when the FAM was already marked won this run.
    virtual bool mark_fam_won() = 0;
    virtual bool fam_won() const = 0;
    virtual int get_run_alcohol_consumed() const = 0;
    virtual int add_battle_xp(int amount) = 0; // returns new total XP
    virtual int total_xp() const = 0;
    virtual int player_level() const = 0;
    virtual void achieve_ending(int ending_id) = 0;
    virtual const std::vector<int>& achieved_endings() const = 0;
    virtual void reset_progress_for_new_game() = 0;
    virtual void async_save_data() = 0;
    virtual bool b_start_new_game() const = 0;
    virtual void set_b_start_new_game(bool value) = 0;
    virtual bool does_save_data_exist() const = 0;
    virtual void start_new_game_with_difficulty(scoring::Difficulty difficulty) = 0;
    virtual void prepare_normal_continue_from_title() = 0;
    virtual scoring::Difficulty difficulty() const = 0;
    virtual bool b_level_advanced_on_this_start() const = 0;
    virtual void set_b_level_advanced_on_this_start(bool value) = 0;
};

struct ProgressSnapshot {
    int coin = 0;
    // Recovered BCS_PlayerProgressSubsystem ctor 0x144d11460 @0x144d11683:
    //   mov qword ptr [rbx+0x244], rdi  => LP (+0x244) = MaxLP (+0x248) = 0
    //   mov qword ptr [rbx+0x24c], 1    => level (+0x24c) = 1, XP (+0x250) = 0
    // ApplyLevelRow 0x144e05e50 copies DT_PlayerLevelStatus row.LP raw into
    // +0x248 (MaxLP) and +0x244 (LP): row 1 LP=0 (bands 1-2:0, 3-5:1, 6-9:2,
    // 10-20:3).  The earlier host lp=initial_lp=max_lp=3 default was a
    // clean-room placeholder (par03 residual).  AddBattleXP applies the row LP
    // on level-up (docs/gameplay/scoring_recovered.md H3/H5); reset/new-game
    // recompute the level from XP and apply the row LP via ApplyLevelRow.
    // Evidence: analysis/gameplay/p16_agent10_lp_start_evidence.json
    // (B_LP_START resolved statically; live capture B_RUNTIME_CAPTURE pending).
    int lp = 0;
    int max_lp = 0;
    int total_xp = 0;
    int player_level = 1;
    // BCS_PlayerProgressSubsystem current game level (1-based, DT_GameLevel
    // row index).  GetDifficulty 0x144e0aad0 forces Hard when this equals the
    // rule GameLevelCount (5) even if the stored difficulty byte is Normal
    // (docs/gameplay/scoring_recovered.md H6).  Host default 1 (first level).
    int current_game_level = 1;
    int run_alcohol_consumed = 0;
    bool fam_won = false;
    bool start_new_game = false;
    bool save_exists = false;
    bool level_advanced_on_this_start = false;
    scoring::Difficulty difficulty = scoring::Difficulty::Normal;
    std::vector<int> achieved_endings;
};

class MemoryProgressService final : public ProgressService {
public:
    MemoryProgressService() = default;
    explicit MemoryProgressService(ProgressSnapshot snapshot) : snapshot_(std::move(snapshot)) {}

    int get_lp() const override { return snapshot_.lp; }
    void add_coin(int amount) override { snapshot_.coin += amount; }
    int coin() const override { return snapshot_.coin; }
    bool mark_fam_won() override {
        // Mirrors 0x144e0d530: already-set bFamWon (+0x1b8) -> false; first win
        // sets the flag and returns true.
        if (snapshot_.fam_won) {
            return false;
        }
        snapshot_.fam_won = true;
        return true;
    }
    bool fam_won() const override { return snapshot_.fam_won; }
    int get_run_alcohol_consumed() const override { return snapshot_.run_alcohol_consumed; }
    int add_battle_xp(int amount) override;
    int total_xp() const override { return snapshot_.total_xp; }
    int player_level() const override { return snapshot_.player_level; }
    void achieve_ending(int ending_id) override;
    const std::vector<int>& achieved_endings() const override { return snapshot_.achieved_endings; }
    void reset_progress_for_new_game() override;
    void async_save_data() override { ++save_count_; }
    bool b_start_new_game() const override { return snapshot_.start_new_game; }
    void set_b_start_new_game(bool value) override { snapshot_.start_new_game = value; }
    bool does_save_data_exist() const override { return snapshot_.save_exists; }
    void start_new_game_with_difficulty(scoring::Difficulty difficulty) override;
    void prepare_normal_continue_from_title() override;
    scoring::Difficulty difficulty() const override { return snapshot_.difficulty; }
    bool b_level_advanced_on_this_start() const override { return snapshot_.level_advanced_on_this_start; }
    void set_b_level_advanced_on_this_start(bool value) override {
        snapshot_.level_advanced_on_this_start = value;
    }

    // fix12 F2/F7 saved-progress bridge (P93-12 host save-load integration):
    // restores the two BCS_SaveGame-persisted progress fields loaded from a
    // save into this session:
    //   * bHasWonAgainstFam [save+0x1b8] -> snapshot_.fam_won. Original
    //     MarkFamWon 0x144e0d530 tests/updates that save byte (via save
    //     pointer [this+0x3d8]) and returns true only on 0->1, so a Continue
    //     from a save with bFamWon=true must see fam_won()==true before the
    //     next T26 (CS_Battle_Win, not CS_EVENT_010_00). Continue
    //     (PrepareNormalContinueFromTitle) never clears the byte. New Game
    //     and Retry's ClearedToNewGame rebuild DeleteOldSave 0x144e11540 and
    //     recreate the save (default false); Retry's retry-restore branches
    //     (PendingToken1b0 / ConsumedContinue / RestoredLastBattle early
    //     returns in 0x144e106f0) preserve save+0x1b8 and the progress
    //     baseline; the Challenge tail 0x144e0e970 sets save+0x1b8=1 at
    //     0x144e0ea8a (fix12 helper a49 audit).
    //   * AchievedEndingIDs [save+0x168] -> snapshot_.achieved_endings with
    //     order-preserving dedupe (AchieveEnding 0x144e051a0 appends only when
    //     absent; the arrays survive New Game / Retry reset 0x144e106f0).
    // Only these two fields are restored; LP/level/XP remain governed by the
    // existing host scenario and progress services.
    void restore_saved_progress(bool saved_has_won_against_fam,
                                const std::vector<int>& saved_achieved_endings);

    // Host/test configuration helpers (not part of the service interface).
    void set_lp(int lp) { snapshot_.lp = lp; }
    int max_lp() const { return snapshot_.max_lp; }
    void set_max_lp(int max_lp) { snapshot_.max_lp = max_lp; }
    void set_coin(int coin) { snapshot_.coin = coin; }
    void set_run_alcohol_consumed(int value) { snapshot_.run_alcohol_consumed = value; }
    void set_difficulty(scoring::Difficulty difficulty) { snapshot_.difficulty = difficulty; }
    int current_game_level() const { return snapshot_.current_game_level; }
    void set_current_game_level(int level) { snapshot_.current_game_level = level; }
    void set_save_exists(bool exists) { snapshot_.save_exists = exists; }
    void set_total_xp_and_level(int total_xp, int player_level) {
        snapshot_.total_xp = total_xp;
        snapshot_.player_level = player_level;
    }
    // Recovered AddBattleXP 0x144e05570 result/events of the last call (H3).
    const scoring::recovered::BattleXpResult& last_battle_xp() const {
        return last_battle_xp_;
    }
    const ProgressSnapshot& snapshot() const { return snapshot_; }
    int save_count() const { return save_count_; }
    int reset_count() const { return reset_count_; }
    int new_game_count() const { return new_game_count_; }
    int continue_count() const { return continue_count_; }

private:
    void reset_recovered_progress_baseline();

    ProgressSnapshot snapshot_;
    scoring::recovered::BattleXpResult last_battle_xp_;
    int save_count_ = 0;
    int reset_count_ = 0;
    int new_game_count_ = 0;
    int continue_count_ = 0;
};

// UI / audio / camera / widget presentation sink (mock or host rendering).
class PresentationService {
public:
    virtual ~PresentationService() = default;
    virtual void show_widget(std::string_view widget) = 0;
    virtual void hide_widget(std::string_view widget) = 0;
    // Decoded HideCoinUI sink: BP_ChobiCommand_HideCoinUI_C enumerates
    // WB_MainGame_C actors and calls the WB_MainGame "Out Coin UI" function
    // (ubergraph pc15 -> WB_Coin.End()). Unlike hide_widget("WB_MainGame")
    // this ends the coin widget only, not the whole main HUD.
    virtual void out_coin_ui(std::string_view widget) = 0;
    // Decoded AddCoinBattleWin sink: BP_ChobiCommand_AddCoinBattleWin_C
    // (CBS_Command::Execute @182) enumerates WB_MainGame_C @203, calls
    // Array_Get(0) @255 and the local virtual Pop Coin UI @310
    // (WB_MainGame ubergraph pc60 -> WB_Coin.Start), then Delay(0.5) @346
    // before the latent resume @26 computes/grants the reward.
    virtual void pop_coin_ui(std::string_view widget) = 0;
    virtual void set_text(std::string_view target, std::string_view value) = 0;
    virtual void play_audio(std::string_view cue) = 0;
    virtual void play_sequence(std::string_view sequence) = 0;
    virtual void set_camera_mode(std::string_view mode) = 0;
    virtual void start_camera_fade(double seconds) = 0;
    // Decoded BCS_ChobiCommand_SetBGMVolume Volume value (story_bundle.json
    // cs_battle_gameover export 3: 0.3, Duration 0.3). Optional adapter hook:
    // the event router's RuntimeAudioService already carries the same state on
    // the playthrough path; the default keeps third-party PresentationService
    // wrappers source-compatible.
    virtual void set_bgm_volume(double volume) { (void)volume; }
    virtual void show_choice_dialog(const scoring::ChoiceDialogModel& dialog) = 0;
    virtual void update_coin_display(int old_coin, int new_coin) = 0;
    virtual void set_draw_cards(int count) = 0;
};

class MemoryPresentationService final : public PresentationService {
public:
    struct Event {
        std::string kind;
        std::string detail;
    };

    void show_widget(std::string_view widget) override;
    void hide_widget(std::string_view widget) override;
    void out_coin_ui(std::string_view widget) override;
    void pop_coin_ui(std::string_view widget) override;
    void set_text(std::string_view target, std::string_view value) override;
    void play_audio(std::string_view cue) override;
    void play_sequence(std::string_view sequence) override;
    void set_camera_mode(std::string_view mode) override;
    void start_camera_fade(double seconds) override;
    void set_bgm_volume(double volume) override;
    void show_choice_dialog(const scoring::ChoiceDialogModel& dialog) override;
    void update_coin_display(int old_coin, int new_coin) override;
    void set_draw_cards(int count) override;

    const std::vector<Event>& events() const { return events_; }
    int count(std::string_view kind) const;
    bool has(std::string_view kind, std::string_view detail_substring) const;

private:
    void push(std::string kind, std::string detail);
    std::vector<Event> events_;
};

// BCS_SearchModeSubsystem:Start(bool,bool). Observed calls: Start(true,false)
// before StartGamePhase (player controller K[101]) and from BustPlayer K[145],
// Start(false,false) at player controller K[166].
class SearchModeService {
public:
    virtual ~SearchModeService() = default;
    virtual void start(bool arg_a, bool arg_b) = 0;
};

class MemorySearchModeService final : public SearchModeService {
public:
    struct Call {
        bool arg_a = false;
        bool arg_b = false;
    };
    void start(bool arg_a, bool arg_b) override { calls_.push_back(Call{arg_a, arg_b}); }
    const std::vector<Call>& calls() const { return calls_; }

private:
    std::vector<Call> calls_;
};

// OpenLevelBySoftObjectPtr(map, absolute, options) navigation sink.
class MapNavigationService {
public:
    virtual ~MapNavigationService() = default;
    virtual void open_level_by_soft_object_ptr(std::string_view map_path, bool absolute,
                                               std::string_view options) = 0;
};

class MemoryMapNavigationService final : public MapNavigationService {
public:
    struct Request {
        std::string map_path;
        bool absolute = true;
        std::string options;
    };
    void open_level_by_soft_object_ptr(std::string_view map_path, bool absolute,
                                       std::string_view options) override;
    const std::vector<Request>& requests() const { return requests_; }

private:
    std::vector<Request> requests_;
};

// WB_GameMenu opening sink; the session decides whether the menu is blocked.
class GameMenuService {
public:
    virtual ~GameMenuService() = default;
    virtual void open_game_menu() = 0;
};

class MemoryGameMenuService final : public GameMenuService {
public:
    void open_game_menu() override { ++opens_; }
    int open_count() const { return opens_; }

private:
    int opens_ = 0;
};

// ---------------------------------------------------------------------------
// Policies for hypothesized branches / unresolved hooks
// ---------------------------------------------------------------------------

enum class BustPlayerDecision : std::uint8_t {
    GameOver = 0,       // T23: LP exhausted -> GameOver
    SearchMode = 1,     // T24: SearchModeSubsystem:Start + end ability
    ChoiceSkillItem = 2 // T25: Turn.End -> ChoiseSkillItem (default when LP remains)
};
const char* bust_player_decision_name(BustPlayerDecision decision);

struct SessionContext;

struct SessionPolicies {
    // T12/T13: the recovered Kismet predicate is
    // BooleanOR(IsFamRuleGaugeFull(), this.ForceSuggest) (agent-36 decode);
    // the exact native helper semantics / ForceSuggest writer remain a
    // documented partial guard, so the host seam is retained. Default false.
    std::function<bool(const SessionContext&)> suggest_rules_fast_path;
    // T13 accept/pay decision (PayFamRuleChangeCost / coin/cost predicate is
    // unresolved beyond the recovered Kismet call sites). Default accepts.
    std::function<bool(const SessionContext&, int suggested_rule_id)> accept_fam_rule_suggestion;
    // G10: GetRetryOpenLevelOptions() recovered p07 U16 (0x144e65a70) and
    // re-verified from the original Shipping exe by the F6 probe
    // (tools/parity/fix12_agent22_retry_open_level_options.py, agent-22).
    // Precedence proven from the impl bytes:
    //   !has_gi || !subsystem -> "From=NewGame?";
    //   ChallengeCheck(+0x3f0 == 1, demo flag) -> "";
    //   byte [+0x1b7] != 0 -> "From=Continue?" (checked before +0x1d4/+0x1b5);
    //   byte [+0x1d4] != 0 || byte [+0x1b5] != 0 -> "";
    //   else -> "From=NewGame?".
    // Default evaluates rec_scoring::get_retry_open_level_options over the
    // SessionContext retry_* mirrors below; challenge_choice_only forces the
    // challenge path (equivalent to subsystem +0x3f0 == 1).
    std::function<std::string(const SessionContext&)> retry_open_level_options;
    // U16: ResolveRetryButtonText override key for WB_GameOver choice dialog.
    std::function<std::string(const SessionContext&)> retry_text_override_key;
    // U16: ResolveRetryButtonText hide byte (+0x340): when true the retry
    // button text resolves to empty regardless of override/default.
    std::function<bool(const SessionContext&)> retry_text_hidden;
    // Optional observer invoked after each gameplay state enter.
    std::function<void(SessionContext&, StateIndex)> on_state_entered;
    // P03-C: optional observer invoked after Cheer evaluates the recovered
    // p07 U08/U10 overkill predicate (IsFamOverkill 0x144df26b0 /
    // GetExcessAlcohol 0x144daa4d0) and stores ctx.overkill_excess /
    // ctx.battle_alcohol_score. RuntimeEngine forwards it into the event-runtime
    // RuntimeState (apply_fam_overkill) so BCS_ChobiCondition_FamOverkill tracks
    // the current round.
    std::function<void(const SessionContext&)> on_overkill_evaluated;
};

SessionPolicies default_session_policies();

// ---------------------------------------------------------------------------
// Session context (subsystem mirrors + runtime state + trace)
// ---------------------------------------------------------------------------

struct SessionTraceEntry {
    std::uint64_t tick = 0;
    std::uint64_t sequence = 0;
    std::string action;
    std::string state;
    std::string detail;
};

// One decoded ending-command effect replayed against the session services.
// Events that follow a decoded wait (CBS_Command_Wait / WaitScriptTime /
// WaitMovieTime or a WaitNext/WaitConfirm/... UI barrier) are queued with a
// due time on the state-machine clock instead of firing in the same call
// (fix12 F7 cross-review: CS_Battle_GameOver ShowEnding -> FadeIn(0.5) ->
// SetBGMVolume(0.3) -> Wait(2.0) -> WaitNext -> HideEnding(0.3)).
struct PendingScriptEffect {
    double due_seconds = 0.0;
    std::string kind;
    int ending_id = 0;
    std::string heading_key;
    std::string name_key;
    std::string voice_key;
    double duration = 0.0;
    bool has_volume = false;
    double volume = 0.0;
};

struct SessionContext {
    // Services.
    std::shared_ptr<ScriptRunner> scripts;
    std::shared_ptr<ProgressService> progress;
    std::shared_ptr<PresentationService> presentation;
    std::shared_ptr<SearchModeService> search_mode;
    std::shared_ptr<MapNavigationService> navigation;
    std::shared_ptr<GameMenuService> game_menu;

    SessionPolicies policies;
    bar::RuleHooks rule_hooks;
    scoring::ScoringHooks scoring_hooks;
    const bar::RulesCatalog* bar_catalog_override = nullptr;
    const scoring::ScoringCatalog* scoring_catalog_override = nullptr;

    // Deterministic host RNG (SplitMix64, not claimed to match the game RNG).
    std::uint64_t rng_seed = 20261229;
    bar::DeterministicRng rng;

    // --- BCS_MainGameSubsystem mirror fields (analysis I5) ---
    std::string main_game_director = "BP_MainGameDirector";
    std::string player = "BP_MainGamePlayer";
    std::string bartender = "BP_MainGameBartender";
    GamePhase current_phase = GamePhase::MainGameEntry;
    std::string glass_placement_handler = "BCS_GlassPlacementHandler";
    int board_glass_count = 0;
    std::vector<bar::BuiltGlass> board_glasses;
    std::string main_game_rule = "DA_MainGameRule";
    int current_turn = 0;
    bool b_is_finished_1st_cheer = false;
    bool b_is_reverse_glass_select = false;
    // F2: BCS_MainGameSubsystem.bIsRecoverCoinFlip (BoolProperty on the
    // subsystem; original live snapshot analysis/rev/snapshots/bar_round.jsonl
    // shows false). GA_MainGameState_BustBartender @6117 JumpIfNot
    // bIsRecoverCoinFlip: true -> Start CoinFlip @6153 (WB_CoinFlip @4963),
    // false -> Bust @6168 -> @6909 MarkFamWon() @4349 -> RunScriptAsync @4546
    // -> PopExecutionFlow @4962 (no WB_CoinFlip on the Bust path).
    bool b_is_recover_coin_flip = false;
    // F2 recover-CoinFlip path (b_is_recover_coin_flip == true):
    // WB_CoinFlipResult IsFront = RandomBool() @6919 drawn from ctx.rng unless
    // a host test fixes the outcome here.
    bool recover_coin_flip_result = false;
    bool recover_coin_flip_fix_result = false;
    bool b_is_event_scene = false;
    int fam_rule_gauge = 0;
    int fam_rule_gauge_max = 3; // reference threshold used by bar::advance_fam_rule_gauge
    int current_fam_skill = 0;
    int pending_next_fam_skill = 0;
    int active_fam_rule_id = 0;
    bool fam_rule_gauge_trigger_due = false;
    bool forced_next_turn = false;
    int game_level_index = 1;
    std::vector<int> unlocked_drinks;

    // --- Session runtime mirrors ---
    std::uint64_t current_tick = 0; // last tick observed (for service callbacks)
    StateIndex active_state = StateIndex::Count; // Count while MapEntry/none
    bool map_active = false;
    bool map_entered = false;
    std::string map_options;
    MapEntryMode entry_mode = MapEntryMode::Direct;
    bool awaiting_start_game_phase = false;
    bool start_game_phase_started = false;
    bool level_exited = false;
    bool menu_blocked = false;
    int running_scripts = 0;
    std::string last_script;
    std::string last_script_completed;
    std::string last_achievement_stat;
    // p87: round_index is 1-based after StartState increments 0->1 (native
    // Ctx+0x274 is the 0-based cursor = max(round_index - 1, 0)).
    int round_index = 0;
    // p87: recovered GetRoundCostBase(level, round) for the current level/round
    // (replaces the CDO RerollCost placeholder; CDO RerollCost=10 matches L1R1).
    int reroll_cost = 10;
    int reroll_count = 0;

    // p87: recovered level/round runtime mirrors (BCS_PlayerProgressSubsystem
    // + BCS_GameLevelDataAsset via p87_agent43_fam_level_state.h). Refreshed on
    // StartState, PlayDrinkToBoard and CustomDeck from the cooked level data.
    // Native Ctx+0x37c epoch and +0x66c/+0x670 reroll cache start
    // zero-initialized; free reroll counts (+0x2b4/+0x24c) and price scale
    // (+0x39c) are exposed for item/UI hooks.
    int level_epoch = 0;
    int reroll_epoch_cache = 0;
    int reroll_cached_max = 0;
    int free_reroll_base = 0;
    int free_reroll_bonus = 0;
    float price_scale = 1.0f;
    int level_fam_alcohol_max = 6; // natural round FamAlcoholMax (before Hard x1.5)
    int level_round_count = 0;     // cooked rounds in the current level asset
    bool hard_modifiers_active = false; // 0x144e0ab30 Hard/final-level table
    int total_tp = 0;
    int hovered_skill_item = 0;
    int selected_skill_item = 0;
    int selected_trick_skill_id = 0;
    int default_skill_item = 1;

    // Selection state.
    int player_glass_slot = -1;
    int player_drink_id = 10;
    int fam_glass_slot = -1;
    int fam_drink_id = 10;
    int both_glass_slot = -1;
    int first_cheers_index = -1;
    int draw_card_count = 1;
    bool fam_glass_selected = false;
    bool cheer_launched = false;
    bool waiting_for_turn_end = false;
    bool cheer_safe = false;
    int cheer_count = 0;

    // Drinker status.
    int player_intoxication = 0;
    int player_alcohol_max = 14; // DA_MainGameRule.InitialAlcoholMax = 14
    int fam_intoxication = 0;
    // p87: recovered GetCurrentFamAlcoholMax (0x144df0df0). Default is the
    // recovered L1R1 natural value (DA_GameLevel_01 round 1 FamAlcoholMax=6);
    // StartState/PlayDrinkToBoard refresh it from the current level/round
    // (Hard modifier x1.5 applies on Hard or the final level).
    int fam_alcohol_max = 6;

    // Results.
    bool last_player_busted = false;
    bool last_fam_busted = false;
    std::string last_bust_outcome = "None";
    std::string last_bust_transition;
    int last_ending_id = kNoEndingId;
    // fix12 F7 (agent-60): GA_MainGameState_Ending_01 sets WB_Ending_Kari
    // Message from localized text key D7C4F3C04187C6B2839848BE2A35306E
    // (p15_agent34_ending_closure.json message_source_string); Ending_02 is a
    // CDO-only package (Q2) and keeps the formatted ID fallback.
    std::string ending_message;
    std::string ending_message_key;
    // WB_Ending_Kari Construct formats 'Ending ID {ID}' (key
    // A277EB524F4944BE08AEC28EB59328A1) into TextBlock_EndingID after running
    // CS_Battle_GameOver.
    std::string ending_id_text;
    // Decoded StoryScriptRunner execution replay cursor: every recorded
    // execution is applied once to the session services (fix12 F7 ending
    // command effects). Non-decoded ScriptRunner doubles are a no-op.
    const ScriptRunner* applied_script_runner = nullptr;
    std::size_t applied_script_executions = 0;
    bool applying_script_effects = false;
    // State-machine clock (seconds) at the latest state/event/update point;
    // decoded wait effects are scheduled against this timeline.
    double current_seconds = 0.0;
    // Ending_02 is a CDO-only package (2 exports, no functions, Q2): its
    // inherited family hypothesis still records the sync CS_Battle_GameOver
    // call, but Ending_01's decoded ending effects (AchieveEnding(1),
    // WB_Ending END_HEADING_BAD, HideEnding) must not be applied to id 2.
    bool suppress_decoded_ending_script_effects = false;
    std::vector<PendingScriptEffect> pending_script_effects;
    int last_coin_delta = 0;
    int last_xp_granted = 0;
    bool challenge_choice_only = false;
    // F6 GetRetryOpenLevelOptions 0x144e65a70 (agent-22 probe
    // reports/evidence/fix12/agent22/retry_open_level_options_probe.json):
    // host mirrors of the subsystem bytes read by the original impl.  GI and
    // subsystem are present by default so a flags-only row reaches the
    // precedence chain (the zero-flag default still resolves From=NewGame?).
    bool retry_has_game_instance = true;   // first getter 0x143d87310 != null
    bool retry_subsystem_present = true;   // subsystem getter 0x144da8e20 != null
    bool retry_demo_build = false;         // ShippingDemoFlag 0x144480680 (false in Shipping)
    int retry_challenge_flag_3f0 = 0;      // byte [+0x3f0]; ChallengeCheck requires == 1
    bool retry_continue_flag_1b7 = false;  // byte [+0x1b7] -> "From=Continue?"
    bool retry_block_flag_1d4 = false;     // byte [+0x1d4] -> ""
    bool retry_block_flag_1b5 = false;     // byte [+0x1b5] -> ""
    // fix12 agent-6: recovered retry-save state machine shared with
    // StoryScriptRunner (retry_save_state.h). RetryFrom*OnRetry commands set
    // the subsystem bytes while `engaged` is true; the default policy and the
    // GameOver Retry handler then read/update this state and project +0x1b7/
    // +0x1d4/+0x1b5 into the mirrors above. While not engaged the mirrors
    // remain the direct host policy inputs (existing tests/adapters).
    std::shared_ptr<RetrySaveState> retry_state;
    // F5: WB_GameOver IsLevelUpOnly flag (native byte +0x328 low byte, p07 U16
    // 0x144e65e60; ShowGrowthScreen clears it, ShowLevelUp sets it). On
    // Finish Update entry 4367 -> Delay(0.2) @4400 -> entry 1650: true ->
    // NotifyGrowthFinished @1684 with NO WB_Choise/choice UI; false ->
    // ShowChoiseUI @1695.
    // fix12 P03-C: this is the GA_MainGameState_GameOver-instance flag; the
    // command-created WB_GameOver_C widgets configured by ShowGrowthScreen /
    // ShowGrowthScreenLeftOnly / ShowLevelUp live in ctx.growth_widget below
    // and never write this field.
    bool growth_is_level_up_only = false;
    // fix12 P03-C: decoded growth-widget commands applied from the
    // StoryScriptRunner event stream (show_growth_screen 0x144d86f30 /
    // show_growth_screen_left_only virtual slot +0x2e8 0x144d872c0 /
    // show_level_up 0x144d890b0). Each command creates a fresh WB_GameOver_C,
    // so fields never carry over between commands; retry text resolution uses
    // ResolveRetryButtonText 0x144e65ec0 (hidden -> "", override -> override,
    // else SYS_05BTN_TTL_000). See gameplay/growth_widget_state.h.
    GrowthWidgetState growth_widget;
    // F5 host seam: the port's growth simulation is synchronous, so the
    // original SkipButton-available window (ResetSkip @1082/SetSkipAvailable
    // (true) @1114 -> OnFinishUpdate @4367) would have zero length. When
    // true, GameOverState pauses after start-update/bind/AsyncSaveData/skip
    // enable and completes OnFinishUpdate on the next state update tick or
    // immediately via session_events::kGameOverSkipGrowth (SkipToEnd).
    bool growth_pause_after_start = false;
    bool has_miser_soul = false;
    int overkill_excess = 0;
    int battle_alcohol_score = 0;

    // Recovered tag / handler / RNG inputs for deterministic host tests.
    // T06: HasGameplayTag(Bacchus.SkillEffect.Drink.Twice.Player) @1753.
    bool glass_twice_player_tag = false;
    // T05/T07/T08: HasGameplayTag(Skip.Player) fast path / unconditional T07.
    bool glass_skip_player_tag = false;
    // T07/T08: HasGameplayTag(Twice.Fam) re-grant loop.
    bool glass_twice_fam_tag = false;
    // T07/T08: GlassPlacementHandler::IsSelectedByPlayerAndBartender() switch @1722.
    bool glass_is_selected_by_player_and_bartender = true;
    // T18/T19: CoinFlip RandResult 1..6; FixResult.Front forces 6.
    int coin_flip_rand_result = 6;
    bool coin_flip_fix_result_front = false;
    // T23/T24/T25: BustPlayer LP!=0 -> CS_Battle_Lose -> Start CoinFlip
    // (WB_CoinFlip) -> kCoinFlipPressed -> Result (RandomBool + WaitDelay
    // 2.0 s) -> OnFinish_37D1. By default the host draws from ctx.rng
    // (deterministic SplitMix64) at Result time and stores the outcome here;
    // set bust_coin_flip_fix_result=true with bust_coin_flip_result=<value>
    // to inject a recovered/deterministic input (host tests). OnFinish true
    // -> Shuffle(false)/glass Restart/Turn.End/ChoiseSkillItem (T25); false
    // -> Bust() re-reads GetLP: 0 -> GameOver (T23, DoOnce), else
    // SearchModeSubsystem::Start(false,false) (T24).
    bool bust_coin_flip_result = false;
    bool bust_coin_flip_fix_result = false;
    // G09: Level=Conv_BoolToInt(FinishedOpening) on the Start grant.
    bool start_game_phase_finished_opening = false;
    // fix12a helper agent-56: native RestartMainGame 0x144df5ed0 sets the
    // subsystem restart byte +0x459=1 (0x144df5ef8) for the duration of the
    // StartGamePhase override 0x144df8240 call and restores it to 0 at
    // 0x144df5f88. While +0x459!=0 StartGamePhase jumps at 0x144df831b/
    // 0x144df8322 to 0x144df8600, skipping 0x144df8328..0x144df85dc: the
    // round/level parameter block (progress+0x274+1 read at 0x144df836c,
    // TryAdvanceGameLevelOnRoundStart 0x144e35b20 at 0x144df8428) and the
    // 0x144e06a30/[0x644] reset. StartState consumes this flag on entry so a
    // BustBoth T27 restart keeps the current round_index and level-runtime
    // mirrors instead of advancing to round+1.
    bool start_game_phase_restart = false;

    // Trace.
    std::uint64_t trace_sequence = 0;
    std::vector<SessionTraceEntry> trace;

    SessionContext();
    void record(std::string_view action, std::string_view state, std::uint64_t tick,
                std::string detail = {});
    void record_active(std::string_view action, std::uint64_t tick, std::string detail = {});
    // on_complete = OnCompleted continuation; on_aborted = OnAborted
    // continuation; on_failed = OnFailed continuation. args carries the
    // decoded CBS_ScriptArgs (e.g. RemainLife=GetLP()). When on_failed is
    // empty a runner-reported failure falls back to on_aborted (legacy
    // 2-callback behaviour); when both are empty the runner calls on_complete.
    // on_executed is the script body: the decoded commands execute inside the
    // script (RunScriptAsync) before OnCompleted fires, so run_script invokes
    // it on the success path before recording script_completed (never on
    // abort/failure).
    void run_script(std::string_view script_id, bool async, ScriptDone on_complete = {},
                    const ScriptRunArgs& args = {}, ScriptDone on_aborted = {},
                    ScriptDone on_failed = {}, ScriptDone on_executed = {});
    // Consumes decoded StoryScriptRunner executions not yet applied (one pass
    // per ScriptExecution) and routes the recovered ending commands to the
    // session services (evidence: story_bundle.json CS_Battle_GameOver):
    //   achieve_ending -> progress->achieve_ending(ending_id)
    //   show_ending    -> show_widget WB_Ending + Heading/Name text keys +
    //                     Voice audio cue (name-convention hypothesis)
    //   hide_ending    -> hide_widget WB_Ending
    //   fade_in/out    -> presentation->start_camera_fade(duration)
    //   set_bgm_volume -> presentation->set_bgm_volume(volume)
    // fix12 P03-C growth-widget commands:
    //   show_growth_screen           -> growth_widget.apply_show_growth_screen(
    //                                   retry_text_key)
    //   show_growth_screen_left_only -> growth_widget.apply_show_growth_screen_left_only()
    //   show_level_up                -> growth_widget.apply_show_level_up()
    // (fresh WB_GameOver_C per command; no trace rows and no GameOver-state
    // flag writes so existing full-round trace pins stay identical).
    // Only applies to StoryScriptRunner (MemoryScriptRunner/RecordingRunner
    // stand-ins emit no decoded events); consumed-index tracking makes it
    // idempotent across synchronous callbacks, pump() and nested run_script.
    // Events after a decoded wait are queued on the state-machine clock
    // (current_seconds) and flushed by apply_script_effects_due() from
    // state updates, events and MainGameSession::pump().
    void apply_script_execution_effects();
    void apply_script_effects_due();

    const bar::RulesCatalog& rules_catalog() const;
    const scoring::ScoringCatalog& scoring_catalog() const;
};

// ---------------------------------------------------------------------------
// State factories and integration entry points
// ---------------------------------------------------------------------------

std::unique_ptr<dg::core::State> make_state(StateIndex index,
                                            std::shared_ptr<SessionContext> context);
std::unique_ptr<dg::core::State> make_map_entry_state(std::shared_ptr<SessionContext> context,
                                                      std::string options_string);

// G09: native BCS_MainGameSubsystem::StartGamePhase (0x144dd6b90) guard/set
// +0x58, broadcast OnStartGamePhase(+0x38), then the BP_Drinker_Player
// handler grants GA_MainGameState_Start with Level=FinishedOpening. Called once
// map entry scripts are idle (MainGameSession::pump after deferred async
// completion; MapEntryState at the end of on_enter).
void maybe_start_game_phase(SessionContext& context, dg::core::StateMachine& machine,
                            const std::shared_ptr<SessionContext>& self);

// Title handoff helpers for r11 (WB_Title G02/G03/G12 stay in boot/title flow).
std::string begin_new_game_from_title(SessionContext& context, scoring::Difficulty difficulty);
std::string begin_continue_from_title(SessionContext& context);

// p87: recovered cost of the next reroll (ordinal reroll_count + 1) from
// GetRerollCost 0x144df0c30 (D1 cache, free rerolls, difficulty multiplier)
// plus the active Fam rule MultiplyCostCoin multiplier (rule 0001 x2 /
// rule 0002 x3; SYS_01RUL_01_01/02_01 "Coins earned and spent are doubled/
// tripled"). Pure preview: does not mutate the session runtime cache.
int recovered_next_reroll_cost(const SessionContext& context);

// ---------------------------------------------------------------------------
// Session wrapper
// ---------------------------------------------------------------------------

struct SessionDependencies {
    std::shared_ptr<ScriptRunner> scripts;
    std::shared_ptr<ProgressService> progress;
    std::shared_ptr<PresentationService> presentation;
    std::shared_ptr<SearchModeService> search_mode;
    std::shared_ptr<MapNavigationService> navigation;
    std::shared_ptr<GameMenuService> game_menu;
    SessionPolicies policies; // empty std::function => default policy applies
    bar::RuleHooks rule_hooks;
    scoring::ScoringHooks scoring_hooks;
    std::uint64_t rng_seed = 20261229;
    bool complete_async_scripts_immediately = true;
    const bar::RulesCatalog* bar_catalog = nullptr;
    const scoring::ScoringCatalog* scoring_catalog = nullptr;
};

class MainGameSession {
public:
    explicit MainGameSession(SessionDependencies dependencies = {});
    ~MainGameSession();

    MainGameSession(const MainGameSession&) = delete;
    MainGameSession& operator=(const MainGameSession&) = delete;

    // Primary entry: queues MapEntry for an LV_Sandbox_MainGame launch
    // (options_string examples: "From=NewGame?", "From=Continue?", "").
    void enter_from_map(dg::core::StateMachine& machine, std::string_view options_string = {});

    // Direct G09 entry: queues GA_MainGameState_Start without MapEntry.
    void install(dg::core::StateMachine& machine);

    // Variant/debug hook: pushes a single gameplay state (CustomDeck,
    // ReduceAlcohol, CoinFlip, ...). Does not touch the map-entry flow.
    // The legacy T29 enter_ending hook was removed in fix12d; tests/tools that
    // need an ending state push Ending_01 / Ending_02 / Ending through here.
    void enter_state(dg::core::StateMachine& machine, StateIndex index);

    // Completes deferred async scripts and then applies maybe_start_game_phase.
    void pump(dg::core::StateMachine& machine);

    const std::shared_ptr<SessionContext>& context() const { return context_; }
    std::string trace_hash() const { return hash_trace(context_->trace); }

    static std::string format_trace(const std::vector<SessionTraceEntry>& trace);
    static std::string hash_trace(const std::vector<SessionTraceEntry>& trace);

private:
    std::shared_ptr<SessionContext> context_;
    bool installed_ = false;
};

// ---------------------------------------------------------------------------
// Deterministic full-round headless scenario (trace tool + tests)
// ---------------------------------------------------------------------------

struct ScenarioResult {
    std::string name;
    std::vector<SessionTraceEntry> trace;
    std::string trace_text;
    std::string trace_hash;
    std::uint64_t ticks = 0;
    std::vector<std::string> visited_states; // unique, first-visit order
};

// Drives MapEntry("From=NewGame?") -> full round loop covering the confirmed
// setup chain, Cheer, Turn.End forward, DrawCard, SuggestChangeRules fast and
// main paths, BustBartender -> ChoiseSkillItem, BustPlayer (>0 LP) ->
// ChoiseSkillItem and BustPlayer (LP 0) -> GameOver -> Retry navigation.
// `policies` supplies optional observers (for example on_overkill_evaluated);
// the scenario's own deterministic suggest_rules_fast_path policy is applied
// on top of it.
ScenarioResult run_full_round_scenario(std::uint64_t rng_seed = 20261229,
                                       SessionPolicies policies = {});

// Same deterministic scenario with an injected ScriptRunner (for example
// StoryScriptRunner over the decoded story bundle so the recovered script
// commands/args execute on the session path, fix12 F8). A null runner keeps
// the record-only host MemoryScriptRunner(true).
ScenarioResult run_full_round_scenario(std::uint64_t rng_seed,
                                       std::shared_ptr<ScriptRunner> script_runner);

// Combined form (fix12 owner integration): injected decoded ScriptRunner plus
// SessionPolicies observers (P03-C on_overkill_evaluated / suggest_rules fast
// path host).
ScenarioResult run_full_round_scenario(std::uint64_t rng_seed,
                                       std::shared_ptr<ScriptRunner> script_runner,
                                       SessionPolicies policies);

// Same combined scenario with caller-provided session progress (fix12 helper
// agent-9 saved-progress bridge): the host save-load / Continue path seeds
// MemoryProgressService::restore_saved_progress() from the loaded save before
// entering the round so T26/T28 observe the persisted bHasWonAgainstFam /
// AchievedEndingIDs. A null pointer keeps the default fresh progress (LP set
// to 1 by the scenario; fam_won=false, achieved_endings empty), byte-identical
// to the 3-argument form.
ScenarioResult run_full_round_scenario(std::uint64_t rng_seed,
                                       std::shared_ptr<ScriptRunner> script_runner,
                                       SessionPolicies policies,
                                       std::shared_ptr<MemoryProgressService> progress);

} // namespace dg::gameplay::session
