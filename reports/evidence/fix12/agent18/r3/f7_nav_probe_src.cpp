// fix12 helper agent-23: independent lifecycle probe against original Kismet.
//
// Drives the real MainGameSession (dg_gameplay_session) with recording
// ScriptRunner / ProgressService / PresentationService wrappers installed over
// deferred MemoryScriptRunner(false) so the ordering of script invocation,
// progress mutations and widget presentation can be measured exactly.
//
// Expected behaviour is taken from the ORIGINAL shipping assets decoded by
// tools/gameplay/state_probe (see
// reports/evidence/fix12/agent-23/original_kismet_lifecycle_evidence.json and
// reports/evidence/fix12/agent-23/original_f1_f2_command_blueprints.json):
//   * F5 GameOver:  GA_MainGameState_GameOver K2_ActivateAbility -> @108
//     RunScriptAsync(CS_Battle_GameOver); OnStarted @736->780 is a no-op;
//     OnCompleted @712, OnAborted @688, OnFailed @489 all reach @508 which
//     creates WB_GameOver_C, calls SetupChallengeGameOver @561, sets
//     bPlayFadeIn=false @603 and AddToPlayerScreen(0) @636.
//   * F7 Ending_01: GA_MainGameState_Ending_01 creates WB_Ending_Kari_C with
//     Ending ID=1; WB_Ending_Kari Construct runs RunScript(CS_Battle_GameOver)
//     once (sync @244), formats "Ending ID {ID}" @563, SetText @654/@699,
//     Delay(5.0) @744, AchieveEnding @829, then creates WB_GameOver_C @45
//     directly (AddToPlayerScreen @98). No second CS_Battle_GameOver.
//   * F2 BustBartender/T26 (v2 strict, original_f1_f2_command_blueprints):
//     K2_ActivateAbility @6117 JumpIfNot bIsRecoverCoinFlip -> false @6168
//     local Bust -> @6909 -> @6183 -> @4319 MarkFamWon() @4349 (returns true
//     only when this call newly sets fam-won) -> Temp_bool @4391 ->
//     SwitchValue @4546: true -> @4410 CS_EVENT_010_00, false -> @4429
//     CS_Battle_Win -> RunScriptAsync @4546 -> Activate @4926 -> Pop @4962.
//     WB_CoinFlip_C @4963 + AddToViewport @5035 live ONLY in Start CoinFlip
//     (@6153, bIsRecoverCoinFlip == true), NOT on the default Bust path.
//   * F1/F2 AddCoinBattleWin (BP_ChobiCommand_AddCoinBattleWin @182): enumerates
//     WB_MainGame, virtual Pop Coin UI @310, Delay(0.5) SkipOffset=26 @346,
//     resume @26 CalcVictoryCoinReward @56 -> PlayerProgress.AddCoin @136 ->
//     FinishExecute @15. No timeline/CurveFloat sequence; WB_MainGame is not
//     hidden. WinItemDrop TimelineFloat @3758 belongs only to Start Select
//     Reward Item @7302 -> spawn BP_SkillItem_C @3328.
//   * F1 HideCoinUI (BP_ChobiCommand_HideCoinUI @279): GetAllWidgetsOfClass(
//     WB_MainGame_C), if non-empty Array_Get(0) -> virtual Out Coin UI @208
//     (WB_MainGame.Out Coin UI @15 -> WB_Coin.End), FinishExecute; it never
//     hides/removes WB_MainGame.
//   * F1/F7 BustBoth/T27: GA_MainGameState_BustBoth K2_ActivateAbility entry
//     604 -> @127 RunScriptAsync(CS_Battle_Draw), binds OnStarted/OnCompleted/
//     OnAborted/OnFailed, @467 Activate; OnStarted no-op, the three completion
//     callbacks call K2_EndAbility @10. CS_Battle_Draw export 18 executes
//     AddCoinBattleWin + HideCoinUI + RestartMainGame (decoded execution order
//     AddCoinBattleWin @26 -> HideCoinUI @30 -> RestartMainGame @45). No
//     WB_Ending_Kari.
//   * Result script command order (decoded event_scripts_decoded.json):
//     AddCoinBattleWin -> HideCoinUI -> HideOverkillBonus -> ShowLevelUp ->
//     StartSearchMode (ShowOverkillBonus is guarded by FamOverkill/overkill>0;
//     HideOverkillBonus is a separate unconditional command).
//
// This probe is a review/diagnostic tool: it never modifies the session and
// reports every check as PASS/FAIL with expected vs actual. It compiles against
// the base a520f1f1 headers as well as the a16/a49/a25/owner candidates because
// it only uses the stable public session API.
//
// Usage: fix12_lifecycle_probe [--out PATH]
// Exit code: 0 on probe completion (mismatches are data, not errors), 2 on IO.

#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <fstream>
#include <iostream>
#include <memory>
#include <sstream>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "core/state_machine.h"
#include "gameplay/bar_rules.h"
#include "gameplay/main_game_session.h"

namespace scoring = dg::gameplay::scoring;
using namespace dg::gameplay::session;

namespace {

// ---------------------------------------------------------------------------
// JSON helpers
// ---------------------------------------------------------------------------

std::string json_escape(const std::string& text) {
    std::string out;
    out.reserve(text.size() + 8);
    for (const char raw : text) {
        const unsigned char ch = static_cast<unsigned char>(raw);
        switch (ch) {
        case '"': out += "\\\""; break;
        case '\\': out += "\\\\"; break;
        case '\n': out += "\\n"; break;
        case '\r': out += "\\r"; break;
        case '\t': out += "\\t"; break;
        default:
            if (ch < 0x20) {
                char buf[8];
                std::snprintf(buf, sizeof(buf), "\\u%04x", static_cast<unsigned>(ch));
                out += buf;
            } else {
                out.push_back(raw);
            }
            break;
        }
    }
    return out;
}

std::string q(const std::string& text) { return "\"" + json_escape(text) + "\""; }

// ---------------------------------------------------------------------------
// Shared ordered event log + recording service wrappers
// ---------------------------------------------------------------------------

struct EventLog {
    std::vector<std::string> entries;

    void add(std::string entry) { entries.push_back(std::move(entry)); }

    int first(std::string_view needle) const {
        for (std::size_t i = 0; i < entries.size(); ++i) {
            if (entries[i].find(needle) != std::string::npos) {
                return static_cast<int>(i);
            }
        }
        return -1;
    }

    int count(std::string_view needle) const {
        int n = 0;
        for (const std::string& entry : entries) {
            if (entry.find(needle) != std::string::npos) {
                ++n;
            }
        }
        return n;
    }
};

class RecordingRunner final : public ScriptRunner {
public:
    struct Call {
        std::string script;
        bool async = false;
    };

    RecordingRunner(bool complete_immediately, EventLog* log)
        : complete_immediately_(complete_immediately), log_(log) {}

    void run_script(std::string_view script_id, bool async, ScriptDone done) override {
        std::string id(script_id);
        calls_.push_back(Call{id, async});
        log_->add("script:" + id + (async ? ":async" : ":sync"));
        if (async && !complete_immediately_) {
            pending_.push_back(Pending{id, std::move(done)});
            return;
        }
        log_->add("script_complete:" + id);
        if (done) {
            done();
        }
    }

    void pump() override {
        std::vector<Pending> pending = std::move(pending_);
        pending_.clear();
        for (Pending& item : pending) {
            log_->add("script_complete:" + item.script);
            if (item.done) {
                item.done();
            }
        }
    }

    const std::vector<Call>& calls() const { return calls_; }
    std::size_t pending_count() const { return pending_.size(); }

private:
    struct Pending {
        std::string script;
        ScriptDone done;
    };
    bool complete_immediately_ = true;
    EventLog* log_ = nullptr;
    std::vector<Call> calls_;
    std::vector<Pending> pending_;
};

// Wraps MemoryProgressService so every mutation is also logged in order with
// script invocations and widget events, without copying its semantics.
class RecordingProgress final : public ProgressService {
public:
    RecordingProgress(std::shared_ptr<MemoryProgressService> inner, EventLog* log)
        : inner_(std::move(inner)), log_(log) {}

    int get_lp() const override { return inner_->get_lp(); }
    void add_coin(int amount) override {
        log_->add("progress.add_coin:" + std::to_string(amount));
        inner_->add_coin(amount);
    }
    int coin() const override { return inner_->coin(); }
#if defined(FIX12_PROBE_MARK_FAM_WON_BOOL) && FIX12_PROBE_MARK_FAM_WON_BOOL
    // Candidates that model the original bool MarkFamWon() return (true only
    // when bFamWon +0x1b8 transitions 0 -> 1) expose ProgressService::mark_fam_won
    // as returning bool. run_probe.ps1 detects the header signature and sets
    // FIX12_PROBE_MARK_FAM_WON_BOOL so one probe source compiles against both
    // the legacy void interface and the corrected bool interface.
    bool mark_fam_won() override {
        log_->add("progress.mark_fam_won");
        return inner_->mark_fam_won();
    }
#else
    void mark_fam_won() override {
        log_->add("progress.mark_fam_won");
        inner_->mark_fam_won();
    }
#endif
    bool fam_won() const override { return inner_->fam_won(); }
    int get_run_alcohol_consumed() const override { return inner_->get_run_alcohol_consumed(); }
    int add_battle_xp(int amount) override {
        log_->add("progress.add_battle_xp:" + std::to_string(amount));
        return inner_->add_battle_xp(amount);
    }
    int total_xp() const override { return inner_->total_xp(); }
    int player_level() const override { return inner_->player_level(); }
    void achieve_ending(int ending_id) override {
        log_->add("progress.achieve_ending:" + std::to_string(ending_id));
        inner_->achieve_ending(ending_id);
    }
    const std::vector<int>& achieved_endings() const override { return inner_->achieved_endings(); }
    void reset_progress_for_new_game() override {
        log_->add("progress.reset_progress_for_new_game");
        inner_->reset_progress_for_new_game();
    }
    void async_save_data() override {
        log_->add("progress.async_save_data");
        inner_->async_save_data();
    }
    bool b_start_new_game() const override { return inner_->b_start_new_game(); }
    void set_b_start_new_game(bool value) override { inner_->set_b_start_new_game(value); }
    bool does_save_data_exist() const override { return inner_->does_save_data_exist(); }
    void start_new_game_with_difficulty(scoring::Difficulty difficulty) override {
        inner_->start_new_game_with_difficulty(difficulty);
    }
    void prepare_normal_continue_from_title() override { inner_->prepare_normal_continue_from_title(); }
    scoring::Difficulty difficulty() const override { return inner_->difficulty(); }
    bool b_level_advanced_on_this_start() const override {
        return inner_->b_level_advanced_on_this_start();
    }
    void set_b_level_advanced_on_this_start(bool value) override {
        inner_->set_b_level_advanced_on_this_start(value);
    }

    int save_count() const { return inner_->save_count(); }

private:
    std::shared_ptr<MemoryProgressService> inner_;
    EventLog* log_ = nullptr;
};

class RecordingPresentation final : public PresentationService {
public:
    RecordingPresentation(std::shared_ptr<MemoryPresentationService> inner, EventLog* log)
        : inner_(std::move(inner)), log_(log) {}

    void show_widget(std::string_view widget) override {
        log_->add("presentation.show_widget:" + std::string(widget));
        inner_->show_widget(widget);
    }
    void hide_widget(std::string_view widget) override {
        log_->add("presentation.hide_widget:" + std::string(widget));
        inner_->hide_widget(widget);
    }
#if defined(FIX12_PROBE_HAS_OUT_COIN_UI) && FIX12_PROBE_HAS_OUT_COIN_UI
    // Candidates that model the original HideCoinUI -> WB_MainGame.Out Coin UI()
    // virtual with a dedicated PresentationService sink expose out_coin_ui().
    void out_coin_ui(std::string_view widget) override {
        log_->add("presentation.out_coin_ui:" + std::string(widget));
        inner_->out_coin_ui(widget);
    }
#endif
    void set_text(std::string_view target, std::string_view value) override {
        log_->add("presentation.set_text:" + std::string(target) + "=" + std::string(value));
        inner_->set_text(target, value);
    }
    void play_audio(std::string_view cue) override {
        log_->add("presentation.play_audio:" + std::string(cue));
        inner_->play_audio(cue);
    }
    void play_sequence(std::string_view sequence) override {
        log_->add("presentation.play_sequence:" + std::string(sequence));
        inner_->play_sequence(sequence);
    }
    void set_camera_mode(std::string_view mode) override {
        log_->add("presentation.set_camera_mode:" + std::string(mode));
        inner_->set_camera_mode(mode);
    }
    void start_camera_fade(double seconds) override {
        log_->add("presentation.start_camera_fade:" + std::to_string(seconds));
        inner_->start_camera_fade(seconds);
    }
    void show_choice_dialog(const scoring::ChoiceDialogModel& dialog) override {
        log_->add("presentation.show_choice_dialog:" + dialog.left_text_en + "|" +
                  dialog.right_text_en);
        inner_->show_choice_dialog(dialog);
    }
    void update_coin_display(int old_coin, int new_coin) override {
        log_->add("presentation.update_coin_display:" + std::to_string(old_coin) + "->" +
                  std::to_string(new_coin));
        inner_->update_coin_display(old_coin, new_coin);
    }
    void set_draw_cards(int count) override {
        log_->add("presentation.set_draw_cards:" + std::to_string(count));
        inner_->set_draw_cards(count);
    }

private:
    std::shared_ptr<MemoryPresentationService> inner_;
    EventLog* log_ = nullptr;
};

// ---------------------------------------------------------------------------
// Rig
// ---------------------------------------------------------------------------

SessionDependencies make_deps(const std::shared_ptr<ScriptRunner>& scripts,
                              const std::shared_ptr<ProgressService>& progress,
                              const std::shared_ptr<PresentationService>& presentation,
                              const std::shared_ptr<MemorySearchModeService>& search_mode,
                              const std::shared_ptr<MemoryMapNavigationService>& navigation,
                              const std::shared_ptr<MemoryGameMenuService>& game_menu) {
    SessionDependencies deps;
    deps.scripts = scripts;
    deps.progress = progress;
    deps.presentation = presentation;
    deps.search_mode = search_mode;
    deps.navigation = navigation;
    deps.game_menu = game_menu;
    return deps;
}

ProgressSnapshot make_snapshot(int coin, int lp, int total_xp, int player_level,
                               int run_alcohol_consumed, bool fam_won) {
    ProgressSnapshot snap;
    snap.coin = coin;
    snap.lp = lp;
    snap.initial_lp = lp;
    snap.total_xp = total_xp;
    snap.player_level = player_level;
    snap.run_alcohol_consumed = run_alcohol_consumed;
    snap.fam_won = fam_won;
    return snap;
}

struct Rig {
    EventLog log;
    std::shared_ptr<RecordingRunner> runner;
    std::shared_ptr<MemoryProgressService> progress_inner;
    std::shared_ptr<RecordingProgress> progress;
    std::shared_ptr<MemoryPresentationService> presentation_inner;
    std::shared_ptr<RecordingPresentation> presentation;
    std::shared_ptr<MemorySearchModeService> search_mode;
    std::shared_ptr<MemoryMapNavigationService> navigation;
    std::shared_ptr<MemoryGameMenuService> game_menu;
    dg::core::StateMachine machine;
    MainGameSession session;
    std::uint64_t ticks = 0;

    Rig(bool complete_async_immediately, ProgressSnapshot snap)
        : runner(std::make_shared<RecordingRunner>(complete_async_immediately, &log)),
          progress_inner(std::make_shared<MemoryProgressService>(snap)),
          progress(std::make_shared<RecordingProgress>(progress_inner, &log)),
          presentation_inner(std::make_shared<MemoryPresentationService>()),
          presentation(std::make_shared<RecordingPresentation>(presentation_inner, &log)),
          search_mode(std::make_shared<MemorySearchModeService>()),
          navigation(std::make_shared<MemoryMapNavigationService>()),
          game_menu(std::make_shared<MemoryGameMenuService>()),
          machine(),
          session(make_deps(runner, progress, presentation, search_mode, navigation, game_menu)) {}

    SessionContext& ctx() { return *session.context(); }
    std::string top_state() const { return std::string(machine.top_name()); }

    void step(int count = 1) {
        for (int i = 0; i < count; ++i) {
            machine.step(1.0 / 60.0);
            ++ticks;
        }
    }

    void enter(StateIndex index) {
        session.enter_state(machine, index);
        step();
    }

    void enter_ending(int id) {
        session.enter_ending(machine, id);
        step();
    }

    void pump() { session.pump(machine); }
};

// ---------------------------------------------------------------------------
// Scenario result structures
// ---------------------------------------------------------------------------

struct Check {
    std::string name;
    std::string expected;
    std::string actual;
    bool pass = false;
    std::string note;
};

struct Scenario {
    std::string name;
    std::string question;
    std::vector<Check> checks;
    std::vector<std::string> log;
    std::vector<std::string> script_calls;
    std::vector<std::string> trace;
    std::string before_state;
    std::string after_state;
};

void add_check(Scenario& sc, std::string name, std::string expected, std::string actual,
               bool pass, std::string note = {}) {
    sc.checks.push_back(Check{std::move(name), std::move(expected), std::move(actual), pass,
                              std::move(note)});
}

std::vector<std::string> dump_calls(const RecordingRunner& runner) {
    std::vector<std::string> out;
    for (const RecordingRunner::Call& call : runner.calls()) {
        out.push_back(call.script + (call.async ? ":async" : ":sync"));
    }
    return out;
}

std::vector<std::string> dump_trace(const SessionContext& ctx) {
    std::vector<std::string> out;
    for (const SessionTraceEntry& e : ctx.trace) {
        std::string line = std::to_string(e.sequence) + "|" + std::to_string(e.tick) + "|" +
                           e.action + "|" + e.state;
        if (!e.detail.empty()) {
            line += "|" + e.detail;
        }
        out.push_back(std::move(line));
    }
    return out;
}

// First index in ctx.trace matching action (and optional detail substring), or -1.
int trace_index(const SessionContext& ctx, std::string_view action,
                std::string_view detail_needle = {}) {
    for (std::size_t i = 0; i < ctx.trace.size(); ++i) {
        const SessionTraceEntry& e = ctx.trace[i];
        if (e.action == action &&
            (detail_needle.empty() || e.detail.find(detail_needle) != std::string::npos)) {
            return static_cast<int>(i);
        }
    }
    return -1;
}

bool trace_has(const SessionContext& ctx, std::string_view action, std::string_view detail_needle) {
    return trace_index(ctx, action, detail_needle) >= 0;
}

int count_calls(const RecordingRunner& runner, std::string_view script, int* async_count = nullptr,
                int* sync_count = nullptr) {
    int total = 0;
    int async = 0;
    int sync = 0;
    for (const RecordingRunner::Call& call : runner.calls()) {
        if (call.script == script) {
            ++total;
            if (call.async) {
                ++async;
            } else {
                ++sync;
            }
        }
    }
    if (async_count != nullptr) {
        *async_count = async;
    }
    if (sync_count != nullptr) {
        *sync_count = sync;
    }
    return total;
}

int trace_count(const SessionContext& ctx, std::string_view action,
                std::string_view detail_needle = {}) {
    int n = 0;
    for (const SessionTraceEntry& e : ctx.trace) {
        if (e.action == action &&
            (detail_needle.empty() || e.detail.find(detail_needle) != std::string::npos)) {
            ++n;
        }
    }
    return n;
}

int count_play_sequences(const EventLog& log, std::string_view needle) {
    static const std::string kPrefix = "presentation.play_sequence:";
    int n = 0;
    for (const std::string& entry : log.entries) {
        if (entry.compare(0, kPrefix.size(), kPrefix) == 0 &&
            entry.find(needle) != std::string::npos) {
            ++n;
        }
    }
    return n;
}

std::string list_play_sequences(const EventLog& log) {
    static const std::string kPrefix = "presentation.play_sequence:";
    std::string out;
    for (const std::string& entry : log.entries) {
        if (entry.compare(0, kPrefix.size(), kPrefix) == 0) {
            if (!out.empty()) {
                out += ",";
            }
            out += entry.substr(kPrefix.size());
        }
    }
    return out.empty() ? std::string("<none>") : out;
}

// ---------------------------------------------------------------------------
// F5: GameOver lifecycle
// ---------------------------------------------------------------------------

Scenario probe_gameover() {
    Scenario sc;
    sc.name = "f5_gameover";
    sc.question =
        "Original GA_MainGameState_GameOver waits for RunScriptAsync(CS_Battle_GameOver) "
        "OnCompleted/OnAborted/OnFailed before creating WB_GameOver (OnStarted is a no-op)";

    Rig rig(false, make_snapshot(5, 3, 0, 1, 0, false));
    rig.enter(StateIndex::GameOver);
    SessionContext& ctx = rig.ctx();
    sc.before_state = rig.top_state();

    int async_calls = 0;
    int sync_calls = 0;
    const int calls_before = count_calls(*rig.runner, "CS_Battle_GameOver", &async_calls, &sync_calls);
    const int wb_before = rig.log.count("presentation.show_widget:WB_GameOver");
    const int xp_before = rig.log.count("progress.add_battle_xp");
    const int save_before = rig.log.count("progress.async_save_data");
    const int dialog_before = rig.log.count("presentation.show_choice_dialog");
    const bool pending_before = rig.runner->pending_count() > 0;

    rig.pump();
    rig.step();

    const int calls_after = count_calls(*rig.runner, "CS_Battle_GameOver");
    const int wb_after = rig.log.count("presentation.show_widget:WB_GameOver");
    const int xp_after = rig.log.count("progress.add_battle_xp");
    const int save_after = rig.log.count("progress.async_save_data");
    const int dialog_after = rig.log.count("presentation.show_choice_dialog");
    sc.after_state = rig.top_state();

    add_check(sc, "gameover_script_called_once_async",
              "CS_Battle_GameOver calls==1 (async=true) [@108 RunScriptAsync]",
              "calls=" + std::to_string(calls_before) + " async=" + std::to_string(async_calls) +
                  " sync=" + std::to_string(sync_calls),
              calls_before == 1 && async_calls == 1 && sync_calls == 0);
    add_check(sc, "pending_async_after_enter", "pending async script after enter (deferred runner)",
              std::string(pending_before ? "pending=true" : "pending=false"), pending_before);
    add_check(sc, "wb_gameover_absent_before_completion",
              "show_widget WB_GameOver count==0 before script completion (OnStarted @736->780 no-op)",
              "count=" + std::to_string(wb_before), wb_before == 0);
    add_check(sc, "growth_absent_before_completion",
              "no add_battle_xp / show_choice_dialog / async_save_data before completion",
              "xp=" + std::to_string(xp_before) + " dialog=" + std::to_string(dialog_before) +
                  " save=" + std::to_string(save_before),
              xp_before == 0 && dialog_before == 0 && save_before == 0);
    add_check(sc, "wb_gameover_shown_after_completion",
              "show_widget WB_GameOver count>=1 after OnCompleted (create @508)",
              "count=" + std::to_string(wb_after), wb_after >= 1);
    add_check(sc, "wb_gameover_shown_once", "show_widget WB_GameOver count==1",
              "count=" + std::to_string(wb_after), wb_after == 1);
    add_check(sc, "growth_after_completion",
              "WB_GameOver lifecycle (add_battle_xp / choice dialog / async_save_data) after completion",
              "xp=" + std::to_string(xp_after) + " dialog=" + std::to_string(dialog_after) +
                  " save=" + std::to_string(save_after),
              xp_after >= 1 && dialog_after >= 1 && save_after >= 1);
    add_check(sc, "gameover_no_extra_script_call", "CS_Battle_GameOver total calls==1 after completion",
              "total=" + std::to_string(calls_after), calls_after == 1);

    sc.log = rig.log.entries;
    sc.script_calls = dump_calls(*rig.runner);
    sc.trace = dump_trace(ctx);
    return sc;
}

// ---------------------------------------------------------------------------
// F7: Ending_01 lifecycle
// ---------------------------------------------------------------------------

Scenario probe_ending01() {
    Scenario sc;
    sc.name = "f7_ending_01";
    sc.question =
        "Original Ending_01 -> WB_Ending_Kari Construct runs RunScript(CS_Battle_GameOver) once "
        "(sync @244), Delay(5.0), AchieveEnding(1), then creates WB_GameOver_C directly @45";

    Rig rig(false, make_snapshot(5, 3, 0, 1, 0, false));
    rig.enter_ending(1);
    rig.step();
    SessionContext& ctx = rig.ctx();
    sc.after_state = rig.top_state();

    int async_calls = 0;
    int sync_calls = 0;
    const int total = count_calls(*rig.runner, "CS_Battle_GameOver", &async_calls, &sync_calls);
    const int wb_ending = rig.log.count("presentation.show_widget:WB_Ending_Kari");
    const int wb_gameover = rig.log.count("presentation.show_widget:WB_GameOver");
    const bool achieved = std::find(rig.progress_inner->achieved_endings().begin(),
                                    rig.progress_inner->achieved_endings().end(),
                                    1) != rig.progress_inner->achieved_endings().end();
    const bool to_gameover = trace_has(ctx, "transition", "to=GameOver");

    add_check(sc, "ending_script_once", "CS_Battle_GameOver calls==1 (WB_Ending_Kari @244 only)",
              "calls=" + std::to_string(total), total == 1);
    add_check(sc, "ending_script_sync", "CS_Battle_GameOver sync=1 async=0 (RunScript @244, not Async)",
              "sync=" + std::to_string(sync_calls) + " async=" + std::to_string(async_calls),
              sync_calls == 1 && async_calls == 0);
    add_check(sc, "ending_widget_shown", "show_widget WB_Ending_Kari count>=1",
              "count=" + std::to_string(wb_ending), wb_ending >= 1);
    add_check(sc, "ending_achieves_id_1", "AchieveEnding(1) recorded", achieved ? "yes" : "no", achieved);
    add_check(sc, "ending_wb_gameover_shown_once",
              "show_widget WB_GameOver count==1 (WB_Ending_Kari @45/@98 direct create)",
              "count=" + std::to_string(wb_gameover), wb_gameover == 1);
    add_check(sc, "ending_no_gameover_state_transition",
              "no transition to=GameOver (WB_Ending_Kari creates WB_GameOver directly, no GA_GameOver state)",
              std::string("top=") + sc.after_state + " transition=" + (to_gameover ? "yes" : "no"),
              !to_gameover && sc.after_state != "GameOver",
              "F7/T29 legacy hook: GA_MainGameState_Ending_* are dead assets (0 inbound); the port "
              "keeps a Q2 enter_ending hook, but it must not replay CS_Battle_GameOver via GameOverState.");

    sc.log = rig.log.entries;
    sc.script_calls = dump_calls(*rig.runner);
    sc.trace = dump_trace(ctx);
    return sc;
}

// ---------------------------------------------------------------------------
// F1/F7: BustBoth / T27
// ---------------------------------------------------------------------------

Scenario probe_bustboth() {
    Scenario sc;
    sc.name = "f1_f7_bustboth_t27";
    sc.question =
        "Original BustBoth runs RunScriptAsync(CS_Battle_Draw) and executes decoded "
        "AddCoinBattleWin + HideCoinUI + RestartMainGame commands; OnStarted no-op; "
        "OnCompleted/OnAborted/OnFailed -> K2_EndAbility; no WB_Ending_Kari";

    Rig rig(false, make_snapshot(5, 3, 0, 1, 0, false));
    rig.enter(StateIndex::BustBoth);
    SessionContext& ctx = rig.ctx();
    sc.before_state = rig.top_state();

    int async_calls = 0;
    int sync_calls = 0;
    const int calls_before = count_calls(*rig.runner, "CS_Battle_Draw", &async_calls, &sync_calls);
    const bool restart_trace_before = trace_has(ctx, "restart_main_game", "") ||
                                      trace_has(ctx, "start_game_phase", "");
    const int coin_before_pump = rig.progress->coin();
    const int hide_coin_before = rig.log.count("presentation.hide_widget:WB_MainGame");
    const int ending_before = rig.log.count("presentation.show_widget:WB_Ending_Kari");

    rig.pump();
    rig.step();

    const bool victory_coin_after = trace_has(ctx, "victory_coin", "") ||
                                    trace_has(ctx, "add_coin", "");
    const bool hide_coin_after = rig.log.count("presentation.hide_widget:WB_MainGame") > 0 ||
                                 trace_has(ctx, "hide_coin", "") ||
                                 trace_has(ctx, "script_command", "HideCoinUI");
    const int completed_idx = trace_index(ctx, "script_completed", "CS_Battle_Draw");
    int restart_idx = trace_index(ctx, "restart_main_game", "");
    const int phase_idx = trace_index(ctx, "start_game_phase", "");
    if (phase_idx >= 0 && (restart_idx < 0 || phase_idx < restart_idx)) {
        restart_idx = phase_idx;
    }
    const int transition_start_idx = trace_index(ctx, "transition", "to=Start");
    if (transition_start_idx >= 0 && (restart_idx < 0 || transition_start_idx < restart_idx)) {
        restart_idx = transition_start_idx;
    }
    const bool restart_after = restart_idx >= 0 && completed_idx >= 0 && restart_idx > completed_idx;
    const int coin_after = rig.progress->coin();
    sc.after_state = rig.top_state();
    const int victory_count = trace_count(ctx, "victory_coin");
    const int victory_idx = trace_index(ctx, "victory_coin", "");
    const int add_coin_log_count = rig.log.count("progress.add_coin:");
    const int win_itemdrop_sequences = count_play_sequences(rig.log, "WinItemDrop");
    const int hide_wb_main_after = rig.log.count("presentation.hide_widget:WB_MainGame");
    const int out_coin_ui_count = rig.log.count("presentation.out_coin_ui:WB_MainGame");
    const int add_cmd_idx = trace_index(ctx, "script_command", "AddCoinBattleWin");
    const int hide_cmd_idx = trace_index(ctx, "script_command", "HideCoinUI");
    const bool draw_order_ok = add_cmd_idx >= 0 && hide_cmd_idx > add_cmd_idx &&
                               restart_idx > hide_cmd_idx;

    add_check(sc, "draw_script_called_once_async",
              "CS_Battle_Draw calls==1 async=true (@127 RunScriptAsync)",
              "calls=" + std::to_string(calls_before) + " async=" + std::to_string(async_calls) +
                  " sync=" + std::to_string(sync_calls),
              calls_before == 1 && async_calls == 1 && sync_calls == 0);
    add_check(sc, "no_restart_before_script_completion",
              "no restart_main_game/start_game_phase and state!=Start before script completion",
              "restart_trace=" + std::string(restart_trace_before ? "yes" : "no") + " top=" +
                  sc.before_state + " coin=" + std::to_string(coin_before_pump),
              !restart_trace_before && sc.before_state != "Start");
    add_check(sc, "no_ending_widget_in_bustboth",
              "WB_Ending_Kari not shown by BustBoth/T27 (CS_Battle_Draw has no ending widget)",
              "count=" + std::to_string(ending_before), ending_before == 0);
    add_check(sc, "draw_coin_award_after_script",
              "F1: CS_Battle_Draw AddCoinBattleWin -> victory_coin/add_coin trace or coin increase",
              "victory_coin_trace=" + std::string(victory_coin_after ? "yes" : "no") +
                  " coin=" + std::to_string(coin_before_pump) + "->" + std::to_string(coin_after),
              victory_coin_after || coin_after > coin_before_pump,
              "CS_Battle_Draw export 18 decoded exec [26,30]: AddCoinBattleWin (PopCoinUI -> "
              "Delay(0.5) -> CalcVictoryCoinReward -> AddCoin(reward)) + HideCoinUI. This probe "
              "installs a recording host runner (no decoded command effects); a session-level F1 "
              "fix must surface the award here, while a ScriptVm/StoryScriptRunner effect bridge "
              "must be verified separately with the story runner.");
    add_check(sc, "draw_hide_coin_ui_after_script",
              "F1: HideCoinUI executed when CS_Battle_Draw runs",
              std::string("hide_ui=") + (hide_coin_after ? "yes" : "no") + " before_pump=" +
                  std::to_string(hide_coin_before),
              hide_coin_after,
              "Same runner limitation as draw_coin_award_after_script (see note there).");
    add_check(sc, "restart_after_script",
              "RestartMainGame -> Start reached only after script_completed(CS_Battle_Draw) "
              "(OnCompleted @275 -> K2_EndAbility @10; RestartMainGame is a decoded CS_Battle_Draw command)",
              "top=" + sc.after_state + " script_completed_idx=" + std::to_string(completed_idx) +
                  " restart_idx=" + std::to_string(restart_idx),
              restart_after);
    add_check(sc, "draw_award_once_after_completion",
              "victory_coin trace count==1 after script_completed (AddCoinBattleWin @26: "
              "CalcVictoryCoinReward @56 -> AddCoin @136)",
              "victory_coin_count=" + std::to_string(victory_count) + " victory_idx=" +
                  std::to_string(victory_idx) + " completed_idx=" + std::to_string(completed_idx) +
                  " add_coin_log=" + std::to_string(add_coin_log_count),
              victory_count == 1 && victory_idx >= 0 && completed_idx >= 0 &&
                  victory_idx > completed_idx,
              "Original BP_ChobiCommand_AddCoinBattleWin_C: Pop Coin UI -> Delay(0.5) -> "
              "CalcVictoryCoinReward -> AddCoin; single award per command.");
    add_check(sc, "draw_no_win_itemdrop_sequence",
              "play_sequence containing WinItemDrop count==0 "
              "(CurveFloat_WinItemDrop belongs only to Start Select Reward Item @7302 -> @3758)",
              "sequences=" + list_play_sequences(rig.log) + " winitemdrop_count=" +
                  std::to_string(win_itemdrop_sequences),
              win_itemdrop_sequences == 0);
    add_check(sc, "draw_hide_coin_ui_not_hide_wb_maingame",
              "presentation.hide_widget:WB_MainGame count==0 "
              "(HideCoinUI @208 calls WB_MainGame.Out Coin UI -> WB_Coin.End @15)",
              "hide_wb_maingame_count=" + std::to_string(hide_wb_main_after),
              hide_wb_main_after == 0,
              "Original HideCoinUI never hides/removes WB_MainGame; it calls the Out Coin UI "
              "virtual on the first WB_MainGame widget.");
    add_check(sc, "draw_hide_coin_ui_out_coin_ui_sink",
              "presentation.out_coin_ui:WB_MainGame count>=1 "
              "(HideCoinUI @208 -> WB_MainGame.Out Coin UI virtual -> WB_Coin.End @15)",
              "out_coin_ui_count=" + std::to_string(out_coin_ui_count) +
                  " ideal_sink_present=" +
#if defined(FIX12_PROBE_HAS_OUT_COIN_UI) && FIX12_PROBE_HAS_OUT_COIN_UI
                  "yes",
#else
                  "no",
#endif
              out_coin_ui_count >= 1,
              "BP_ChobiCommand_HideCoinUI_C enumerates WB_MainGame_C, checks "
              "Array_IsNotEmpty and calls Out Coin UI on Array_Get(0); WB_MainGame.Out Coin UI "
              "@15 invokes WB_Coin.End.");
    add_check(sc, "draw_command_order_addcoin_hidecoin_restart",
              "script_command AddCoinBattleWin < HideCoinUI < RestartMainGame "
              "(decoded CS_Battle_Draw execution order @26 -> @30 -> @45)",
              "addcoin_idx=" + std::to_string(add_cmd_idx) + " hidecoin_idx=" +
                  std::to_string(hide_cmd_idx) + " restart_idx=" + std::to_string(restart_idx),
              draw_order_ok);

    sc.log = rig.log.entries;
    sc.script_calls = dump_calls(*rig.runner);
    sc.trace = dump_trace(ctx);
    return sc;
}

// ---------------------------------------------------------------------------
// F2: BustBartender / T26
// ---------------------------------------------------------------------------

Scenario probe_bustbartender(bool initial_fam_won) {
    Scenario sc;
    sc.name = initial_fam_won ? "f2_bustbartender_t26_fam_already_won" : "f2_bustbartender_t26";
    sc.question =
        "Original BustBartender K2_ActivateAbility @6117 gate: bIsRecoverCoinFlip=false -> "
        "Bust @6168 -> MarkFamWon @4349 (true only if newly won) -> SwitchValue @4546 "
        "(true -> CS_EVENT_010_00 @4410, false -> CS_Battle_Win @4429) -> RunScriptAsync "
        "@4546; default path creates NO WB_CoinFlip (only Start CoinFlip @6153 creates it); "
        "completion commands AddCoinBattleWin (no timeline) -> HideCoinUI (Out Coin UI, not "
        "hide WB_MainGame) -> HideOverkillBonus -> ShowLevelUp -> StartSearchMode";

    Rig rig(false, make_snapshot(5, 3, 0, 1, 0, initial_fam_won));
    rig.enter(StateIndex::BustBartender);
    SessionContext& ctx = rig.ctx();
    sc.before_state = rig.top_state();

    const std::size_t call_count_before = rig.runner->calls().size();
    bool has_event_script = false;
    bool has_win_script = false;
    bool all_async = !rig.runner->calls().empty();
    for (const RecordingRunner::Call& call : rig.runner->calls()) {
        if (call.script == "CS_EVENT_010_00") {
            has_event_script = true;
        }
        if (call.script == "CS_Battle_Win") {
            has_win_script = true;
        }
        if (!call.async) {
            all_async = false;
        }
    }
    const std::string selected_script =
        has_event_script ? "CS_EVENT_010_00" : (has_win_script ? "CS_Battle_Win" : "");
    const int fam_won_before = rig.log.count("progress.mark_fam_won");
    const int fam_idx = rig.log.first("progress.mark_fam_won");
    const int script_idx = rig.log.first("script:");
    const int coin_idx = rig.log.first("progress.add_coin");
    const int coin_flip_widget = rig.log.count("presentation.show_widget:WB_CoinFlip");
    const int coin_flip_result_widget = rig.log.count("presentation.show_widget:WB_CoinFlipResult");
    const int coin_before_pump = rig.progress->coin();

    rig.pump();
    rig.step(2);

    const int coin_after = rig.progress->coin();
    sc.after_state = rig.top_state();
    const std::size_t call_count_after = rig.runner->calls().size();
    const int fam_won_after = rig.log.count("progress.mark_fam_won");
    const int coinflip_widgets_after = rig.log.count("presentation.show_widget:WB_CoinFlip") +
                                        rig.log.count("presentation.show_widget:WB_CoinFlipResult");
    const int add_coin_log_count = rig.log.count("progress.add_coin:");
    const int victory_count = trace_count(ctx, "victory_coin");
    const int victory_idx = trace_index(ctx, "victory_coin", "");
    const int completed_idx = trace_index(ctx, "script_completed", selected_script);
    const int win_itemdrop_sequences = count_play_sequences(rig.log, "WinItemDrop");
    const int hide_wb_main_after = rig.log.count("presentation.hide_widget:WB_MainGame");
    const int out_coin_ui_count = rig.log.count("presentation.out_coin_ui:WB_MainGame");
    const int add_cmd_idx = trace_index(ctx, "script_command", "AddCoinBattleWin");
    const int hide_cmd_idx = trace_index(ctx, "script_command", "HideCoinUI");
    const int hide_over_idx = trace_index(ctx, "script_command", "HideOverkillBonus");
    const int level_idx = trace_index(ctx, "script_command", "ShowLevelUp");
    const int search_idx = trace_index(ctx, "script_command", "StartSearchMode");
    const int show_over_idx = trace_index(ctx, "script_command", "ShowOverkillBonus");
    const int overkill_widget_show = rig.log.count("presentation.show_widget:WB_OverkillBonus");
    const bool result_order_ok = add_cmd_idx >= 0 && hide_cmd_idx > add_cmd_idx &&
                                 hide_over_idx > hide_cmd_idx && level_idx > hide_over_idx &&
                                 search_idx > level_idx;
    const bool polarity_ok = initial_fam_won ? (has_win_script && !has_event_script)
                                             : (has_event_script && !has_win_script);

    add_check(sc, "single_script_call_at_entry",
              "script calls==1 at T26 entry (one of CS_EVENT_010_00/CS_Battle_Win)",
              "calls=" + std::to_string(call_count_before) + " cs_event=" +
                  (has_event_script ? "yes" : "no") + " cs_win=" + (has_win_script ? "yes" : "no"),
              call_count_before == 1);
    add_check(sc, "script_choice_not_both",
              "CS_EVENT_010_00 and CS_Battle_Win are mutually exclusive (SwitchValue @4546 on MarkFamWon)",
              std::string("event=") + (has_event_script ? "yes" : "no") + " win=" +
                  (has_win_script ? "yes" : "no"),
              !(has_event_script && has_win_script));
    add_check(sc, "script_call_is_async", "RunScriptAsync @4546 -> async=true",
              all_async && call_count_before > 0 ? "async=true" : "sync/mixed", all_async &&
                  call_count_before > 0);
    add_check(sc, "script_polarity_matches_mark_fam_won",
              initial_fam_won
                  ? "initial fam_won=true -> MarkFamWon returns false -> CS_Battle_Win "
                    "(SwitchValue false case @4429/@4546)"
                  : "initial fam_won=false -> MarkFamWon returns true -> CS_EVENT_010_00 "
                    "(SwitchValue true case @4410/@4546)",
              "initial_fam_won=" + std::string(initial_fam_won ? "true" : "false") +
                  " selected=" + (selected_script.empty() ? std::string("<none>") : selected_script),
              polarity_ok,
              "Original MarkFamWon (exe 0x144e0d530) returns true only when this call sets "
              "save+0x1b8 (first win); @4391 copies the return to Temp_bool_Variable used as "
              "the @4546 SwitchValue index.");
    add_check(sc, "mark_fam_won_before_script",
              "MarkFamWon (@4349) before first script invocation (@4546)",
              "mark_idx=" + std::to_string(fam_idx) + " script_idx=" + std::to_string(script_idx) +
                  " mark_calls=" + std::to_string(fam_won_before),
              fam_won_before == 1 && fam_idx >= 0 && script_idx >= 0 && fam_idx < script_idx);
    add_check(sc, "mark_fam_won_called_once",
              "progress.mark_fam_won count==1 total (after script completion/pump)",
              "before=" + std::to_string(fam_won_before) + " after=" + std::to_string(fam_won_after),
              fam_won_before == 1 && fam_won_after == 1);
    add_check(sc, "mark_fam_won_before_add_coin",
              "MarkFamWon (@4349) before AddCoin (script AddCoinBattleWin @136 / PopCoin @1646)",
              "mark_idx=" + std::to_string(fam_idx) + " coin_idx=" + std::to_string(coin_idx),
              fam_idx >= 0 && (coin_idx < 0 || fam_idx < coin_idx),
              "Original control flow: Bust(6909)->6183->4319 MarkFamWon -> select/RunScriptAsync -> "
              "Pop@4962; default path does NOT create WB_CoinFlip. CalcVictoryCoinReward@1596/"
              "AddCoin@1646/Delay(3)@1687 sit in PopCoin's own continuation; AddCoinBattleWin "
              "also awards after Delay(0.5). Whether both execute in one battle stays BLOCKED "
              "on live original runtime capture.");
    add_check(sc, "no_wb_coinflip_on_default_entry",
              "show_widget WB_CoinFlip/WB_CoinFlipResult count==0 "
              "(Start CoinFlip @6153 only when bIsRecoverCoinFlip=true; default @6117 -> Bust @6168)",
              "before_pump=" + std::to_string(coin_flip_widget + coin_flip_result_widget) +
                  " after_pump=" + std::to_string(coinflip_widgets_after),
              coinflip_widgets_after == 0 && coin_flip_widget == 0 && coin_flip_result_widget == 0,
              "Original WB_CoinFlip_C Create @4963 / AddToViewport @5035 are reachable only from "
              "Start CoinFlip (@7297 -> @7160); K2_ActivateAbility @6117 JumpIfNot "
              "bIsRecoverCoinFlip -> false @6168 Bust -> @4319 MarkFamWon -> @4546 RunScriptAsync "
              "-> @4962 PopExecutionFlow.");
    add_check(sc, "coin_not_awarded_before_pump",
              "no coin award before script runs/completes (AddCoin @1646 later path)",
              "coin=" + std::to_string(coin_before_pump) + " (start 5) -> after_pump=" +
                  std::to_string(coin_after),
              coin_before_pump == 5);
    add_check(sc, "state_before_pump", "state stays BustBartender before RunScriptAsync completes",
              sc.before_state, sc.before_state == "BustBartender",
              "recorded: port replaces state synchronously in on_enter on base/owner WIP.");
    add_check(sc, "result_no_extra_script_call",
              "total script calls==1 after pump (single RunScriptAsync @4546)",
              "before=" + std::to_string(call_count_before) + " after=" +
                  std::to_string(call_count_after),
              call_count_after == 1 && call_count_before == 1);
    add_check(sc, "result_award_once_after_completion",
              "victory_coin trace count==1 after script_completed (AddCoinBattleWin @26: "
              "CalcVictoryCoinReward @56 -> AddCoin @136)",
              "victory_coin_count=" + std::to_string(victory_count) + " victory_idx=" +
                  std::to_string(victory_idx) + " completed_idx=" + std::to_string(completed_idx) +
                  " add_coin_log=" + std::to_string(add_coin_log_count),
              victory_count == 1 && victory_idx >= 0 && completed_idx >= 0 &&
                  victory_idx > completed_idx,
              "Original AddCoinBattleWin runs CalcVictoryCoinReward @56 -> AddCoin @136 once "
              "after Delay(0.5) @346; no timeline/curve is played.");
    add_check(sc, "result_commands_after_script_completion",
              "script_command AddCoinBattleWin executes after script_completed",
              "completed_idx=" + std::to_string(completed_idx) + " addcoin_idx=" +
                  std::to_string(add_cmd_idx),
              completed_idx >= 0 && add_cmd_idx > completed_idx);
    add_check(sc, "result_no_win_itemdrop_sequence",
              "play_sequence containing WinItemDrop count==0 "
              "(CurveFloat_WinItemDrop belongs only to Start Select Reward Item @7302 -> @3758)",
              "sequences=" + list_play_sequences(rig.log) + " winitemdrop_count=" +
                  std::to_string(win_itemdrop_sequences),
              win_itemdrop_sequences == 0);
    add_check(sc, "hide_coin_ui_not_hide_wb_maingame",
              "presentation.hide_widget:WB_MainGame count==0 "
              "(HideCoinUI @208 calls WB_MainGame.Out Coin UI -> WB_Coin.End @15)",
              "hide_wb_maingame_count=" + std::to_string(hide_wb_main_after),
              hide_wb_main_after == 0,
              "Original HideCoinUI enumerates WB_MainGame_C and calls virtual Out Coin UI on "
              "Array_Get(0) when the array is non-empty; it never hides/removes WB_MainGame.");
    add_check(sc, "hide_coin_ui_out_coin_ui_sink",
              "presentation.out_coin_ui:WB_MainGame count>=1 "
              "(HideCoinUI @208 -> WB_MainGame.Out Coin UI virtual -> WB_Coin.End @15)",
              "out_coin_ui_count=" + std::to_string(out_coin_ui_count) +
                  " ideal_sink_present=" +
#if defined(FIX12_PROBE_HAS_OUT_COIN_UI) && FIX12_PROBE_HAS_OUT_COIN_UI
                  "yes",
#else
                  "no",
#endif
              out_coin_ui_count >= 1,
              "BP_ChobiCommand_HideCoinUI_C calls Out Coin UI on the first WB_MainGame_C "
              "widget; WB_MainGame.Out Coin UI @15 invokes WB_Coin.End.");
    add_check(sc, "result_command_order",
              "script_command AddCoinBattleWin < HideCoinUI < HideOverkillBonus < ShowLevelUp "
              "< StartSearchMode (decoded CS_Battle_Win / CS_EVENT_010_00 command order)",
              "addcoin_idx=" + std::to_string(add_cmd_idx) + " hidecoin_idx=" +
                  std::to_string(hide_cmd_idx) + " hideover_idx=" + std::to_string(hide_over_idx) +
                  " levelup_idx=" + std::to_string(level_idx) + " search_idx=" +
                  std::to_string(search_idx),
              result_order_ok);
    add_check(sc, "hide_overkill_bonus_without_overkill",
              "HideOverkillBonus executed while ShowOverkillBonus absent (ctx.overkill_excess=0)",
              "hideover_idx=" + std::to_string(hide_over_idx) + " showover_idx=" +
                  std::to_string(show_over_idx) + " overkill_widget_show=" +
                  std::to_string(overkill_widget_show),
              hide_over_idx >= 0 && show_over_idx < 0 && overkill_widget_show == 0,
              "Decoded scripts: ShowOverkillBonus is behind the FamOverkill If, HideOverkillBonus "
              "is a separate unconditional top-level command (CS_Battle_Win #54, "
              "CS_EVENT_010_00 #21).");

    sc.log = rig.log.entries;
    sc.script_calls = dump_calls(*rig.runner);
    sc.trace = dump_trace(ctx);
    if (initial_fam_won) {
        sc.question += " [variant: ProgressSnapshot.fam_won=true]";
    }
    return sc;
}

// ---------------------------------------------------------------------------
// JSON serialization
// ---------------------------------------------------------------------------

void write_scenario(std::ostream& out, const Scenario& sc, bool last) {
    out << "    " << q(sc.name) << ": {\n";
    out << "      \"question\": " << q(sc.question) << ",\n";
    out << "      \"before_state\": " << q(sc.before_state) << ",\n";
    out << "      \"after_state\": " << q(sc.after_state) << ",\n";
    out << "      \"checks\": [\n";
    for (std::size_t i = 0; i < sc.checks.size(); ++i) {
        const Check& c = sc.checks[i];
        out << "        {\"name\": " << q(c.name) << ", \"pass\": " << (c.pass ? "true" : "false")
            << ", \"expected\": " << q(c.expected) << ", \"actual\": " << q(c.actual)
            << ", \"note\": " << q(c.note) << "}" << (i + 1 < sc.checks.size() ? "," : "") << "\n";
    }
    out << "      ],\n";
    auto write_array = [&out](const char* key, const std::vector<std::string>& items, bool comma) {
        out << "      " << q(key) << ": [";
        for (std::size_t i = 0; i < items.size(); ++i) {
            out << (i == 0 ? "\n" : ",\n") << "        " << q(items[i]);
        }
        out << (items.empty() ? "]" : "\n      ]") << (comma ? "," : "") << "\n";
    };
    write_array("script_calls", sc.script_calls, true);
    write_array("event_log", sc.log, true);
    write_array("trace", sc.trace, false);
    out << "    }" << (last ? "" : ",") << "\n";
}

} // namespace


// ---------------------------------------------------------------------------
// F7: WB_GameOver On Retry (G10) / On Title (G11) from Ending_01 / Ending_02
// Original: handlers live on WB_GameOver widget (umg_bytecode_lift 3956/4116);
// WB_Ending_Kari creates WB_GameOver directly without GA_MainGameState_GameOver.
// ---------------------------------------------------------------------------

Scenario probe_ending_wb_gameover_nav() {
    Scenario sc;
    sc.name = "f7_ending_wb_gameover_nav";
    sc.question =
        "WB_GameOver On Retry (G10) / On Title (G11) are widget handlers; in Ending_01/02 "
        "WB_GameOver is created directly by WB_Ending_Kari (no GameOver state), so both "
        "events must still execute there.";

    // Ending_01 + On Retry (G10)
    {
        ProgressSnapshot snap = make_snapshot(5, 3, 0, 1, 4, false);
        snap.lp = 1;
        Rig rig(false, snap);
        rig.enter_ending(1);
        rig.step();
        SessionContext& ctx = rig.ctx();
        const std::string before = rig.top_state();
        (void)rig.machine.events().push(session_events::kGameOverRetry);
        rig.step(30);
        const bool handled = trace_has(ctx, "gameover_retry", "");
        const bool reset_trace = trace_has(ctx, "reset_progress_for_new_game", "");
        const bool save_trace = trace_has(ctx, "async_save_data", "");
        const bool nav_trace = trace_has(ctx, "transition", "to=LV_Sandbox_MainGame G10");
        const bool lp_restored = rig.progress_inner->get_lp() == 3;
        const bool cleared = rig.machine.depth() == 0 || rig.top_state() != before;
        add_check(sc, "ending01_retry_wb_gameover_handler_runs",
                  "trace gameover_retry recorded after kGameOverRetry while in Ending_01 (WB_GameOver On Retry G10)",
                  "state_before=" + before + " state_after=" + rig.top_state() +
                      " handled=" + std::string(handled ? "yes" : "no") +
                      " reset=" + std::string(reset_trace ? "yes" : "no") +
                      " save=" + std::string(save_trace ? "yes" : "no") +
                      " nav=" + std::string(nav_trace ? "yes" : "no") +
                      " lp=" + std::to_string(rig.progress_inner->get_lp()),
                  handled && reset_trace && save_trace && nav_trace && lp_restored && cleared);
    }

    // Ending_01 + On Title (G11)
    {
        Rig rig(false, make_snapshot(5, 3, 0, 1, 0, false));
        rig.enter_ending(1);
        rig.step();
        SessionContext& ctx = rig.ctx();
        const std::string before = rig.top_state();
        (void)rig.machine.events().push(session_events::kGameOverTitle);
        rig.step(30);
        const bool handled = trace_has(ctx, "gameover_title", "");
        const bool nav_trace = trace_has(ctx, "transition", "to=Boot G11");
        const bool cleared = rig.machine.depth() == 0 || rig.top_state() != before;
        add_check(sc, "ending01_title_wb_gameover_handler_runs",
                  "trace gameover_title recorded after kGameOverTitle while in Ending_01 (WB_GameOver On Title G11)",
                  "state_before=" + before + " state_after=" + rig.top_state() +
                      " handled=" + std::string(handled ? "yes" : "no") +
                      " nav=" + std::string(nav_trace ? "yes" : "no"),
                  handled && nav_trace && cleared);
    }

    // Ending_02 + On Retry (G10)
    {
        ProgressSnapshot snap = make_snapshot(5, 3, 0, 1, 4, false);
        snap.lp = 1;
        Rig rig(false, snap);
        rig.enter_ending(2);
        rig.step();
        SessionContext& ctx = rig.ctx();
        const std::string before = rig.top_state();
        (void)rig.machine.events().push(session_events::kGameOverRetry);
        rig.step(30);
        const bool handled = trace_has(ctx, "gameover_retry", "");
        const bool reset_trace = trace_has(ctx, "reset_progress_for_new_game", "");
        const bool lp_restored = rig.progress_inner->get_lp() == 3;
        add_check(sc, "ending02_retry_wb_gameover_handler_runs",
                  "trace gameover_retry recorded after kGameOverRetry while in Ending_02 (WB_GameOver On Retry G10)",
                  "state_before=" + before + " state_after=" + rig.top_state() +
                      " handled=" + std::string(handled ? "yes" : "no") +
                      " reset=" + std::string(reset_trace ? "yes" : "no") +
                      " lp=" + std::to_string(rig.progress_inner->get_lp()),
                  handled && reset_trace && lp_restored);
    }

    // Control: GA_MainGameState_GameOver + On Retry still works (immediate script completion)
    {
        Rig rig(true, make_snapshot(5, 3, 0, 1, 0, false));
        rig.enter(StateIndex::GameOver);
        rig.step();
        SessionContext& ctx = rig.ctx();
        const std::string before = rig.top_state();
        (void)rig.machine.events().push(session_events::kGameOverRetry);
        rig.step(5);
        const bool handled = trace_has(ctx, "gameover_retry", "");
        add_check(sc, "gameover_state_retry_control",
                  "control: kGameOverRetry while in GameOver state is handled (trace gameover_retry, state cleared)",
                  "state_before=" + before + " state_after=" + rig.top_state() +
                      " handled=" + std::string(handled ? "yes" : "no"),
                  handled && (rig.machine.depth() == 0 || rig.top_state() != before));
    }

    return sc;
}

int main(int argc, char** argv) {
    std::string out_path;
    for (int i = 1; i < argc; ++i) {
        const std::string_view arg(argv[i]);
        if (arg == "--out" && i + 1 < argc) {
            out_path = argv[++i];
        } else if (arg == "--help" || arg == "-h") {
            std::cout << "usage: fix12_lifecycle_probe [--out PATH]\n";
            return 0;
        } else {
            std::cerr << "unknown argument: " << arg << "\n";
            return 2;
        }
    }

    std::vector<Scenario> scenarios;
    scenarios.push_back(probe_ending_wb_gameover_nav());

    int total = 0;
    int passed = 0;
    for (const Scenario& sc : scenarios) {
        for (const Check& c : sc.checks) {
            ++total;
            if (c.pass) {
                ++passed;
            }
        }
    }

    std::ostringstream oss;
    oss << "{\n";
    oss << "  \"probe\": \"f7_nav_probe\",\n";
    oss << "  \"probe_version\": 1,\n";
    oss << "  \"generated_by\": \"agent-18 helper fix12 r3 (WB_GameOver Retry/Title nav probe from Ending_01/02)\",\n";
    oss << "  \"evidence\": ["
           "\"reports/evidence/fix12/agent-23/original_kismet_lifecycle_evidence.json\","
           "\"reports/evidence/fix12/agent-23/original_f1_f2_command_blueprints.json\"],\n";
    oss << "  \"summary\": {\"checks\": " << total << ", \"passed\": " << passed
        << ", \"failed\": " << (total - passed) << "},\n";
    oss << "  \"scenarios\": {\n";
    for (std::size_t i = 0; i < scenarios.size(); ++i) {
        write_scenario(oss, scenarios[i], i + 1 == scenarios.size());
    }
    oss << "  }\n}\n";

    const std::string json = oss.str();
    if (!out_path.empty()) {
        std::ofstream file(out_path, std::ios::binary);
        if (!file) {
            std::cerr << "cannot write " << out_path << "\n";
            return 2;
        }
        file.write(json.data(), static_cast<std::streamsize>(json.size()));
        if (!file) {
            std::cerr << "write failed " << out_path << "\n";
            return 2;
        }
    }
    std::cout << "fix12_lifecycle_probe checks=" << total << " passed=" << passed
              << " failed=" << (total - passed) << "\n";
    for (const Scenario& sc : scenarios) {
        for (const Check& c : sc.checks) {
            std::cout << (c.pass ? "PASS " : "FAIL ") << sc.name << " " << c.name
                      << " | expected=" << c.expected << " | actual=" << c.actual << "\n";
        }
    }
    if (!out_path.empty()) {
        std::cout << "wrote " << out_path << "\n";
    }
    return 0;
}
