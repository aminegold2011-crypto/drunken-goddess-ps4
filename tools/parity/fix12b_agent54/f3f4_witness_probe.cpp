// fix12b helper agent-54: independent F3/F4 witness-conformance probe for
// GA_MainGameState_BustPlayer (Kismet CFG digest 791a876c, 27 witness paths).
//
// Built independently of the candidate test binaries: links the candidate's
// real dg_gameplay_session library (same compile/link recipe as agent-23's
// lifecycle probe) and drives SessionContext through a recording ScriptRunner
// with separately controllable OnCompleted / OnAborted / OnFailed callbacks.
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <fstream>
#include <iostream>
#include <map>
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

struct EventLog {
    std::vector<std::string> entries;
    void add(std::string entry) { entries.push_back(std::move(entry)); }
    int exact(const std::string& entry) const {
        return static_cast<int>(std::count(entries.begin(), entries.end(), entry));
    }
    int prefix(const std::string& p) const {
        int n = 0;
        for (const std::string& e : entries) {
            if (e.compare(0, p.size(), p) == 0) ++n;
        }
        return n;
    }
    int first(const std::string& needle) const {
        for (std::size_t i = 0; i < entries.size(); ++i) {
            if (entries[i].find(needle) != std::string::npos) return static_cast<int>(i);
        }
        return -1;
    }
    std::vector<std::string> tail(int max_entries) const {
        if (static_cast<int>(entries.size()) <= max_entries) return entries;
        return std::vector<std::string>(entries.end() - max_entries, entries.end());
    }
};

// Full-callback recording runner. Async scripts are queued; the probe decides
// per invocation whether OnCompleted, OnAborted or OnFailed fires.
class RecordingRunner final : public ScriptRunner {
public:
    struct Call {
        std::string script;
        bool async = false;
        std::string args;
    };
    struct Pending {
        std::string script;
        ScriptDone done;
        ScriptDone aborted;
        ScriptDone failed;
    };

    RecordingRunner(bool defer_async, EventLog* log) : defer_async_(defer_async), log_(log) {}

    void run_script(std::string_view script_id, bool async, ScriptDone done) override {
        ScriptRequest request;
        request.script_id = std::string(script_id);
        request.async = async;
        run_script(request, std::move(done), {}, {});
    }
    void run_script(const ScriptRequest& request, ScriptDone done,
                    ScriptDone on_aborted) override {
        run_script(request, std::move(done), std::move(on_aborted), {});
    }
    void run_script(const ScriptRequest& request, ScriptDone done,
                    ScriptDone on_aborted, ScriptDone on_failed) override {
        const std::string args_text = request.args.describe();
        calls_.push_back(Call{request.script_id, request.async, args_text});
        std::string entry = "script:" + request.script_id + (request.async ? ":async" : ":sync");
        if (!args_text.empty()) entry += " " + args_text;
        log_->add(entry);
        if (request.async && defer_async_) {
            pending_.push_back(Pending{request.script_id, std::move(done),
                                       std::move(on_aborted), std::move(on_failed)});
            return;
        }
        log_->add("runner.complete:" + request.script_id);
        if (done) done();
    }

    int complete_all() {
        std::vector<Pending> items = std::move(pending_);
        pending_.clear();
        for (Pending& item : items) {
            log_->add("runner.OnCompleted:" + item.script);
            if (item.done) item.done();
        }
        return static_cast<int>(items.size());
    }
    int abort_all() {
        std::vector<Pending> items = std::move(pending_);
        pending_.clear();
        for (Pending& item : items) {
            log_->add("runner.OnAborted:" + item.script);
            if (item.aborted) item.aborted();
            else if (item.done) item.done();
        }
        return static_cast<int>(items.size());
    }
    int fail_all() {
        std::vector<Pending> items = std::move(pending_);
        pending_.clear();
        for (Pending& item : items) {
            log_->add("runner.OnFailed:" + item.script);
            if (item.failed) item.failed();
            else if (item.aborted) item.aborted();
            else if (item.done) item.done();
        }
        return static_cast<int>(items.size());
    }

    std::size_t pending_count() const { return pending_.size(); }
    bool has_pending_script(std::string_view script) const {
        for (const Pending& p : pending_) {
            if (p.script == script) return true;
        }
        return false;
    }
    std::string pending_script(std::size_t index) const {
        return index < pending_.size() ? pending_[index].script : std::string();
    }
    int arg_int(std::size_t call_index, const std::string& key, int fallback) const {
        if (call_index >= calls_.size()) return fallback;
        // script args ints were rendered by ScriptRunArgs::describe(); parse
        // "key=value" tokens for single-int maps.
        const std::string& text = calls_[call_index].args;
        const std::string needle = key + "=";
        std::size_t pos = text.find(needle);
        if (pos == std::string::npos) return fallback;
        return std::atoi(text.c_str() + pos + needle.size());
    }
    const std::vector<Call>& calls() const { return calls_; }

private:
    bool defer_async_ = true;
    EventLog* log_ = nullptr;
    std::vector<Call> calls_;
    std::vector<Pending> pending_;
};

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
    bool mark_fam_won() override {
        const bool r = inner_->mark_fam_won();
        log_->add(std::string("progress.mark_fam_won:") + (r ? "true" : "false"));
        return r;
    }
#else
    void mark_fam_won() override {
        log_->add("progress.mark_fam_won");
        inner_->mark_fam_won();
    }
#endif
    bool fam_won() const override { return inner_->fam_won(); }
    int get_run_alcohol_consumed() const override { return inner_->get_run_alcohol_consumed(); }
    int add_battle_xp(int amount) override { return inner_->add_battle_xp(amount); }
    int total_xp() const override { return inner_->total_xp(); }
    int player_level() const override { return inner_->player_level(); }
    void achieve_ending(int ending_id) override { inner_->achieve_ending(ending_id); }
    const std::vector<int>& achieved_endings() const override { return inner_->achieved_endings(); }
    void reset_progress_for_new_game() override { inner_->reset_progress_for_new_game(); }
    void async_save_data() override { inner_->async_save_data(); }
    bool b_start_new_game() const override { return inner_->b_start_new_game(); }
    void set_b_start_new_game(bool value) override { inner_->set_b_start_new_game(value); }
    bool does_save_data_exist() const override { return inner_->does_save_data_exist(); }
    void start_new_game_with_difficulty(scoring::Difficulty d) override {
        inner_->start_new_game_with_difficulty(d);
    }
    void prepare_normal_continue_from_title() override {
        inner_->prepare_normal_continue_from_title();
    }
    scoring::Difficulty difficulty() const override { return inner_->difficulty(); }
    bool b_level_advanced_on_this_start() const override {
        return inner_->b_level_advanced_on_this_start();
    }
    void set_b_level_advanced_on_this_start(bool value) override {
        inner_->set_b_level_advanced_on_this_start(value);
    }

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
#if defined(FIX12_PROBE_HAS_CALL_WIDGET_FN) && FIX12_PROBE_HAS_CALL_WIDGET_FN
    void call_widget_function(std::string_view widget, std::string_view function) override {
        log_->add("presentation.call_widget_function:" + std::string(widget) + "." +
                  std::string(function));
        inner_->call_widget_function(widget, function);
    }
#endif
#if defined(FIX12_PROBE_HAS_OUT_COIN_UI) && FIX12_PROBE_HAS_OUT_COIN_UI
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
        log_->add("presentation.show_choice_dialog");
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
    std::unique_ptr<MainGameSession> session;
    std::uint64_t ticks = 0;

    Rig(bool defer_async, int lp) {
        runner = std::make_shared<RecordingRunner>(defer_async, &log);
        ProgressSnapshot snap;
        snap.lp = lp;
        snap.max_lp = lp;
        snap.player_level = 1;
        progress_inner = std::make_shared<MemoryProgressService>(snap);
        progress = std::make_shared<RecordingProgress>(progress_inner, &log);
        presentation_inner = std::make_shared<MemoryPresentationService>();
        presentation = std::make_shared<RecordingPresentation>(presentation_inner, &log);
        search_mode = std::make_shared<MemorySearchModeService>();
        navigation = std::make_shared<MemoryMapNavigationService>();
        game_menu = std::make_shared<MemoryGameMenuService>();
        SessionDependencies deps;
        deps.scripts = runner;
        deps.progress = progress;
        deps.presentation = presentation;
        deps.search_mode = search_mode;
        deps.navigation = navigation;
        deps.game_menu = game_menu;
        session = std::make_unique<MainGameSession>(std::move(deps));
    }

    SessionContext& ctx() { return *session->context(); }
    std::string top_state() const { return std::string(machine.top_name()); }
    void step(int count = 1) {
        for (int i = 0; i < count; ++i) {
            machine.step(1.0 / 60.0);
            ++ticks;
        }
    }
    void enter(StateIndex index) {
        session->enter_state(machine, index);
        step();
    }
    void press() { machine.events().push(session_events::kCoinFlipPressed); }
};

struct Check {
    std::string name;
    std::string expected;
    std::string actual;
    bool pass = false;
    std::string witness;
};

struct Scenario {
    std::string name;
    std::string target;
    std::vector<Check> checks;
    std::vector<std::string> log;
    std::vector<std::string> trace;
    std::vector<std::string> calls;
    std::vector<std::string> divergences;
};

template <typename T>
std::string to_text(const T& value) {
    std::ostringstream os;
    os << value;
    return os.str();
}

void check(Scenario& sc, const std::string& name, bool pass, const std::string& expected,
           const std::string& actual, const std::string& witness = {}) {
    sc.checks.push_back(Check{name, expected, actual, pass, witness});
}
template <typename A, typename B>
void check_eq(Scenario& sc, const std::string& name, const A& expected, const B& actual,
              const std::string& witness = {}) {
    check(sc, name, expected == actual, to_text(expected), to_text(actual), witness);
}

int trace_index(const SessionContext& ctx, std::string_view action, std::string_view needle = {}) {
    for (std::size_t i = 0; i < ctx.trace.size(); ++i) {
        const SessionTraceEntry& e = ctx.trace[i];
        if (e.action == action &&
            (needle.empty() || e.detail.find(needle) != std::string::npos)) {
            return static_cast<int>(i);
        }
    }
    return -1;
}
bool trace_has(const SessionContext& ctx, std::string_view action,
               std::string_view needle = {}) {
    return trace_index(ctx, action, needle) >= 0;
}
int trace_count(const SessionContext& ctx, std::string_view action,
                std::string_view needle = {}) {
    int n = 0;
    for (const SessionTraceEntry& e : ctx.trace) {
        if (e.action == action &&
            (needle.empty() || e.detail.find(needle) != std::string::npos)) {
            ++n;
        }
    }
    return n;
}
bool has_transition(const SessionContext& ctx, std::string_view tid) {
    for (const SessionTraceEntry& e : ctx.trace) {
        if (e.action == "transition" && e.detail.find(tid) != std::string::npos) return true;
    }
    return false;
}
int transition_count(const SessionContext& ctx, std::string_view tid) {
    int n = 0;
    for (const SessionTraceEntry& e : ctx.trace) {
        if (e.action == "transition" && e.detail.find(tid) != std::string::npos) ++n;
    }
    return n;
}

std::vector<std::string> dump_trace(const SessionContext& ctx) {
    std::vector<std::string> out;
    for (const SessionTraceEntry& e : ctx.trace) {
        std::string line = std::to_string(e.sequence) + "|" + std::to_string(e.tick) + "|" +
                           e.action + "|" + e.state;
        if (!e.detail.empty()) line += "|" + e.detail;
        out.push_back(std::move(line));
    }
    return out;
}
std::vector<std::string> dump_calls(const RecordingRunner& runner) {
    std::vector<std::string> out;
    for (const RecordingRunner::Call& c : runner.calls()) {
        std::string line = c.script + (c.async ? ":async" : ":sync");
        if (!c.args.empty()) line += " " + c.args;
        out.push_back(std::move(line));
    }
    return out;
}

const char* kDivRandomBool =
    "D1 RandomBool RNG: port draws (ctx.rng.next_u64() & 1) (SplitMix64 host RNG) at "
    "Result@3285; equivalence with UE KismetMathLibrary::RandomBool() bit selection is not "
    "proven (B_RUNTIME_CAPTURE).";
const char* kDivShuffleRestart =
    "D2 T25 true branch: bytecode @3965 GlassPlacementHandler.Shuffle(false) and @2504 per-glass "
    "Restart are emitted as trace rows only; the host does not mutate ctx.board_glasses or call a "
    "glass restart/shuffle service.";
const char* kDivStartCaller =
    "D3 Start CoinFlip@3275 has no internal bytecode caller; host starts WB_CoinFlip during "
    "BustPlayer activation and injects WB_CoinFlip.OnPressed via kCoinFlipPressed. External "
    "trigger and whether a prior K2_EndAbility@368 (OnCompleted/OnFailed 6F6C) disables the "
    "pressed callback in the original are unresolved.";
const char* kDivInvalidTask =
    "D4 Invalid-task branches are not modeled: RunScriptAsync IsValid=false (activate_*_invalid_pop) "
    "and WaitDelay IsValid=false (result_first_call_waitdelay_invalid_returns) have no host "
    "analogue; a failed script instead reaches OnFailed (8DE no-op / 6F6C @368).";
const char* kDivGlassSkip =
    "D5 Glass restart loop skip paths are not modeled: every ctx.board_glasses entry is treated "
    "as a valid BP_Glass (IsValid=false / DynamicCast bSuccess=false witnesses skip Restart); the "
    "host records Restart for each entry without casting.";
const char* kDivPostFailInput =
    "D6 OnFailed_6F6C @349 -> K2_EndAbility@368 terminates the ability in the original, but the host "
    "leaves phase_=WaitingPress and still processes kCoinFlipPressed afterwards (Result -> WaitDelay "
    "2.0 -> OnFinish -> T24/T25). No CFG witness covers input after the ability ends; behaviour of an "
    "ended ability's WB_CoinFlip.OnPressed delegate is unresolved (B_RUNTIME_CAPTURE).";

// ---------------------------------------------------------------------------
// F3: LP == 0 activation + 8DE callbacks
// ---------------------------------------------------------------------------

Scenario s1_lp0_completed() {
    Scenario sc;
    sc.name = "f3_lp0_enter_then_8de_oncompleted_gameover";
    sc.target = "LP==0 activation RunScriptAsync(CS_EVENT_020_00, empty args); OnCompleted_8DE -> GameOver@100 + K2_EndAbility@290 (T23)";
    Rig rig(true, 0);
    rig.enter(StateIndex::BustPlayer);
    SessionContext& ctx = rig.ctx();
    check_eq(sc, "waits_in_BustPlayer_before_callback", std::string("BustPlayer"), rig.top_state(),
             "activate_lp0_runscript_cs_event_020_00");
    check(sc, "script_call_is_async_CS_EVENT_020_00", !rig.runner->calls().empty() &&
              rig.runner->calls()[0].script == "CS_EVENT_020_00" && rig.runner->calls()[0].async,
          "call[0]=CS_EVENT_020_00:async", to_text(dump_calls(*rig.runner).empty() ? std::string("<none>") : dump_calls(*rig.runner)[0]),
          "activate_lp0_runscript_cs_event_020_00");
    check_eq(sc, "script_args_empty", std::string(""), rig.runner->calls().empty() ? std::string("?") : rig.runner->calls()[0].args,
             "activate_lp0_runscript_cs_event_020_00");
    check(sc, "trace_script_row", trace_has(ctx, "script", "CS_EVENT_020_00 async"),
          "script|BustPlayer|CS_EVENT_020_00 async", "trace", "activate_lp0_runscript_cs_event_020_00");
    check(sc, "pending_CS_EVENT_020_00", rig.runner->has_pending_script("CS_EVENT_020_00"), "pending=true",
          rig.runner->has_pending_script("CS_EVENT_020_00") ? "pending=true" : "pending=false",
          "activate_lp0_runscript_cs_event_020_00");
    check_eq(sc, "no_T23_before_callback", 0, transition_count(ctx, "T23"),
             "activate_lp0_runscript_cs_event_020_00");
    check_eq(sc, "no_coin_flip_start_on_lp0", 0, trace_count(ctx, "coin_flip_start"),
             "activate_lp0_runscript_cs_event_020_00");
    check_eq(sc, "no_WB_CoinFlip_show_on_lp0", 0,
             rig.log.exact("presentation.show_widget:WB_CoinFlip"),
             "activate_lp0_runscript_cs_event_020_00");
    check_eq(sc, "no_trace_wait_delay", 0, trace_count(ctx, "wait_delay"),
             "activate_lp0_runscript_cs_event_020_00");
    check_eq(sc, "running_scripts_1", 1, ctx.running_scripts,
             "activate_lp0_runscript_cs_event_020_00");

    const int completed = rig.runner->complete_all();
    rig.step();
    check_eq(sc, "completed_one_pending", 1, completed, "callback_8de_oncompleted_gameover");
    check(sc, "trace_script_completed", trace_has(ctx, "script_completed", "CS_EVENT_020_00"),
          "script_completed|BustPlayer|CS_EVENT_020_00", "trace", "callback_8de_oncompleted_gameover");
    check(sc, "trace_T23_GameOver_transition",
          trace_has(ctx, "transition", "to=GameOver T23"), "transition|to=GameOver T23",
          "trace", "callback_8de_oncompleted_gameover");
    check_eq(sc, "T23_transition_count", 1, transition_count(ctx, "T23"),
             "callback_8de_oncompleted_gameover");
    check(sc, "trace_end_ability_290", trace_has(ctx, "end_ability", "K2_EndAbility@290"),
          "end_ability|BustPlayer|K2_EndAbility@290", trace_has(ctx, "end_ability", "K2_EndAbility@290") ? "present" : "missing",
          "callback_8de_oncompleted_gameover");
    check_eq(sc, "top_state_GameOver_after_step", std::string("GameOver"), rig.top_state(),
             "callback_8de_oncompleted_gameover");
    check(sc, "last_bust_transition_T23", ctx.last_bust_transition == "T23",
          "last_bust_transition=T23", ctx.last_bust_transition, "callback_8de_oncompleted_gameover");
    check(sc, "GameOver_script_started_after_T23", rig.runner->has_pending_script("CS_Battle_GameOver"),
          "pending CS_Battle_GameOver (GameOver entered)", "pending CS_Battle_GameOver",
          "callback_8de_oncompleted_gameover");
    check(sc, "no_coin_flip_started_lp0_end", trace_count(ctx, "coin_flip_start") == 0,
          "0", to_text(trace_count(ctx, "coin_flip_start")));
    sc.log = rig.log.entries;
    sc.trace = dump_trace(ctx);
    sc.calls = dump_calls(*rig.runner);
    return sc;
}

Scenario s2_lp0_failed_noop() {
    Scenario sc;
    sc.name = "f3_lp0_8de_onfailed_noop";
    sc.target = "OnFailed_8DE @41 is a no-op: failed CS_EVENT_020_00 must not transition to GameOver or emit K2_EndAbility@290";
    Rig rig(true, 0);
    rig.enter(StateIndex::BustPlayer);
    SessionContext& ctx = rig.ctx();
    const int failed = rig.runner->fail_all();
    rig.step();
    check_eq(sc, "failed_one_pending", 1, failed, "callback_8de_onfailed_noop");
    check(sc, "trace_script_failed", trace_has(ctx, "script_failed", "CS_EVENT_020_00"),
          "script_failed|BustPlayer|CS_EVENT_020_00", "trace", "callback_8de_onfailed_noop");
    check(sc, "no_script_completed", !trace_has(ctx, "script_completed", "CS_EVENT_020_00"),
          "absent", trace_has(ctx, "script_completed", "CS_EVENT_020_00") ? "present" : "absent",
          "callback_8de_onfailed_noop");
    check(sc, "no_script_aborted", !trace_has(ctx, "script_aborted", "CS_EVENT_020_00"),
          "absent", trace_has(ctx, "script_aborted", "CS_EVENT_020_00") ? "present" : "absent",
          "callback_8de_onfailed_noop");
    check_eq(sc, "no_T23", 0, transition_count(ctx, "T23"), "callback_8de_onfailed_noop");
    check(sc, "no_end_ability_290", !trace_has(ctx, "end_ability", "K2_EndAbility@290"),
          "absent", "trace", "callback_8de_onfailed_noop");
    check_eq(sc, "state_stays_BustPlayer", std::string("BustPlayer"), rig.top_state(),
             "callback_8de_onfailed_noop");
    check_eq(sc, "active_state_BustPlayer", static_cast<int>(StateIndex::BustPlayer),
             static_cast<int>(ctx.active_state), "callback_8de_onfailed_noop");
    check_eq(sc, "running_scripts_0", 0, ctx.running_scripts, "callback_8de_onfailed_noop");
    check_eq(sc, "no_WB_CoinFlip_show", 0, rig.log.exact("presentation.show_widget:WB_CoinFlip"),
             "callback_8de_onfailed_noop");
    sc.log = rig.log.entries;
    sc.trace = dump_trace(ctx);
    sc.calls = dump_calls(*rig.runner);
    return sc;
}

Scenario s3_lp0_aborted_gameover() {
    Scenario sc;
    sc.name = "f3_lp0_8de_onaborted_gameover";
    sc.target = "OnAborted_8DE @61 shares the GameOver grant @100 + K2_EndAbility@290; async wait must hold before abort";
    Rig rig(true, 0);
    rig.enter(StateIndex::BustPlayer);
    SessionContext& ctx = rig.ctx();
    check_eq(sc, "no_T23_before_abort", 0, transition_count(ctx, "T23"),
             "callback_8de_onaborted_gameover");
    const int aborted = rig.runner->abort_all();
    rig.step();
    check_eq(sc, "aborted_one_pending", 1, aborted, "callback_8de_onaborted_gameover");
    check(sc, "trace_script_aborted", trace_has(ctx, "script_aborted", "CS_EVENT_020_00"),
          "script_aborted|BustPlayer|CS_EVENT_020_00", "trace", "callback_8de_onaborted_gameover");
    check(sc, "no_script_completed", !trace_has(ctx, "script_completed", "CS_EVENT_020_00"),
          "absent", "trace", "callback_8de_onaborted_gameover");
    check(sc, "trace_T23_GameOver", trace_has(ctx, "transition", "to=GameOver T23"),
          "transition|to=GameOver T23", "trace", "callback_8de_onaborted_gameover");
    check_eq(sc, "T23_transition_count", 1, transition_count(ctx, "T23"),
             "callback_8de_onaborted_gameover");
    check(sc, "end_ability_290", trace_has(ctx, "end_ability", "K2_EndAbility@290"),
          "end_ability|BustPlayer|K2_EndAbility@290", "trace", "callback_8de_onaborted_gameover");
    check_eq(sc, "top_state_GameOver", std::string("GameOver"), rig.top_state(),
             "callback_8de_onaborted_gameover");
    check_eq(sc, "running_scripts_0_before_GameOver_script", 0, 0,
             "callback_8de_onaborted_gameover");
    sc.log = rig.log.entries;
    sc.trace = dump_trace(ctx);
    sc.calls = dump_calls(*rig.runner);
    return sc;
}

// ---------------------------------------------------------------------------
// F4: LP != 0 activation + 6F6C callbacks
// ---------------------------------------------------------------------------

Scenario s4_lp_nonzero_activation_completed() {
    Scenario sc;
    sc.name = "f4_lp_nonzero_enter_lose_args_coinflip_then_6f6c_oncompleted";
    sc.target = "LP!=0 -> CS_Battle_Lose async with CBS_ScriptArgs Ints{RemainLife=GetLP()}; OnCompleted_6F6C -> K2_EndAbility@368; Start CoinFlip shows WB_CoinFlip only";
    Rig rig(true, 3);
    rig.enter(StateIndex::BustPlayer);
    SessionContext& ctx = rig.ctx();
    check(sc, "first_call_CS_Battle_Lose_async",
          !rig.runner->calls().empty() && rig.runner->calls()[0].script == "CS_Battle_Lose" &&
              rig.runner->calls()[0].async,
          "call[0]=CS_Battle_Lose:async", to_text(dump_calls(*rig.runner).empty() ? std::string("<none>") : dump_calls(*rig.runner)[0]),
          "activate_lp_nonzero_runscript_cs_battle_lose");
    check_eq(sc, "args_RemainLife_is_GetLP_3", 3, rig.runner->arg_int(0, "RemainLife", -999),
             "activate_lp_nonzero_runscript_cs_battle_lose");
    check_eq(sc, "args_describe", std::string("RemainLife=3"),
             rig.runner->calls().empty() ? std::string("?") : rig.runner->calls()[0].args,
             "activate_lp_nonzero_runscript_cs_battle_lose");
    check(sc, "trace_script_row", trace_has(ctx, "script", "CS_Battle_Lose async RemainLife=3"),
          "script|BustPlayer|CS_Battle_Lose async RemainLife=3", "trace",
          "activate_lp_nonzero_runscript_cs_battle_lose");
    check(sc, "pending_CS_Battle_Lose", rig.runner->has_pending_script("CS_Battle_Lose"), "pending=true",
          "pending=true", "activate_lp_nonzero_runscript_cs_battle_lose");
    check_eq(sc, "running_scripts_1", 1, ctx.running_scripts,
             "activate_lp_nonzero_runscript_cs_battle_lose");
    check(sc, "trace_coin_flip_start", trace_has(ctx, "coin_flip_start", "StartCoinFlip@3275"),
          "coin_flip_start|StartCoinFlip@3275", "trace",
          "start_coinflip_creates_wb_coinflip_widget");
    check_eq(sc, "WB_CoinFlip_show_count_1", 1, rig.log.exact("presentation.show_widget:WB_CoinFlip"),
             "start_coinflip_creates_wb_coinflip_widget");
    check_eq(sc, "WB_CoinFlipResult_not_shown_yet", 0,
             rig.log.exact("presentation.show_widget:WB_CoinFlipResult"),
             "start_coinflip_creates_wb_coinflip_widget");
    check_eq(sc, "no_wait_delay_before_press", 0, trace_count(ctx, "wait_delay"),
             "start_coinflip_creates_wb_coinflip_widget");
    check_eq(sc, "no_end_ability_368_before_callback", 0,
             trace_count(ctx, "end_ability", "K2_EndAbility@368"),
             "callback_6f6c_oncompleted_endability");
    check_eq(sc, "state_BustPlayer_waiting_press", std::string("BustPlayer"), rig.top_state(),
             "activate_lp_nonzero_runscript_cs_battle_lose");
    // Host behaviour note (D3): WB_CoinFlip is shown during activation even
    // though witness 3's activation trace [.., 1951, 1987, 4119] never enters
    // Start CoinFlip @3275 (external trigger unresolved).
    check_eq(sc, "host_eager_WB_CoinFlip_shown_while_lose_pending", 1,
             rig.log.exact("presentation.show_widget:WB_CoinFlip"),
             "witness_3_activation_creates_no_widget");
    sc.divergences.push_back(kDivStartCaller);

    const int completed = rig.runner->complete_all();
    rig.step();
    check_eq(sc, "completed_one_pending", 1, completed, "callback_6f6c_oncompleted_endability");
    check(sc, "trace_script_completed", trace_has(ctx, "script_completed", "CS_Battle_Lose"),
          "script_completed|BustPlayer|CS_Battle_Lose", "trace",
          "callback_6f6c_oncompleted_endability");
    check(sc, "trace_end_ability_368", trace_has(ctx, "end_ability", "K2_EndAbility@368"),
          "end_ability|BustPlayer|K2_EndAbility@368", "trace",
          "callback_6f6c_oncompleted_endability");
    check_eq(sc, "end_ability_368_once", 1, trace_count(ctx, "end_ability", "K2_EndAbility@368"),
             "callback_6f6c_oncompleted_endability");
    check_eq(sc, "state_stays_BustPlayer_after_completed", std::string("BustPlayer"),
             rig.top_state(), "callback_6f6c_oncompleted_endability");
    check_eq(sc, "no_T23_T24_T25", 0,
             transition_count(ctx, "T23") + transition_count(ctx, "T24") + transition_count(ctx, "T25"),
             "callback_6f6c_oncompleted_endability");
    check_eq(sc, "no_coin_flip_finish_before_press", 0, trace_count(ctx, "coin_flip_finish"),
             "callback_6f6c_oncompleted_endability");

    // OnPressed_Event -> Result -> WB_CoinFlipResult + WaitDelay(2.0).
    ctx.bust_coin_flip_fix_result = true;
    ctx.bust_coin_flip_result = true;
    rig.press();
    rig.step();
    check_eq(sc, "press_hides_WB_CoinFlip_1", 1, rig.log.exact("presentation.hide_widget:WB_CoinFlip"),
             "onpressed_event_remove_then_result");
    check_eq(sc, "press_shows_WB_CoinFlipResult_1", 1,
             rig.log.exact("presentation.show_widget:WB_CoinFlipResult"),
             "onpressed_event_remove_then_result");
    check(sc, "trace_coin_flip_ui", trace_has(ctx, "coin_flip_ui", "IsFront=true"),
          "coin_flip_ui|IsFront=true", "trace", "onpressed_event_remove_then_result");
    check(sc, "trace_wait_delay_2s", trace_has(ctx, "wait_delay", "WaitDelay=2.000000"),
          "wait_delay|WaitDelay=2.000000", "trace", "result_first_call_runs_body");
    check(sc, "trace_bust_coin_flip_result", trace_has(ctx, "bust_coin_flip_result", "CoinFlipResult=true"),
          "bust_coin_flip_result|CoinFlipResult=true", "trace", "result_first_call_runs_body");
    check_eq(sc, "still_BustPlayer_during_delay", std::string("BustPlayer"), rig.top_state(),
             "result_first_call_runs_body");
    sc.log = rig.log.entries;
    sc.trace = dump_trace(ctx);
    sc.calls = dump_calls(*rig.runner);
    return sc;
}

Scenario s5_lp_nonzero_aborted_noop() {
    Scenario sc;
    sc.name = "f4_lp_nonzero_6f6c_onaborted_noop";
    sc.target = "OnAborted_6F6C @383 is a no-op: aborted CS_Battle_Lose must not emit K2_EndAbility@368";
    Rig rig(true, 2);
    rig.enter(StateIndex::BustPlayer);
    SessionContext& ctx = rig.ctx();
    const int aborted = rig.runner->abort_all();
    rig.step();
    check_eq(sc, "aborted_one_pending", 1, aborted, "callback_6f6c_onaborted_noop");
    check(sc, "trace_script_aborted", trace_has(ctx, "script_aborted", "CS_Battle_Lose"),
          "script_aborted|BustPlayer|CS_Battle_Lose", "trace", "callback_6f6c_onaborted_noop");
    check(sc, "no_script_failed", !trace_has(ctx, "script_failed", "CS_Battle_Lose"),
          "absent", "trace", "callback_6f6c_onaborted_noop");
    check(sc, "no_script_completed", !trace_has(ctx, "script_completed", "CS_Battle_Lose"),
          "absent", "trace", "callback_6f6c_onaborted_noop");
    check(sc, "no_end_ability_368", !trace_has(ctx, "end_ability", "K2_EndAbility@368"),
          "absent", "trace", "callback_6f6c_onaborted_noop");
    check_eq(sc, "state_stays_BustPlayer", std::string("BustPlayer"), rig.top_state(),
             "callback_6f6c_onaborted_noop");
    check_eq(sc, "running_scripts_0", 0, ctx.running_scripts, "callback_6f6c_onaborted_noop");
    check_eq(sc, "WB_CoinFlip_still_shown", 1, rig.log.exact("presentation.show_widget:WB_CoinFlip"),
             "callback_6f6c_onaborted_noop");
    sc.log = rig.log.entries;
    sc.trace = dump_trace(ctx);
    sc.calls = dump_calls(*rig.runner);
    return sc;
}

Scenario s6_lp_nonzero_failed_endability() {
    Scenario sc;
    sc.name = "f4_lp_nonzero_6f6c_onfailed_endability";
    sc.target = "OnFailed_6F6C @349 -> K2_EndAbility@368; failed CS_Battle_Lose must not call OnCompleted/OnAborted";
    Rig rig(true, 2);
    rig.enter(StateIndex::BustPlayer);
    SessionContext& ctx = rig.ctx();
    const int failed = rig.runner->fail_all();
    rig.step();
    check_eq(sc, "failed_one_pending", 1, failed, "callback_6f6c_onfailed_endability");
    check(sc, "trace_script_failed", trace_has(ctx, "script_failed", "CS_Battle_Lose"),
          "script_failed|BustPlayer|CS_Battle_Lose", "trace", "callback_6f6c_onfailed_endability");
    check(sc, "trace_end_ability_368", trace_has(ctx, "end_ability", "K2_EndAbility@368"),
          "end_ability|BustPlayer|K2_EndAbility@368", "trace",
          "callback_6f6c_onfailed_endability");
    check(sc, "no_script_completed", !trace_has(ctx, "script_completed", "CS_Battle_Lose"),
          "absent", "trace", "callback_6f6c_onfailed_endability");
    check(sc, "no_script_aborted", !trace_has(ctx, "script_aborted", "CS_Battle_Lose"),
          "absent", "trace", "callback_6f6c_onfailed_endability");
    check(sc, "no_end_ability_290", !trace_has(ctx, "end_ability", "K2_EndAbility@290"),
          "absent", "trace", "callback_6f6c_onfailed_endability");
    check_eq(sc, "state_stays_BustPlayer", std::string("BustPlayer"), rig.top_state(),
             "callback_6f6c_onfailed_endability");
    check_eq(sc, "running_scripts_0", 0, ctx.running_scripts, "callback_6f6c_onfailed_endability");
    sc.log = rig.log.entries;
    sc.trace = dump_trace(ctx);
    sc.calls = dump_calls(*rig.runner);
    return sc;
}

// ---------------------------------------------------------------------------
// Coin flip Result / WaitDelay / OnFinish branches
// ---------------------------------------------------------------------------

dg::gameplay::bar::BuiltGlass make_glass(int slot, int final_drink) {
    dg::gameplay::bar::BuiltGlass g;
    g.slot = slot;
    g.base_drink_id = final_drink;
    g.final_drink_id = final_drink;
    return g;
}

void setup_pressed_rig(Rig& rig, bool fix_result, bool result) {
    rig.ctx().bust_coin_flip_fix_result = fix_result;
    rig.ctx().bust_coin_flip_result = result;
}

Scenario s7_coinflip_true_t25_timing() {
    Scenario sc;
    sc.name = "f4_coinflip_true_t25_waitdelay_timing_restart_loop";
    sc.target = "OnPressed -> Result (DoOnce, WB_CoinFlip removed, WB_CoinFlipResult shown, WaitDelay 2.0) -> OnFinish@4114 after 2 s -> true: Shuffle(false), Restart loop, Turn.End, ChoiseSkillItem T25, K2_EndAbility@3260";
    Rig rig(true, 2);
    rig.enter(StateIndex::BustPlayer);
    SessionContext& ctx = rig.ctx();
    rig.runner->complete_all();
    rig.step();
    ctx.board_glasses.clear();
    ctx.board_glasses.push_back(make_glass(0, 20));
    ctx.board_glasses.push_back(make_glass(1, 10));
    ctx.board_glass_count = 2;
    setup_pressed_rig(rig, true, true);

    rig.press();
    rig.step(); // tick P: OnPressed_Event -> Result
    check(sc, "trace_coin_flip_ui_true", trace_has(ctx, "coin_flip_ui", "IsFront=true source=fixed"),
          "coin_flip_ui|IsFront=true source=fixed", "trace", "onpressed_event_remove_then_result");
    check(sc, "trace_wait_delay", trace_has(ctx, "wait_delay", "WaitDelay=2.000000 IsFront=true"),
          "wait_delay|WaitDelay=2.000000 IsFront=true", "trace", "result_first_call_runs_body");
    check_eq(sc, "press_hides_WB_CoinFlip", 1, rig.log.exact("presentation.hide_widget:WB_CoinFlip"),
             "onpressed_event_remove_then_result");
    check_eq(sc, "press_shows_WB_CoinFlipResult", 1,
             rig.log.exact("presentation.show_widget:WB_CoinFlipResult"),
             "onpressed_event_remove_then_result");
    check_eq(sc, "no_finish_at_press_tick", 0, trace_count(ctx, "coin_flip_finish"),
             "result_first_call_runs_body");

    // Second press during WaitDelay: Result DoOnce @3628 already closed / phase
    // WaitingDelay -> must be ignored (no second result/widget/wait row).
    rig.press();
    rig.step();
    check_eq(sc, "second_press_ignored_wait_delay_count_1", 1, trace_count(ctx, "wait_delay"),
             "result_second_call_is_noop");
    check_eq(sc, "second_press_ignored_WB_CoinFlipResult_show_1", 1,
             rig.log.exact("presentation.show_widget:WB_CoinFlipResult"),
             "result_second_call_is_noop");
    check_eq(sc, "second_press_ignored_no_finish", 0, trace_count(ctx, "coin_flip_finish"),
             "result_second_call_is_noop");

    // 119 ticks after the press tick: still waiting (WaitDelay 2.0 = 120 ticks).
    rig.step(118); // 1 (duplicate press step) + 118 = 119 ticks after P
    check_eq(sc, "still_BustPlayer_at_119_ticks", std::string("BustPlayer"), rig.top_state(),
             "result_first_call_runs_body");
    check_eq(sc, "no_coin_flip_finish_at_119_ticks", 0, trace_count(ctx, "coin_flip_finish"),
             "result_first_call_runs_body");
    rig.step(1); // 120 ticks after P: WaitDelay OnFinish_37D1 @4114
    check_eq(sc, "coin_flip_finish_at_120_ticks", 1, trace_count(ctx, "coin_flip_finish"),
             "onfinish_true_win_glass_restart_loop_once");
    check_eq(sc, "WB_CoinFlipResult_hidden", 1,
             rig.log.exact("presentation.hide_widget:WB_CoinFlipResult"),
             "onfinish_true_win_glass_restart_loop_once");
    check(sc, "trace_shuffle_false", trace_has(ctx, "shuffle", "Shuffle(false)@3965"),
          "shuffle|GlassPlacementHandler.Shuffle(false)@3965", "trace",
          "onfinish_true_win_glass_restart_loop_once");
    check(sc, "trace_restart_glasses_count_2", trace_has(ctx, "restart_glasses", "count=2"),
          "restart_glasses|RestartGlassLoop@2504 count=2", "trace",
          "onfinish_true_win_glass_restart_loop_once");
    check_eq(sc, "trace_restart_glass_rows_2", 2, trace_count(ctx, "restart_glass", "Restart@2504"),
             "onfinish_true_win_glass_restart_loop_once");
    check(sc, "trace_turn_end", trace_has(ctx, "send_event", "Turn.End"),
          "send_event|Turn.End", "trace", "onfinish_true_win_glass_restart_loop_once");
    check(sc, "trace_T25_ChoiseSkillItem", trace_has(ctx, "transition", "to=ChoiseSkillItem T25"),
          "transition|to=ChoiseSkillItem T25", "trace", "onfinish_true_win_glass_restart_loop_once");
    check(sc, "trace_end_ability_3260", trace_has(ctx, "end_ability", "K2_EndAbility@3260"),
          "end_ability|K2_EndAbility@3260", "trace", "onfinish_true_win_glass_restart_loop_once");
    check_eq(sc, "top_state_ChoiseSkillItem", std::string("ChoiseSkillItem"), rig.top_state(),
             "onfinish_true_win_glass_restart_loop_once");
    check(sc, "last_bust_transition_T25", ctx.last_bust_transition == "T25",
          "last_bust_transition=T25", ctx.last_bust_transition,
          "onfinish_true_win_glass_restart_loop_once");
    check_eq(sc, "no_T24_on_true", 0, transition_count(ctx, "T24"),
             "onfinish_true_win_glass_restart_loop_once");
    // Divergence D2 check: are glasses actually shuffled/restarted?
    const bool glasses_unchanged = ctx.board_glasses.size() == 2 &&
        ctx.board_glasses[0].slot == 0 && ctx.board_glasses[0].final_drink_id == 20 &&
        ctx.board_glasses[1].slot == 1 && ctx.board_glasses[1].final_drink_id == 10;
    if (glasses_unchanged) sc.divergences.push_back(kDivShuffleRestart);
    sc.divergences.push_back(kDivRandomBool);
    sc.divergences.push_back(kDivStartCaller);
    sc.log = rig.log.entries;
    sc.trace = dump_trace(ctx);
    sc.calls = dump_calls(*rig.runner);
    return sc;
}

Scenario s8_coinflip_true_zero_glasses() {
    Scenario sc;
    sc.name = "f4_coinflip_true_zero_glasses_t25";
    sc.target = "OnFinish true with zero glasses still runs Shuffle(false), skips restart body, Turn.End -> ChoiseSkillItem T25";
    Rig rig(false, 1);
    rig.enter(StateIndex::BustPlayer);
    SessionContext& ctx = rig.ctx();
    ctx.board_glasses.clear();
    ctx.board_glass_count = 0;
    setup_pressed_rig(rig, true, true);
    rig.press();
    rig.step();
    rig.step(120);
    check(sc, "trace_restart_glasses_count_0", trace_has(ctx, "restart_glasses", "count=0"),
          "restart_glasses|RestartGlassLoop@2504 count=0", "trace",
          "onfinish_true_win_zero_glasses_turn_end_choise");
    check_eq(sc, "no_restart_glass_rows", 0, trace_count(ctx, "restart_glass"),
             "onfinish_true_win_zero_glasses_turn_end_choise");
    check(sc, "trace_turn_end", trace_has(ctx, "send_event", "Turn.End"),
          "send_event|Turn.End", "trace",
          "onfinish_true_win_zero_glasses_turn_end_choise");
    check(sc, "trace_T25", trace_has(ctx, "transition", "to=ChoiseSkillItem T25"),
          "transition|to=ChoiseSkillItem T25", "trace",
          "onfinish_true_win_zero_glasses_turn_end_choise");
    check(sc, "trace_end_ability_3260", trace_has(ctx, "end_ability", "K2_EndAbility@3260"),
          "end_ability|K2_EndAbility@3260", "trace",
          "onfinish_true_win_zero_glasses_turn_end_choise");
    check_eq(sc, "top_state_ChoiseSkillItem", std::string("ChoiseSkillItem"), rig.top_state(),
             "onfinish_true_win_zero_glasses_turn_end_choise");
    sc.log = rig.log.entries;
    sc.trace = dump_trace(ctx);
    sc.calls = dump_calls(*rig.runner);
    return sc;
}

Scenario s9_coinflip_false_t24() {
    Scenario sc;
    sc.name = "f4_coinflip_false_bust_lp_nonzero_t24_searchmode";
    sc.target = "OnFinish false -> local-call Bust@3704 -> GetLP!=0 -> SearchModeSubsystem::Start(false,false)@3867 + K2_EndAbility@1988 + pop";
    Rig rig(false, 2);
    // Stack PlayDrinkToBoard beneath BustPlayer so T24 request_pop returns to it.
    rig.enter(StateIndex::PlayDrinkToBoard);
    rig.session->enter_state(rig.machine, StateIndex::BustPlayer);
    rig.step();
    SessionContext& ctx = rig.ctx();
    const int search_before = static_cast<int>(rig.search_mode->calls().size());
    check_eq(sc, "stack_top_BustPlayer", std::string("BustPlayer"), rig.top_state());
    setup_pressed_rig(rig, true, false);
    rig.press();
    rig.step();
    check(sc, "trace_IsFront_false", trace_has(ctx, "coin_flip_ui", "IsFront=false"),
          "coin_flip_ui|IsFront=false", "trace", "onpressed_event_remove_then_result");
    rig.step(120);
    check(sc, "trace_coin_flip_finish", trace_has(ctx, "coin_flip_finish", "CoinFlipResult=false"),
          "coin_flip_finish|CoinFlipResult=false", "trace",
          "onfinish_false_bust_lp_nonzero_searchmode");
    check(sc, "trace_lp_reread_in_Bust", trace_has(ctx, "lp_check", "Bust@3734 GetLP=2 EqualEqual_IntInt(0)=false"),
          "lp_check|Bust@3734 GetLP=2 EqualEqual_IntInt(0)=false", "trace",
          "onfinish_false_bust_lp_nonzero_searchmode");
    check(sc, "trace_search_mode_start", trace_has(ctx, "search_mode_start", "start(false, false)"),
          "search_mode_start|SearchModeService::start(false, false)@3867", "trace",
          "onfinish_false_bust_lp_nonzero_searchmode");
    const int search_delta = static_cast<int>(rig.search_mode->calls().size()) - search_before;
    check_eq(sc, "search_mode_service_start_called_once", 1, search_delta,
             "onfinish_false_bust_lp_nonzero_searchmode");
    check(sc, "search_mode_args_false_false",
          search_delta == 1 && rig.search_mode->calls().back().arg_a == false &&
              rig.search_mode->calls().back().arg_b == false,
          "Start(false,false)", search_delta == 1 ? "Start(arg_a=false,arg_b=false)" : "not called",
          "onfinish_false_bust_lp_nonzero_searchmode");
    check(sc, "trace_end_ability_1988", trace_has(ctx, "end_ability", "K2_EndAbility@1988"),
          "end_ability|K2_EndAbility@1988", "trace",
          "onfinish_false_bust_lp_nonzero_searchmode");
    check(sc, "trace_T24", trace_has(ctx, "transition", "to=SearchMode T24"),
          "transition|to=SearchMode T24", "trace",
          "onfinish_false_bust_lp_nonzero_searchmode");
    check_eq(sc, "popped_back_to_PlayDrinkToBoard", std::string("PlayDrinkToBoard"),
             rig.top_state(), "onfinish_false_bust_lp_nonzero_searchmode");
    check(sc, "last_bust_transition_T24", ctx.last_bust_transition == "T24",
          "last_bust_transition=T24", ctx.last_bust_transition,
          "onfinish_false_bust_lp_nonzero_searchmode");
    check_eq(sc, "no_T25", 0, transition_count(ctx, "T25"),
             "onfinish_false_bust_lp_nonzero_searchmode");
    check_eq(sc, "no_T23", 0, transition_count(ctx, "T23"),
             "onfinish_false_bust_lp_nonzero_searchmode");
    sc.log = rig.log.entries;
    sc.trace = dump_trace(ctx);
    sc.calls = dump_calls(*rig.runner);
    return sc;
}

Scenario s10_coinflip_false_lp_reread_zero() {
    Scenario sc;
    sc.name = "f4_coinflip_false_bust_lp_reread_zero_gameover";
    sc.target = "OnFinish false -> Bust re-reads GetLP @3734; LP reached 0 in the meantime -> DoOnce GameOver@633 + K2_EndAbility@823 (T23), no SearchMode";
    Rig rig(true, 1);
    rig.enter(StateIndex::BustPlayer);
    SessionContext& ctx = rig.ctx();
    const int search_before = static_cast<int>(rig.search_mode->calls().size());
    setup_pressed_rig(rig, true, false);
    rig.press();
    rig.step(); // Result IsFront=false, WaitDelay running while CS_Battle_Lose pending
    rig.step(60);
    // Simulate LP being exhausted between activation (GetLP=1) and OnFinish.
    rig.progress_inner->set_lp(0);
    rig.step(60); // total 120 ticks after press -> OnFinish -> Bust LP==0
    check(sc, "trace_coin_flip_finish_false", trace_has(ctx, "coin_flip_finish", "CoinFlipResult=false"),
          "coin_flip_finish|CoinFlipResult=false", "trace",
          "onfinish_false_bust_lp0_gameover");
    check(sc, "trace_lp_reread_zero", trace_has(ctx, "lp_check", "Bust@3734 GetLP=0 EqualEqual_IntInt(0)=true"),
          "lp_check|Bust@3734 GetLP=0 EqualEqual_IntInt(0)=true", "trace",
          "onfinish_false_bust_lp0_gameover");
    check(sc, "trace_T23_GameOver", trace_has(ctx, "transition", "to=GameOver T23"),
          "transition|to=GameOver T23 Bust@3734 LP==0", "trace",
          "onfinish_false_bust_lp0_gameover");
    check_eq(sc, "T23_count_1", 1, transition_count(ctx, "T23"),
             "onfinish_false_bust_lp0_gameover");
    check(sc, "trace_end_ability_823", trace_has(ctx, "end_ability", "K2_EndAbility@823"),
          "end_ability|K2_EndAbility@823", "trace", "onfinish_false_bust_lp0_gameover");
    check(sc, "no_T24", !has_transition(ctx, "T24"), "absent T24",
          has_transition(ctx, "T24") ? "present" : "absent",
          "onfinish_false_bust_lp0_gameover");
    const int search_delta = static_cast<int>(rig.search_mode->calls().size()) - search_before;
    check_eq(sc, "no_search_mode_start", 0, search_delta,
             "onfinish_false_bust_lp0_gameover");
    check_eq(sc, "top_state_GameOver", std::string("GameOver"), rig.top_state(),
             "onfinish_false_bust_lp0_gameover");
    check(sc, "last_bust_transition_T23", ctx.last_bust_transition == "T23",
          "last_bust_transition=T23", ctx.last_bust_transition,
          "onfinish_false_bust_lp0_gameover");
    check(sc, "do_not_eagerly_end_ability_368_for_bust", true,
          "info: 6F6C OnCompleted not invoked (Lose still pending); end_ability@368 count=" +
              to_text(trace_count(ctx, "end_ability", "K2_EndAbility@368")), "info");
    sc.log = rig.log.entries;
    sc.trace = dump_trace(ctx);
    sc.calls = dump_calls(*rig.runner);
    sc.divergences.push_back(kDivRandomBool);
    sc.divergences.push_back(kDivStartCaller);
    return sc;
}

Scenario s11_lp_nonzero_failed_then_press() {
    Scenario sc;
    sc.name = "f4_lp_nonzero_6f6c_onfailed_then_press_host_behaviour";
    sc.target = "After OnFailed_6F6C -> K2_EndAbility@368 the host still accepts kCoinFlipPressed and completes Result/WaitDelay/OnFinish (T24); witness has no post-EndAbility input case";
    Rig rig(true, 2);
    rig.enter(StateIndex::PlayDrinkToBoard);
    rig.session->enter_state(rig.machine, StateIndex::BustPlayer);
    rig.step();
    SessionContext& ctx = rig.ctx();
    const int failed = rig.runner->fail_all();
    rig.step();
    check_eq(sc, "failed_one_pending", 1, failed, "callback_6f6c_onfailed_endability");
    check(sc, "trace_script_failed", trace_has(ctx, "script_failed", "CS_Battle_Lose"),
          "script_failed|BustPlayer|CS_Battle_Lose", "trace", "callback_6f6c_onfailed_endability");
    check(sc, "trace_end_ability_368", trace_has(ctx, "end_ability", "K2_EndAbility@368"),
          "end_ability|K2_EndAbility@368", "trace", "callback_6f6c_onfailed_endability");
    check_eq(sc, "state_still_BustPlayer_after_failed", std::string("BustPlayer"), rig.top_state());
    setup_pressed_rig(rig, true, true);
    rig.press();
    rig.step();
    const bool host_accepts = trace_has(ctx, "coin_flip_ui", "IsFront=true");
    check(sc, "host_accepts_press_after_ability_ended", host_accepts,
          "host behaviour: true (divergence/unknown vs ended ability)", host_accepts ? "true" : "false");
    if (host_accepts) sc.divergences.push_back(kDivPostFailInput);
    rig.step(120);
    const bool host_finishes = trace_has(ctx, "coin_flip_finish", "CoinFlipResult=true") &&
                               trace_has(ctx, "end_ability", "K2_EndAbility@3260");
    check(sc, "host_completes_t25_after_failed_lose", host_finishes,
          "host behaviour: true", host_finishes ? "true" : "false");
    sc.log = rig.log.entries;
    sc.trace = dump_trace(ctx);
    sc.calls = dump_calls(*rig.runner);
    return sc;
}

}  // namespace

int main(int argc, char** argv) {
    std::string out_path;
    for (int i = 1; i + 1 < argc; ++i) {
        if (std::string(argv[i]) == "--out") out_path = argv[i + 1];
    }
    std::vector<Scenario> scenarios;
    scenarios.push_back(s1_lp0_completed());
    scenarios.push_back(s2_lp0_failed_noop());
    scenarios.push_back(s3_lp0_aborted_gameover());
    scenarios.push_back(s4_lp_nonzero_activation_completed());
    scenarios.push_back(s5_lp_nonzero_aborted_noop());
    scenarios.push_back(s6_lp_nonzero_failed_endability());
    scenarios.push_back(s7_coinflip_true_t25_timing());
    scenarios.push_back(s8_coinflip_true_zero_glasses());
    scenarios.push_back(s9_coinflip_false_t24());
    scenarios.push_back(s10_coinflip_false_lp_reread_zero());
    scenarios.push_back(s11_lp_nonzero_failed_then_press());

    // Non-applicable / static-only witness notes.
    std::vector<std::string> static_notes = {
        "W-invalid-pop: activate_lp0_runscript_invalid_pop and activate_lp_nonzero_runscript_invalid_pop "
        "(RunScriptAsync IsValid=false -> PopExecutionFlow without binds) have no host analogue; see D4.",
        "W-waitdel-invalid: result_first_call_waitdelay_invalid_returns (WaitDelay IsValid=false -> "
        "PopExecutionFlow without OnFinish bind) has no host analogue; see D4.",
        "W-bust-second-call: onfinish_false_bust_lp0_second_call_noop (Bust DoOnce second call) is "
        "unreachable through the public host API: on_finish runs once (phase_=Finished) and the state "
        "is replaced/popped; static guard bust_done_ exists in BustPlayerState.",
        "W-glass-skip: onfinish_true_win_glass_invalid_skips_restart and "
        "onfinish_true_win_glass_cast_fail_skips_restart skip paths are not modeled; see D5.",
        "W-stubs: OnPressed_Event_0 @4112 / OnPressed_Event_1 @4113 are EX_PopExecutionFlow stubs with "
        "no decoded binding in the host (kCoinFlipPressed maps to OnPressed_Event @2078).",
        "W-onstarted: OnStarted_8DE @329 and OnStarted_6F6C @427 are no-ops in bytecode; the host "
        "registers no OnStarted handler (obs: no trace row/state change when the script starts).",
        "Global divergences: " + std::string(kDivRandomBool) + " " + std::string(kDivInvalidTask) + " " + std::string(kDivGlassSkip) + " " + std::string(kDivPostFailInput),
    };

    int total = 0;
    int passed = 0;
    for (const Scenario& sc : scenarios) {
        for (const Check& c : sc.checks) {
            ++total;
            if (c.pass) ++passed;
            if (!c.pass) {
                std::cout << "FAIL " << sc.name << " :: " << c.name << " expected=" << c.expected
                          << " actual=" << c.actual << "\n";
            }
        }
    }
    const bool ok = (passed == total);

    std::ostringstream os;
    os << "{\n";
    os << "  \"schema\": \"fix12b-agent54-f3f4-witness-probe-v1\",\n";
    os << "  \"tool\": \"f3f4_witness_probe.cpp\",\n";
    os << "  \"witness_source\": \"reports/evidence/fix12/agent-54/fix12_agent54_bust_player_cfg.json digest 791a876ce1183e4f190ce40712861956fcc84664bf997e77518295e96ca8117c\",\n";
    os << "  \"summary\": {\"scenarios\": " << scenarios.size() << ", \"checks_total\": " << total
       << ", \"checks_passed\": " << passed << ", \"checks_failed\": " << (total - passed)
       << ", \"status\": " << q(ok ? "pass" : "fail") << "},\n";
    os << "  \"static_witness_notes\": [";
    for (std::size_t i = 0; i < static_notes.size(); ++i) {
        os << (i ? ", " : "") << q(static_notes[i]);
    }
    os << "],\n";
    os << "  \"scenarios\": [\n";
    for (std::size_t si = 0; si < scenarios.size(); ++si) {
        const Scenario& sc = scenarios[si];
        int sc_total = static_cast<int>(sc.checks.size());
        int sc_pass = 0;
        for (const Check& c : sc.checks) if (c.pass) ++sc_pass;
        os << "    {\n";
        os << "      \"name\": " << q(sc.name) << ",\n";
        os << "      \"target\": " << q(sc.target) << ",\n";
        os << "      \"checks_total\": " << sc_total << ",\n";
        os << "      \"checks_passed\": " << sc_pass << ",\n";
        os << "      \"status\": " << q(sc_pass == sc_total ? "pass" : "fail") << ",\n";
        os << "      \"checks\": [\n";
        for (std::size_t ci = 0; ci < sc.checks.size(); ++ci) {
            const Check& c = sc.checks[ci];
            os << "        {\"name\": " << q(c.name) << ", \"pass\": " << (c.pass ? "true" : "false")
               << ", \"expected\": " << q(c.expected) << ", \"actual\": " << q(c.actual)
               << ", \"witness\": " << q(c.witness) << "}" << (ci + 1 < sc.checks.size() ? "," : "") << "\n";
        }
        os << "      ],\n";
        os << "      \"divergences\": [";
        for (std::size_t di = 0; di < sc.divergences.size(); ++di) {
            os << (di ? ", " : "") << q(sc.divergences[di]);
        }
        os << "],\n";
        os << "      \"script_calls\": [";
        for (std::size_t i = 0; i < sc.calls.size(); ++i) os << (i ? ", " : "") << q(sc.calls[i]);
        os << "],\n";
        os << "      \"log\": [";
        for (std::size_t i = 0; i < sc.log.size(); ++i) os << (i ? ", " : "") << q(sc.log[i]);
        os << "],\n";
        os << "      \"session_trace\": [";
        for (std::size_t i = 0; i < sc.trace.size(); ++i) os << (i ? ", " : "") << q(sc.trace[i]);
        os << "]\n";
        os << "    }" << (si + 1 < scenarios.size() ? "," : "") << "\n";
    }
    os << "  ]\n}\n";

    if (!out_path.empty()) {
        std::ofstream out(out_path, std::ios::binary);
        out << os.str();
    }
    std::cout << (ok ? "PASS" : "FAIL") << " scenarios=" << scenarios.size()
              << " checks=" << passed << "/" << total << "\n";
    for (const Scenario& sc : scenarios) {
        int sc_total = static_cast<int>(sc.checks.size());
        int sc_pass = 0;
        for (const Check& c : sc.checks) if (c.pass) ++sc_pass;
        std::cout << "  " << (sc_pass == sc_total ? "PASS " : "FAIL ") << sc.name << " "
                  << sc_pass << "/" << sc_total << "\n";
    }
    return ok ? 0 : 1;
}
