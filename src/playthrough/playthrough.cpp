// Drunken Goddess Reflux PS4 port - host full-playthrough composition (p20).
// See playthrough.h for the stage contract and docs/parity_playthrough.md for
// the evidence/limitations. Every record is emitted as canonical
// dg-parity-trace-v1 JSON via boot_harness/trace_json.h.
#include "playthrough/playthrough.h"

#include <algorithm>
#include <cerrno>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <map>
#include <memory>
#include <set>
#include <sstream>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "boot_harness/boot_harness.h"
#include "boot_harness/trace_json.h"
#include "gameplay/main_game_session.h"
#include "gameplay/scoring.h"
#include "gameplay/search_runtime.h"
#include "gameplay/story_event_bridge.h"
#include "gameplay/story_script_runner.h"
#include "dg/event_runtime/event_router.hpp"
#include "scoring_ui/scoring_ui.h"
#include "ui/flow/ui_flow_runtime.h"
#include "ui/runtime/ui_catalog.h"
#include "ui/runtime/ui_json.h"
#include "ui/runtime/ui_screen_runtime.h"

#include "dg/save/bcs_paths.hpp"
#include "dg/save/bcs_save.hpp"
#include "dg/save/bcs_settings_ini.hpp"
#include "dg/save/gameplay.hpp"
#include "dg/story/script.hpp"

namespace dg::playthrough {

namespace {

namespace fs = std::filesystem;
namespace bh = dg::boot_harness;
namespace sr = dg::gameplay::search_runtime;
namespace scoring = dg::gameplay::scoring;
namespace session = dg::gameplay::session;
namespace search = dg::gameplay::search;
using bh::detail::JVal;
using bh::detail::Sha256;
using Obj = std::map<std::string, JVal>;

constexpr long long kBaseMenu = 2550;    // harness prefix ends at 2549
constexpr long long kBaseBar = 2570;     // r15 session tick N -> kBaseBar + N
// Later stage bases are derived from the bar_round end tick (kBaseBar +
// round.ticks) so the 2.0 s BustPlayer WaitDelay ticks (or any future session
// tick growth) never overlap the fixed search/result/save/load stages. The
// original offsets (session 32 ticks -> search 2610, result 2630, save 2650,
// load 2670) are preserved: +8, +20, +20, +20.
constexpr long long kBarToSearchGap = 8;
constexpr long long kSearchToResultGap = 20;
constexpr long long kResultToSaveGap = 20;
constexpr long long kSaveToLoadGap = 20;

// Canonical screen id order from tools/parity/schema.py.
const std::vector<std::string>& canonical_screens() {
    static const std::vector<std::string> kScreens = {
        "boot",   "title",  "menu",   "bar_round", "gameplay", "search",
        "result", "save",   "load",   "settings",  "pause",    "cutscene",
        "video",  "error",  "other"};
    return kScreens;
}

const std::vector<std::string>& required_screens() {
    static const std::vector<std::string> kRequired = {
        "boot", "title", "menu", "bar_round", "search",
        "result", "save", "load", "settings"};
    return kRequired;
}

std::string join_path(const std::string& base, const std::string& rel) {
    if (base.empty()) {
        return rel;
    }
    const char last = base.back();
    if (last == '/' || last == '\\') {
        return base + rel;
    }
    return base + "/" + rel;
}

std::string to_hex64(std::uint64_t value) {
    char buffer[17];
    std::snprintf(buffer, sizeof(buffer), "%016llx",
                  static_cast<unsigned long long>(value));
    return std::string(buffer);
}

bool read_file_sha_size(const std::string& path, std::string* sha, long long* size,
                        std::string* error) {
    std::ifstream in(fs::path(path), std::ios::binary);
    if (!in) {
        if (error != nullptr) {
            *error = "cannot open file for hashing";
        }
        return false;
    }
    Sha256 hasher;
    std::vector<char> buffer(65536);
    long long total = 0;
    while (in) {
        in.read(buffer.data(), static_cast<std::streamsize>(buffer.size()));
        const std::streamsize got = in.gcount();
        if (got > 0) {
            hasher.update(buffer.data(), static_cast<std::size_t>(got));
            total += static_cast<long long>(got);
        }
    }
    if (!in.eof()) {
        if (error != nullptr) {
            *error = "I/O error while hashing file";
        }
        return false;
    }
    *sha = hasher.finish_hex();
    *size = total;
    return true;
}

bool read_file_bytes(const std::string& path, std::string* out, std::string* error) {
    std::ifstream in(fs::path(path), std::ios::binary);
    if (!in) {
        if (error != nullptr) {
            *error = "cannot open file for reading";
        }
        return false;
    }
    std::ostringstream buffer;
    buffer << in.rdbuf();
    if (in.bad()) {
        if (error != nullptr) {
            *error = "I/O error while reading file";
        }
        return false;
    }
    *out = buffer.str();
    return true;
}

bool write_file_bytes(const std::string& path, const std::string& bytes, std::string* error) {
    const fs::path target(path);
    std::error_code ec;
    if (target.has_parent_path()) {
        fs::create_directories(target.parent_path(), ec);
        if (ec) {
            if (error != nullptr) {
                *error = "cannot create parent directory";
            }
            return false;
        }
    }
    std::ofstream out(target, std::ios::binary | std::ios::trunc);
    if (!out) {
        if (error != nullptr) {
            *error = "cannot open file for writing";
        }
        return false;
    }
    out.write(bytes.data(), static_cast<std::streamsize>(bytes.size()));
    out.flush();
    if (!out) {
        if (error != nullptr) {
            *error = "I/O error while writing file";
        }
        return false;
    }
    return true;
}

bool parse_int_token(const std::string& token, std::int32_t* out) {
    if (token.empty()) {
        return false;
    }
    errno = 0;
    char* end = nullptr;
    const long value = std::strtol(token.c_str(), &end, 10);
    if (errno != 0 || end == nullptr || *end != '\0') {
        return false;
    }
    *out = static_cast<std::int32_t>(value);
    return true;
}

// Builds the retained harness prefix: header removed, summary removed, and the
// scripted Quit Game tail after the final `title_entered` event dropped because
// the composed playthrough continues from Title into the menu stage.
bool extract_harness_prefix(const std::string& trace_text, std::vector<std::string>* kept,
                            long long* last_tick, std::string* error) {
    std::vector<std::string> lines;
    std::size_t pos = 0;
    while (pos <= trace_text.size()) {
        const std::size_t nl = trace_text.find('\n', pos);
        if (nl == std::string::npos) {
            break;
        }
        std::string line = trace_text.substr(pos, nl - pos);
        if (!line.empty() && line.back() == '\r') {
            line.pop_back();
        }
        lines.push_back(std::move(line));
        pos = nl + 1;
    }
    if (lines.size() < 3) {
        *error = "harness trace has fewer than 3 lines";
        return false;
    }
    ui::JsonValue header;
    if (!ui::parse_json(lines[0], &header, error) ||
        header.get_string("type", "") != "header") {
        if (error != nullptr && error->empty()) {
            *error = "harness trace does not start with a header";
        }
        return false;
    }
    int cut = -1;
    for (std::size_t i = 1; i < lines.size(); ++i) {
        ui::JsonValue rec;
        std::string perr;
        if (!ui::parse_json(lines[i], &rec, &perr)) {
            *error = "harness record " + std::to_string(i) + ": " + perr;
            return false;
        }
        const std::string type = rec.get_string("type", "");
        if (type == "event" && rec.get_string("name", "") == "title_entered") {
            cut = static_cast<int>(i);
        }
    }
    if (cut < 0) {
        *error = "harness trace has no title_entered event";
        return false;
    }
    kept->clear();
    for (int i = 1; i <= cut; ++i) {
        kept->push_back(lines[static_cast<std::size_t>(i)]);
    }
    // Safety: the dropped exit tail must not leak into the kept prefix.
    ui::JsonValue last;
    std::string perr;
    if (!ui::parse_json(kept->back(), &last, &perr)) {
        *error = "cannot parse harness cut record: " + perr;
        return false;
    }
    *last_tick = static_cast<long long>(last.get_number("tick", 0.0));
    return true;
}

void collect_screen_refs(const std::string& line, std::set<std::string>* refs) {
    ui::JsonValue rec;
    std::string err;
    if (!ui::parse_json(line, &rec, &err)) {
        return;
    }
    const std::string type = rec.get_string("type", "");
    const auto add = [refs](const std::string& value) {
        if (!value.empty()) {
            refs->insert(value);
        }
    };
    if (type == "state") {
        add(rec.get_string("screen", ""));
        add(rec.get_string("from", ""));
    } else if (type == "ui" || type == "screenshot") {
        add(rec.get_string("screen", ""));
    } else if (type == "summary") {
        add(rec.get_string("final_screen", ""));
    }
}

std::string short_join(const std::vector<std::string>& items, std::size_t limit = 6) {
    std::string out;
    for (std::size_t i = 0; i < items.size() && i < limit; ++i) {
        if (!out.empty()) {
            out += ", ";
        }
        out += items[i];
    }
    if (items.size() > limit) {
        out += ", ...";
    }
    return out;
}

// ---------------------------------------------------------------------------
// Recovered AV cue projection (p13 trigger table -> p20 audio trace records).
//
// analysis/parity/p20_av_cue_table.json is generated deterministically by
// tools/parity/p20_build_av_cue_table.py from tools/gameplay/recover_av_cues.py
// (p13). It holds only the unconditional direct top-level PlaySE/PlayBGM
// commands of each EventScript (no IF/Switch/Random branch). When the r15
// session trace reports `script <name>`, the cues below are emitted at that
// script's dispatch tick; intra-script Wait timing is not modelled by the host
// scenario and is documented in docs/parity_playthrough.md.
// ---------------------------------------------------------------------------
struct AvCue {
    std::string action;
    std::string cue;
    std::string channel;
    bool has_volume = false;
    long long volume = 1;
    bool has_loop = false;
    bool loop = false;
};

using AvCueTable = std::map<std::string, std::vector<AvCue>>;

bool load_av_cue_table(const std::string& repo_root, AvCueTable* table,
                       std::string* table_sha, std::string* error) {
    const std::string rel = "analysis/parity/p20_av_cue_table.json";
    const std::string path = join_path(repo_root, rel);
    ui::JsonValue doc;
    std::string perr;
    if (!ui::load_json_file(path, &doc, &perr)) {
        *error = "cannot load " + rel + ": " + perr;
        return false;
    }
    if (doc.get_string("schema", "") != "dgps4.p20-av-cue-table/1") {
        *error = rel + " has unexpected schema";
        return false;
    }
    const ui::JsonValue* scripts = doc.find("scripts");
    if (scripts == nullptr || !scripts->is_object()) {
        *error = rel + " has no scripts object";
        return false;
    }
    for (const auto& kv : scripts->object_items) {
        if (!kv.second.is_array()) {
            *error = rel + " script " + kv.first + " is not an array";
            return false;
        }
        std::vector<AvCue> cues;
        for (const ui::JsonValue& item : kv.second.array_items) {
            if (!item.is_object()) {
                *error = rel + " script " + kv.first + " has a non-object cue";
                return false;
            }
            AvCue cue;
            cue.action = item.get_string("action", "");
            cue.cue = item.get_string("cue", "");
            cue.channel = item.get_string("channel", "");
            if (cue.cue.empty() || cue.channel.empty() ||
                (cue.action != "play" && cue.action != "one_shot")) {
                *error = rel + " script " + kv.first + " has an invalid cue entry";
                return false;
            }
            const ui::JsonValue* volume = item.find("volume");
            if (volume != nullptr) {
                if (!volume->is_number()) {
                    *error = rel + " script " + kv.first + " has a non-numeric volume";
                    return false;
                }
                const double value = volume->number_value;
                const double rounded = static_cast<double>(std::llround(value));
                if (value < 0.0 || value > 2.0 || std::abs(value - rounded) > 1e-9) {
                    *error = rel + " script " + kv.first +
                             " volume is outside the integer [0,2] trace encoding";
                    return false;
                }
                cue.has_volume = true;
                cue.volume = static_cast<long long>(rounded);
            }
            const ui::JsonValue* loop = item.find("loop");
            if (loop != nullptr) {
                if (!loop->is_bool()) {
                    *error = rel + " script " + kv.first + " has a non-boolean loop";
                    return false;
                }
                cue.has_loop = true;
                cue.loop = loop->bool_value;
            }
            cues.push_back(std::move(cue));
        }
        (*table)[kv.first] = std::move(cues);
    }
    std::string sha;
    long long size = 0;
    if (!read_file_sha_size(path, &sha, &size, error)) {
        return false;
    }
    *table_sha = sha;
    return true;
}

std::string script_name_from_detail(const std::string& detail) {
    const std::size_t space = detail.find(' ');
    return space == std::string::npos ? detail : detail.substr(0, space);
}

}  // namespace

PlaythroughResult run_playthrough(const PlaythroughOptions& options) {
    PlaythroughResult result;
    auto fail = [&result](const std::string& message) {
        result.ok = false;
        result.error = message;
        return result;
    };

    std::vector<std::string> body;
    long long last_tick = 0;
    auto add = [&body, &last_tick](const char* type, long long tick, Obj fields) {
        Obj record;
        record["type"] = JVal::str(type);
        record["tick"] = JVal::integer(tick);
        for (auto& kv : fields) {
            record[kv.first] = std::move(kv.second);
        }
        body.push_back(JVal::object(std::move(record)).dump());
        if (tick > last_tick) {
            last_tick = tick;
        }
    };

    // -----------------------------------------------------------------------
    // Stage 0: boot / title / pause / settings via the p75 boot harness
    // (`replay_boot_flow` prefix up to the final title_entered record).
    // -----------------------------------------------------------------------
    bh::BootHarnessOptions bopt;
    bopt.repo_root = options.repo_root;
    bopt.output_dir = join_path(options.output_dir, "boot_harness");
    bopt.fresh = false;
    bopt.write_outputs = false;
    bopt.emit_snapshots = false;
    bopt.scenario = "replay_boot_flow";
    const bh::BootHarnessResult harness = bh::run_boot_harness(bopt);
    if (!harness.ok) {
        return fail("boot harness replay_boot_flow failed: result=" + harness.result +
                    " error=" + (harness.error.empty() ? harness.result : harness.error));
    }
    std::vector<std::string> harness_prefix;
    long long harness_last_tick = 0;
    std::string prefix_error;
    if (!extract_harness_prefix(harness.trace_text, &harness_prefix, &harness_last_tick,
                                &prefix_error)) {
        return fail("harness prefix: " + prefix_error);
    }
    for (const std::string& line : harness_prefix) {
        body.push_back(line);
    }
    last_tick = harness_last_tick;
    result.harness_records = static_cast<int>(harness_prefix.size());
    result.harness_ticks = static_cast<int>(harness_last_tick + 1);
    result.notes.push_back(
        "boot/title/pause/settings prefix = dg_boot_harness replay_boot_flow records 0.." +
        std::to_string(harness_last_tick) +
        "; the scripted Quit Game tail after the final title_entered event is omitted so the "
        "playthrough continues Title -> menu (no title_action exit record)");

    // -----------------------------------------------------------------------
    // Shared real-UI environment: extracted layouts + committed flow bindings.
    // -----------------------------------------------------------------------
    ui::WidgetCatalog catalog;
    std::string ui_error;
    if (!catalog.load_repo(options.repo_root, &ui_error)) {
        return fail("WidgetCatalog::load_repo: " + ui_error);
    }
    ui::flow::UiFlowRuntime flow;
    flow.set_catalog(&catalog);
    flow.set_language("en");
    if (!flow.load_bindings_file(
            join_path(options.repo_root, "analysis/ui/runtime/p18_flow_bindings.json"),
            &ui_error)) {
        return fail("UiFlowRuntime::load_bindings_file: " + ui_error);
    }
    scoring_ui::ScoringUiBinder binder(catalog, "en");
    const scoring::ScoringHooks default_scoring_hooks;

    auto string_field = [](const std::string& value) { return JVal::str(value); };
    auto int_field = [](long long value) { return JVal::integer(value); };
    auto bool_field = [](bool value) { return JVal::boolean(value); };
    auto read_text = [](ui::ScreenRuntime* rt, const std::string& path,
                        std::string* out) -> bool {
        if (rt == nullptr) {
            return false;
        }
        const int idx = rt->find_node(path);
        if (idx < 0) {
            return false;
        }
        const std::string& text = rt->node_text(idx);
        if (text.empty()) {
            return false;
        }
        *out = text;
        return true;
    };

    // -----------------------------------------------------------------------
    // Stage 1: menu -> real WB_DifficultySelect + r17 bind_difficulty_select.
    // -----------------------------------------------------------------------
    if (!flow.apply_scenario("difficulty_select", &ui_error)) {
        return fail("apply_scenario(difficulty_select): " + ui_error);
    }
    ui::ScreenRuntime* diff_rt = flow.top();
    if (diff_rt == nullptr || !diff_rt->ready() || flow.stack_size() != 1) {
        return fail("difficulty_select did not mount a ready root screen");
    }
    const std::string diff_asset = flow.layer_asset(0);
    const scoring_ui::DifficultyUiResult diff =
        scoring_ui::bind_difficulty_select(*diff_rt, binder, 0, default_scoring_hooks);
    if (!diff.ok || diff.bind.missing != 0 || diff.bind.bound <= 0) {
        return fail("bind_difficulty_select failed: ok=" + std::to_string(diff.ok) +
                    " missing=" + std::to_string(diff.bind.missing) +
                    " paths=" + short_join(diff.bind.missing_paths));
    }
    result.notes.push_back("menu = extracted WB_DifficultySelect driven by UiFlowRuntime "
                           "scenario difficulty_select + scoring_ui::bind_difficulty_select");

    {
        Obj state;
        state["screen"] = string_field("menu");
        state["phase"] = string_field("replace");
        state["from"] = string_field("title");
        state["raw"] = string_field("difficulty_select");
        state["stack_depth"] = int_field(1);
        add("state", kBaseMenu, std::move(state));
    }
    {
        Obj ui;
        ui["screen"] = string_field("menu");
        ui["widget"] = string_field(diff_asset);
        ui["visible"] = bool_field(true);
        ui["tag"] = string_field("mounted");
        add("ui", kBaseMenu, std::move(ui));
    }
    {
        const int fi = diff_rt->focused();
        if (fi >= 0 && static_cast<std::size_t>(fi) < diff_rt->model().nodes.size()) {
            Obj ui;
            ui["screen"] = string_field("menu");
            ui["widget"] = string_field(diff_rt->model().nodes[static_cast<std::size_t>(fi)].path);
            ui["focus"] = bool_field(true);
            ui["tag"] = string_field("focus");
            add("ui", kBaseMenu + 1, std::move(ui));
        }
    }
    int offset = 0;
    {
        const std::string body_prefix = "Root/PanelOverlay/Content/Body/LeftPanel/";
        const struct {
            const char* path;
            const char* tag;
        } paths[] = {
            {"Row_AlcoholMax/Row_AlcoholMax_Size/Row_AlcoholMax_Box/Label_AlcoholMax",
             "label_alcohol_max"},
            {"Row_LP/Row_LP_Size/Row_LP_Box/Label_LP", "label_lp"},
            {"Row_InitialHandCount/Row_InitialHandCount_Size/Row_InitialHandCount_Box/"
             "Label_InitialHandCount",
             "label_initial_hand"},
            {"Row_HandLimit/Row_HandLimit_Size/Row_HandLimit_Box/Label_HandLimit",
             "label_hand_limit"},
            {"Row_AlcoholMax/Row_AlcoholMax_Size/Row_AlcoholMax_Box/Text_AlcoholMax",
             "value_alcohol_max"},
            {"Row_LP/Row_LP_Size/Row_LP_Box/Text_LP", "value_lp"},
            {"Row_InitialHandCount/Row_InitialHandCount_Size/Row_InitialHandCount_Box/"
             "Text_InitialHandCount",
             "value_initial_hand"},
            {"Row_HandLimit/Row_HandLimit_Size/Row_HandLimit_Box/Text_HandLimit",
             "value_hand_limit"},
        };
        for (const auto& item : paths) {
            std::string text;
            const std::string full_path = body_prefix + item.path;
            if (read_text(diff_rt, full_path, &text)) {
                // dg-parity-trace-v1 widget names are limited to 128 chars;
                // fall back to the leaf widget name for long layout paths.
                std::string widget = full_path;
                if (widget.size() > 128) {
                    const std::size_t slash = widget.rfind('/');
                    widget = slash == std::string::npos ? widget.substr(0, 128)
                                                        : widget.substr(slash + 1);
                }
                Obj ui;
                ui["screen"] = string_field("menu");
                ui["widget"] = string_field(widget);
                ui["text"] = string_field(text);
                ui["tag"] = string_field(item.tag);
                add("ui", kBaseMenu + 1 + (offset++), std::move(ui));
            }
        }
    }
    {
        Obj ev;
        ev["name"] = string_field("difficulty_selected");
        ev["detail"] = string_field("Normal card selected; WB_DifficultySelect bound from "
                                    "recovered difficulty preview");
        Obj data;
        data["difficulty"] = string_field("normal");
        data["level"] = int_field(diff.preview.level);
        data["max_level"] = int_field(diff.preview.max_level);
        data["alcohol_max"] = int_field(diff.preview.alcohol_max);
        data["lp"] = int_field(diff.preview.lp);
        data["initial_hand"] = int_field(diff.preview.initial_hand_count);
        data["hand_limit"] = int_field(diff.preview.hand_limit);
        data["bound"] = int_field(diff.bind.bound);
        ev["data"] = JVal::object(std::move(data));
        add("event", kBaseMenu + 1 + offset, std::move(ev));
    }
    result.counters["menu_bound"] = diff.bind.bound;

    // -----------------------------------------------------------------------
    // Stage 2: bar_round -> r15 MainGameSession full-round scenario
    // (MapEntry From=NewGame -> 6 turns -> GameOver Retry) + real bar HUD.
    // -----------------------------------------------------------------------
    AvCueTable av_cues;
    std::string av_cue_table_sha;
    {
        std::string table_error;
        if (!load_av_cue_table(options.repo_root, &av_cues, &av_cue_table_sha,
                               &table_error)) {
            return fail("recovered AV cue table: " + table_error);
        }
    }
    // fix12 F8: execute the recovered decoded EventScripts (commands and
    // CBS_ScriptArgs included) through StoryScriptRunner over the recovered
    // analysis/gameplay/story_bundle.json instead of the record-only memory
    // runner.
    session::ScenarioResult round;
    std::shared_ptr<session::StoryScriptRunner> story_runner;
    {
        const std::string story_path =
            (fs::path(options.repo_root) / "analysis/gameplay/story_bundle.json").string();
        dg::save::Result<dg::story::ScriptLibrary> loaded =
            dg::story::ScriptLibrary::load_from_file(story_path);
        if (!loaded.ok()) {
            return fail("story bundle load failed: " + loaded.error().message);
        }
        story_runner = std::make_shared<session::StoryScriptRunner>(
            std::make_shared<const dg::story::ScriptLibrary>(loaded.take()));
        round = session::run_full_round_scenario(options.session_seed, story_runner);
    }
    if (round.trace.empty()) {
        return fail("run_full_round_scenario returned an empty trace");
    }
    // fix12 R2-3: replay the decoded OutputEvents recorded by every
    // StoryScriptRunner execution through EventRouter so the concrete runtime
    // services (RuntimeDialogue/Audio/Presentation/Gameplay/SaveService) apply
    // them over a RuntimeState; only summary counters are exported so the
    // playthrough trace body stays unchanged.
    dg::event_runtime::RuntimeState play_state =
        dg::event_runtime::make_runtime_state(&search::default_catalog());
    dg::event_runtime::EventRouter play_router;
    play_router.bind_runtime_services(play_state, &search::default_catalog());
    const session::StoryEventRouteSummary play_route =
        session::route_script_events(story_runner->executions(), play_router);
    {
        Obj state;
        state["screen"] = string_field("bar_round");
        state["phase"] = string_field("replace");
        state["from"] = string_field("menu");
        state["raw"] = string_field("MapEntry");
        state["stack_depth"] = int_field(1);
        add("state", kBaseBar, std::move(state));
    }
    // Mount the real WB_MainGame / WB_MainGame_Board HUD layers.
    if (!flow.apply_scenario("bar_hud", &ui_error)) {
        return fail("apply_scenario(bar_hud): " + ui_error);
    }
    if (flow.stack_size() < 2) {
        return fail("bar_hud scenario did not stack the main HUD + board");
    }
    for (int i = 0; i < flow.stack_size(); ++i) {
        const std::string asset = flow.layer_asset(i);
        if (asset.empty()) {
            return fail("bar_hud layer " + std::to_string(i) + " has no asset name");
        }
        Obj ui;
        ui["screen"] = string_field("bar_round");
        ui["widget"] = string_field(asset);
        ui["visible"] = bool_field(true);
        ui["tag"] = string_field("mounted");
        add("ui", kBaseBar, std::move(ui));
    }
    int session_score_records = 0;
    int script_dispatches = 0;
    int audio_cue_records = 0;
    int audio_cue_bgm = 0;
    int audio_cue_one_shot = 0;
    std::set<std::string> audio_cue_scripts;
    for (const session::SessionTraceEntry& entry : round.trace) {
        const long long tick = kBaseBar + static_cast<long long>(entry.tick);
        if (entry.action == "enter") {
            Obj state;
            state["screen"] = string_field("bar_round");
            state["phase"] = string_field("enter");
            state["raw"] = string_field(entry.state);
            add("state", tick, std::move(state));
        } else if (entry.action == "map_enter") {
            Obj ev;
            ev["name"] = string_field("map_enter");
            if (!entry.detail.empty()) {
                ev["detail"] = string_field(entry.detail);
            }
            Obj data;
            data["state"] = string_field(entry.state);
            data["seq"] = int_field(static_cast<long long>(entry.sequence));
            ev["data"] = JVal::object(std::move(data));
            add("event", tick, std::move(ev));
        } else {
            Obj ev;
            ev["name"] = string_field(entry.action);
            if (!entry.detail.empty()) {
                ev["detail"] = string_field(entry.detail);
            }
            Obj data;
            data["state"] = string_field(entry.state);
            data["seq"] = int_field(static_cast<long long>(entry.sequence));
            ev["data"] = JVal::object(std::move(data));
            add("event", tick, std::move(ev));
        }
        // Recovered AV cue projection: every script dispatch that names an
        // EventScript with unconditional direct PlaySE/PlayBGM commands emits
        // those cues at the dispatch tick (table from p13, never guessed).
        if (entry.action == "script") {
            ++script_dispatches;
            const std::string script = script_name_from_detail(entry.detail);
            const auto cue_it = av_cues.find(script);
            if (cue_it != av_cues.end()) {
                audio_cue_scripts.insert(script);
                for (const AvCue& cue : cue_it->second) {
                    Obj audio;
                    audio["action"] = string_field(cue.action);
                    audio["cue"] = string_field(cue.cue);
                    audio["channel"] = string_field(cue.channel);
                    if (cue.has_volume) {
                        audio["volume"] = int_field(cue.volume);
                    }
                    if (cue.has_loop) {
                        audio["loop"] = bool_field(cue.loop);
                    }
                    add("audio", tick, std::move(audio));
                    ++audio_cue_records;
                    if (cue.action == "play") {
                        ++audio_cue_bgm;
                    } else {
                        ++audio_cue_one_shot;
                    }
                }
            }
        }
        // Derive score records from the recovered service results recorded in
        // the session trace (no invented numbers).
        if (entry.action == "add_coin") {
            long long amount = 0;
            int old_coin = 0;
            int new_coin = 0;
            if (std::sscanf(entry.detail.c_str(), "amount=%lld coin=%d->%d", &amount,
                            &old_coin, &new_coin) == 3) {
                Obj score;
                score["target"] = string_field("coins");
                score["value"] = int_field(new_coin);
                score["delta"] = int_field(new_coin - old_coin);
                score["reason"] = string_field("bust_bartender_victory_coin");
                add("score", tick, std::move(score));
                ++session_score_records;
            }
        } else if (entry.action == "add_battle_xp") {
            long long xp = 0;
            int total = 0;
            int level = 0;
            if (std::sscanf(entry.detail.c_str(), "xp=%lld total_xp=%d level=%d", &xp, &total,
                            &level) == 3 &&
                xp != 0) {
                Obj score;
                score["target"] = string_field("xp.total");
                score["value"] = int_field(total);
                score["delta"] = int_field(xp);
                score["reason"] = string_field("battle_xp");
                add("score", tick, std::move(score));
                ++session_score_records;
            }
        }
    }
    // a13 fix12: derive later stage tick bases from the actual bar_round end
    // tick (r15 session ticks grew 32 -> 153 with the recovered BustPlayer
    // Start CoinFlip -> OnPressed -> WaitDelay(2.0) chain; fixed 2610/2630/
    // 2650/2670 bases would make the trace non-monotonic).
    const long long bar_end_tick = kBaseBar + static_cast<long long>(round.ticks);
    const long long kBaseSearch = bar_end_tick + kBarToSearchGap;
    const long long kBaseResult = kBaseSearch + kSearchToResultGap;
    const long long kBaseSave = kBaseResult + kResultToSaveGap;
    const long long kBaseLoad = kBaseSave + kSaveToLoadGap;
    result.session_entries = static_cast<int>(round.trace.size());
    result.session_ticks = static_cast<int>(round.ticks);
    result.counters["session_entries"] = static_cast<long long>(round.trace.size());
    result.counters["session_ticks"] = static_cast<long long>(round.ticks);
    result.counters["session_states"] = static_cast<long long>(round.visited_states.size());
    result.counters["session_score_records"] = session_score_records;
    result.counters["script_dispatches"] = script_dispatches;
    {
        long long executed_commands = 0;
        long long script_faults = 0;
        for (const session::ScriptExecution& execution : story_runner->executions()) {
            executed_commands += static_cast<long long>(execution.executed_commands);
            if (!execution.found || !execution.finished || execution.faulted) {
                ++script_faults;
            }
        }
        result.counters["script_executions"] =
            static_cast<long long>(story_runner->executions().size());
        result.counters["script_commands_executed"] = executed_commands;
        result.counters["script_faults"] = script_faults;
    }
    result.counters["script_events_dispatched"] =
        static_cast<long long>(play_route.events_dispatched);
    result.counters["script_events_routed"] =
        static_cast<long long>(play_route.routed_events);
    result.counters["script_events_unrouted"] =
        static_cast<long long>(play_route.unrouted_events);
    result.counters["script_events_lifecycle"] =
        static_cast<long long>(play_route.lifecycle_events);
    result.counters["script_events_control"] =
        static_cast<long long>(play_route.control_events);
    // Deduplicated newly saved endings (see RuntimeSaveService::
    // new_endings_recorded); script_events_* and edge event counts above stay
    // raw routed event counts.
    result.counters["script_endings_recorded"] =
        static_cast<long long>(play_router.runtime_save() != nullptr
                                   ? play_router.runtime_save()
                                         ->new_endings_recorded()
                                   : play_route.count_kind("achieve_ending"));
    result.counters["script_ending_shows"] =
        static_cast<long long>(play_route.count_kind("show_ending"));
    result.counters["script_ending_hides"] =
        static_cast<long long>(play_route.count_kind("hide_ending"));
    result.counters["script_bgm_plays"] =
        static_cast<long long>(play_route.count_kind("play_bgm"));
    result.counters["script_bgm_stops"] =
        static_cast<long long>(play_route.count_kind("stop_bgm"));
    result.counters["script_se_plays"] =
        static_cast<long long>(play_route.count_kind("play_se"));
    result.counters["script_dialogue_events"] =
        static_cast<long long>(play_route.count_category("dialogue"));
    result.counters["script_wait_events"] =
        static_cast<long long>(play_route.count_category("wait"));
    result.counters["audio_cue_records"] = audio_cue_records;
    result.counters["audio_cue_bgm"] = audio_cue_bgm;
    result.counters["audio_cue_one_shot"] = audio_cue_one_shot;
    result.counters["audio_cue_scripts"] =
        static_cast<long long>(audio_cue_scripts.size());
    result.notes.push_back(
        "bar_round = r15 run_full_round_scenario(seed=" + std::to_string(options.session_seed) +
        ") entries=" + std::to_string(round.trace.size()) + " ticks=" +
        std::to_string(round.ticks) + " fnv_hash=" + round.trace_hash +
        "; WB_MainGame/WB_MainGame_Board mounted from extracted layouts; " +
        std::to_string(audio_cue_records) + " audio cue records from " +
        std::to_string(audio_cue_scripts.size()) +
        " executed scripts via recovered p13 table; session scripts executed via "
        "StoryScriptRunner over decoded story_bundle.json (" +
        std::to_string(story_runner->executions().size()) + " executions, " +
        std::to_string(result.counters["script_commands_executed"]) + " commands, " +
        std::to_string(result.counters["script_faults"]) + " faults)");

    // -----------------------------------------------------------------------
    // Stage 3: search -> r18 SearchRuntime (lose start, interaction, fixed
    // soul collection, rabbit reward, counter reduction) + WB_SearchMode.
    // -----------------------------------------------------------------------
    sr::SearchRuntime search_rt(search::default_catalog());
    const search::StartSearchOutcome search_start = search_rt.start_search_from_lose();
    if (!search_start.ok) {
        return fail("SearchRuntime::start_search_from_lose failed");
    }
    const search::InteractionOutcome interaction =
        search_rt.execute_interaction("ToiletMirror");
    if (!interaction.ok) {
        return fail("SearchRuntime::execute_interaction(ToiletMirror) failed: " +
                    interaction.error);
    }
    const search::AcquireSoulResult soul =
        search_rt.collect_soul_at_spot("WallMirror", "SOULS_SPECIAL_SILVER01");
    if (!soul.ok) {
        return fail("SearchRuntime::collect_soul_at_spot(WallMirror, SOULS_SPECIAL_SILVER01) "
                    "failed");
    }
    const search::RabbitResult rabbit = search_rt.resolve_rabbit("RabbitBarTable");
    if (!rabbit.ok) {
        return fail("SearchRuntime::resolve_rabbit(RabbitBarTable) failed: " + rabbit.error);
    }
    const search::NativeCounterOutcome reduced = search_rt.reduce_search_count();
    if (!reduced.changed) {
        return fail("SearchRuntime::reduce_search_count did not change the counter");
    }
    {
        Obj state;
        state["screen"] = string_field("search");
        state["phase"] = string_field("replace");
        state["from"] = string_field("bar_round");
        state["raw"] = string_field("search_mode");
        state["stack_depth"] = int_field(2);
        add("state", kBaseSearch, std::move(state));
    }
    const std::vector<search::SearchEvent>& search_events = search_rt.event_log();
    for (const search::SearchEvent& ev : search_events) {
        Obj record;
        record["name"] = string_field(search::event_type_name(ev.type));
        const std::string detail = search::describe_event(ev);
        if (!detail.empty()) {
            record["detail"] = string_field(detail);
        }
        Obj data;
        data["a"] = int_field(ev.a);
        data["b"] = int_field(ev.b);
        data["c"] = int_field(ev.c);
        if (!ev.rule_id.empty()) {
            data["rule"] = string_field(std::string(ev.rule_id));
        }
        record["data"] = JVal::object(std::move(data));
        add("event", kBaseSearch + 1, std::move(record));
    }
    if (rabbit.coin_awarded != 0) {
        Obj score;
        score["target"] = string_field("coins");
        score["value"] = int_field(rabbit.coins_after);
        score["delta"] = int_field(rabbit.coin_awarded);
        score["reason"] = string_field("rabbit_reward");
        add("score", kBaseSearch + 1, std::move(score));
    }
    {
        Obj ev;
        ev["name"] = string_field("search_log_summary");
        ev["detail"] = string_field("r18 SearchRuntime event log digest (FNV-1a 64-bit)");
        Obj data;
        data["events"] = int_field(static_cast<long long>(search_events.size()));
        data["hash"] = string_field(to_hex64(search_rt.event_log_hash()));
        data["coins"] = int_field(search_rt.state().coins);
        data["remaining_search_count"] = int_field(search_rt.state().search_available_count);
        data["rabbit_coin_awarded"] = int_field(rabbit.coin_awarded);
        data["soul_acquisitions"] = int_field(search_rt.progress().soul_acquisitions_total);
        ev["data"] = JVal::object(std::move(data));
        add("event", kBaseSearch + 2, std::move(ev));
    }
    if (!flow.apply_scenario("search_mode", &ui_error)) {
        return fail("apply_scenario(search_mode): " + ui_error);
    }
    if (flow.stack_size() < 2) {
        return fail("search_mode scenario did not stack the main HUD + search HUD");
    }
    for (int i = 0; i < flow.stack_size(); ++i) {
        const std::string asset = flow.layer_asset(i);
        if (asset.empty()) {
            return fail("search_mode layer " + std::to_string(i) + " has no asset name");
        }
        Obj ui;
        ui["screen"] = string_field("search");
        ui["widget"] = string_field(asset);
        ui["visible"] = bool_field(true);
        ui["tag"] = string_field("mounted");
        add("ui", kBaseSearch + 2, std::move(ui));
    }
    const dg::save::ProfileSave search_profile = search_rt.export_profile();
    result.search_events = static_cast<int>(search_events.size());
    result.counters["search_events"] = static_cast<long long>(search_events.size());
    result.counters["search_coins"] = search_rt.state().coins;
    result.counters["search_rabbit_coin"] = rabbit.coin_awarded;
    result.notes.push_back(
        "search = r18 SearchRuntime(default_catalog): start_search_from_lose, "
        "execute_interaction(ToiletMirror), collect_soul_at_spot(WallMirror, "
        "SOULS_SPECIAL_SILVER01), resolve_rabbit(RabbitBarTable) +" +
        std::to_string(rabbit.coin_awarded) + " coins, reduce_search_count; events=" +
        std::to_string(search_events.size()) + " hash=" +
        to_hex64(search_rt.event_log_hash()));

    // -----------------------------------------------------------------------
    // Stage 4: result -> WB_GameOver + WB_Choise (p18 game_over scenario +
    // pushed choice modal) bound by r17 bind_game_over / g02 growth transition.
    // -----------------------------------------------------------------------
    if (!flow.apply_scenario("game_over", &ui_error)) {
        return fail("apply_scenario(game_over): " + ui_error);
    }
    if (flow.stack_size() < 2 || flow.layer(1) == nullptr || !flow.layer(1)->ready()) {
        return fail("game_over scenario did not mount WB_GameOver over main_hud");
    }
    if (!flow.push("choice", &ui_error)) {
        return fail("UiFlowRuntime::push(choice): " + ui_error);
    }
    ui::ScreenRuntime* game_over_rt = flow.layer(1);
    ui::ScreenRuntime* choice_rt = flow.top();
    if (choice_rt == nullptr || !choice_rt->ready() || flow.stack_size() < 3) {
        return fail("choice modal did not mount over WB_GameOver");
    }
    scoring::GrowthTransitionInput growth_input;
    growth_input.difficulty = scoring::Difficulty::Normal;
    growth_input.total_xp_before = 0;
    growth_input.player_level_before = 1;
    growth_input.run_alcohol_consumed = 0;
    const scoring_ui::GrowthUiResult growth = scoring_ui::bind_game_over(
        *game_over_rt, choice_rt, catalog, binder, growth_input, default_scoring_hooks);
    if (!growth.transition.ok || !growth.ok || growth.bind.missing != 0) {
        return fail("bind_game_over failed: transition.ok=" +
                    std::to_string(growth.transition.ok) + " ok=" +
                    std::to_string(growth.ok) + " missing=" +
                    std::to_string(growth.bind.missing) + " paths=" +
                    short_join(growth.bind.missing_paths));
    }
    {
        Obj state;
        state["screen"] = string_field("result");
        state["phase"] = string_field("replace");
        state["from"] = string_field("search");
        state["raw"] = string_field("game_over");
        state["stack_depth"] = int_field(flow.stack_size());
        add("state", kBaseResult, std::move(state));
    }
    {
        Obj ev;
        ev["name"] = string_field("growth_transition");
        ev["detail"] = string_field(
            "g02 simulate_growth_transition bound onto WB_GameOver and WB_Choise");
        Obj data;
        data["xp_granted"] = int_field(growth.transition.battle_xp.xp_granted);
        data["total_xp_before"] = int_field(growth.transition.battle_xp.total_xp_before);
        data["total_xp_after"] = int_field(growth.transition.battle_xp.total_xp_after);
        data["level_before"] = int_field(growth.transition.battle_xp.level_before);
        data["level_after"] = int_field(growth.transition.battle_xp.level_after);
        data["ticks_executed"] = int_field(growth.transition.ticks_executed);
        data["finished"] = bool_field(growth.transition.finished);
        data["status_rows"] = int_field(growth.status_rows);
        data["bound"] = int_field(growth.bind.bound);
        ev["data"] = JVal::object(std::move(data));
        add("event", kBaseResult, std::move(ev));
    }
    {
        Obj ev;
        ev["name"] = string_field("choice_dialog");
        ev["detail"] = string_field("WB_GameOver choice dialog bound onto WB_Choise");
        Obj data;
        data["left_key"] = string_field(growth.transition.choice.left_text_key);
        data["right_key"] = string_field(growth.transition.choice.right_text_key);
        data["use_money"] = bool_field(growth.transition.choice.use_money);
        data["retry_text_resolved"] =
            bool_field(growth.transition.choice.retry_text_resolved);
        data["hide_retry_button"] = bool_field(growth.transition.choice.hide_retry_button);
        ev["data"] = JVal::object(std::move(data));
        add("event", kBaseResult, std::move(ev));
    }
    {
        Obj score;
        score["target"] = string_field("xp.total");
        score["value"] = int_field(growth.transition.battle_xp.total_xp_after);
        score["delta"] = int_field(growth.transition.battle_xp.xp_granted);
        score["reason"] = string_field("growth_transition");
        add("score", kBaseResult + 1, std::move(score));
    }
    {
        Obj score;
        score["target"] = string_field("player.level");
        score["value"] = int_field(growth.transition.battle_xp.level_after);
        score["delta"] = int_field(growth.transition.battle_xp.level_after -
                                   growth.transition.battle_xp.level_before);
        score["reason"] = string_field("growth_transition");
        add("score", kBaseResult + 1, std::move(score));
    }
    for (int i = 0; i < flow.stack_size(); ++i) {
        const std::string asset = flow.layer_asset(i);
        Obj ui;
        ui["screen"] = string_field("result");
        ui["widget"] = string_field(asset);
        ui["visible"] = bool_field(true);
        ui["tag"] = string_field("mounted");
        add("ui", kBaseResult + 1, std::move(ui));
    }
    {
        const char* gauge_paths[] = {
            "CanvasPanel_19/VerticalBox_67/WB_GameOver_Gauge/HorizontalBox_50/Text_CurrentLevel",
            "CanvasPanel_19/VerticalBox_67/WB_GameOver_Gauge/HorizontalBox_50/Text_MaxLevel",
        };
        for (const char* path : gauge_paths) {
            std::string text;
            if (read_text(game_over_rt, path, &text)) {
                Obj ui;
                ui["screen"] = string_field("result");
                ui["widget"] = string_field(path);
                ui["text"] = string_field(text);
                ui["tag"] = string_field("bound_gauge");
                add("ui", kBaseResult + 2, std::move(ui));
            }
        }
    }
    {
        const char* choice_paths[] = {
            "CanvasPanel_12/Root_Hand_Left/Root_Hand_Left_text/WidgetSwitcher_Text_Left/"
            "TextBox_Left",
            "CanvasPanel_12/Root_Hand_Right/Root_Hand_text_Right/WidgetSwitcher_Text_Right/"
            "TextBox_Right",
        };
        for (const char* path : choice_paths) {
            std::string text;
            if (read_text(choice_rt, path, &text)) {
                Obj ui;
                ui["screen"] = string_field("result");
                ui["widget"] = string_field(path);
                ui["text"] = string_field(text);
                ui["tag"] = string_field("bound_choice");
                add("ui", kBaseResult + 2, std::move(ui));
            }
        }
    }
    result.counters["result_bound"] = growth.bind.bound;
    result.counters["result_status_rows"] = growth.status_rows;
    result.notes.push_back(
        "result = WB_GameOver + WB_Choise mounted over real WB_MainGame layout; "
        "growth transition input matches the r15 GameOver trace (xp 0, level 1, run alcohol 0); "
        "status rows=" + std::to_string(growth.status_rows) + " bound=" +
        std::to_string(growth.bind.bound));

    // -----------------------------------------------------------------------
    // Stage 5/6: save / load -> recovered UE 5.8 save format (p73 dg_save)
    //   profile  -> GameData.sav          (/Script/Bacchus.BCS_SaveGame GVAS)
    //   system   -> SystemData.sav        (/Script/Bacchus.BCS_SystemSaveGame GVAS)
    //   settings -> GameUserSettings.ini  ([/Script/Bacchus.BCS_GameUserSettings])
    // The bytes are written by the recovered GVAS/INI serializers, re-read
    // from disk, parsed by the recovered loaders and compared value-by-value.
    // -----------------------------------------------------------------------
    const std::string save_root =
        options.save_dir.empty() ? join_path(options.output_dir, "save_state")
                                 : options.save_dir;
    if (options.reset_save_dir) {
        std::error_code ec;
        fs::remove_all(fs::path(save_root), ec);
        if (ec) {
            return fail("cannot reset save dir (remove_all failed)");
        }
    }
    {
        Obj state;
        state["screen"] = string_field("save");
        state["phase"] = string_field("replace");
        state["from"] = string_field("result");
        state["raw"] = string_field("save_profile");
        state["stack_depth"] = int_field(1);
        add("state", kBaseSave, std::move(state));
    }
    const dg::save::BcsPaths bcs_paths = dg::save::bcs_paths_for_host(
        "", save_root, join_path(save_root, dg::save::kBcsSettingsFileName));
    const std::string profile_path = bcs_paths.game_data_path();
    const std::string system_path = bcs_paths.system_data_path();
    const std::string settings_path = bcs_paths.game_user_settings_ini;
    if (profile_path.empty() || system_path.empty() || settings_path.empty()) {
        return fail("recovered BcsPaths produced an empty save/settings path");
    }

    // Map the r18 exported ProfileSave into the recovered BCS_SaveGame fields.
    const dg::save::ProfileSave& profile_state = search_profile;
    if (!profile_state.search.lock_drink.empty() ||
        profile_state.search.reset_glass_location) {
        return fail("search profile carries clean-room-only SearchState fields "
                    "(LockDrink/bResetGlassLocation) with no native BCS_SearchSaveState "
                    "property");
    }
    dg::save::BcsSaveGameFile profile_file;
    dg::save::BcsSaveGame& game = profile_file.game;
    game.save_data_version = dg::save::kCurrentBcsSaveDataVersion;
    game.clear_round_index = profile_state.clear_round_index;
    game.game_level = profile_state.game_level > 0 ? profile_state.game_level : 1;
    game.player_level = profile_state.player_level > 0 ? profile_state.player_level : 1;
    game.level_win_count = profile_state.level_win_count;
    game.coins = profile_state.coins;
    game.total_xp = profile_state.total_xp;
    game.one_night_count = profile_state.one_night_count;
    game.run_alcohol_consumed =
        static_cast<std::int32_t>(std::llround(profile_state.run_alcohol_consumed));
    game.difficulty = dg::save::BcsDifficulty::Normal;  // menu selection: Normal
    game.last_saved_time = 0;  // deterministic FDateTime ticks (no wall clock in trace)
    game.has_seen_fam_rule_suggest = profile_state.has_seen_fam_rule_suggest;
    game.has_seen_drink_deck_help = profile_state.has_seen_drink_deck_help;
    game.has_seen_first_play_help = profile_state.has_seen_first_play_help;
    game.has_seen_level_help = profile_state.has_seen_level_help;
    game.has_seen_fam_trick_help = profile_state.has_seen_fam_trick_help;
    game.has_acquired_rabbit_memo = profile_state.has_acquired_rabbit_memo;
    game.has_pressed_challenge_button = profile_state.has_pressed_challenge_button;
    game.has_won_against_fam = profile_state.has_won_against_fam;
    game.bar_drink_bonus_pending = profile_state.bar_drink_bonus_pending;
    game.fam_room_morning_talk_pending = profile_state.fam_room_morning_talk_pending;
    game.fam_in_room = profile_state.fam_in_room;

    const auto fill_int_vec = [](const std::vector<std::string>& tokens,
                                 std::vector<std::int32_t>* out, const char* field,
                                 std::string* error) -> bool {
        out->clear();
        for (const std::string& token : tokens) {
            std::int32_t value = 0;
            if (!parse_int_token(token, &value)) {
                *error = std::string("BCS_SaveGame.") + field + " has non-integer token '" +
                         token + "'";
                return false;
            }
            out->push_back(value);
        }
        return true;
    };
    const auto fill_int_map = [](const std::map<std::string, int>& in,
                                 dg::save::BcsMap<std::int32_t, std::int32_t>* out,
                                 const char* field, std::string* error) -> bool {
        out->clear();
        for (const auto& kv : in) {
            std::int32_t key = 0;
            if (!parse_int_token(kv.first, &key)) {
                *error = std::string("BCS_SaveGame.") + field + " has non-integer key '" +
                         kv.first + "'";
                return false;
            }
            out->set(key, static_cast<std::int32_t>(kv.second));
        }
        return true;
    };
    std::string map_error;
    if (!fill_int_vec(profile_state.unlocked_drink_ids, &game.unlocked_drink_ids,
                      "UnlockedDrinkIDs", &map_error) ||
        !fill_int_vec(profile_state.current_skill_item_ids, &game.current_skill_item_ids,
                      "CurrentSkillItemIDs", &map_error) ||
        !fill_int_vec(profile_state.achieved_ending_ids, &game.achieved_ending_ids,
                      "AchievedEndingIDs", &map_error) ||
        !fill_int_vec(profile_state.ending_ids_reached_this_run,
                      &game.ending_ids_reached_this_run, "EndingIDsReachedThisRun",
                      &map_error) ||
        !fill_int_map(profile_state.skill_item_ranks, &game.skill_item_ranks,
                      "SkillItemRanks", &map_error) ||
        !fill_int_map(profile_state.seen_skill_ranks, &game.seen_skill_ranks,
                      "SeenSkillRanks", &map_error) ||
        !fill_int_map(profile_state.each_round_win_counts, &game.each_round_win_counts,
                      "EachRoundWinCounts", &map_error)) {
        return fail("BCS_SaveGame mapping: " + map_error);
    }
    game.acquired_tip_ids = profile_state.acquired_tip_ids;
    game.read_tip_ids = profile_state.read_tip_ids;
    game.seen_painting_ids = profile_state.seen_painting_ids;
    game.owned_key_item_ids = profile_state.owned_key_item_ids;
    game.ever_acquired_key_item_ids = profile_state.ever_acquired_key_item_ids;
    game.pending_next_round_soul_ids = profile_state.pending_next_round_soul_ids;
    game.recent_acquired_soul_ids = profile_state.recent_acquired_soul_ids;
    game.acquired_soul_counts.clear();
    for (const auto& kv : profile_state.acquired_soul_counts) {
        game.acquired_soul_counts.set(kv.first, static_cast<std::int32_t>(kv.second));
    }
    {
        const dg::save::SearchState& src = profile_state.search;
        dg::save::BcsSearchSaveState& dst = game.search_state;
        dst.in_progress = src.in_progress;
        dst.win = src.win;
        dst.player_alcohol = static_cast<std::int32_t>(std::llround(src.player_alcohol));
        dst.fam_alcohol = static_cast<std::int32_t>(std::llround(src.fam_alcohol));
        dst.remaining_search_count = src.remaining_search_count;
        dst.max_search_count = src.max_search_count;
        dst.rabbit_spot_name = src.rabbit_spot_name.empty() ? "None" : src.rabbit_spot_name;
        dst.rabbit_found = src.rabbit_found;
        dst.fam_room_documents_read = src.fam_room_documents_read;
        dst.bar_drink_used = src.bar_drink_used;
        for (const dg::save::SoulAssignment& s : src.soul_assignments) {
            dg::save::BcsSearchSavedSoulAssignment item;
            item.spot_name = s.spot_id;
            item.soul_id = s.soul_id;
            dst.soul_assignments.push_back(std::move(item));
        }
        // r04 models the native bFound field as bFaceDown (documented name
        // mismatch in docs/architecture/save_schema_evidence.md).  In the r18
        // state the found rabbit spot (rabbit_found=true, rabbit_spot_name) is
        // the entry with bFaceDown=false, so bFound = !bFaceDown (hypothesis).
        for (const dg::save::RabbitAssignment& r : src.rabbit_assignments) {
            dg::save::BcsSearchSavedRabbitAssignment item;
            item.spot_name = r.spot_name;
            item.memo_id = r.memo_id;
            item.found = !r.face_down;
            dst.rabbit_assignments.push_back(std::move(item));
        }
    }

    dg::save::BcsSystemSaveFile system_file;
    system_file.data.save_data_version = dg::save::kCurrentBcsSaveDataVersion;
    system_file.data.culture_name = "en-US";  // observed captured SystemData value

    dg::save::BcsGameUserSettings settings;
    dg::save::IniDocument settings_ini;
    settings_ini.newline = "\r\n";
    {
        const dg::save::Result<void> applied =
            dg::save::apply_bcs_game_user_settings_to_ini(settings_ini, settings, true);
        if (!applied.ok()) {
            return fail("apply_bcs_game_user_settings_to_ini: " +
                        applied.error().message);
        }
    }

    const dg::save::Result<std::string> profile_bytes_res =
        dg::save::save_bcs_savegame_file(profile_file);
    if (!profile_bytes_res.ok()) {
        return fail("save_bcs_savegame_file(GameData): " +
                    profile_bytes_res.error().message);
    }
    const dg::save::Result<std::string> system_bytes_res =
        dg::save::save_bcs_system_save_file(system_file);
    if (!system_bytes_res.ok()) {
        return fail("save_bcs_system_save_file(SystemData): " +
                    system_bytes_res.error().message);
    }
    const dg::save::Result<std::string> settings_bytes_res =
        dg::save::serialize_ini_document(settings_ini);
    if (!settings_bytes_res.ok()) {
        return fail("serialize_ini_document(GameUserSettings.ini): " +
                    settings_bytes_res.error().message);
    }
    std::string io_error;
    if (!write_file_bytes(profile_path, profile_bytes_res.value(), &io_error)) {
        return fail("write GameData.sav: " + io_error);
    }
    if (!write_file_bytes(system_path, system_bytes_res.value(), &io_error)) {
        return fail("write SystemData.sav: " + io_error);
    }
    if (!write_file_bytes(settings_path, settings_bytes_res.value(), &io_error)) {
        return fail("write GameUserSettings.ini: " + io_error);
    }

    std::string profile_sha;
    long long profile_size = 0;
    std::string system_sha;
    long long system_size = 0;
    std::string settings_sha;
    long long settings_size = 0;
    std::string hash_error;
    if (!read_file_sha_size(profile_path, &profile_sha, &profile_size, &hash_error)) {
        return fail("profile hash: " + hash_error);
    }
    if (!read_file_sha_size(system_path, &system_sha, &system_size, &hash_error)) {
        return fail("system hash: " + hash_error);
    }
    if (!read_file_sha_size(settings_path, &settings_sha, &settings_size, &hash_error)) {
        return fail("settings hash: " + hash_error);
    }
    auto emit_save = [&add](long long tick, const char* action, const char* slot,
                            const std::string& sha, long long size) {
        Obj save;
        save["action"] = JVal::str(action);
        save["slot"] = JVal::str(slot);
        save["result"] = JVal::str("ok");
        save["sha256"] = JVal::str(sha);
        save["size"] = JVal::integer(size);
        add("save", tick, std::move(save));
    };
    emit_save(kBaseSave + 1, "save", "GameData", profile_sha, profile_size);
    emit_save(kBaseSave + 2, "save", "SystemData", system_sha, system_size);
    emit_save(kBaseSave + 3, "save", "settings", settings_sha, settings_size);

    {
        Obj state;
        state["screen"] = string_field("load");
        state["phase"] = string_field("replace");
        state["from"] = string_field("save");
        state["raw"] = string_field("load_profile");
        state["stack_depth"] = int_field(1);
        add("state", kBaseLoad, std::move(state));
    }
    std::string profile_disk_bytes;
    std::string system_disk_bytes;
    std::string settings_disk_bytes;
    if (!read_file_bytes(profile_path, &profile_disk_bytes, &io_error)) {
        return fail("read GameData.sav: " + io_error);
    }
    if (!read_file_bytes(system_path, &system_disk_bytes, &io_error)) {
        return fail("read SystemData.sav: " + io_error);
    }
    if (!read_file_bytes(settings_path, &settings_disk_bytes, &io_error)) {
        return fail("read GameUserSettings.ini: " + io_error);
    }
    const dg::save::Result<dg::save::BcsSaveGameFile> loaded_profile_file =
        dg::save::load_bcs_savegame_file(profile_disk_bytes);
    if (!loaded_profile_file.ok()) {
        return fail("load_bcs_savegame_file(GameData): " +
                    loaded_profile_file.error().message);
    }
    const dg::save::Result<dg::save::BcsSystemSaveFile> loaded_system_file =
        dg::save::load_bcs_system_save_file(system_disk_bytes);
    if (!loaded_system_file.ok()) {
        return fail("load_bcs_system_save_file(SystemData): " +
                    loaded_system_file.error().message);
    }
    const dg::save::Result<dg::save::IniDocument> parsed_ini =
        dg::save::IniDocument::parse(settings_disk_bytes);
    if (!parsed_ini.ok()) {
        return fail("IniDocument::parse(GameUserSettings.ini): " +
                    parsed_ini.error().message);
    }
    std::vector<std::string> ini_unknown_keys;
    const dg::save::Result<dg::save::BcsGameUserSettings> loaded_settings =
        dg::save::bcs_game_user_settings_from_ini(parsed_ini.value(),
                                                  &ini_unknown_keys);
    if (!loaded_settings.ok()) {
        return fail("bcs_game_user_settings_from_ini: " +
                    loaded_settings.error().message);
    }
    if (!ini_unknown_keys.empty()) {
        return fail("GameUserSettings.ini roundtrip has unexpected keys: " +
                    ini_unknown_keys.front());
    }
    if (loaded_profile_file.value().game != profile_file.game ||
        loaded_system_file.value().data != system_file.data ||
        loaded_settings.value() != settings) {
        return fail("load stage decoded values differ from the saved state");
    }
    if (!loaded_profile_file.value().unknown_fields.empty() ||
        !loaded_system_file.value().unknown_fields.empty()) {
        return fail("load stage decoded unexpected unknown save properties");
    }
    std::string load_profile_sha;
    long long load_profile_size = 0;
    std::string load_system_sha;
    long long load_system_size = 0;
    std::string load_settings_sha;
    long long load_settings_size = 0;
    if (!read_file_sha_size(profile_path, &load_profile_sha, &load_profile_size,
                            &hash_error) ||
        !read_file_sha_size(system_path, &load_system_sha, &load_system_size,
                            &hash_error) ||
        !read_file_sha_size(settings_path, &load_settings_sha, &load_settings_size,
                            &hash_error)) {
        return fail("load-stage file hash: " + hash_error);
    }
    if (load_profile_sha != profile_sha || load_profile_size != profile_size ||
        load_system_sha != system_sha || load_system_size != system_size ||
        load_settings_sha != settings_sha || load_settings_size != settings_size) {
        return fail("load stage observed different save file bytes/sizes than save stage");
    }
    emit_save(kBaseLoad + 1, "load", "GameData", load_profile_sha, load_profile_size);
    emit_save(kBaseLoad + 2, "load", "SystemData", load_system_sha, load_system_size);
    emit_save(kBaseLoad + 3, "load", "settings", load_settings_sha, load_settings_size);
    {
        const dg::save::BcsSaveGame& loaded_game = loaded_profile_file.value().game;
        Obj ev;
        ev["name"] = string_field("save_load_verified");
        ev["detail"] = string_field(
            "p73 recovered GVAS BCS_SaveGame (GameData.sav), BCS_SystemSaveGame "
            "(SystemData.sav) and GameUserSettings.ini save then re-read/parsed load; "
            "decoded values and file digests match");
        Obj data;
        data["format"] = string_field("GVAS+INI");
        data["profile_equal"] = bool_field(true);
        data["system_equal"] = bool_field(true);
        data["settings_equal"] = bool_field(true);
        data["save_data_version"] = int_field(loaded_game.save_data_version);
        data["coins"] = int_field(loaded_game.coins);
        data["game_level"] = int_field(loaded_game.game_level);
        data["player_level"] = int_field(loaded_game.player_level);
        data["unlocked_drinks"] =
            int_field(static_cast<long long>(loaded_game.unlocked_drink_ids.size()));
        data["acquired_souls"] =
            int_field(static_cast<long long>(loaded_game.acquired_soul_counts.size()));
        data["has_acquired_rabbit_memo"] =
            bool_field(loaded_game.has_acquired_rabbit_memo);
        data["culture_name"] = string_field(loaded_system_file.value().data.culture_name);
        data["sound_volume_master"] =
            int_field(loaded_settings.value().sound_volume_master);
        ev["data"] = JVal::object(std::move(data));
        add("event", kBaseLoad + 4, std::move(ev));
    }
    result.counters["save_profile_bytes"] = profile_size;
    result.counters["save_system_bytes"] = system_size;
    result.counters["save_settings_bytes"] = settings_size;
    result.notes.push_back(
        "save/load = recovered p73 dg_save format: GVAS BCS_SaveGame (GameData.sav), "
        "GVAS BCS_SystemSaveGame (SystemData.sav), GameUserSettings.ini "
        "[/Script/Bacchus.BCS_GameUserSettings]; bytes written by the recovered "
        "serializers, re-read from disk and parsed by the recovered loaders; digests/"
        "sizes read from the written files");

    // -----------------------------------------------------------------------
    // Header, summary and canonical serialization.
    // -----------------------------------------------------------------------
    std::set<std::string> refs;
    for (const std::string& line : body) {
        collect_screen_refs(line, &refs);
    }
    std::vector<std::string> screens;
    for (const std::string& candidate : canonical_screens()) {
        if (refs.count(candidate) != 0) {
            screens.push_back(candidate);
        }
    }
    for (const std::string& required : required_screens()) {
        if (std::find(screens.begin(), screens.end(), required) == screens.end()) {
            return fail("composed trace is missing required coverage screen: " + required);
        }
    }
    result.screens = screens;

    // Summary counters (numeric in PlaythroughResult, hash strings in trace).
    result.counters["boot_harness_ticks"] = static_cast<long long>(result.harness_ticks);
    result.counters["boot_harness_records"] =
        static_cast<long long>(result.harness_records);
    result.counters["search_log_hash_low32"] =
        static_cast<long long>(search_rt.event_log_hash() & 0xFFFFFFFFULL);
    result.counters["body_records"] = static_cast<long long>(body.size());
    result.final_tick = static_cast<int>(last_tick);
    result.counters["final_tick"] = last_tick;
    result.counters["records"] = static_cast<long long>(body.size() + 2);
    result.final_screen = "load";

    const std::string session_trace_hash = round.trace_hash;
    const std::string search_log_hash = to_hex64(search_rt.event_log_hash());

    {
        Obj header;
        header["type"] = JVal::str("header");
        header["schema"] = JVal::str("dg-parity-trace-v1");
        header["scenario"] = JVal::str("p20.full_playthrough");
        header["source"] = JVal::str("port");
        header["provenance"] = JVal::str(
            "port host composition (p20): recovered modules dg_boot_harness "
            "replay_boot_flow prefix + dg_gameplay_session full-round scenario + "
            "dg_search_runtime + dg_ui/UiFlowRuntime real extracted layouts + "
            "dg_scoring_ui + dg_save recovered GVAS/INI save/load + p13 recovered "
            "AV cue table projection");
        std::vector<JVal> screen_values;
        screen_values.reserve(screens.size());
        for (const std::string& screen : screens) {
            screen_values.push_back(JVal::str(screen));
        }
        header["screens"] = JVal::array(std::move(screen_values));
        header["tick_rate"] = JVal::integer(60);
        header["description"] = JVal::str(
            "Deterministic host full playthrough (boot -> title -> pause/settings -> menu "
            "-> bar_round -> search -> result -> save -> load) composed from the recovered "
            "port modules and the real extracted UI layouts/localization, with real audio "
            "cue records projected from the recovered p13 EventScript cue table. The p75 "
            "harness exit tail after the final title_entered record (tick 2549) is omitted "
            "because play continues Title -> menu. Reference port trace, not an original "
            "capture; see docs/parity_playthrough.md.");
        header["evidence"] = JVal::str(
            "Stage provenance: boot/title/pause/settings from dg_boot_harness "
            "replay_boot_flow (data/config/boot_harness_scenarios.json; Boot.umap order "
            "p48/p02); menu from WB_DifficultySelect (analysis/ui/layouts) + "
            "scoring_ui::bind_difficulty_select; bar_round from r15 "
            "run_full_round_scenario seed=" + std::to_string(options.session_seed) +
            " (" + std::to_string(round.trace.size()) +
            "-entry reference trace hash " + session_trace_hash +
            ") + WB_MainGame/WB_MainGame_Board; search from r18 SearchRuntime default "
            "catalog (event log hash " + search_log_hash +
            ") + WB_SearchMode; result from WB_GameOver/WB_Choise + "
            "scoring_ui::bind_game_over; save/load from p73 dg_save recovered UE 5.8 "
            "format (GVAS BCS_SaveGame GameData.sav, GVAS BCS_SystemSaveGame "
            "SystemData.sav, GameUserSettings.ini BCS_GameUserSettings section); "
            "audio cues from analysis/parity/"
            "p20_av_cue_table.json sha256 " + av_cue_table_sha +
            " (tools/parity/p20_build_av_cue_table.py extracting the unconditional "
            "direct PlaySE/PlayBGM commands recovered by tools/gameplay/"
            "recover_av_cues.py p13, emitted at each executed script's dispatch tick "
            "in the r15 scenario). Original shipping exe reference sha256 "
            "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082 (not "
            "re-executed by this host run).");
        header["capture_tool"] = JVal::str("dg_playthrough (p20 host composition)");
        // Header must be the first line, so emit it separately below.
        Obj summary_counters;
        for (const auto& kv : result.counters) {
            summary_counters[kv.first] = JVal::integer(kv.second);
        }
        summary_counters["session_trace_hash"] = JVal::str(session_trace_hash);
        summary_counters["search_log_hash"] = JVal::str(search_log_hash);
        summary_counters["av_cue_table_sha256"] = JVal::str(av_cue_table_sha);
        summary_counters["save_profile_sha256"] = JVal::str(profile_sha);
        summary_counters["save_system_sha256"] = JVal::str(system_sha);
        summary_counters["save_settings_sha256"] = JVal::str(settings_sha);
        Obj summary;
        summary["type"] = JVal::str("summary");
        summary["tick"] = JVal::integer(last_tick);
        summary["result"] = JVal::str("ok");
        summary["final_screen"] = JVal::str(result.final_screen);
        summary["counters"] = JVal::object(std::move(summary_counters));

        const std::string header_line = JVal::object(std::move(header)).dump();
        const std::string summary_line = JVal::object(std::move(summary)).dump();

        result.records = static_cast<int>(body.size()) + 2;
        result.body_records = static_cast<int>(body.size());
        std::string trace;
        trace.reserve(header_line.size() + summary_line.size() + body.size() * 96);
        trace += header_line;
        trace.push_back('\n');
        for (const std::string& line : body) {
            trace += line;
            trace.push_back('\n');
        }
        trace += summary_line;
        trace.push_back('\n');
        result.trace_text = std::move(trace);
        result.trace_sha256 = bh::detail::sha256_hex(result.trace_text);
    }
    result.ok = true;
    return result;
}

bool write_playthrough_trace(const PlaythroughResult& result, const std::string& output_dir,
                             std::string* error) {
    if (!result.ok) {
        if (error != nullptr) {
            *error = "cannot write trace for failed playthrough";
        }
        return false;
    }
    std::error_code ec;
    const fs::path dir = fs::path(output_dir);
    fs::create_directories(dir, ec);
    if (ec) {
        if (error != nullptr) {
            *error = "cannot create output directory";
        }
        return false;
    }
    const fs::path path = dir / "trace.jsonl";
    std::ofstream out(path, std::ios::binary | std::ios::trunc);
    if (!out) {
        if (error != nullptr) {
            *error = "cannot open trace output file";
        }
        return false;
    }
    out.write(result.trace_text.data(), static_cast<std::streamsize>(result.trace_text.size()));
    out.flush();
    if (!out) {
        if (error != nullptr) {
            *error = "failed while writing trace output file";
        }
        return false;
    }
    return true;
}

}  // namespace dg::playthrough
