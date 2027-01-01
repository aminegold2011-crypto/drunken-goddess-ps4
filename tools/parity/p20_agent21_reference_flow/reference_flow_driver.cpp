// p20 helper agent-21 — host reference-flow oracle driver (new files only).
//
// Drives the recovered host modules for the post-boot stages of the p20
// full-playthrough trace:
//
//   * menu       : dg::gameplay::menu::GameMenuFlow (WB_GameMenu p05 Q6 native
//                  confirm/quit/back state machine, VAs 0x144e5e450 ctor,
//                  0x144e5e7e0 deferred confirm, 0x144e617d0 TitleButton,
//                  0x144e617b0 QuitButton, 0x144e5fc80 BackButton);
//   * audio cues : dg::audio::CueManifest + CueController::resolveCue on the
//                  committed converted data/audio/audio_cue_manifest.json;
//   * bar_round  : dg::gameplay::session::run_full_round_scenario(seed);
//   * search     : dg::gameplay::search_runtime::SearchRuntime over
//                  search::default_catalog() (win search -> spot interactions
//                  -> fixed-spot soul + KEY_SILVER -> rabbit -> bar drink ->
//                  level win/advance check);
//   * result     : dg::gameplay::scoring::recovered::calc_victory_coin_reward /
//                  calc_drink_deck_bonus / make_signed_number_text and
//                  dg::scoring_ui::recovered::is_fam_overkill;
//   * save/load  : dg::persistence::PersistenceService slot 2 create + fresh
//                  service instance load + field equality, into --save-root.
//
// Emits one JSON object per line (dg-parity-trace-v1 body records with
// relative ticks starting at 0).  The Python runner merges these records after
// the real dg_boot_harness_cli replay_boot_flow trace, shifts ticks, enriches
// the save/load records with the actual saved-file SHA-256/size and adds the
// header/summary.  No absolute paths, timestamps or host names are emitted.
//
// Build: compiled standalone by run_reference_flow.py against the existing
// host build static libraries (no repository CMakeLists change; owner
// agent-44 owns src/playthrough/** and the root CMake configuration).

#include <algorithm>
#include <cstdint>
#include <cstdlib>
#include <iostream>
#include <map>
#include <memory>
#include <optional>
#include <sstream>
#include <stdexcept>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "dg/audio/cue_controller.hpp"
#include "dg/audio/cue_manifest.hpp"
#include "dg/persistence/paths.hpp"
#include "dg/persistence/service.hpp"
#include "dg/save/gameplay.hpp"
#include "gameplay/data/json.h"
#include "gameplay/game_menu_flow.h"
#include "gameplay/main_game_session.h"
#include "gameplay/scoring_recovered.h"
#include "gameplay/search_runtime.h"
#include "scoring_ui/recovered_result_composition.h"

namespace menu = dg::gameplay::menu;
namespace session = dg::gameplay::session;
namespace srx = dg::gameplay::search_runtime;
namespace search = dg::gameplay::search;
namespace scoring = dg::gameplay::scoring::recovered;
namespace sui = dg::scoring_ui::recovered;
namespace save = dg::save;
namespace persist = dg::persistence;
namespace audio = dg::audio;
using dg::gameplay::data::JsonValue;

namespace {

std::string jstr(std::string_view value) {
    std::string out;
    out.reserve(value.size() + 2);
    out.push_back('"');
    for (unsigned char c : value) {
        if (c == '"') {
            out += "\\\"";
        } else if (c == '\\') {
            out += "\\\\";
        } else if (c == '\n') {
            out += "\\n";
        } else if (c == '\r') {
            out += "\\r";
        } else if (c == '\t') {
            out += "\\t";
        } else if (c < 0x20 || c >= 0x7f) {
            out.push_back('?');
        } else {
            out.push_back(static_cast<char>(c));
        }
    }
    out.push_back('"');
    return out;
}

std::string ident(std::string_view value, std::size_t max_len = 80) {
    std::string out;
    out.reserve(std::min<std::size_t>(value.size(), max_len));
    for (unsigned char c : value) {
        const bool ok = (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') ||
                        (c >= '0' && c <= '9') || c == '_' || c == '.' || c == ':' ||
                        c == '/' || c == '-';
        out.push_back(ok ? static_cast<char>(c) : '_');
        if (out.size() >= max_len) break;
    }
    if (out.empty()) out = "x";
    const unsigned char first = static_cast<unsigned char>(out.front());
    if (!((first >= 'a' && first <= 'z') || (first >= 'A' && first <= 'Z') ||
          (first >= '0' && first <= '9'))) {
        out.insert(out.begin(), 'x');
        if (out.size() > max_len) out.resize(max_len);
    }
    return out;
}

std::string hex_u64(std::uint64_t value) {
    static constexpr char kHex[] = "0123456789abcdef";
    std::string out(16, '0');
    for (int i = 15; i >= 0; --i) {
        out[static_cast<std::size_t>(i)] = kHex[value & 0xf];
        value >>= 4;
    }
    return out;
}

struct JVal {
    bool is_num = false;
    long long num = 0;
    std::string str;

    static JVal n(long long v) {
        JVal j;
        j.is_num = true;
        j.num = v;
        return j;
    }
    static JVal s(std::string v) {
        JVal j;
        j.str = std::move(v);
        return j;
    }
    static JVal b(bool v) { return n(v ? 1 : 0); }
};

using JObj = std::vector<std::pair<std::string, JVal>>;

class Emitter {
public:
    explicit Emitter(std::ostream& out) : out_(out) {}

    int next_tick() { return ++tick_; }
    int tick() const { return tick_; }

    void state(int tick, const std::string& screen, const std::string& phase,
               const std::string& from, const std::string& raw, int stack_depth = 1) {
        out_ << "{\"type\":\"state\",\"tick\":" << tick << ",\"screen\":" << jstr(screen)
             << ",\"phase\":" << jstr(phase);
        if (!from.empty()) out_ << ",\"from\":" << jstr(from);
        if (!raw.empty()) out_ << ",\"raw\":" << jstr(raw.substr(0, 128));
        out_ << ",\"stack_depth\":" << stack_depth << "}\n";
    }

    void input(int tick, const std::string& device, const std::string& state_name,
               const std::string& action, std::optional<long long> value = std::nullopt) {
        out_ << "{\"type\":\"input\",\"tick\":" << tick << ",\"device\":" << jstr(device)
             << ",\"state\":" << jstr(state_name) << ",\"action\":" << jstr(action);
        if (value.has_value()) out_ << ",\"value\":" << *value;
        out_ << "}\n";
    }

    void event(int tick, const std::string& name, const JObj& data = {},
               const std::string& detail = "") {
        out_ << "{\"type\":\"event\",\"tick\":" << tick << ",\"name\":" << jstr(ident(name, 95));
        if (!data.empty()) {
            out_ << ",\"data\":{";
            for (std::size_t i = 0; i < data.size(); ++i) {
                if (i != 0) out_ << ",";
                out_ << jstr(data[i].first) << ":";
                if (data[i].second.is_num) {
                    out_ << data[i].second.num;
                } else {
                    out_ << jstr(data[i].second.str);
                }
            }
            out_ << "}";
        }
        if (!detail.empty()) out_ << ",\"detail\":" << jstr(detail.substr(0, 1900));
        out_ << "}\n";
    }

    void ui(int tick, const std::string& screen, const std::string& widget, bool visible,
            bool focus, const std::string& text = "", const std::string& tag = "") {
        out_ << "{\"type\":\"ui\",\"tick\":" << tick << ",\"screen\":" << jstr(screen)
             << ",\"widget\":" << jstr(widget) << ",\"visible\":" << (visible ? "true" : "false")
             << ",\"focus\":" << (focus ? "true" : "false");
        if (!text.empty()) out_ << ",\"text\":" << jstr(text.substr(0, 1900));
        if (!tag.empty()) out_ << ",\"tag\":" << jstr(tag);
        out_ << "}\n";
    }

    void score(int tick, const std::string& target, long long value, const std::string& reason,
               std::optional<long long> delta = std::nullopt) {
        out_ << "{\"type\":\"score\",\"tick\":" << tick << ",\"target\":" << jstr(target)
             << ",\"value\":" << value;
        if (delta.has_value()) out_ << ",\"delta\":" << *delta;
        out_ << ",\"reason\":" << jstr(reason) << "}\n";
    }

    void audio(int tick, const std::string& action, const std::string& cue,
               const std::string& channel, bool loop) {
        out_ << "{\"type\":\"audio\",\"tick\":" << tick << ",\"action\":" << jstr(action)
             << ",\"cue\":" << jstr(cue) << ",\"channel\":" << jstr(channel)
             << ",\"loop\":" << (loop ? "true" : "false") << "}\n";
    }

    void save(int tick, const std::string& action, const std::string& slot,
              const std::string& result) {
        out_ << "{\"type\":\"save\",\"tick\":" << tick << ",\"action\":" << jstr(action)
             << ",\"slot\":" << jstr(slot) << ",\"result\":" << jstr(result) << "}\n";
    }

private:
    std::ostream& out_;
    int tick_ = 0;
};

void emit_menu_actions(Emitter& e, menu::GameMenuFlow& flow, int tick) {
    for (const menu::GameMenuAction& action : flow.actions()) {
        const std::string mode = menu::confirm_mode_name(action.mode);
        switch (action.kind) {
            case menu::ActionKind::ShowConfirmDialog:
                e.event(tick, "menu.action.ShowConfirmDialog",
                        {{"mode", JVal::s(mode)}, {"text_key", JVal::s(action.text_key)},
                         {"z_order", JVal::n(action.z_order)}});
                e.ui(tick, "menu", "WB_GameMenu/ConfirmDialog", true, true, action.text_key,
                     mode);
                break;
            case menu::ActionKind::ScheduleDeferredConfirm:
                e.event(tick, "menu.action.ScheduleDeferredConfirm",
                        {{"mode", JVal::s(mode)}});
                break;
            case menu::ActionKind::PlayMenuCue:
                e.event(tick, "menu.action.PlayMenuCue", {{"cue_key", JVal::s(action.cue_key)}});
                break;
            case menu::ActionKind::CreateQuitTransitionWidget:
                e.event(tick, "menu.action.CreateQuitTransitionWidget",
                        {{"z_order", JVal::n(action.z_order)}});
                break;
            case menu::ActionKind::RequestClose:
                e.event(tick, "menu.action.RequestClose",
                        {{"arg0", JVal::n(action.close_arg0)},
                         {"arg1", JVal::n(action.close_arg1)}});
                break;
            case menu::ActionKind::ExecuteConsoleCommand:
                e.event(tick, "menu.action.ExecuteConsoleCommand",
                        {{"command", JVal::s(action.command)}});
                break;
            case menu::ActionKind::OpenLevel:
                e.event(tick, "menu.action.OpenLevel",
                        {{"level", JVal::s(action.level_name)},
                         {"options", JVal::s(action.options)},
                         {"absolute", JVal::b(action.absolute)}});
                break;
            case menu::ActionKind::StopEntryAnimation:
                e.event(tick, "menu.action.StopEntryAnimation");
                break;
            case menu::ActionKind::PlayExitAnimation:
                e.event(tick, "menu.action.PlayExitAnimation");
                break;
        }
    }
    flow.clear_actions();
}

void stage_menu(Emitter& e) {
    e.state(0, "menu", "enter", "title", "WB_GameMenu_TitleConfirm", 2);
    const std::string title_level = "/Game/Bacchus/Maps/Boot.Boot";

    // Title button: open confirm -> cancel -> reopen -> confirm -> deferred
    // confirm -> OpenLevel(Boot.Boot, From=Menu?, absolute=true).
    {
        menu::GameMenuFlow flow;
        flow.set_title_level_name(title_level);

        const int t1 = e.next_tick();
        e.input(t1, "script", "press", "menu.press_title");
        const bool opened = flow.press_button(menu::MenuButton::Title);
        e.event(t1, "menu.press_result",
                {{"button", JVal::s("TitleButton")}, {"accepted", JVal::b(opened)}});
        emit_menu_actions(e, flow, t1);

        const int t2 = e.next_tick();
        flow.on_dialog_result(false);
        emit_menu_actions(e, flow, t2);
        e.event(t2, "menu.confirm_result",
                {{"mode", JVal::s("Title")}, {"confirmed", JVal::n(0)}});
        e.ui(t2, "menu", "WB_GameMenu/ConfirmDialog", false, false, "", "confirm_cancelled");

        const int t3 = e.next_tick();
        e.input(t3, "script", "press", "menu.press_title");
        const bool reopened = flow.press_button(menu::MenuButton::Title);
        e.event(t3, "menu.press_result",
                {{"button", JVal::s("TitleButton")}, {"accepted", JVal::b(reopened)}});
        emit_menu_actions(e, flow, t3);

        const int t4 = e.next_tick();
        flow.on_dialog_result(true);
        emit_menu_actions(e, flow, t4);
        e.event(t4, "menu.confirm_result",
                {{"mode", JVal::s("Title")}, {"confirmed", JVal::n(1)},
                 {"deferred_pending", JVal::b(flow.state().deferred_pending)}});

        const int t5 = e.next_tick();
        const bool executed = flow.execute_deferred_confirm();
        e.event(t5, "menu.deferred_result",
                {{"mode", JVal::s("Title")}, {"executed", JVal::b(executed)},
                 {"title_travel_requested", JVal::b(flow.state().title_travel_requested)}});
        emit_menu_actions(e, flow, t5);
    }

    // Quit button: confirm -> deferred -> PlayMenuCue("Q") +
    // CreateQuitTransitionWidget(z=3) + RequestClose(1,0) + "quit".
    {
        menu::GameMenuFlow flow;
        flow.set_title_level_name(title_level);

        const int t1 = e.next_tick();
        e.input(t1, "script", "press", "menu.press_quit");
        const bool opened = flow.press_button(menu::MenuButton::Quit);
        e.event(t1, "menu.press_result",
                {{"button", JVal::s("QuitButton")}, {"accepted", JVal::b(opened)}});
        emit_menu_actions(e, flow, t1);

        const int t2 = e.next_tick();
        flow.on_dialog_result(true);
        emit_menu_actions(e, flow, t2);
        e.event(t2, "menu.confirm_result",
                {{"mode", JVal::s("Quit")}, {"confirmed", JVal::n(1)},
                 {"deferred_pending", JVal::b(flow.state().deferred_pending)}});

        const int t3 = e.next_tick();
        const bool executed = flow.execute_deferred_confirm();
        e.event(t3, "menu.deferred_result",
                {{"mode", JVal::s("Quit")}, {"executed", JVal::b(executed)},
                 {"console_quit_requested", JVal::b(flow.state().console_quit_requested)}});
        emit_menu_actions(e, flow, t3);
    }

    // Back button: PlayMenuCue("C") + PlayExitAnimation -> out-animation
    // finished -> RequestClose(0,0).
    {
        menu::GameMenuFlow flow;
        const int t1 = e.next_tick();
        e.input(t1, "script", "press", "menu.press_back");
        const bool started = flow.press_button(menu::MenuButton::Back);
        e.event(t1, "menu.press_result",
                {{"button", JVal::s("BackButton")}, {"out_animation", JVal::b(flow.state().out_animation)}});
        emit_menu_actions(e, flow, t1);

        const int t2 = e.next_tick();
        const bool finished = flow.handle_out_animation_finished();
        e.event(t2, "menu.back_finished",
                {{"started", JVal::b(started)}, {"closed", JVal::b(finished)},
                 {"close_requested", JVal::b(flow.state().close_requested)}});
        emit_menu_actions(e, flow, t2);
    }
}

void stage_audio_cues(Emitter& e, const std::string& repo_root) {
    const std::string manifest_path = repo_root + "/data/audio/audio_cue_manifest.json";
    audio::CueManifest manifest;
    std::string error;
    if (!manifest.loadFromFile(manifest_path, &error)) {
        throw std::runtime_error("CueManifest::loadFromFile failed: " + error);
    }
    audio::CueController controller(manifest);
    controller.setRandomSeed(1);

    const auto join_assets = [](const std::vector<std::string>& items) {
        std::string out;
        for (std::size_t i = 0; i < items.size() && i < 8; ++i) {
            if (i != 0) out += ",";
            out += items[i];
        }
        if (items.size() > 8) out += ",...(" + std::to_string(items.size()) + ")";
        return out;
    };

    // 1) Lookup-only recovered WB_GameMenu quit EventScript cue: CS_Menu_Exit
    //    (me/me007 + voice/SYS_EXIT_000/010/020).  CS_* script cues are
    //    lookup-only in the controller (CueStatus::NotPlayable), so this only
    //    records the real manifest resolution, not an audio playback event.
    {
        const std::string cue_name = "CS_Menu_Exit";
        const int t = e.next_tick();
        const std::vector<std::string> resolved = controller.resolveCue(cue_name);
        const audio::CueDefinition* def = controller.findCue(cue_name);
        e.event(t, "audio.cue_resolved",
                {{"cue", JVal::s(cue_name)},
                 {"source", JVal::s(def != nullptr ? def->source : "")},
                 {"category", JVal::s(def != nullptr ? def->category : "")},
                 {"resolved_count", JVal::n(static_cast<long long>(resolved.size()))},
                 {"resolved_assets", JVal::s(join_assets(resolved))},
                 {"playback", JVal::s("lookup_only_cs_script_cue")}});
    }

    // 2) Real dispatch of the manifest SoundCue SC_MainGame_Board_Count_Down
    //    through CueController::playSe (real 9-variant group in
    //    data/audio/audio_cue_manifest.json).  Converted original PCM clips are
    //    not present on this host (data/audio carries only manifest/catalog
    //    JSON and C:\dgps4-cache\original is absent), so a test-only 1-frame
    //    silence AudioClip is supplied via MemoryCueAssetProvider purely to
    //    exercise the real resolve/pool/mixer dispatch path.  The event below
    //    labels this explicitly; the trace audio record asserts cue dispatch
    //    metadata, not original PCM sample parity.
    {
        const std::string cue_name = "SC_MainGame_Board_Count_Down";
        const int t = e.next_tick();
        const std::vector<std::string> resolved = controller.resolveCue(cue_name);
        const audio::CueDefinition* def = controller.findCue(cue_name);
        const audio::CueAssetInfo* first =
            resolved.empty() ? nullptr : manifest.findAsset(resolved.front());
        std::string bus;
        if (first != nullptr && !first->bus.empty()) {
            bus = first->bus;
        } else if (def != nullptr && !def->bus.empty()) {
            bus = def->bus;
        }
        if (bus.empty()) bus = "SFX";

        audio::MemoryCueAssetProvider provider;
        std::vector<float> silence(static_cast<std::size_t>(audio::kMixChannels), 0.0f);
        const auto clip = std::make_shared<const audio::AudioClip>(
            silence, audio::kMixSampleRate, audio::kMixChannels);
        for (const std::string& asset_id : resolved) {
            provider.putClip(asset_id, clip);
        }
        controller.setProvider(&provider);
        audio::PlayOptions options;
        const audio::PlayResult play = controller.playSe(cue_name, options);
        e.event(t, "audio.cue_dispatched",
                {{"cue", JVal::s(cue_name)},
                 {"source", JVal::s(def != nullptr ? def->source : "")},
                 {"category", JVal::s(def != nullptr ? def->category : "")},
                 {"bus", JVal::s(bus)},
                 {"resolved_count", JVal::n(static_cast<long long>(resolved.size()))},
                 {"status", JVal::s(audio::cueStatusName(play.status))},
                 {"ok", JVal::b(play.ok())},
                 {"resolved_asset_id", JVal::s(play.resolvedAssetId)},
                 {"resolved_cue_name", JVal::s(play.resolvedCueName)},
                 {"variant_index", JVal::n(static_cast<long long>(play.variantIndex))},
                 {"provider_pcm", JVal::s("host_test_silence_1frame_no_converted_pcm_on_host")}});
        if (play.ok()) {
            e.audio(t, "play", cue_name, bus, false);
        }
        controller.setProvider(nullptr);
    }
}

void stage_bar_round(Emitter& e, std::uint64_t seed) {
    const session::ScenarioResult result = session::run_full_round_scenario(seed);

    const int t0 = e.next_tick();
    e.state(t0, "bar_round", "enter", "menu", "MapEntry", 2);
    e.input(t0, "script", "press", "bar_round.start", static_cast<long long>(seed));

    for (const session::SessionTraceEntry& row : result.trace) {
        const int t = e.next_tick();
        std::string detail = row.detail;
        if (detail.size() > 240) detail.resize(240);
        e.event(t, "bar_round.step." + ident(row.action, 56),
                {{"sequence", JVal::n(static_cast<long long>(row.sequence))},
                 {"state", JVal::s(row.state)},
                 {"action", JVal::s(row.action)},
                 {"source_tick", JVal::n(static_cast<long long>(row.tick))}},
                detail);
    }

    const int t_end = e.next_tick();
    e.event(t_end, "bar_round.completed",
            {{"name", JVal::s(result.name)},
             {"ticks", JVal::n(static_cast<long long>(result.ticks))},
             {"entries", JVal::n(static_cast<long long>(result.trace.size()))},
             {"visited_states", JVal::n(static_cast<long long>(result.visited_states.size()))},
             {"trace_hash", JVal::s(result.trace_hash)}});
    e.input(t_end, "script", "press", "bar_round.finish");
    e.state(t_end, "bar_round", "exit", "", "round_complete", 1);
}

std::string join_sv(const std::vector<std::string_view>& items, std::size_t max_items = 8) {
    std::string out;
    for (std::size_t i = 0; i < items.size() && i < max_items; ++i) {
        if (i != 0) out += ",";
        out += std::string(items[i]);
    }
    if (items.size() > max_items) {
        out += ",...(" + std::to_string(items.size()) + ")";
    }
    return out;
}

std::string join_s(const std::vector<std::string>& items, std::size_t max_items = 8) {
    std::string out;
    for (std::size_t i = 0; i < items.size() && i < max_items; ++i) {
        if (i != 0) out += ",";
        out += items[i];
    }
    if (items.size() > max_items) {
        out += ",...(" + std::to_string(items.size()) + ")";
    }
    return out;
}

save::ProfileSave stage_search(Emitter& e) {
    const int t0 = e.next_tick();
    e.state(t0, "search", "enter", "bar_round", "SearchStart", 2);

    save::ProfileSave seed_profile;
    seed_profile.game_level = 1;
    seed_profile.level_win_count = 3;
    seed_profile.coins = 500;
    seed_profile.player_level = 2;
    seed_profile.total_xp = 640;
    seed_profile.search.in_progress = true;
    seed_profile.search.win = true;

    srx::RuntimeOptions options;
    srx::SearchRuntime runtime(search::default_catalog(), options, srx::RuntimeHooks{});
    const srx::ImportReport import = runtime.import_profile(seed_profile);

    const auto emit_new_events = [&](std::size_t from, int tick) {
        const std::vector<search::SearchEvent>& log = runtime.event_log();
        for (std::size_t i = from; i < log.size(); ++i) {
            const search::SearchEvent& ev = log[i];
            const std::string type_name = search::event_type_name(ev.type);
            e.event(tick, "search.event." + ident(type_name, 48),
                    {{"rule", JVal::s(std::string(ev.rule_id))},
                     {"confidence", JVal::s(std::string(search::confidence_name(ev.confidence)))},
                     {"a", JVal::n(ev.a)},
                     {"b", JVal::n(ev.b)},
                     {"c", JVal::n(ev.c)}});
        }
    };

    const int t1 = e.next_tick();
    e.input(t1, "script", "press", "search.start_from_win");
    std::size_t before = runtime.event_count();
    const search::StartSearchOutcome start = runtime.start_search_from_win();
    e.event(t1, "search.start_result",
            {{"ok", JVal::b(start.ok)},
             {"resumed", JVal::b(start.resumed)},
             {"result", JVal::s(search::search_result_name(start.result))},
             {"import_ok", JVal::b(import.ok)},
             {"soul_assignments", JVal::n(static_cast<long long>(runtime.soul_assignments().size()))},
             {"rabbit_assignments", JVal::n(static_cast<long long>(runtime.rabbit_assignments().size()))}});
    emit_new_events(before, t1);

    const int t2 = e.next_tick();
    e.input(t2, "script", "press", "search.interact_gramophone");
    before = runtime.event_count();
    const search::InteractionOutcome gram = runtime.execute_interaction("Gramophone");
    e.event(t2, "search.interaction",
            {{"spot", JVal::s("Gramophone")},
             {"ok", JVal::b(gram.ok)},
             {"flow", JVal::n(static_cast<long long>(gram.flow))},
             {"deny", JVal::n(static_cast<long long>(gram.deny))}});
    emit_new_events(before, t2);

    const int t3 = e.next_tick();
    e.input(t3, "script", "press", "search.interact_bookpile");
    before = runtime.event_count();
    const search::InteractionOutcome book = runtime.execute_interaction("BookPile");
    e.event(t3, "search.interaction",
            {{"spot", JVal::s("BookPile")},
             {"ok", JVal::b(book.ok)},
             {"flow", JVal::n(static_cast<long long>(book.flow))},
             {"deny", JVal::n(static_cast<long long>(book.deny))}});
    emit_new_events(before, t3);

    const int t4 = e.next_tick();
    e.input(t4, "script", "press", "search.collect_soul_silver");
    before = runtime.event_count();
    const search::AcquireSoulResult silver =
        runtime.collect_soul_at_spot("WallMirror", "SOULS_SPECIAL_SILVER01");
    e.event(t4, "search.soul_acquired",
            {{"ok", JVal::b(silver.ok)},
             {"spot", JVal::s("WallMirror")},
             {"soul", JVal::s("SOULS_SPECIAL_SILVER01")},
             {"coin_spent", JVal::n(silver.coin_spent)},
             {"first_key_grant", JVal::b(silver.first_key_grant)},
             {"key_items", JVal::s(join_sv(silver.key_items_granted))},
             {"unlocked_drinks", JVal::n(static_cast<long long>(silver.unlocked_drinks.size()))}});
    e.ui(t4, "search", "WB_Search/SoulAcquire", true, false, "SOULS_SPECIAL_SILVER01",
         "soul_acquired");
    e.score(t4, "search.coins", runtime.state().coins, "collect_soul_at_spot");
    emit_new_events(before, t4);

    const int t5 = e.next_tick();
    e.input(t5, "script", "press", "search.resolve_rabbit");
    before = runtime.event_count();
    const search::RabbitResult rabbit = runtime.resolve_rabbit("RabbitBarTable");
    e.event(t5, "search.rabbit_resolved",
            {{"ok", JVal::b(rabbit.ok)},
             {"spot", JVal::s("RabbitBarTable")},
             {"rabbit_spot_index", JVal::n(rabbit.rabbit_spot_index)},
             {"coin_awarded", JVal::n(rabbit.coin_awarded)},
             {"coins_after", JVal::n(rabbit.coins_after)},
             {"memo_shown", JVal::b(rabbit.memo_shown)}});
    e.ui(t5, "search", "WB_Search/RabbitReward", true, false, "RabbitBarTable",
         "rabbit_found");
    if (rabbit.ok) {
        e.score(t5, "search.coins", rabbit.coins_after, "resolve_rabbit", rabbit.coin_awarded);
    }
    emit_new_events(before, t5);

    const int t6 = e.next_tick();
    e.input(t6, "script", "press", "search.bar_drink");
    before = runtime.event_count();
    const search::BarDrinkResult drink = runtime.perform_bar_drink();
    e.event(t6, "search.bar_drink",
            {{"glass_drink_id", JVal::n(drink.glass_drink_id)},
             {"already_used_before", JVal::b(drink.already_used_before)},
             {"bar_drink_count", JVal::n(drink.bar_drink_count)}});
    emit_new_events(before, t6);

    const int t7 = e.next_tick();
    e.input(t7, "script", "press", "search.record_level_win");
    before = runtime.event_count();
    const search::LevelWinResult win = runtime.record_level_win();
    e.event(t7, "search.level_win",
            {{"level", JVal::n(win.level)},
             {"level_win_count", JVal::n(win.level_win_count)},
             {"returned_keys", JVal::n(static_cast<long long>(win.returned_key_items.size()))}});
    emit_new_events(before, t7);

    const int t8 = e.next_tick();
    const search::LevelAdvanceCheck check = runtime.check_level_advance();
    e.event(t8, "search.level_advance_check",
            {{"can_advance", JVal::b(check.can_advance)},
             {"reason", JVal::s(search::level_advance_deny_name(check.reason))},
             {"missing_keys", JVal::s(join_sv(check.missing_key_items))},
             {"next_level", JVal::n(check.next_level)}});
    before = runtime.event_count();
    const search::LevelAdvanceResult advance = runtime.advance_level();
    e.event(t8, "search.level_advance",
            {{"ok", JVal::b(advance.ok)},
             {"deny", JVal::s(search::level_advance_deny_name(advance.deny))},
             {"from_level", JVal::n(advance.from_level)},
             {"to_level", JVal::n(advance.to_level)},
             {"lost_keys", JVal::n(static_cast<long long>(advance.lost_key_items.size()))}});
    emit_new_events(before, t8);

    const srx::ProgressSnapshot progress = runtime.progress();
    const int t9 = e.next_tick();
    e.event(t9, "search.progress",
            {{"game_level", JVal::n(progress.game_level)},
             {"current_round_index", JVal::n(progress.current_round_index)},
             {"level_win_count", JVal::n(progress.level_win_count)},
             {"wins_total", JVal::n(progress.wins_total)},
             {"soul_acquisitions_total", JVal::n(progress.soul_acquisitions_total)},
             {"remaining_search_count", JVal::n(progress.remaining_search_count)},
             {"max_search_count", JVal::n(progress.max_search_count)},
             {"coins", JVal::n(progress.coins)},
             {"search_in_progress", JVal::b(progress.search_in_progress)},
             {"rabbit_found", JVal::b(progress.rabbit_found)},
             {"endings_achieved", JVal::n(progress.endings_achieved)},
             {"soul_assignments", JVal::n(progress.soul_assignments)},
             {"rabbit_assignments", JVal::n(progress.rabbit_assignments)}});
    e.score(t9, "search.progress.coins", progress.coins, "progress_snapshot");
    e.ui(t9, "search", "WB_Search/Progress", true, false,
         "level=" + std::to_string(progress.game_level) + " coins=" +
             std::to_string(progress.coins) + " wins=" +
             std::to_string(progress.wins_total),
         "search_progress");
    e.event(t9, "search.event_log",
            {{"events", JVal::n(static_cast<long long>(runtime.event_count()))},
             {"hash", JVal::s(hex_u64(runtime.event_log_hash()))}});

    save::ProfileSave exported = runtime.export_profile();

    const int t10 = e.next_tick();
    e.state(t10, "search", "exit", "", "SearchComplete", 1);
    return exported;
}

void stage_result(Emitter& e) {
    const int t = e.next_tick();
    e.state(t, "result", "enter", "search", "BattleWin", 2);
    e.input(t, "script", "press", "result.compose");

    // U08 / H7: CalcVictoryCoinReward with default RULE_CDO_DEFAULTS and the
    // committed vector shape (fam 20/50, player 10, level multiplier 3).
    const JsonValue fam = JsonValue::make_object(
        {{"alcohol", JsonValue::make_number(20)}, {"alcohol_max", JsonValue::make_number(50)}});
    const JsonValue player =
        JsonValue::make_object({{"alcohol", JsonValue::make_number(10)}});
    const JsonValue level_multiplier = JsonValue::make_number(3);
    scoring::Rule rule;
    const scoring::VictoryCoinReward reward =
        scoring::calc_victory_coin_reward(&fam, &player, &level_multiplier, &rule);
    const std::string reward_text = scoring::make_signed_number_text(reward.reward, false);

    // U09 / H8: CalcDrinkDeckBonus on the H8_U09_009 vector components
    // ({5 special, 5 plain, 9 special}) -> sum 19, special 2, same 2, bonus 43.
    const JsonValue components = JsonValue::make_array(
        {JsonValue::make_object(
             {{"alcohol", JsonValue::make_number(5)}, {"is_special", JsonValue::make_number(1)}}),
         JsonValue::make_object({{"alcohol", JsonValue::make_number(5)}}),
         JsonValue::make_object(
             {{"alcohol", JsonValue::make_number(9)}, {"is_special", JsonValue::make_number(1)}})});
    const scoring::DrinkDeckBonus bonus = scoring::calc_drink_deck_bonus(components, 1.0, 1.0);
    const std::string bonus_text = scoring::make_signed_number_text(bonus.bonus, true);

    // H9 / U10: IsFamOverkill predicate (fam 20/50, margin 10 -> false).
    sui::OverkillPredicateInput overkill_input;
    overkill_input.fam_component_present = true;
    overkill_input.fam_alcohol = 20;
    overkill_input.fam_alcohol_max = 50;
    overkill_input.player_status_present = true;
    overkill_input.player_status_byte_0x120 = 0;
    overkill_input.rule_present = true;
    overkill_input.overkill_margin = 10;
    const bool overkill = sui::is_fam_overkill(overkill_input);

    const int t1 = e.next_tick();
    e.event(t1, "result.victory_reward",
            {{"multiplier", JVal::n(reward.multiplier)},
             {"alcohol_sum", JVal::n(reward.alcohol_sum)},
             {"base", JVal::n(reward.base)},
             {"overkill", JVal::b(reward.overkill)},
             {"pre_multiplier_reward", JVal::n(reward.pre_multiplier_reward)},
             {"reward", JVal::n(reward.reward)}});
    e.score(t1, "result.victory_coin_reward", reward.reward, "calc_victory_coin_reward",
            reward.reward);
    e.event(t1, "result.drink_deck_bonus",
            {{"sum_alcohol", JVal::n(bonus.sum_alcohol)},
             {"special_count", JVal::n(bonus.special_count)},
             {"same_alcohol_count", JVal::n(bonus.same_alcohol_count)},
             {"bonus", JVal::n(bonus.bonus)}});
    e.score(t1, "result.drink_deck_bonus", bonus.bonus, "calc_drink_deck_bonus",
            bonus.bonus);
    e.event(t1, "result.overkill_predicate",
            {{"fam_alcohol", JVal::n(overkill_input.fam_alcohol)},
             {"fam_alcohol_max", JVal::n(overkill_input.fam_alcohol_max)},
             {"overkill_margin", JVal::n(overkill_input.overkill_margin)},
             {"overkill", JVal::b(overkill)}});

    const int t2 = e.next_tick();
    e.ui(t2, "result", "WB_Result/VictoryCoinReward", true, false, reward_text, "coin_reward");
    e.ui(t2, "result", "WB_Result/DrinkDeckBonus", true, false, bonus_text, "deck_bonus");
    e.event(t2, "result.composed",
            {{"reward", JVal::n(reward.reward)},
             {"reward_text", JVal::s(reward_text)},
             {"bonus", JVal::n(bonus.bonus)},
             {"bonus_text", JVal::s(bonus_text)},
             {"overkill", JVal::b(overkill)}});
    e.state(t2, "result", "exit", "", "ResultComposed", 1);
}

void stage_save_load(Emitter& e, const save::ProfileSave& exported_profile,
                     const std::string& save_root) {
    const persist::PersistencePaths paths = persist::persistence_paths_for_root(save_root);
    persist::PersistenceService service(paths);
    const save::Result<void> dirs = service.ensure_directories();
    if (!dirs.ok()) {
        throw std::runtime_error("ensure_directories failed: " + dirs.error().message);
    }

    persist::SaveSlot slot;
    slot.slot = 2;
    slot.saved_at = "2026-12-30T00:00:00Z";
    slot.label = "p20-agent21-reference";
    slot.play_time_seconds = 1234;

    save::ProfileSave profile = exported_profile;
    profile.last_saved_time = "2026-12-30T00:00:00Z";
    profile.clear_round_index = 1;
    profile.player_level = 2;
    profile.total_xp = 640;
    profile.coins = exported_profile.coins;
    profile.run_alcohol_consumed = 1.5;
    profile.one_night_count = 1;
    profile.unlocked_drink_ids = {"10", "20", "30"};
    profile.current_skill_item_ids = {"1"};
    profile.achieved_ending_ids = {"1"};
    profile.has_seen_first_play_help = true;
    slot.profile = profile;

    save::ChallengeSave challenge = save::default_challenge_save();
    challenge.last_saved_time = "2026-12-30T00:00:00Z";
    challenge.max_started_internal_level = 2;
    challenge.battle_round = 3;
    challenge.bgm_game_level = 1;
    slot.challenge = challenge;

    int acquired_soul_total = 0;
    for (const auto& entry : profile.acquired_soul_counts) {
        acquired_soul_total += entry.second;
    }

    const int t_save = e.next_tick();
    e.state(t_save, "save", "enter", "result", "SaveSlot", 2);
    e.input(t_save, "script", "press", "save.create_slot");
    const save::Result<persist::SaveSlot> created = service.create_slot(2, slot);
    if (!created.ok()) {
        throw std::runtime_error("create_slot failed: " + created.error().message);
    }
    const persist::SaveSlot expected = created.value();
    e.event(t_save, "save.slot_created",
            {{"slot", JVal::n(expected.slot)},
             {"play_time_seconds", JVal::n(expected.play_time_seconds)},
             {"player_level", JVal::n(expected.profile.player_level)},
             {"coins", JVal::n(expected.profile.coins)},
             {"total_xp", JVal::n(expected.profile.total_xp)},
             {"clear_round_index", JVal::n(expected.profile.clear_round_index)},
             {"acquired_soul_total", JVal::n(acquired_soul_total)},
             {"acquired_soul_kinds", JVal::n(static_cast<long long>(profile.acquired_soul_counts.size()))},
             {"owned_key_items", JVal::s(join_s(profile.owned_key_item_ids))},
             {"saved_at", JVal::s(expected.saved_at)}});
    e.save(t_save, "save", "2", "ok");

    const int t_save_exit = e.next_tick();
    e.state(t_save_exit, "save", "exit", "", "SlotWritten", 1);

    const int t_load = e.next_tick();
    e.state(t_load, "load", "enter", "save", "LoadSlot", 2);
    e.input(t_load, "script", "press", "load.load_slot");
    persist::PersistenceService reloaded_service(paths);
    const persist::SlotLoadResult loaded = reloaded_service.load_slot(2);
    if (!loaded.usable()) {
        throw std::runtime_error("load_slot did not return a usable slot");
    }
    const bool equal = loaded.value == expected;
    if (!equal) {
        throw std::runtime_error("loaded slot 2 payload differs from saved payload");
    }
    e.event(t_load, "load.slot_verified",
            {{"slot", JVal::n(loaded.value.slot)},
             {"usable", JVal::b(loaded.usable())},
             {"equal", JVal::b(equal)},
             {"play_time_seconds", JVal::n(loaded.value.play_time_seconds)},
             {"player_level", JVal::n(loaded.value.profile.player_level)},
             {"coins", JVal::n(loaded.value.profile.coins)},
             {"total_xp", JVal::n(loaded.value.profile.total_xp)},
             {"clear_round_index", JVal::n(loaded.value.profile.clear_round_index)},
             {"saved_at", JVal::s(loaded.value.saved_at)},
             {"label", JVal::s(loaded.value.label)}});
    e.save(t_load, "load", "2", "ok");
    e.ui(t_load, "load", "WB_Title/ContinueSlot2", true, true, loaded.value.label, "slot_loaded");

    const int t_load_exit = e.next_tick();
    e.state(t_load_exit, "load", "exit", "", "SlotVerified", 1);

    const int t_title = e.next_tick();
    e.state(t_title, "title", "replace", "load", "TitleAfterLoad", 1);
}

}  // namespace

int main(int argc, char** argv) {
    std::string repo_root;
    std::string save_root;
    std::uint64_t seed = 20261229ULL;
    for (int i = 1; i < argc; ++i) {
        const std::string_view arg = argv[i];
        if (arg == "--repo-root" && i + 1 < argc) {
            repo_root = argv[++i];
        } else if (arg == "--save-root" && i + 1 < argc) {
            save_root = argv[++i];
        } else if (arg == "--seed" && i + 1 < argc) {
            seed = std::strtoull(argv[++i], nullptr, 10);
        } else {
            std::cerr << "reference_flow_driver: unknown or incomplete argument: " << arg << "\n";
            return 2;
        }
    }
    if (repo_root.empty() || save_root.empty()) {
        std::cerr << "usage: reference_flow_driver --repo-root <dir> --save-root <dir> "
                     "[--seed <n>]\n";
        return 2;
    }
    try {
        std::ostringstream buffer;
        Emitter emitter(buffer);
        stage_menu(emitter);
        stage_audio_cues(emitter, repo_root);
        stage_bar_round(emitter, seed);
        const save::ProfileSave exported = stage_search(emitter);
        stage_result(emitter);
        stage_save_load(emitter, exported, save_root);
        std::cout << buffer.str();
        return 0;
    } catch (const std::exception& ex) {
        std::cerr << "reference_flow_driver: " << ex.what() << "\n";
        return 1;
    }
}
