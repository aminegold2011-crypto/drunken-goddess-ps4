// fix12d independent helper probe (agent-36).
//
// Cross-reviews the integrated fix12d preview on top of agent-20/fix12:
//   * a11 F7 residuals: decoded CS_Battle_GameOver effects run on the
//     state-machine clock (ShowEnding/FadeIn/BGMVolume on tick 1, Wait 2.0 +
//     WaitNext -> HideEnding once at tick 127) and Ending_02 suppression;
//   * a50 Retry/Title: WB_GameOver On Retry (G10) / On Title (G11) stay live in
//     Ending_01/Ending_02 after F7 removed the legacy T28 GameOver transition;
//   * F7/T29 legacy duplicate hooks: one sync CS_Battle_GameOver, no T28
//     transition, no GameOver entry, no second async execution;
//   * GameOverState (T20-T27) still runs its own async CS_Battle_GameOver and
//     routes Retry/Title after completion.
//
// Expected values come from the original shipping assets:
//   analysis/gameplay/story_bundle.json cs_battle_gameover (19 commands,
//   sha256 71839b3f0a834a9601602a7507d3acca794c2cecdbf41eb751dc84c4e723bbed):
//   AchieveEnding(1) -> ShowEnding(T_ENDING_000, END_HEADING_BAD,
//   END_000_VOICE, END_000, FadeSeconds 0.3) -> FadeIn(0.5) ->
//   SetBGMVolume(0.3, 0.3) -> Wait(2.0) -> WaitNext -> HideEnding(0.3/0.2);
//   analysis/gameplay/p15_agent34_ending_closure.json:
//   Ending_01 message key D7C4F3C04187C6B2839848BE2A35306E / source text,
//   Ending_02 CDO-only (2 exports, 0 functions);
//   analysis/ui/umg_bytecode_lift.json entries 3956/4116: WB_GameOver On Retry /
//   On Title G10/G11.
//
// Usage: fix12d_independent_probe <path/to/story_bundle.json>
// Exit code 0 on completion (checks report PASS/FAIL; exit 2 on load error).

#include <cmath>
#include <cstdint>
#include <cstdio>
#include <fstream>
#include <iostream>
#include <memory>
#include <string>
#include <string_view>
#include <vector>

#include "core/state_machine.h"
#include "dg/story/script.hpp"
#include "gameplay/main_game_session.h"
#include "gameplay/story_script_runner.h"

namespace story = dg::story;
using namespace dg::gameplay::session;

namespace {

int g_checks = 0;
int g_failed = 0;

void check(bool ok, const std::string& name, const std::string& detail) {
    ++g_checks;
    if (!ok) {
        ++g_failed;
    }
    std::cout << (ok ? "PASS " : "FAIL ") << name << " | " << detail << "\n";
}

bool trace_has(const SessionContext& ctx, std::string_view action,
               std::string_view state, std::string_view detail_sub) {
    for (const SessionTraceEntry& entry : ctx.trace) {
        if (entry.action != action) continue;
        if (!state.empty() && entry.state != state) continue;
        if (!detail_sub.empty() && entry.detail.find(detail_sub) == std::string::npos) {
            continue;
        }
        return true;
    }
    return false;
}

int trace_count(const SessionContext& ctx, std::string_view action,
                std::string_view state, std::string_view detail_sub) {
    int n = 0;
    for (const SessionTraceEntry& entry : ctx.trace) {
        if (entry.action != action) continue;
        if (!state.empty() && entry.state != state) continue;
        if (!detail_sub.empty() && entry.detail.find(detail_sub) == std::string::npos) {
            continue;
        }
        ++n;
    }
    return n;
}

struct TimedPresentationEvent {
    int tick = 0;
    std::string kind;
    std::string detail;
};

struct Rig {
    std::shared_ptr<StoryScriptRunner> runner;
    std::shared_ptr<MemoryProgressService> progress;
    std::shared_ptr<MemoryPresentationService> presentation;
    std::shared_ptr<MemoryMapNavigationService> navigation;
    std::shared_ptr<MemorySearchModeService> search_mode;
    std::shared_ptr<MemoryGameMenuService> game_menu;
    dg::core::StateMachine machine;
    MainGameSession session;

    explicit Rig(std::shared_ptr<const story::ScriptLibrary> library)
        : runner(std::make_shared<StoryScriptRunner>(library)),
          progress(std::make_shared<MemoryProgressService>()),
          presentation(std::make_shared<MemoryPresentationService>()),
          navigation(std::make_shared<MemoryMapNavigationService>()),
          search_mode(std::make_shared<MemorySearchModeService>()),
          game_menu(std::make_shared<MemoryGameMenuService>()),
          machine(),
          session(make_deps()) {}

    SessionDependencies make_deps() {
        SessionDependencies deps;
        deps.scripts = runner;
        deps.progress = progress;
        deps.presentation = presentation;
        deps.search_mode = search_mode;
        deps.navigation = navigation;
        deps.game_menu = game_menu;
        return deps;
    }

    SessionContext& ctx() { return *session.context(); }
    std::string top() const { return std::string(machine.top_name()); }
    void step(int count = 1) {
        for (int i = 0; i < count; ++i) {
            machine.step(1.0 / 60.0);
        }
    }
    void push(dg::core::EventType type) { (void)machine.events().push(type); }

    // Runs `ticks` single-tick steps starting at `first_tick` and records every
    // new presentation event with the 1-based state-machine tick it fired on.
    std::vector<TimedPresentationEvent> run_timed(int ticks, int first_tick) {
        std::vector<TimedPresentationEvent> out;
        for (int t = 0; t < ticks; ++t) {
            const std::size_t before = presentation->events().size();
            machine.step(1.0 / 60.0);
            const auto& events = presentation->events();
            for (std::size_t i = before; i < events.size(); ++i) {
                out.push_back({first_tick + t, events[i].kind, events[i].detail});
            }
        }
        return out;
    }
};

int count_kind(const MemoryPresentationService& service, std::string_view kind,
               std::string_view detail) {
    int n = 0;
    for (const auto& event : service.events()) {
        if (event.kind == kind && event.detail == detail) ++n;
    }
    return n;
}

void print_timed(const std::vector<TimedPresentationEvent>& events) {
    for (const auto& e : events) {
        std::cout << "  tick=" << e.tick << " " << e.kind << " | " << e.detail << "\n";
    }
}

// ---------------------------------------------------------------------------
// Ending_01 with StoryScriptRunner: exact tick-by-tick decoded effect timeline.
// ---------------------------------------------------------------------------
void probe_ending_01_clock(const std::shared_ptr<const story::ScriptLibrary>& library) {
    std::cout << "=== ending_01_story_clock ===\n";
    Rig rig(library);
    rig.session.enter_state(rig.machine, StateIndex::Ending_01);
    const auto events = rig.run_timed(135, 1);
    print_timed(events);

    const std::vector<TimedPresentationEvent> expected_tick1 = {
        {1, "show_widget", "WB_Ending_Kari"},
        {1, "set_text", "WB_Ending_Kari.EndingID=1"},
        {1, "set_text",
         "WB_Ending_Kari.Message=\xE3\x82\xA2\xE3\x83\x8F\xE3\x83\x8F\xE3\x83\x8F\xE3\x83\x8F\xEF\xBC\x81"
         "\xE3\x80\x80\xE6\xAD\xBB\xE3\x81\xAF\xE6\x95\x91\xE3\x81\x84\xEF\xBC\x81"
         "\xE3\x80\x80\xE6\xAD\xBB\xE3\x81\xAF\xE6\x95\x91\xE3\x81\x84\xEF\xBC\x81"
         "\r\n\xE3\x81\xBE\xE3\x81\xA3\xE3\x81\x9F\xE3\x81\x8F\xE3\x82\x82"
         "\xE3\x81\xA3\xE3\x81\xA6\xE3\x80\x81\xE6\xAD\xBB\xE3\x81\xAF\xE6\x95\x91"
         "\xE3\x81\x84\xE3\x81\xA0\xE3\x81\xAD\xE3\x81\x88\xEF\xBC\x81"},
        {1, "show_widget", "WB_Ending"},
        {1, "set_text", "WB_Ending.Heading=END_HEADING_BAD"},
        {1, "set_text", "WB_Ending.Name=END_000"},
        {1, "audio", "END_000_VOICE"},
        {1, "camera_fade", "0.50"},
        {1, "bgm_volume", "0.30"},
        {1, "set_text", "WB_Ending_Kari.TextBlock_EndingID=Ending ID 1"},
        {1, "show_widget", "WB_GameOver"},
        {1, "hide_widget", "WB_Ending_Kari"},
        {127, "hide_widget", "WB_Ending"},
    };
    bool sequence_ok = events.size() == expected_tick1.size();
    if (sequence_ok) {
        for (std::size_t i = 0; i < events.size(); ++i) {
            if (events[i].tick != expected_tick1[i].tick ||
                events[i].kind != expected_tick1[i].kind ||
                events[i].detail != expected_tick1[i].detail) {
                sequence_ok = false;
                break;
            }
        }
    }
    check(sequence_ok,
          "ending_01_event_timeline",
          "events=" + std::to_string(events.size()) + " expected=" +
              std::to_string(expected_tick1.size()) +
              " hide_WB_Ending_tick=" +
              (events.empty() ? std::string("none") : std::to_string(events.back().tick)));

    const SessionContext& ctx = rig.ctx();
    check(rig.top() == "Ending_01" && rig.machine.depth() == 1,
          "ending_01_top_unchanged", "top=" + rig.top() + " depth=" +
                                         std::to_string(rig.machine.depth()));
    check(rig.runner->calls().size() == 1 && rig.runner->calls()[0].script == "CS_Battle_GameOver" &&
              !rig.runner->calls()[0].async,
          "ending_01_single_sync_script",
          "calls=" + std::to_string(rig.runner->calls().size()) +
              " async=" + (rig.runner->calls().empty()
                               ? std::string("none")
                               : std::to_string(rig.runner->calls()[0].async)));
    check(rig.runner->executions().size() == 1,
          "ending_01_single_execution", "executions=" + std::to_string(rig.runner->executions().size()));
    check(rig.progress->achieved_endings().size() == 1 && rig.progress->achieved_endings()[0] == 1,
          "ending_01_achieved_id1",
          "achieved=" + std::to_string(rig.progress->achieved_endings().size()));
    check(trace_count(ctx, "script", "Ending_01", "CS_Battle_GameOver sync") == 1,
          "ending_01_trace_script_sync_once",
          "count=" + std::to_string(trace_count(ctx, "script", "Ending_01", "CS_Battle_GameOver sync")));
    check(trace_count(ctx, "script", "GameOver", "CS_Battle_GameOver async") == 0 &&
              trace_count(ctx, "script", "Ending_01", "CS_Battle_GameOver async") == 0,
          "ending_01_no_duplicate_async",
          "async_rows=" + std::to_string(trace_count(ctx, "script", "", "CS_Battle_GameOver async")));
    check(!trace_has(ctx, "transition", "", "to=GameOver") && !trace_has(ctx, "enter", "GameOver", "") &&
              trace_count(ctx, "transition", "Ending_01", "T28") == 0,
          "ending_01_no_t28_gameover_transition",
          "to_GameOver=" + std::to_string(trace_count(ctx, "transition", "", "to=GameOver")) +
              " enter_GameOver=" + std::to_string(trace_count(ctx, "enter", "GameOver", "")) +
              " T28=" + std::to_string(trace_count(ctx, "transition", "Ending_01", "T28")));
    check(rig.progress->save_count() == 0 && rig.progress->reset_count() == 0,
          "ending_01_no_gameover_lifecycle",
          "saves=" + std::to_string(rig.progress->save_count()) +
              " resets=" + std::to_string(rig.progress->reset_count()));
    int wait_events = 0;
    if (const ScriptExecution* exec = rig.runner->last_execution("CS_Battle_GameOver")) {
        wait_events = exec->event_count("wait") + exec->event_count("wait_next");
        check(exec->finished && exec->event_count("achieve_ending") == 1 &&
                  exec->event_count("show_ending") == 1 && exec->event_count("hide_ending") == 1 &&
                  exec->event_count("set_bgm_volume") == 1 && wait_events == 2,
              "ending_01_decoded_script_events",
              "finished=" + std::to_string(exec->finished) +
                  " achieve=" + std::to_string(exec->event_count("achieve_ending")) +
                  " show=" + std::to_string(exec->event_count("show_ending")) +
                  " hide=" + std::to_string(exec->event_count("hide_ending")) +
                  " bgm=" + std::to_string(exec->event_count("set_bgm_volume")) +
                  " waits=" + std::to_string(wait_events));
    } else {
        check(false, "ending_01_decoded_script_events", "no CS_Battle_GameOver execution");
    }
}

// ---------------------------------------------------------------------------
// Ending_01 On Retry / On Title with StoryScriptRunner, including early retry
// before the delayed HideEnding fires.
// ---------------------------------------------------------------------------
void probe_ending_01_nav(const std::shared_ptr<const story::ScriptLibrary>& library) {
    std::cout << "=== ending_01_retry_title ===\n";
    {
        Rig rig(library);
        rig.progress->set_lp(1);
        rig.progress->set_run_alcohol_consumed(4);
        rig.progress->mark_fam_won();
        rig.session.enter_state(rig.machine, StateIndex::Ending_01);
        rig.step();
        rig.push(session_events::kGameOverRetry);
        rig.step();
        const SessionContext& ctx = rig.ctx();
        const auto& reqs = rig.navigation->requests();
        bool nav_ok = reqs.size() == 1 &&
                      reqs[0].map_path == "/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame" &&
                      reqs[0].options == "From=NewGame?" && reqs[0].absolute;
        check(rig.machine.depth() == 0 && ctx.level_exited,
              "ending_01_retry_clears_level",
              "depth=" + std::to_string(rig.machine.depth()) +
                  " level_exited=" + std::to_string(ctx.level_exited));
        check(trace_has(ctx, "gameover_retry", "Ending_01",
                        "On Retry WB_Choise right button fade_out_delay=0.600000 "
                        "fade_out_choice=0.500000 K@3956 FadeOut K@4276 WB_Choise.FadeOut K@4312 Delay"),
              "ending_01_retry_trace",
              "rows=" + std::to_string(trace_count(ctx, "gameover_retry", "Ending_01", "")));
        check(trace_has(ctx, "reset_progress_for_new_game", "Ending_01", "K[40] @1252 lp=3") &&
                  trace_has(ctx, "async_save_data", "Ending_01", "K[42] @1324 AsyncSaveData") &&
                  trace_has(ctx, "set_b_start_new_game", "Ending_01", "value=true") &&
                  trace_has(ctx, "transition", "Ending_01",
                            "to=LV_Sandbox_MainGame G10 options=From=NewGame?"),
              "ending_01_retry_lifecycle_rows",
              "reset=" + std::to_string(trace_count(ctx, "reset_progress_for_new_game", "Ending_01", "")) +
                  " save=" + std::to_string(trace_count(ctx, "async_save_data", "Ending_01", "")) +
                  " start_new=" + std::to_string(trace_count(ctx, "set_b_start_new_game", "Ending_01", "")));
        check(rig.progress->reset_count() == 1 && rig.progress->save_count() == 1 &&
                  rig.progress->b_start_new_game() && rig.progress->get_lp() == 3 &&
                  rig.progress->get_run_alcohol_consumed() == 0 && !rig.progress->fam_won(),
              "ending_01_retry_progress_effects",
              "resets=" + std::to_string(rig.progress->reset_count()) +
                  " saves=" + std::to_string(rig.progress->save_count()) +
                  " lp=" + std::to_string(rig.progress->get_lp()) +
                  " fam_won=" + std::to_string(rig.progress->fam_won()));
        check(ctx.pending_script_effects.empty(),
              "ending_01_retry_clears_pending",
              "pending=" + std::to_string(ctx.pending_script_effects.size()));
        check(nav_ok, "ending_01_retry_navigation",
              "requests=" + std::to_string(reqs.size()) +
                  (reqs.empty() ? "" : " path=" + reqs[0].map_path + " options=" + reqs[0].options));
        check(count_kind(*rig.presentation, "camera_fade", "0.60") == 1 &&
                  count_kind(*rig.presentation, "camera_fade", "0.50") == 1,
              "ending_01_retry_both_fades",
              "fade_0.60=" + std::to_string(count_kind(*rig.presentation, "camera_fade", "0.60")) +
                  " decoded_fade_0.50=" +
                  std::to_string(count_kind(*rig.presentation, "camera_fade", "0.50")));
        const int hide_before = count_kind(*rig.presentation, "hide_widget", "WB_Ending");
        rig.step(135);
        const int hide_after = count_kind(*rig.presentation, "hide_widget", "WB_Ending");
        check(hide_after == hide_before && rig.runner->calls().size() == 1,
              "ending_01_retry_no_post_exit_effects",
              "hide_before=" + std::to_string(hide_before) +
                  " hide_after=" + std::to_string(hide_after) +
                  " stale_pending=" + std::to_string(ctx.pending_script_effects.size()) +
                  " calls=" + std::to_string(rig.runner->calls().size()));
    }
    {
        Rig rig(library);
        rig.progress->set_lp(1);
        rig.progress->mark_fam_won();
        rig.session.enter_state(rig.machine, StateIndex::Ending_01);
        rig.step();
        rig.push(session_events::kGameOverTitle);
        rig.step();
        const SessionContext& ctx = rig.ctx();
        const auto& reqs = rig.navigation->requests();
        bool nav_ok = reqs.size() == 1 && reqs[0].map_path == "/Game/Bacchus/Maps/Boot.Boot" &&
                      reqs[0].options == "From=Menu?" && reqs[0].absolute;
        check(trace_has(ctx, "gameover_title", "Ending_01",
                        "On Title WB_Choise left button fade_out_delay=0.600000 "
                        "fade_out_choice=0.500000 K@4116 FadeOut K@1710 WB_Choise.FadeOut K@1746 Delay") &&
                  trace_has(ctx, "transition", "Ending_01", "to=Boot G11 options=From=Menu?") &&
                  rig.machine.depth() == 0 && ctx.level_exited && nav_ok,
              "ending_01_title",
              "rows=" + std::to_string(trace_count(ctx, "gameover_title", "Ending_01", "")) +
                  " depth=" + std::to_string(rig.machine.depth()) +
                  " nav=" + std::to_string(reqs.size()));
        check(rig.progress->reset_count() == 0 && rig.progress->save_count() == 0 &&
                  rig.progress->get_lp() == 1 && !rig.progress->b_start_new_game() &&
                  rig.progress->fam_won() && ctx.pending_script_effects.empty(),
              "ending_01_title_no_reset_save",
              "resets=" + std::to_string(rig.progress->reset_count()) +
                  " saves=" + std::to_string(rig.progress->save_count()) +
                  " fam_won=" + std::to_string(rig.progress->fam_won()) +
                  " pending=" + std::to_string(ctx.pending_script_effects.size()));
    }
}

// ---------------------------------------------------------------------------
// Ending_02 (CDO-only, Q2): suppressed decoded Ending_01 effects + nav helpers.
// ---------------------------------------------------------------------------
void probe_ending_02(const std::shared_ptr<const story::ScriptLibrary>& library) {
    std::cout << "=== ending_02_story_clock ===\n";
    {
        Rig rig(library);
        rig.session.enter_state(rig.machine, StateIndex::Ending_02);
        const auto events = rig.run_timed(135, 1);
        print_timed(events);
        const std::vector<TimedPresentationEvent> expected = {
            {1, "show_widget", "WB_Ending_Kari"},
            {1, "set_text", "WB_Ending_Kari.EndingID=2"},
            {1, "set_text", "WB_Ending_Kari.Message=Ending ID 2"},
            {1, "set_text", "WB_Ending_Kari.TextBlock_EndingID=Ending ID 2"},
            {1, "show_widget", "WB_GameOver"},
            {1, "hide_widget", "WB_Ending_Kari"},
        };
        bool same = events.size() == expected.size();
        if (same) {
            for (std::size_t i = 0; i < events.size(); ++i) {
                if (events[i].tick != expected[i].tick || events[i].kind != expected[i].kind ||
                    events[i].detail != expected[i].detail) {
                    same = false;
                    break;
                }
            }
        }
        check(same, "ending_02_event_timeline",
              "events=" + std::to_string(events.size()) + " expected=" +
                  std::to_string(expected.size()));
        const SessionContext& ctx = rig.ctx();
        check(rig.progress->achieved_endings().size() == 1 &&
                  rig.progress->achieved_endings()[0] == 2 &&
                  trace_count(ctx, "achieve_ending", "Ending_02", "ending_id=2") == 1,
              "ending_02_achieved_id2_only",
              "achieved_count=" + std::to_string(rig.progress->achieved_endings().size()));
        check(count_kind(*rig.presentation, "show_widget", "WB_Ending") == 0 &&
                  count_kind(*rig.presentation, "hide_widget", "WB_Ending") == 0 &&
                  count_kind(*rig.presentation, "camera_fade", "0.50") == 0 &&
                  count_kind(*rig.presentation, "bgm_volume", "0.30") == 0 &&
                  count_kind(*rig.presentation, "audio", "END_000_VOICE") == 0,
              "ending_02_no_decoded_ending_01_effects",
              "WB_Ending_show=" +
                  std::to_string(count_kind(*rig.presentation, "show_widget", "WB_Ending")) +
                  " WB_Ending_hide=" +
                  std::to_string(count_kind(*rig.presentation, "hide_widget", "WB_Ending")) +
                  " fade=" + std::to_string(count_kind(*rig.presentation, "camera_fade", "0.50")) +
                  " bgm=" + std::to_string(count_kind(*rig.presentation, "bgm_volume", "0.30")));
        check(rig.runner->calls().size() == 1 && !rig.runner->calls()[0].async &&
                  rig.runner->calls()[0].script == "CS_Battle_GameOver" &&
                  rig.runner->executions().size() == 1 &&
                  rig.top() == "Ending_02" && rig.machine.depth() == 1 &&
                  trace_count(ctx, "transition", "", "to=GameOver") == 0 &&
                  trace_count(ctx, "transition", "Ending_02", "T28") == 0,
              "ending_02_family_call_suppressed",
              "calls=" + std::to_string(rig.runner->calls().size()) +
                  " executions=" + std::to_string(rig.runner->executions().size()) +
                  " top=" + rig.top());
    }
    {
        Rig rig(library);
        rig.session.enter_state(rig.machine, StateIndex::Ending_02);
        rig.step();
        rig.push(session_events::kGameOverRetry);
        rig.step();
        const SessionContext& ctx = rig.ctx();
        const auto& reqs = rig.navigation->requests();
        check(trace_has(ctx, "gameover_retry", "Ending_02",
                        "On Retry WB_Choise right button fade_out_delay=0.600000") &&
                  trace_has(ctx, "transition", "Ending_02",
                            "to=LV_Sandbox_MainGame G10 options=From=NewGame?") &&
                  reqs.size() == 1 &&
                  reqs[0].map_path == "/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame" &&
                  rig.machine.depth() == 0 && ctx.level_exited && rig.progress->save_count() == 1 &&
                  ctx.pending_script_effects.empty(),
              "ending_02_retry",
              "rows=" + std::to_string(trace_count(ctx, "gameover_retry", "Ending_02", "")) +
                  " nav=" + std::to_string(reqs.size()));
    }
    {
        Rig rig(library);
        rig.session.enter_state(rig.machine, StateIndex::Ending_02);
        rig.step();
        rig.push(session_events::kGameOverTitle);
        rig.step();
        const SessionContext& ctx = rig.ctx();
        const auto& reqs = rig.navigation->requests();
        check(trace_has(ctx, "gameover_title", "Ending_02",
                        "On Title WB_Choise left button fade_out_delay=0.600000") &&
                  trace_has(ctx, "transition", "Ending_02", "to=Boot G11 options=From=Menu?") &&
                  reqs.size() == 1 && reqs[0].map_path == "/Game/Bacchus/Maps/Boot.Boot" &&
                  rig.machine.depth() == 0 && ctx.level_exited && rig.progress->reset_count() == 0 &&
                  rig.progress->save_count() == 0 && ctx.pending_script_effects.empty(),
              "ending_02_title",
              "rows=" + std::to_string(trace_count(ctx, "gameover_title", "Ending_02", "")) +
                  " nav=" + std::to_string(reqs.size()));
    }
}

// ---------------------------------------------------------------------------
// GameOverState (T20-T27) with StoryScriptRunner: async script + clock effects
// and Retry/Title routing remain intact (no regression from F7 changes).
// ---------------------------------------------------------------------------
void probe_gameover_state(const std::shared_ptr<const story::ScriptLibrary>& library) {
    std::cout << "=== gameover_state_story ===\n";
    {
        Rig rig(library);
        rig.session.enter_state(rig.machine, StateIndex::GameOver);
        const auto events = rig.run_timed(132, 1);
        print_timed(events);
        int hide_tick = -1;
        int hide_count = 0;
        int show_wb_ending = 0;
        for (const auto& e : events) {
            if (e.kind == "show_widget" && e.detail == "WB_Ending") ++show_wb_ending;
            if (e.kind == "hide_widget" && e.detail == "WB_Ending") {
                ++hide_count;
                if (hide_tick < 0) hide_tick = e.tick;
            }
        }
        check(show_wb_ending == 1 && hide_count == 1 && hide_tick == 127,
              "gameover_story_clock_timing",
              "show_WB_Ending=" + std::to_string(show_wb_ending) + " hide_count=" +
                  std::to_string(hide_count) + " hide_tick=" + std::to_string(hide_tick));
        check(rig.runner->calls().size() == 1 && rig.runner->calls()[0].async &&
                  rig.runner->calls()[0].script == "CS_Battle_GameOver",
              "gameover_async_script",
              "calls=" + std::to_string(rig.runner->calls().size()));
        check(rig.progress->achieved_endings().size() == 1 &&
                  rig.progress->achieved_endings()[0] == 1 && rig.top() == "GameOver",
              "gameover_achieves_id1",
              "achieved=" + std::to_string(rig.progress->achieved_endings().size()));
    }
    {
        // Immediate Retry on the entry tick (same as fix12_f5 test with the
        // Memory runner, now over StoryScriptRunner).
        Rig rig(library);
        rig.session.enter_state(rig.machine, StateIndex::GameOver);
        rig.push(session_events::kGameOverRetry);
        rig.step();
        const SessionContext& ctx = rig.ctx();
        const auto& reqs = rig.navigation->requests();
        check(trace_has(ctx, "gameover_retry", "GameOver",
                        "On Retry WB_Choise right button fade_out_delay=0.600000 "
                        "fade_out_choice=0.500000") &&
                  trace_has(ctx, "transition", "GameOver",
                            "to=LV_Sandbox_MainGame G10 options=From=NewGame?") &&
                  reqs.size() == 1 && rig.machine.depth() == 0 && ctx.level_exited &&
                  ctx.pending_script_effects.empty(),
              "gameover_retry_immediate_story",
              "retry_rows=" + std::to_string(trace_count(ctx, "gameover_retry", "GameOver", "")) +
                  " depth=" + std::to_string(rig.machine.depth()) +
                  " nav=" + std::to_string(reqs.size()) +
                  " pending=" + std::to_string(ctx.pending_script_effects.size()));
        const int hides_before = count_kind(*rig.presentation, "hide_widget", "WB_Ending");
        rig.step(140);
        check(count_kind(*rig.presentation, "hide_widget", "WB_Ending") == hides_before,
              "gameover_retry_no_stale_hide_after_exit",
              "hide_before=" + std::to_string(hides_before) + " hide_after=" +
                  std::to_string(count_kind(*rig.presentation, "hide_widget", "WB_Ending")));
    }
    {
        Rig rig(library);
        rig.session.enter_state(rig.machine, StateIndex::GameOver);
        rig.push(session_events::kGameOverTitle);
        rig.step();
        const SessionContext& ctx = rig.ctx();
        const auto& reqs = rig.navigation->requests();
        check(trace_has(ctx, "gameover_title", "GameOver",
                        "On Title WB_Choise left button fade_out_delay=0.600000 "
                        "fade_out_choice=0.500000") &&
                  trace_has(ctx, "transition", "GameOver", "to=Boot G11 options=From=Menu?") &&
                  reqs.size() == 1 && reqs[0].map_path == "/Game/Bacchus/Maps/Boot.Boot" &&
                  rig.machine.depth() == 0 && ctx.level_exited &&
                  ctx.pending_script_effects.empty(),
              "gameover_title_immediate_story",
              "title_rows=" + std::to_string(trace_count(ctx, "gameover_title", "GameOver", "")) +
                  " depth=" + std::to_string(rig.machine.depth()) +
                  " nav=" + std::to_string(reqs.size()) +
                  " pending=" + std::to_string(ctx.pending_script_effects.size()));
        const int hides_before = count_kind(*rig.presentation, "hide_widget", "WB_Ending");
        rig.step(140);
        check(count_kind(*rig.presentation, "hide_widget", "WB_Ending") == hides_before,
              "gameover_title_no_stale_hide_after_exit",
              "hide_before=" + std::to_string(hides_before) + " hide_after=" +
                  std::to_string(count_kind(*rig.presentation, "hide_widget", "WB_Ending")));
    }
}

}  // namespace

int main(int argc, char** argv) {
    if (argc < 2) {
        std::cerr << "usage: fix12d_independent_probe <story_bundle.json>\n";
        return 2;
    }
    auto loaded = story::ScriptLibrary::load_from_file(argv[1]);
    if (!loaded.ok()) {
        std::cerr << "failed to load script library: " << argv[1] << "\n";
        return 2;
    }
    auto library = std::make_shared<const story::ScriptLibrary>(loaded.take());
    probe_ending_01_clock(library);
    probe_ending_01_nav(library);
    probe_ending_02(library);
    probe_gameover_state(library);
    std::cout << "SUMMARY checks=" << g_checks << " passed=" << (g_checks - g_failed)
              << " failed=" << g_failed << "\n";
    return 0;
}
