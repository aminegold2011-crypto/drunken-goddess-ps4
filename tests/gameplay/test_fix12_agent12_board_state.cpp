// fix12 helper agent-12: decoded result-script bar-board state tests.
//
// Original shipping exe evidence (PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe,
// sha256 9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082):
//   * BCS_ChobiCommand_TiltBoard Execute 0x144d74c60 resolves the board actor
//     through root 0x144d56740 -> ctx 0x144d56ca0 +0x2a8 and reads cmd byte
//     +0x98 (Reset, ctor 0x144d74c30 default 0). Reset != 0 calls effect
//     0x144e42f40, Reset == 0 calls effect 0x144e428b0.
//   * 0x144e428b0: if actor+0x6ac == 0, saves the 24-byte baseline transform
//     [[actor+0x3b0]+0x160..0x178] at actor+0x690..0x6a8 and sets +0x6ac = 1;
//     then clears dword actor+0x6a8, sets +0x6ad = 1 and applies the transform
//     (call 0x14270a4c0 + virtual slot +0x488(1)). Repeated tilts keep the
//     original baseline.
//   * 0x144e42f40: only when actor+0x6ac != 0 restores the saved transform,
//     clears the word at actor+0x6ac (both +0x6ac/+0x6ad) and calls virtual
//     slot +0x488; with +0x6ac == 0 it is a no-op.
//   * BCS_ChobiCommand_RemoveAllGlasses Execute 0x144d6d3d0 resolves
//     ctx+0x1e8, snapshots the board glass TArray (+0x310/+0x318) and destroys
//     every valid glass entry through 0x144dc6a40 (live array emptied).
//
// Decoded scripts (analysis/gameplay/event_scripts_decoded.json):
//   * CS_Battle_Win: If_9 (export 237, FamOverkill) Then TiltBoard_0 (export
//     78, no Reset property) + ShowOverkillBonus_0 runs before top-level
//     TiltBoard_1 (export 77, Reset=true); RemoveAllGlasses_1 is export 56.
//   * CS_EVENT_010_00: If_1 (export 55, FamOverkill) Then TiltBoard_0 (export
//     32) + ShowOverkillBonus_0 runs before top-level TiltBoard_1 (export 31,
//     Reset=true); RemoveAllGlasses_1 is export 22.
// The tests pin the resulting RuntimeState.board transitions and verify the
// decoded events reach them through the real runner/EventRouter bridge.
#include <cstddef>
#include <cstdint>
#include <memory>
#include <string>
#include <vector>

#include "dg/event_runtime/condition_providers.hpp"
#include "dg/event_runtime/event_router.hpp"
#include "dg/story/script.hpp"
#include "dg/story/vm.hpp"
#include "gameplay/main_game_session.h"
#include "gameplay/search_collection.h"
#include "gameplay/story_event_bridge.h"
#include "gameplay/story_script_runner.h"
#include "gameplay_test_runner.h"
#include "test_harness.h"

namespace er = dg::event_runtime;
namespace story = dg::story;
namespace gsearch = dg::gameplay::search;
using dg::gameplay::session::ScriptExecution;
using dg::gameplay::session::StoryEventRouteSummary;
using dg::gameplay::session::StoryScriptRunner;
using dg::gameplay::session::route_script_events;
using dg::gameplay::session::run_full_round_scenario;

namespace {

std::shared_ptr<const story::ScriptLibrary> bundle_library() {
    static std::shared_ptr<const story::ScriptLibrary> library = [] {
        dg::save::Result<story::ScriptLibrary> loaded =
            story::ScriptLibrary::load_from_file(DG_STORY_BUNDLE_PATH);
        if (!loaded.ok()) {
            return std::shared_ptr<const story::ScriptLibrary>{};
        }
        return std::make_shared<const story::ScriptLibrary>(loaded.take());
    }();
    return library;
}

story::OutputEvent board_event(const char* kind, bool has_reset, bool reset) {
    story::OutputEvent event;
    event.kind = kind;
    event.command_class = kind == std::string("tilt_board")
                              ? "BCS_ChobiCommand_TiltBoard"
                              : "BCS_ChobiCommand_RemoveAllGlasses";
    if (has_reset) {
        story::Json payload = story::Json::object();
        payload.set("reset", story::Json(reset));
        event.payload = payload;
    }
    return event;
}

story::OutputEvent board_visibility_event(const char* kind, bool has_speed,
                                          double speed) {
    story::OutputEvent event;
    event.kind = kind;
    event.command_class = kind == std::string("show_board")
                              ? "BCS_ChobiCommand_ShowBoard"
                              : "BCS_ChobiCommand_HideBoard";
    if (has_speed) {
        story::Json payload = story::Json::object();
        payload.set("speed", story::Json(speed));
        event.payload = payload;
    }
    return event;
}

const story::OutputEvent* find_event_kind(const ScriptExecution& execution,
                                          const std::string& kind,
                                          int export_index = -1) {
    for (const story::OutputEvent& event : execution.events) {
        if (event.kind == kind &&
            (export_index < 0 || event.export_index == export_index)) {
            return &event;
        }
    }
    return nullptr;
}

int count_event_kind(const ScriptExecution& execution, const char* kind) {
    int count = 0;
    for (const story::OutputEvent& event : execution.events) {
        if (event.kind == kind) {
            ++count;
        }
    }
    return count;
}

bool payload_has_key(const story::Json& payload, std::string_view key) {
    return payload.is_object() && payload.find(key) != nullptr;
}

bool payload_reset_true(const story::Json& payload) {
    if (!payload.is_object()) {
        return false;
    }
    const story::Json* value = payload.find("reset");
    return value != nullptr && value->is_bool() && value->as_bool();
}

struct DecodedRun {
    std::shared_ptr<er::RuntimeState> state;
    StoryEventRouteSummary summary;
    // last_execution() returns a pointer into the runner's executions_ vector,
    // so the runner must outlive the returned DecodedRun (agent-13 fix:
    // previously the local runner was destroyed on return, leaving the
    // execution pointer dangling).
    std::unique_ptr<StoryScriptRunner> runner;
    const ScriptExecution* execution = nullptr;
    bool ran = false;
};

// Runs one decoded script through StoryScriptRunner with a shared
// RuntimeState (so FamOverkill drives decoded CBS_Command_If) and routes the
// recorded OutputEvents through EventRouter into the bound services.
DecodedRun run_decoded(const std::shared_ptr<const story::ScriptLibrary>& library,
                       const char* script, bool fam_overkill) {
    DecodedRun run;
    const gsearch::Catalog& catalog = gsearch::default_catalog();
    run.state = std::make_shared<er::RuntimeState>(
        er::make_runtime_state(&catalog));
    run.state->battle.fam_overkill = fam_overkill;
    StoryScriptRunner::Options options;
    options.condition_state = run.state;
    run.runner = std::make_unique<StoryScriptRunner>(library, options);
    run.runner->run_script(script, false, [] {});
    run.execution = run.runner->last_execution(script);
    er::EventRouter router;
    router.bind_runtime_services(*run.state, &catalog);
    if (run.execution != nullptr) {
        run.summary = route_script_events(*run.execution, router);
        run.ran = run.execution->found && run.execution->finished &&
                  !run.execution->faulted;
    }
    return run;
}

// Expected state after feeding the decoded script's tilt_board events in
// order through the original exe state machine (0x144e428b0 / 0x144e42f40):
// Reset=false saves the baseline once (+0x6ac 0 -> 1) and sets +0x6ad = 1;
// Reset=true restores and clears +0x6ac/+0x6ad only when +0x6ac != 0, else
// no-op.
struct TiltModel {
    bool baseline_saved = false;
    bool tilted = false;
    int tilts = 0;
    int saves = 0;
    int resets = 0;
    int restored = 0;
    int noops = 0;

    void apply(bool has_reset, const story::Json& payload) {
        bool reset = false;
        if (has_reset && payload.is_object()) {
            const story::Json* value = payload.find("reset");
            reset = value != nullptr && value->is_bool() && value->as_bool();
        }
        if (reset) {
            ++resets;
            if (baseline_saved) {
                baseline_saved = false;
                tilted = false;
                ++restored;
            } else {
                ++noops;
            }
        } else {
            ++tilts;
            if (!baseline_saved) {
                baseline_saved = true;
                ++saves;
            }
            tilted = true;
        }
    }
};

}  // namespace

// Direct EventRouter state-machine tests for tilt_board (category board ->
// RuntimePresentationService) and remove_all_glasses (category glass ->
// RuntimeGameplayService) with original-exe transition semantics.
DG_TEST(fix12_a12_board_tilt_and_reset_state_machine) {
    const gsearch::Catalog& catalog = gsearch::default_catalog();
    er::RuntimeState state = er::make_runtime_state(&catalog);
    er::EventRouter router;
    er::RuntimeGameplayService& gameplay =
        router.bind_runtime_services(state, &catalog);
    const er::RuntimePresentationService* presentation =
        router.runtime_presentation();
    DG_CHECK(presentation != nullptr);

    // TiltBoard Reset=true before any tilt: actor+0x6ac == 0 -> no-op.
    DG_CHECK(router.dispatch(board_event("tilt_board", true, true)) ==
             er::RouteCategory::Board);
    DG_CHECK_EQ(state.board.reset_commands, 1);
    DG_CHECK_EQ(state.board.reset_noops, 1);
    DG_CHECK_EQ(state.board.resets_applied, 0);
    DG_CHECK(!state.board.baseline_saved);
    DG_CHECK(!state.board.tilted);

    // TiltBoard with no Reset property (TiltBoard_0, ctor default false):
    // saves the baseline once and tilts.
    DG_CHECK(router.dispatch(board_event("tilt_board", false, false)) ==
             er::RouteCategory::Board);
    DG_CHECK_EQ(state.board.tilt_commands, 1);
    DG_CHECK_EQ(state.board.baseline_saves, 1);
    DG_CHECK(state.board.baseline_saved);
    DG_CHECK(state.board.tilted);

    // Repeated Reset=false while +0x6ac != 0: applies tilt again without
    // overwriting the saved baseline.
    DG_CHECK(router.dispatch(board_event("tilt_board", true, false)) ==
             er::RouteCategory::Board);
    DG_CHECK_EQ(state.board.tilt_commands, 2);
    DG_CHECK_EQ(state.board.baseline_saves, 1);
    DG_CHECK(state.board.baseline_saved);
    DG_CHECK(state.board.tilted);

    // Reset=true with a saved baseline: restores it and clears +0x6ac/+0x6ad.
    DG_CHECK(router.dispatch(board_event("tilt_board", true, true)) ==
             er::RouteCategory::Board);
    DG_CHECK_EQ(state.board.reset_commands, 2);
    DG_CHECK_EQ(state.board.resets_applied, 1);
    DG_CHECK_EQ(state.board.reset_noops, 1);
    DG_CHECK(!state.board.baseline_saved);
    DG_CHECK(!state.board.tilted);

    // Reset=true again with no baseline: no-op.
    DG_CHECK(router.dispatch(board_event("tilt_board", true, true)) ==
             er::RouteCategory::Board);
    DG_CHECK_EQ(state.board.reset_commands, 3);
    DG_CHECK_EQ(state.board.resets_applied, 1);
    DG_CHECK_EQ(state.board.reset_noops, 2);

    // New tilt cycle saves a fresh baseline (second 0x6ac 0 -> 1).
    DG_CHECK(router.dispatch(board_event("tilt_board", false, false)) ==
             er::RouteCategory::Board);
    DG_CHECK_EQ(state.board.tilt_commands, 3);
    DG_CHECK_EQ(state.board.baseline_saves, 2);
    DG_CHECK(state.board.baseline_saved);
    DG_CHECK(state.board.tilted);

    // RemoveAllGlasses (category glass -> RuntimeGameplayService) empties the
    // board glass array in the original; RuntimeState records the command.
    DG_CHECK(router.dispatch(board_event("remove_all_glasses", false, false)) ==
             er::RouteCategory::Glass);
    DG_CHECK_EQ(state.board.remove_all_glasses_commands, 1);
    DG_CHECK_EQ(gameplay.count_kind("remove_all_glasses"), 1);
    DG_CHECK_EQ(presentation->count_kind("tilt_board"), 6);
    DG_CHECK_EQ(router.stats().unrouted_events, 0);
}

// Decoded CS_Battle_Win: TiltBoard_0 (If_9 FamOverkill branch) precedes
// top-level TiltBoard_1 (Reset=true); RemoveAllGlasses_1 is top-level.
//   * FamOverkill=false -> only Reset=true executes -> no-op.
//   * FamOverkill=true  -> TiltBoard_0 saves/tilts then TiltBoard_1 restores.
DG_TEST(fix12_a12_cs_battle_win_tilt_board_state) {
    const auto library = bundle_library();
    DG_CHECK(library != nullptr);
    if (library == nullptr) {
        return;
    }
    {
        DecodedRun run = run_decoded(library, "CS_Battle_Win", false);
        DG_CHECK(run.ran);
        if (!run.ran) {
            return;
        }
        DG_CHECK_EQ(count_event_kind(*run.execution, "tilt_board"), 1);
        DG_CHECK_EQ(count_event_kind(*run.execution, "remove_all_glasses"), 1);
        const story::OutputEvent* reset_event =
            find_event_kind(*run.execution, "tilt_board");
        DG_CHECK(reset_event != nullptr);
        if (reset_event != nullptr) {
            DG_CHECK_EQ(reset_event->export_index, 77);
            DG_CHECK(payload_has_key(reset_event->payload, "reset"));
            DG_CHECK(payload_reset_true(reset_event->payload));
        }
        DG_CHECK_EQ(run.summary.count_kind("tilt_board"), 1);
        DG_CHECK_EQ(run.summary.count_kind("remove_all_glasses"), 1);
        DG_CHECK_EQ(run.state->board.reset_commands, 1);
        DG_CHECK_EQ(run.state->board.reset_noops, 1);
        DG_CHECK_EQ(run.state->board.resets_applied, 0);
        DG_CHECK_EQ(run.state->board.tilt_commands, 0);
        DG_CHECK_EQ(run.state->board.baseline_saves, 0);
        DG_CHECK(!run.state->board.baseline_saved);
        DG_CHECK(!run.state->board.tilted);
        DG_CHECK_EQ(run.state->board.remove_all_glasses_commands, 1);
    }
    {
        DecodedRun run = run_decoded(library, "CS_Battle_Win", true);
        DG_CHECK(run.ran);
        if (!run.ran) {
            return;
        }
        DG_CHECK_EQ(count_event_kind(*run.execution, "tilt_board"), 2);
        const story::OutputEvent* tilt_event =
            find_event_kind(*run.execution, "tilt_board", 78);
        const story::OutputEvent* reset_event =
            find_event_kind(*run.execution, "tilt_board", 77);
        DG_CHECK(tilt_event != nullptr);
        DG_CHECK(reset_event != nullptr);
        if (tilt_event != nullptr) {
            // TiltBoard_0 has no decoded Reset property: payload key omitted,
            // ctor default false.
            DG_CHECK(!payload_has_key(tilt_event->payload, "reset"));
        }
        if (tilt_event != nullptr && reset_event != nullptr) {
            // Decoded exec order: If_9 (export 237) runs before export 77.
            DG_CHECK(tilt_event->sequence < reset_event->sequence);
        }
        DG_CHECK_EQ(run.summary.count_kind("tilt_board"), 2);
        DG_CHECK_EQ(run.state->board.tilt_commands, 1);
        DG_CHECK_EQ(run.state->board.baseline_saves, 1);
        DG_CHECK_EQ(run.state->board.reset_commands, 1);
        DG_CHECK_EQ(run.state->board.resets_applied, 1);
        DG_CHECK_EQ(run.state->board.reset_noops, 0);
        DG_CHECK(!run.state->board.baseline_saved);
        DG_CHECK(!run.state->board.tilted);
        DG_CHECK_EQ(run.state->board.remove_all_glasses_commands, 1);
    }
}

// Decoded CS_EVENT_010_00: If_1 (FamOverkill) Then TiltBoard_0 precedes
// top-level TiltBoard_1 (Reset=true); RemoveAllGlasses_1 is export 22.
DG_TEST(fix12_a12_cs_event_010_00_tilt_board_state) {
    const auto library = bundle_library();
    DG_CHECK(library != nullptr);
    if (library == nullptr) {
        return;
    }
    {
        DecodedRun run = run_decoded(library, "CS_EVENT_010_00", false);
        DG_CHECK(run.ran);
        if (!run.ran) {
            return;
        }
        DG_CHECK_EQ(count_event_kind(*run.execution, "tilt_board"), 1);
        const story::OutputEvent* reset_event =
            find_event_kind(*run.execution, "tilt_board");
        DG_CHECK(reset_event != nullptr);
        if (reset_event != nullptr) {
            DG_CHECK_EQ(reset_event->export_index, 31);
            DG_CHECK(payload_reset_true(reset_event->payload));
        }
        DG_CHECK_EQ(run.summary.count_kind("tilt_board"), 1);
        DG_CHECK_EQ(run.state->board.reset_commands, 1);
        DG_CHECK_EQ(run.state->board.reset_noops, 1);
        DG_CHECK_EQ(run.state->board.resets_applied, 0);
        DG_CHECK_EQ(run.state->board.tilt_commands, 0);
        DG_CHECK(!run.state->board.baseline_saved);
        DG_CHECK(!run.state->board.tilted);
        DG_CHECK_EQ(run.summary.count_kind("remove_all_glasses"), 1);
        DG_CHECK_EQ(run.state->board.remove_all_glasses_commands, 1);
    }
    {
        DecodedRun run = run_decoded(library, "CS_EVENT_010_00", true);
        DG_CHECK(run.ran);
        if (!run.ran) {
            return;
        }
        DG_CHECK_EQ(count_event_kind(*run.execution, "tilt_board"), 2);
        const story::OutputEvent* tilt_event =
            find_event_kind(*run.execution, "tilt_board", 32);
        const story::OutputEvent* reset_event =
            find_event_kind(*run.execution, "tilt_board", 31);
        DG_CHECK(tilt_event != nullptr);
        DG_CHECK(reset_event != nullptr);
        if (tilt_event != nullptr) {
            DG_CHECK(!payload_has_key(tilt_event->payload, "reset"));
        }
        if (tilt_event != nullptr && reset_event != nullptr) {
            DG_CHECK(tilt_event->sequence < reset_event->sequence);
        }
        DG_CHECK_EQ(run.summary.count_kind("tilt_board"), 2);
        DG_CHECK_EQ(run.state->board.tilt_commands, 1);
        DG_CHECK_EQ(run.state->board.baseline_saves, 1);
        DG_CHECK_EQ(run.state->board.reset_commands, 1);
        DG_CHECK_EQ(run.state->board.resets_applied, 1);
        DG_CHECK_EQ(run.state->board.reset_noops, 0);
        DG_CHECK(!run.state->board.baseline_saved);
        DG_CHECK(!run.state->board.tilted);
        DG_CHECK_EQ(run.summary.count_kind("remove_all_glasses"), 1);
        DG_CHECK_EQ(run.state->board.remove_all_glasses_commands, 1);
    }
}

// Decoded CS_EVENT_110_00 (overkill branch): If_1 FamOverkill -> Jump_0 to
// Label_2; the branch runs TiltBoard_0 (export 23, no Reset property) +
// ShowOverkillBonus_0 and never issues TiltBoard Reset=true, so the saved
// baseline and +0x6ad tilt flag persist at script end. With FamOverkill=false
// Jump_1 skips the overkill branch and no board command executes.
// CS_Battle_Draw (export 17) and CS_Battle_Lose (export 16) run
// RemoveAllGlasses_1 and no TiltBoard command.
DG_TEST(fix12_a12_overkill_event_110_and_draw_lose_board_commands) {
    const auto library = bundle_library();
    DG_CHECK(library != nullptr);
    if (library == nullptr) {
        return;
    }
    {
        DecodedRun run = run_decoded(library, "CS_EVENT_110_00", false);
        DG_CHECK(run.ran);
        if (run.ran) {
            DG_CHECK_EQ(count_event_kind(*run.execution, "tilt_board"), 0);
            DG_CHECK_EQ(count_event_kind(*run.execution, "remove_all_glasses"),
                        0);
            DG_CHECK_EQ(run.summary.count_kind("tilt_board"), 0);
            DG_CHECK_EQ(run.state->board.tilt_commands, 0);
            DG_CHECK_EQ(run.state->board.reset_commands, 0);
            DG_CHECK_EQ(run.state->board.baseline_saves, 0);
            DG_CHECK(!run.state->board.baseline_saved);
            DG_CHECK(!run.state->board.tilted);
            DG_CHECK_EQ(run.state->board.remove_all_glasses_commands, 0);
        }
    }
    {
        DecodedRun run = run_decoded(library, "CS_EVENT_110_00", true);
        DG_CHECK(run.ran);
        if (run.ran) {
            DG_CHECK_EQ(count_event_kind(*run.execution, "tilt_board"), 1);
            const story::OutputEvent* tilt_event =
                find_event_kind(*run.execution, "tilt_board", 23);
            DG_CHECK(tilt_event != nullptr);
            if (tilt_event != nullptr) {
                DG_CHECK(!payload_has_key(tilt_event->payload, "reset"));
            }
            DG_CHECK_EQ(run.summary.count_kind("tilt_board"), 1);
            DG_CHECK_EQ(run.state->board.tilt_commands, 1);
            DG_CHECK_EQ(run.state->board.baseline_saves, 1);
            DG_CHECK_EQ(run.state->board.reset_commands, 0);
            DG_CHECK_EQ(run.state->board.resets_applied, 0);
            DG_CHECK_EQ(run.state->board.reset_noops, 0);
            DG_CHECK(run.state->board.baseline_saved);
            DG_CHECK(run.state->board.tilted);
            DG_CHECK_EQ(run.state->board.remove_all_glasses_commands, 0);
        }
    }
    {
        DecodedRun run = run_decoded(library, "CS_Battle_Draw", false);
        DG_CHECK(run.ran);
        if (run.ran) {
            DG_CHECK_EQ(count_event_kind(*run.execution, "tilt_board"), 0);
            DG_CHECK_EQ(count_event_kind(*run.execution, "remove_all_glasses"),
                        1);
            const story::OutputEvent* remove_event = find_event_kind(
                *run.execution, "remove_all_glasses", 17);
            DG_CHECK(remove_event != nullptr);
            DG_CHECK_EQ(run.summary.count_kind("tilt_board"), 0);
            DG_CHECK_EQ(run.summary.count_kind("remove_all_glasses"), 1);
            DG_CHECK_EQ(run.state->board.remove_all_glasses_commands, 1);
            DG_CHECK_EQ(run.state->board.tilt_commands, 0);
            DG_CHECK_EQ(run.state->board.reset_commands, 0);
        }
    }
    {
        DecodedRun run = run_decoded(library, "CS_Battle_Lose", false);
        DG_CHECK(run.ran);
        if (run.ran) {
            DG_CHECK_EQ(count_event_kind(*run.execution, "tilt_board"), 0);
            DG_CHECK_EQ(count_event_kind(*run.execution, "remove_all_glasses"),
                        1);
            const story::OutputEvent* remove_event = find_event_kind(
                *run.execution, "remove_all_glasses", 16);
            DG_CHECK(remove_event != nullptr);
            DG_CHECK_EQ(run.summary.count_kind("tilt_board"), 0);
            DG_CHECK_EQ(run.summary.count_kind("remove_all_glasses"), 1);
            DG_CHECK_EQ(run.state->board.remove_all_glasses_commands, 1);
            DG_CHECK_EQ(run.state->board.tilt_commands, 0);
            DG_CHECK_EQ(run.state->board.reset_commands, 0);
        }
    }
}

// ShowBoard Execute 0x144d74790 / HideBoard Execute 0x144d72f90 append
// float Speed (+0x98) to the board actor's ChobiShowBoard/ChobiHideBoard
// call; ctors 0x144d74760/0x144d72f60 initialize +0x98 to 1.0f (0x3f800000)
// so a decoded export without a Speed property uses the 1.0 default.
DG_TEST(fix12_a12_board_show_hide_visibility_state) {
    // Direct EventRouter: show/hide transition and effective speed.
    {
        const gsearch::Catalog& catalog = gsearch::default_catalog();
        er::RuntimeState state = er::make_runtime_state(&catalog);
        er::EventRouter router;
        router.bind_runtime_services(state, &catalog);
        DG_CHECK(!state.board.visibility_known);

        router.dispatch(board_visibility_event("show_board", false, 0.0));
        DG_CHECK(state.board.visibility_known);
        DG_CHECK(state.board.visible);
        DG_CHECK_EQ(state.board.show_board_commands, 1);
        DG_CHECK(state.board.last_show_board_speed == 1.0);

        router.dispatch(board_visibility_event("hide_board", false, 0.0));
        DG_CHECK(!state.board.visible);
        DG_CHECK_EQ(state.board.hide_board_commands, 1);
        DG_CHECK(state.board.last_hide_board_speed == 1.0);

        router.dispatch(board_visibility_event("show_board", true, 10.0));
        DG_CHECK(state.board.visible);
        DG_CHECK_EQ(state.board.show_board_commands, 2);
        DG_CHECK(state.board.last_show_board_speed == 10.0);

        router.dispatch(board_visibility_event("hide_board", true, 2.5));
        DG_CHECK(!state.board.visible);
        DG_CHECK_EQ(state.board.hide_board_commands, 2);
        DG_CHECK(state.board.last_hide_board_speed == 2.5);
    }

    const auto library = bundle_library();
    DG_CHECK(library != nullptr);
    if (library == nullptr) {
        return;
    }

    // CS_Battle_Start: ShowBoard_0 (export 4, no Speed property) -> 1.0f.
    {
        const DecodedRun run = run_decoded(library, "CS_Battle_Start", false);
        const story::OutputEvent* event =
            run.execution != nullptr
                ? find_event_kind(*run.execution, "show_board", 4)
                : nullptr;
        DG_CHECK(event != nullptr);
        if (event != nullptr) {
            DG_CHECK(!payload_has_key(event->payload, "speed"));
        }
        DG_CHECK_EQ(run.state->board.show_board_commands, 1);
        DG_CHECK_EQ(run.state->board.hide_board_commands, 0);
        DG_CHECK(run.state->board.visibility_known);
        DG_CHECK(run.state->board.visible);
        DG_CHECK(run.state->board.last_show_board_speed == 1.0);
    }

    // CS_EVENT_000_01: HideBoard_0 (export 28, Speed 10.0), RemoveAllGlasses_0
    // (export 53), ShowBoard_0 (export 64, no Speed -> 1.0f).
    {
        const DecodedRun run = run_decoded(library, "CS_EVENT_000_01", false);
        const story::OutputEvent* hide =
            run.execution != nullptr
                ? find_event_kind(*run.execution, "hide_board", 28)
                : nullptr;
        const story::OutputEvent* show =
            run.execution != nullptr
                ? find_event_kind(*run.execution, "show_board", 64)
                : nullptr;
        DG_CHECK(hide != nullptr);
        DG_CHECK(show != nullptr);
        if (hide != nullptr) {
            DG_CHECK(payload_has_key(hide->payload, "speed"));
        }
        if (show != nullptr) {
            DG_CHECK(!payload_has_key(show->payload, "speed"));
        }
        DG_CHECK_EQ(run.state->board.hide_board_commands, 1);
        DG_CHECK_EQ(run.state->board.show_board_commands, 1);
        DG_CHECK_EQ(run.state->board.remove_all_glasses_commands, 1);
        DG_CHECK(run.state->board.last_hide_board_speed == 10.0);
        DG_CHECK(run.state->board.last_show_board_speed == 1.0);
        DG_CHECK(run.state->board.visible);
    }

    // CS_EVENT_020_00: HideBoard_0 (export 15, no Speed -> 1.0f), final hidden.
    {
        const DecodedRun run = run_decoded(library, "CS_EVENT_020_00", false);
        const story::OutputEvent* hide =
            run.execution != nullptr
                ? find_event_kind(*run.execution, "hide_board", 15)
                : nullptr;
        DG_CHECK(hide != nullptr);
        if (hide != nullptr) {
            DG_CHECK(!payload_has_key(hide->payload, "speed"));
        }
        DG_CHECK(run.state->board.visibility_known);
        DG_CHECK(!run.state->board.visible);
        DG_CHECK_EQ(run.state->board.hide_board_commands, 1);
        DG_CHECK(run.state->board.last_hide_board_speed == 1.0);
    }

    // CS_EVENT_END08: ShowBoard_0 (export 39, Speed 10.0, order 16) then
    // HideBoard_0 (export 19, Speed 10.0, order 27) -> final hidden at 10.0.
    {
        const DecodedRun run = run_decoded(library, "CS_EVENT_END08_00", false);
        const story::OutputEvent* show =
            run.execution != nullptr
                ? find_event_kind(*run.execution, "show_board", 39)
                : nullptr;
        const story::OutputEvent* hide =
            run.execution != nullptr
                ? find_event_kind(*run.execution, "hide_board", 19)
                : nullptr;
        DG_CHECK(show != nullptr);
        DG_CHECK(hide != nullptr);
        DG_CHECK_EQ(run.state->board.show_board_commands, 1);
        DG_CHECK_EQ(run.state->board.hide_board_commands, 1);
        DG_CHECK(!run.state->board.visible);
        DG_CHECK(run.state->board.last_show_board_speed == 10.0);
        DG_CHECK(run.state->board.last_hide_board_speed == 10.0);
    }
}

// Full-round scenario: every decoded tilt_board / remove_all_glasses event
// is routed and the RuntimeState.board counters match the event stream and
// the original-exe state machine invariants.
DG_TEST(fix12_a12_full_round_board_state_matches_routed_events) {
    const auto library = bundle_library();
    DG_CHECK(library != nullptr);
    if (library == nullptr) {
        return;
    }
    auto runner = std::make_shared<StoryScriptRunner>(library);
    const dg::gameplay::session::ScenarioResult round =
        run_full_round_scenario(20261229, runner);
    // Do not pin the tick count here: the F5 growth-pause / GameOver lifecycle
    // work changes the full-round tick count (32 on e3669f6b, 153 with the
    // a57 R3 F5 base); the board events/executions below stay unchanged.
    DG_CHECK(round.ticks > 0);

    const gsearch::Catalog& catalog = gsearch::default_catalog();
    er::RuntimeState state = er::make_runtime_state(&catalog);
    er::EventRouter router;
    er::RuntimeGameplayService& gameplay =
        router.bind_runtime_services(state, &catalog);
    const StoryEventRouteSummary summary =
        route_script_events(runner->executions(), router);

    const int tilt_events = summary.count_kind("tilt_board");
    const int remove_events = summary.count_kind("remove_all_glasses");
    const int show_events = summary.count_kind("show_board");
    const int hide_events = summary.count_kind("hide_board");
    DG_CHECK(tilt_events >= 1);
    DG_CHECK(remove_events >= 1);
    DG_CHECK(show_events >= 1);
    DG_CHECK(hide_events >= 1);
    DG_CHECK_EQ(summary.unrouted_events, 0);
    DG_CHECK_EQ(router.runtime_presentation()->count_kind("tilt_board"),
                tilt_events);
    DG_CHECK_EQ(router.runtime_presentation()->count_kind("show_board"),
                show_events);
    DG_CHECK_EQ(router.runtime_presentation()->count_kind("hide_board"),
                hide_events);
    DG_CHECK_EQ(gameplay.count_kind("remove_all_glasses"), remove_events);
    DG_CHECK_EQ(state.board.tilt_commands + state.board.reset_commands,
                tilt_events);
    DG_CHECK_EQ(state.board.remove_all_glasses_commands, remove_events);
    DG_CHECK_EQ(state.board.show_board_commands, show_events);
    DG_CHECK_EQ(state.board.hide_board_commands, hide_events);
    DG_CHECK(state.board.visibility_known);
    DG_CHECK_EQ(state.board.resets_applied + state.board.reset_noops,
                state.board.reset_commands);
    DG_CHECK_EQ(state.board.baseline_saved, state.board.tilted);
    DG_CHECK_EQ(state.board.baseline_saves,
                state.board.resets_applied +
                    (state.board.baseline_saved ? 1 : 0));
    DG_CHECK(state.board.baseline_saves <= state.board.tilt_commands);

    // Independent walk of the actual recorded event order.
    TiltModel model;
    int model_remove = 0;
    int model_show = 0;
    int model_hide = 0;
    double model_last_show_speed = 0.0;
    double model_last_hide_speed = 0.0;
    bool model_visible = false;
    for (const ScriptExecution& execution : runner->executions()) {
        for (const story::OutputEvent& event : execution.events) {
            if (event.kind == "tilt_board") {
                std::printf(
                    "  board event: script=%s export=%d kind=tilt_board "
                    "reset_key=%d reset=%d\n",
                    execution.script.c_str(), event.export_index,
                    payload_has_key(event.payload, "reset") ? 1 : 0,
                    payload_reset_true(event.payload) ? 1 : 0);
                model.apply(true, event.payload);
            } else if (event.kind == "remove_all_glasses") {
                std::printf(
                    "  board event: script=%s export=%d "
                    "kind=remove_all_glasses\n",
                    execution.script.c_str(), event.export_index);
                ++model_remove;
            } else if (event.kind == "show_board" ||
                       event.kind == "hide_board") {
                double speed = 1.0;
                bool has_speed = false;
                if (event.payload.is_object()) {
                    const story::Json* value = event.payload.find("speed");
                    if (value != nullptr && value->is_real()) {
                        speed = value->as_double();
                        has_speed = true;
                    } else if (value != nullptr && value->is_integer()) {
                        speed = static_cast<double>(value->as_int());
                        has_speed = true;
                    }
                }
                std::printf(
                    "  board event: script=%s export=%d kind=%s speed_key=%d "
                    "speed=%.3f\n",
                    execution.script.c_str(), event.export_index,
                    event.kind.c_str(), has_speed ? 1 : 0, speed);
                if (event.kind == "show_board") {
                    ++model_show;
                    model_last_show_speed = speed;
                    model_visible = true;
                } else {
                    ++model_hide;
                    model_last_hide_speed = speed;
                    model_visible = false;
                }
            }
        }
    }
    DG_CHECK_EQ(state.board.tilt_commands, model.tilts);
    DG_CHECK_EQ(state.board.baseline_saves, model.saves);
    DG_CHECK_EQ(state.board.reset_commands, model.resets);
    DG_CHECK_EQ(state.board.resets_applied, model.restored);
    DG_CHECK_EQ(state.board.reset_noops, model.noops);
    DG_CHECK_EQ(state.board.baseline_saved, model.baseline_saved);
    DG_CHECK_EQ(state.board.tilted, model.tilted);
    DG_CHECK_EQ(state.board.remove_all_glasses_commands, model_remove);
    DG_CHECK_EQ(state.board.show_board_commands, model_show);
    DG_CHECK_EQ(state.board.hide_board_commands, model_hide);
    DG_CHECK(state.board.last_show_board_speed == model_last_show_speed);
    DG_CHECK(state.board.last_hide_board_speed == model_last_hide_speed);
    DG_CHECK_EQ(state.board.visible, model_visible);
    std::printf(
        "board state full round: executions=%d tilt_events=%d "
        "tilt_cmds=%d baseline_saves=%d reset_cmds=%d restored=%d noops=%d "
        "baseline_saved=%d tilted=%d remove_all_glasses=%d show_board=%d "
        "hide_board=%d visible=%d last_show_speed=%.3f last_hide_speed=%.3f\n",
        summary.executions, tilt_events, state.board.tilt_commands,
        state.board.baseline_saves, state.board.reset_commands,
        state.board.resets_applied, state.board.reset_noops,
        state.board.baseline_saved ? 1 : 0, state.board.tilted ? 1 : 0,
        state.board.remove_all_glasses_commands,
        state.board.show_board_commands, state.board.hide_board_commands,
        state.board.visible ? 1 : 0, state.board.last_show_board_speed,
        state.board.last_hide_board_speed);
}

int main() {
    return run_gameplay_test_suite("dg_fix12_agent12_board_state_tests");
}
