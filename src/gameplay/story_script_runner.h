// Drunken Goddess Reflux PS4 port - decoded EventScript runner for the
// main-game session (fix12 F8).
//
// SessionContext::run_script dispatches the recovered script names
// (CS_Battle_Lose, CS_Battle_GameOver, CS_EVENT_020_00, ...) through the
// ScriptRunner service. MemoryScriptRunner is a record-only host double; this
// adapter is the real executor: it runs the decoded CBS_ScriptAsset command
// tree from analysis/gameplay/story_bundle.json through dg::story::ScriptVm,
// applies the recovered CBS_ScriptArgs (for example BustPlayer K[65]
// RunScriptAsync(CS_Battle_Lose) with Ints{RemainLife: GetLP()}) and exposes
// the executed command/event stream to the host.
//
// Evidence:
//   * analysis/gameplay/bar_state_machine_recovered.json - GA_MainGameState_
//     BustPlayer @1542/@1579 populates CBS_ScriptArgs.Ints RemainLife=GetLP(),
//     @1615 RunScriptAsync(CS_Battle_Lose).
//   * analysis/gameplay/event_scripts_decoded.json - CS_Battle_Lose exec 10
//     BCS_ChobiCondition_RemainLife (Value=2 / Value=3 switch cases) and exec
//     18 BCS_ChobiCommand_StartSearchMode (Win=false).
//   * src/story/src/vm.cpp - recovered ScriptVm command/condition semantics.
#pragma once

#include <cstdint>
#include <functional>
#include <map>
#include <memory>
#include <optional>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "dg/event_runtime/condition_providers.hpp"
#include "dg/story/vm.hpp"
#include "gameplay/main_game_session.h"

namespace dg::gameplay::session {

// Result of executing one decoded script asset through dg::story::ScriptVm.
struct ScriptExecution {
    std::string script;
    bool found = false;
    bool finished = false;
    bool faulted = false;
    dg::story::VmStatus final_status = dg::story::VmStatus::Idle;
    std::uint64_t executed_commands = 0;
    std::uint64_t unknown_commands = 0;
    std::uint64_t timer_steps = 0;
    int advances = 0;
    int choices = 0;
    int externals = 0;
    int steps = 0;
    std::vector<dg::story::OutputEvent> events;
    std::vector<std::string> diagnostics;
    std::string last_error;

    int event_count(std::string_view kind) const;
    const dg::story::OutputEvent* find_event(std::string_view kind) const;
    // Command events matching command_name (OutputEvent::command_name, which
    // is the decoded export name such as "BCS_ChobiCommand_StartSearchMode_1").
    int command_count(std::string_view command_name) const;
    // All command-class events whose decoded class name equals class_name.
    int class_count(std::string_view class_name) const;
};

// Real ScriptRunner over a decoded dg::story::ScriptLibrary. Script execution
// is synchronous at run_script() time (OnStarted semantics: the script runs
// and its result is captured immediately); when defer_async_callbacks is set,
// async OnCompleted/OnAborted callbacks are held until pump()/abort_pending()
// so callers can model the original blueprint's asynchronous completion.
class StoryScriptRunner final : public ScriptRunner {
public:
    struct Options {
        // Hold async completion callbacks until pump() (default: complete at
        // the end of run_script, like MemoryScriptRunner(true)).
        bool defer_async_callbacks = false;
        bool auto_advance = true;
        bool auto_choose = true;
        int default_choice = 1;
        bool auto_resume_external = true;
        double step_seconds = 0.1;
        int max_steps = 200000;
        std::uint64_t random_seed = 12345;
        bool strict_unknown_commands = false;
        // Evaluate BCS_ChobiCondition_* predicates over a dg::event_runtime
        // RuntimeState snapshot (all 38 decoded providers) when no host
        // evaluator overrides the class. Default true; false restores the
        // always-false fallback for tests that assert missing-provider
        // behaviour.
        bool evaluate_runtime_conditions = true;
        // Optional shared state backing the default evaluator. When null the
        // runner creates its own state via
        // dg::event_runtime::make_runtime_state() (game_level=1,
        // challenge_bgm_level=1, battle/phase/progress flags at defaults).
        std::shared_ptr<dg::event_runtime::RuntimeState> condition_state;
        // fix12 agent-6: optional shared recovered retry-save state
        // (BCS_MainGameSubsystem retry bytes, see retry_save_state.h). When
        // set, every RetryFrom*OnRetry command emitted by an executed script is
        // applied to this state in emission order.
        std::shared_ptr<RetrySaveState> retry_state;
        // Host input for byte[copy+0x280] written by 0x144e20ec0 during
        // RetryFromSearchOnRetry 0x144e0fd00 (active search snapshot flag).
        bool retry_search_snapshot_flag_280 = false;
        // Mirror the runtime event router: RetryFrom* commands set
        // RuntimeState.battle.after_retry=true; apply_battle_start_bonus
        // clears it (port model, see reports/helpers/fix12-agent-6.md).
        bool apply_retry_events_to_conditions = true;
    };

    struct Call {
        std::string script;
        bool async = false;
        ScriptRunArgs args;
    };

    using HostEvaluator = std::function<std::optional<bool>(
        const std::string& class_name, const dg::story::Json& properties)>;

    explicit StoryScriptRunner(
        std::shared_ptr<const dg::story::ScriptLibrary> library);
    StoryScriptRunner(std::shared_ptr<const dg::story::ScriptLibrary> library,
                      Options options);

    void set_host_evaluator(HostEvaluator evaluator) {
        host_evaluator_ = std::move(evaluator);
    }

    // fix12 agent-6: bind the shared retry-save state after construction (used
    // by run_full_round_scenario once the SessionContext exists).
    void set_retry_state(std::shared_ptr<RetrySaveState> state) {
        retry_state_ = std::move(state);
    }

    // Runtime state read by the default BCS_ChobiCondition_* evaluator.
    // Callers (session/playthrough/runtime_engine) can seed it from the live
    // session (game_level, fam_table_level, fam_overkill, current_phase, ...)
    // and ScriptRunArgs.Ints overlay the matching fields per invocation.
    dg::event_runtime::RuntimeState& condition_state() {
        return *condition_state_;
    }
    const dg::event_runtime::RuntimeState& condition_state() const {
        return *condition_state_;
    }

    void run_script(std::string_view script_id, bool async, ScriptDone done) override;
    void run_script(const ScriptRequest& request, ScriptDone done,
                    ScriptDone on_aborted) override;
    // Full invocation with distinct OnFailed continuation (a54 BustPlayer:
    // 8DE OnFailed@41 no-op, 6F6C OnFailed@349 -> K2_EndAbility@368). A
    // missing or faulted script is a failure (on_failed, else on_aborted, else
    // done); an unfinished non-faulted script takes on_aborted (else done).
    void run_script(const ScriptRequest& request, ScriptDone done,
                    ScriptDone on_aborted, ScriptDone on_failed) override;
    void pump() override;
    bool has_pending() const override { return !pending_.empty(); }
    // Completes deferred async scripts through their OnAborted continuation
    // (or done when no separate abort handler was supplied).
    void abort_pending();

    const std::vector<Call>& calls() const { return calls_; }
    const std::vector<ScriptExecution>& executions() const { return executions_; }
    bool has_call(std::string_view script_id) const;
    const ScriptExecution* last_execution(std::string_view script_id) const;
    const std::vector<std::string>& completed() const { return completed_; }
    const std::vector<std::string>& aborted() const { return aborted_; }
    std::size_t pending_count() const { return pending_.size(); }
    const Options& options() const { return options_; }

private:
    struct Pending {
        std::string script;
        ScriptDone done;
        ScriptDone on_aborted;
    };

    ScriptExecution execute(const ScriptRequest& request) const;
    // fix12 agent-6: applies emitted RetryFrom*OnRetry commands to
    // retry_state_ and mirrors RuntimeSaveService's after_retry flag.
    void apply_retry_command_events(
        const std::vector<dg::story::OutputEvent>& events) const;

    std::shared_ptr<const dg::story::ScriptLibrary> library_;
    Options options_;
    std::shared_ptr<dg::event_runtime::RuntimeState> condition_state_;
    std::shared_ptr<RetrySaveState> retry_state_;
    HostEvaluator host_evaluator_;
    std::vector<Call> calls_;
    std::vector<ScriptExecution> executions_;
    std::vector<Pending> pending_;
    std::vector<std::string> completed_;
    std::vector<std::string> aborted_;
};

}  // namespace dg::gameplay::session
