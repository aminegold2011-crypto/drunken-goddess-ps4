// p20 helper (agent-31): cross-module edge-flow regression tests over the
// recovered host modules used by the full playthrough (persistence service,
// SearchRuntime, boot save adapter, settings/pause controllers, boot harness).
//
// These tests are intentionally independent of src/playthrough/**: they lock
// down edge behaviour at the module seams that a full host playthrough relies
// on (slot backup/corruption recovery + search reload determinism, boot save
// adapter language ownership/newer-schema refusal, settings cancel semantics,
// pause confirm gating + embedded read-only refusal, search counter/resume
// boundaries across a real persisted level advance, and boot-harness
// persistence replay determinism).
//
// All file I/O happens inside unique per-test temporary directories. No
// original game files are read or written; committed converted data under
// DG_P20_EDGE_REPO_ROOT is used read-only by the boot harness test.
#include <algorithm>
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <iterator>
#include <map>
#include <string>
#include <vector>

#include "boot_harness/boot_harness.h"
#include "dg/audio/mixer.hpp"
#include "dg/persistence/boot_adapter.hpp"
#include "dg/persistence/language.hpp"
#include "dg/persistence/paths.hpp"
#include "dg/persistence/service.hpp"
#include "dg/persistence/slot.hpp"
#include "dg/save/codec.hpp"
#include "dg/save/dgrs.hpp"
#include "dg/save/error.hpp"
#include "dg/save/game_user_settings.hpp"
#include "dg/save/gameplay.hpp"
#include "dg/save/json.hpp"
#include "dg/save/store.hpp"
#include "dg/settings_ui/pause_menu_controller.hpp"
#include "dg/settings_ui/settings_options.hpp"
#include "dg/settings_ui/settings_ui_controller.hpp"
#include "dg/settings_ui/settings_ui_screens.hpp"
#include "gameplay/boot_sequence.h"
#include "gameplay/search_collection.h"
#include "gameplay/search_runtime.h"
#include "loc_ui/loc_ui_runtime.h"
#include "test_framework.h"

namespace {

namespace boot = dg::gameplay::boot;
namespace ds = dg::save;
namespace dp = dg::persistence;
namespace du = dg::settings_ui;
namespace search = dg::gameplay::search;
namespace sr = dg::gameplay::search_runtime;
namespace bh = dg::boot_harness;
namespace fs = std::filesystem;

const std::string kRepoRoot = DG_P20_EDGE_REPO_ROOT;

class TempDir {
public:
    explicit TempDir(const char* tag = "t") {
        static std::atomic<int> counter{0};
        const auto stamp = std::chrono::steady_clock::now().time_since_epoch().count();
        const auto base = fs::temp_directory_path();
        for (int attempt = 0; attempt < 1000; ++attempt) {
            const auto candidate =
                base / ("dg_p20e_" + std::string(tag) + "_" + std::to_string(stamp) + "_" +
                        std::to_string(counter.fetch_add(1)) + "_" + std::to_string(attempt));
            std::error_code ec;
            if (fs::create_directories(candidate, ec) && !ec) {
                root_ = candidate;
                return;
            }
        }
    }

    ~TempDir() {
        std::error_code ec;
        fs::remove_all(root_, ec);
    }

    TempDir(const TempDir&) = delete;
    TempDir& operator=(const TempDir&) = delete;

    std::string root() const { return root_.generic_string(); }
    std::string sub(const std::string& child) const {
        return (root_ / child).generic_string();
    }

private:
    fs::path root_;
};

bool path_exists(const std::string& path) {
    std::error_code ec;
    return fs::exists(fs::path(path), ec);
}

std::string read_bytes(const std::string& path) {
    std::ifstream in(fs::path(path), std::ios::binary);
    if (!in) return std::string();
    return std::string((std::istreambuf_iterator<char>(in)),
                       std::istreambuf_iterator<char>());
}

bool write_bytes(const std::string& path, const std::string& bytes) {
    const fs::path p(path);
    std::error_code ec;
    if (p.has_parent_path()) fs::create_directories(p.parent_path(), ec);
    std::ofstream out(p, std::ios::binary | std::ios::trunc);
    if (!out) return false;
    out.write(bytes.data(), static_cast<std::streamsize>(bytes.size()));
    return static_cast<bool>(out);
}

bool contains_str(const std::vector<std::string>& values, const std::string& needle) {
    return std::find(values.begin(), values.end(), needle) != values.end();
}

bool contains_text(const std::string& haystack, const std::string& needle) {
    return haystack.find(needle) != std::string::npos;
}

bool contains_sv(const std::vector<std::string_view>& values, std::string_view needle) {
    return std::find(values.begin(), values.end(), needle) != values.end();
}

std::vector<std::string> split_lines(const std::string& text) {
    std::vector<std::string> lines;
    std::size_t start = 0;
    while (start < text.size()) {
        const std::size_t end = text.find('\n', start);
        if (end == std::string::npos) {
            lines.push_back(text.substr(start));
            break;
        }
        lines.push_back(text.substr(start, end - start));
        start = end + 1;
    }
    return lines;
}

std::string top_level_type(const std::string& line) {
    const std::string needle = "\"type\":\"";
    const std::size_t pos = line.find(needle);
    if (pos == std::string::npos) return std::string();
    const std::size_t begin = pos + needle.size();
    const std::size_t end = line.find('"', begin);
    if (end == std::string::npos) return std::string();
    return line.substr(begin, end - begin);
}

std::string text_of(const dg::ui::ScreenRuntime& rt, const std::string& path) {
    const int idx = rt.find_node(path);
    return idx < 0 ? std::string() : rt.node_text(idx);
}

bool focused_on(const dg::ui::ScreenRuntime& rt, const std::string& path) {
    const int idx = rt.find_node(path);
    return idx >= 0 && rt.focused() == idx;
}

bool drawn(const dg::ui::ScreenRuntime& rt, const std::string& path) {
    const int idx = rt.find_node(path);
    return idx >= 0 && rt.is_drawn(idx);
}

bool same_double(double a, double b, double eps = 1e-6) {
    return std::fabs(a - b) <= eps;
}

std::string newer_system_payload_bytes() {
    ds::Json payload = ds::Json::object();
    payload.set("schemaVersion", 77);
    payload.set("language", "ja");
    payload.set("noLanguageSelect", false);
    payload.set("bootFlowPlayed", true);
    payload.set("lastWindowTitle", "future-title");
    const ds::Result<std::string> bytes = ds::encode_dgrs(payload, true);
    return bytes.ok() ? bytes.value() : std::string();
}

}  // namespace

// ===========================================================================
// 1. Persistence slot backup recovery + SearchRuntime reload determinism
// ===========================================================================

TEST_CASE("p20_edge.persistence_slot_search_roundtrip_backup_recovery") {
    TempDir tmp("slot");
    const dp::PersistencePaths paths = dp::persistence_paths_for_root(tmp.sub("app"));
    const dp::PersistenceService service(paths);
    CHECK(!service.has_game_save());

    sr::SearchRuntime runtime;
    ds::ProfileSave initial;
    initial.coins = 500;
    initial.game_level = 1;
    // Fixed spot soul SOULS_SPECIAL_SILVER01 at WallMirror requires 3 wins at
    // level 1; start there so the first grant produces KEY_SILVER.
    initial.level_win_count = 3;
    initial.clear_round_index = 0;
    initial.player_level = 4;
    initial.total_xp = 80;
    initial.last_saved_time = "2026-12-30T00:00:00Z";
    initial.search.in_progress = true;
    initial.search.win = true;
    const sr::ImportReport report = runtime.import_profile(initial);
    CHECK(!report.game_level_clamped);
    CHECK(report.soul_assignments_regenerated);
    CHECK(report.rabbit_assignments_regenerated);
    CHECK(!runtime.soul_assignments().empty());
    CHECK(!runtime.rabbit_assignments().empty());
    CHECK(sr::validate_soul_assignments(runtime.catalog(), runtime.soul_assignments()).empty());
    CHECK(sr::validate_rabbit_assignments(runtime.catalog(), runtime.rabbit_assignments()).empty());

    // Deterministic action sequence spanning collection, key grants, rabbit
    // reward, wins, level advance and round sync.
    CHECK(runtime.acquire_soul("SOULS_UNIQUE_PRIDE01").ok);                          // -50 coins
    CHECK(runtime.collect_soul_at_spot("WallMirror", "SOULS_SPECIAL_SILVER01").ok);  // KEY_SILVER
    CHECK(runtime.grant_key_item("KEY_GOLD").granted);
    search::RuleHooks rabbit_hooks;
    rabbit_hooks.rabbit_has_memo = [](const search::InteractSpotDef&,
                                      const search::SearchState&, bool) { return true; };
    runtime.set_rule_hooks(rabbit_hooks);
    const search::RabbitResult rabbit = runtime.resolve_rabbit("RabbitBarTable");
    CHECK(rabbit.ok);
    CHECK_EQ(rabbit.coin_awarded, 50);
    runtime.set_rule_hooks({});
    CHECK_EQ(runtime.record_level_win().level_win_count, 4);
    CHECK_EQ(runtime.record_level_win().level_win_count, 5);
    const search::LevelAdvanceResult adv = runtime.advance_level();
    CHECK(adv.ok);
    CHECK_EQ(adv.to_level, 2);
    CHECK(runtime.sync_round_from_level(1));
    CHECK_EQ(runtime.record_level_win().level_win_count, 1);
    runtime.set_alcohol(3.5, 2.25);
    runtime.set_search_counts(3, 4);
    runtime.set_lock_drink("50");
    runtime.set_reset_glass_location(true);

    const ds::ProfileSave expected = runtime.export_profile();
    CHECK_EQ(expected.coins, 500 - 50 + 50);
    CHECK_EQ(expected.game_level, 2);
    CHECK_EQ(expected.player_level, 4);
    CHECK_EQ(expected.total_xp, 80);
    CHECK(contains_str(expected.owned_key_item_ids, "KEY_SILVER"));
    CHECK(contains_str(expected.owned_key_item_ids, "KEY_GOLD"));
    CHECK(contains_str(expected.ever_acquired_key_item_ids, "KEY_SILVER"));
    CHECK(contains_str(expected.ever_acquired_key_item_ids, "KEY_GOLD"));
    CHECK(expected.acquired_soul_counts ==
          (std::map<std::string, int>{{"SOULS_UNIQUE_PRIDE01", 1},
                                      {"SOULS_SPECIAL_SILVER01", 1}}));
    CHECK(expected.each_round_win_counts ==
          (std::map<std::string, int>{{"0", 2}, {"1", 1}}));
    CHECK(expected.search.rabbit_found);
    CHECK_EQ(expected.search.rabbit_spot_name, std::string("RabbitBarTable"));
    CHECK_EQ(expected.search.remaining_search_count, 3);
    CHECK_EQ(expected.search.max_search_count, 4);
    CHECK(same_double(expected.search.player_alcohol, 3.5));
    CHECK(same_double(expected.search.fam_alcohol, 2.25));

    // Slot creation stores v1; a second save rotates v1 into .bak (v2 primary).
    dp::SaveSlot slot;
    slot.label = "p20-edge-slot";
    slot.saved_at = "2026-12-30T12:00:00Z";
    slot.play_time_seconds = 1234;
    slot.profile = expected;
    const ds::Result<dp::SaveSlot> created = service.create_slot(3, slot);
    REQUIRE(created.ok());
    CHECK_EQ(created.value().slot, 3);
    CHECK_EQ(created.value().label, std::string("p20-edge-slot"));
    CHECK(created.value().profile == expected);
    CHECK(service.has_game_save());

    dp::SaveSlot v2 = created.value();
    v2.play_time_seconds = 1300;
    v2.profile.coins = 777;
    REQUIRE(service.save_slot(v2).ok());
    CHECK(path_exists(paths.slot_path(3)));
    CHECK(path_exists(paths.slot_path(3) + ".bak"));

    const dp::SlotLoadResult loaded = service.load_slot(3);
    CHECK(loaded.usable());
    CHECK(loaded.status == ds::LoadStatus::Loaded);
    CHECK(loaded.value == v2);
    CHECK_EQ(loaded.value.profile.coins, 777);

    // Corrupt primary: recovery restores the rotated backup (v1) and
    // quarantines the garbage bytes.
    const std::string garbage = "corrupt-slot-primary-bytes";
    REQUIRE(write_bytes(paths.slot_path(3), garbage));
    const dp::SlotLoadResult recovered = service.load_slot(3);
    CHECK(recovered.usable());
    CHECK(recovered.status == ds::LoadStatus::RecoveredFromBackup);
    CHECK(recovered.value == created.value());
    CHECK_EQ(recovered.value.profile.coins, 500);
    CHECK_EQ(read_bytes(paths.slot_path(3) + ".corrupt"), garbage);
    CHECK(contains_text(recovered.detail, "recovered from backup"));

    // Listing reflects the recovered backup without modifying files.
    const std::vector<dp::SlotInfo> listed = service.list_slots();
    REQUIRE(listed.size() == static_cast<std::size_t>(dp::kMaxSaveSlots));
    CHECK(listed[3].state == dp::SlotState::Valid);
    CHECK_EQ(listed[3].summary.label, std::string("p20-edge-slot"));
    CHECK_EQ(listed[3].summary.coins, 500);
    CHECK_EQ(listed[3].summary.play_time_seconds, 1234);
    CHECK(listed[0].state == dp::SlotState::Empty);
    CHECK_EQ(listed[3].detail, std::string(""));

    // Restore into a fresh SearchRuntime: assignments are valid and preserved,
    // export is stable, and follow-up actions replay identically from the
    // restored persisted state.
    sr::SearchRuntime restored;
    const sr::ImportReport restored_report = restored.import_profile(recovered.value.profile);
    CHECK(!restored_report.soul_assignments_regenerated);
    CHECK(!restored_report.rabbit_assignments_regenerated);
    CHECK_EQ(restored_report.dropped_soul_assignments, 0);
    CHECK_EQ(restored_report.dropped_rabbit_assignments, 0);
    CHECK(restored.export_profile() == expected);
    CHECK(restored.state().owns_key_item("KEY_SILVER"));
    CHECK(restored.state().owns_key_item("KEY_GOLD"));
    CHECK(restored.state().owns_soul("SOULS_UNIQUE_PRIDE01"));
    CHECK(restored.state().owns_soul("SOULS_SPECIAL_SILVER01"));
    CHECK_EQ(restored.progress().soul_acquisitions_total, 2);
    CHECK_EQ(restored.progress().wins_total, 3);

    sr::SearchRuntime twin;
    twin.import_profile(recovered.value.profile);
    CHECK(restored.grant_key_item("KEY_GODDESS_FRAGMENT").granted);
    CHECK(twin.grant_key_item("KEY_GODDESS_FRAGMENT").granted);
    CHECK(restored.acquire_soul("SOULS_UNIQUE_DAREKA02").ok);
    CHECK(twin.acquire_soul("SOULS_UNIQUE_DAREKA02").ok);
    CHECK_EQ(restored.event_count(), twin.event_count());
    CHECK(restored.event_log_hash() == twin.event_log_hash());
    CHECK(restored.event_log_hash() == search::hash_event_log(restored.event_log()));
    CHECK(restored.export_profile() == twin.export_profile());
    CHECK_EQ(restored.export_profile().coins, 500 - 50);

    // Out-of-range slot operations are rejected and duplicate create is safe.
    const ds::Result<dp::SaveSlot> bad_neg = service.create_slot(-1, slot);
    CHECK(!bad_neg.ok());
    CHECK(bad_neg.error().code == ds::ErrorCode::ValidationFailed);
    const ds::Result<dp::SaveSlot> bad_high = service.create_slot(dp::kMaxSaveSlots, slot);
    CHECK(!bad_high.ok());
    CHECK(bad_high.error().code == ds::ErrorCode::ValidationFailed);
    const dp::SlotLoadResult out_of_range = service.load_slot(dp::kMaxSaveSlots);
    CHECK(!out_of_range.usable());
    CHECK(out_of_range.error == ds::ErrorCode::ValidationFailed);
    const ds::Result<dp::SaveSlot> duplicate = service.create_slot(3, slot);
    CHECK(!duplicate.ok());
    CHECK(duplicate.error().code == ds::ErrorCode::AlreadyExists);

    // Delete removes all slot artifacts; deleting again reports NotFound.
    REQUIRE(service.delete_slot(3).ok());
    CHECK(!path_exists(paths.slot_path(3)));
    CHECK(!path_exists(paths.slot_path(3) + ".bak"));
    CHECK(!path_exists(paths.slot_path(3) + ".corrupt"));
    const ds::Result<void> deleted_again = service.delete_slot(3);
    CHECK(!deleted_again.ok());
    CHECK(deleted_again.error().code == ds::ErrorCode::NotFound);
    CHECK(!service.has_game_save());
    CHECK(service.list_slots()[3].state == dp::SlotState::Empty);
}

// ===========================================================================
// 2. Boot save adapter: language ownership, has_game_save, newer-schema guard
// ===========================================================================

TEST_CASE("p20_edge.boot_boot_state_adapter_language_ownership") {
    TempDir tmp("bootsave");
    const dp::PersistencePaths paths = dp::persistence_paths_for_root(tmp.sub("app"));
    dp::PersistenceService service(paths);
    dp::PersistenceBootSaveStore store(service);

    // Fresh store: NotFound, no saved language, no game save.
    boot::BootSaveLoadResult loaded = store.load();
    CHECK(loaded.status == boot::BootSaveStatus::NotFound);
    CHECK(!loaded.data.has_played_boot_flow);
    CHECK(!loaded.data.has_saved_language);
    CHECK(loaded.data.language_code.empty());
    CHECK(!loaded.data.has_game_save);
    CHECK_EQ(store.load_calls(), 1);

    // has_saved_language=false must never store a language_code (a first-run
    // boot with language_code set is ignored) and must not create a settings
    // mirror.
    boot::BootSystemData data;
    data.has_played_boot_flow = true;
    data.has_saved_language = false;
    data.language_code = "ja";
    std::string error = "unset";
    CHECK(store.save(data, &error));
    CHECK_EQ(error, std::string(""));
    CHECK_EQ(store.save_calls(), 1);
    CHECK(!path_exists(paths.settings_path()));

    const dp::SystemLoadResult system = service.load_system();
    CHECK(system.status == ds::LoadStatus::Loaded);
    CHECK(system.usable());
    CHECK(system.value.boot_flow_played);
    CHECK(system.value.language.empty());
    CHECK(system.value.no_language_select);

    loaded = store.load();
    CHECK(loaded.status == boot::BootSaveStatus::Ok);
    CHECK(loaded.data.has_played_boot_flow);
    CHECK(!loaded.data.has_saved_language);
    CHECK(loaded.data.language_code.empty());
    CHECK(!loaded.data.has_game_save);

    // Creating a slot flips has_game_save through the adapter.
    REQUIRE(service.create_slot(0).ok());
    loaded = store.load();
    CHECK(loaded.status == boot::BootSaveStatus::Ok);
    CHECK(loaded.data.has_game_save);
    CHECK(!loaded.data.has_saved_language);

    // Saving a language writes SystemSave and mirrors it into settings.
    data.has_played_boot_flow = true;
    data.has_saved_language = true;
    data.language_code = "fr";
    CHECK(store.save(data, &error));
    CHECK_EQ(error, std::string(""));
    const dp::SettingsLoadResult settings = service.load_settings();
    CHECK(settings.status == ds::LoadStatus::Loaded);
    CHECK(settings.usable());
    CHECK_EQ(settings.value.language, std::string("fr"));
    loaded = store.load();
    CHECK(loaded.status == boot::BootSaveStatus::Ok);
    CHECK(loaded.data.has_saved_language);
    CHECK_EQ(loaded.data.language_code, std::string("fr"));

    // Settings UI over the same service observes the mirrored language and a
    // language change updates both SystemSave and settings.
    du::SettingsUiController controller(service);
    std::string open_error = "unset";
    CHECK(controller.open(&open_error));
    CHECK_EQ(open_error, std::string(""));
    CHECK(controller.is_editable());
    CHECK(controller.load_status() == ds::LoadStatus::Loaded);
    CHECK_EQ(controller.committed().language, std::string("fr"));
    CHECK(controller.set_language("de"));
    CHECK(controller.set_setting(du::SettingId::VolumeMaster,
                                 du::SettingValue::make_number(35.0)));
    CHECK(controller.request_confirm());
    CHECK(controller.confirm_yes() == du::ApplyOutcome::Ok);
    CHECK(!controller.dirty());
    CHECK_EQ(service.load_system().value.language, std::string("de"));
    const dp::SettingsLoadResult updated = service.load_settings();
    CHECK(updated.usable());
    CHECK_EQ(updated.value.language, std::string("de"));
    CHECK_EQ(updated.value.sound_volume_master, 35);
    loaded = store.load();
    CHECK_EQ(loaded.data.language_code, std::string("de"));
    controller.back();

    // Newer-schema SystemSave: adapter maps it to Corrupt and refuses to
    // overwrite it; the settings UI language confirm also refuses cleanly.
    const std::string newer = newer_system_payload_bytes();
    REQUIRE(!newer.empty());
    const bool bak_existed_before = path_exists(paths.system_path() + ".bak");
    const std::string bak_before = read_bytes(paths.system_path() + ".bak");
    REQUIRE(write_bytes(paths.system_path(), newer));
    loaded = store.load();
    CHECK(loaded.status == boot::BootSaveStatus::Corrupt);
    CHECK(contains_text(loaded.error, "unsupported newer system save schema"));
    error.clear();
    CHECK(!store.save(data, &error));
    CHECK(contains_text(error, "newer"));
    CHECK_EQ(read_bytes(paths.system_path()), newer);
    CHECK_EQ(path_exists(paths.system_path() + ".bak"), bak_existed_before);
    CHECK_EQ(read_bytes(paths.system_path() + ".bak"), bak_before);
    CHECK(!path_exists(paths.system_path() + ".corrupt"));

    // Existing open controller now edits a language change and the pre-flight
    // refuses because SystemSave is newer; files stay byte-identical.
    const std::string settings_before = read_bytes(paths.settings_path());
    du::SettingsUiController refusal(service);
    open_error = "unset";
    CHECK(refusal.open(&open_error));
    CHECK_EQ(open_error, std::string(""));
    CHECK(refusal.is_editable());
    CHECK(refusal.set_language("it"));
    CHECK(refusal.request_confirm());
    CHECK(refusal.confirm_yes() == du::ApplyOutcome::RefusedBlockedLoad);
    CHECK(refusal.confirm_open());
    CHECK(refusal.dirty());
    CHECK(contains_text(refusal.last_error(), "newer version"));
    CHECK_EQ(read_bytes(paths.system_path()), newer);
    CHECK_EQ(read_bytes(paths.settings_path()), settings_before);
    CHECK(refusal.cancel_confirm());
    CHECK(refusal.back());
}

// ===========================================================================
// 3. Settings cancel semantics + pause confirm gating + embedded refusal
// ===========================================================================

TEST_CASE("p20_edge.pause_confirm_embedded_readonly_and_settings_cancel") {
    TempDir tmp("pause");
    const dp::PersistencePaths paths = dp::persistence_paths_for_root(tmp.sub("app"));
    dp::PersistenceService service(paths);
    REQUIRE(service.ensure_directories().ok());

    dg::loc_ui::LocUiRuntime loc;
    std::string loc_error;
    REQUIRE(loc.load_repo(kRepoRoot, &loc_error));
    REQUIRE(loc.select_language("en"));

    // Initial persisted settings: master 80, bgm 60, English.
    ds::GameUserSettings initial = ds::default_game_user_settings();
    initial.language = "en";
    initial.sound_volume_master = 80;
    initial.sound_volume_bgm = 60;
    REQUIRE(service.save_settings(initial).ok());
    const std::string initial_bytes = read_bytes(paths.settings_path());
    REQUIRE(!initial_bytes.empty());

    dg::audio::Mixer mixer;
    du::SettingsUiController settings(service, &loc, &mixer);
    std::string open_error = "unset";
    REQUIRE(settings.open(&open_error));
    CHECK_EQ(open_error, std::string(""));
    CHECK(settings.is_editable());
    CHECK(settings.load_status() == ds::LoadStatus::Loaded);
    CHECK(same_double(mixer.busVolume(dg::audio::BusId::Master), 0.8));
    CHECK(same_double(mixer.busVolume(dg::audio::BusId::BGM), 0.6));

    // Dirty draft previews on the mixer; Back cancels the confirm first.
    CHECK(settings.toggle_setting(du::SettingId::InvertLookYMouse));
    CHECK(settings.set_setting(du::SettingId::VolumeMaster,
                               du::SettingValue::make_number(20.0)));
    CHECK(settings.dirty());
    CHECK_EQ(settings.dirty_setting_count(), static_cast<std::size_t>(2));
    CHECK(same_double(mixer.busVolume(dg::audio::BusId::Master), 0.2));
    CHECK(settings.request_confirm());
    CHECK(settings.confirm_open());
    CHECK(focused_on(settings.runtime(), du::settings_paths::kConfirmNoButton));
    CHECK(drawn(settings.runtime(), du::settings_paths::kConfirmOverlay));
    CHECK(!drawn(settings.runtime(), du::settings_paths::kMainContent));

    CHECK(settings.back());
    CHECK(!settings.confirm_open());
    CHECK(settings.is_open());
    CHECK(settings.dirty());
    CHECK(settings.draft().invert_look_y_mouse);
    CHECK(settings.draft().sound_volume_master == 20);

    // Second Back discards the draft, restores committed volumes and closes
    // without touching the settings file or creating SystemSave.
    CHECK(settings.back());
    CHECK(!settings.is_open());
    CHECK(!settings.dirty());
    CHECK(settings.committed().sound_volume_master == 80);
    CHECK(settings.committed().sound_volume_bgm == 60);
    CHECK(!settings.draft().invert_look_y_mouse);
    CHECK(same_double(mixer.busVolume(dg::audio::BusId::Master), 0.8));
    CHECK(same_double(mixer.busVolume(dg::audio::BusId::BGM), 0.6));
    CHECK_EQ(read_bytes(paths.settings_path()), initial_bytes);
    CHECK(!path_exists(paths.system_path()));

    // Pause menu: confirm defaults to Cancel, Cancel keeps the pause screen
    // open with no pending action, OK gates QuitGame and closes.
    du::PauseMenuController pause(&loc);
    pause.set_settings_controller(&settings);
    REQUIRE(pause.open());
    du::PauseStatus status;
    status.level = 3;
    status.max_intoxication = 18;
    status.lives = 2;
    status.starting_hand = 4;
    status.max_hand = 8;
    status.souls = 42;
    status.show_trick_new_badge = true;
    pause.set_status(status);
    CHECK_EQ(text_of(pause.runtime(), du::pause_paths::kLevelValue), std::string("3"));
    CHECK_EQ(text_of(pause.runtime(), du::pause_paths::kSoulsValue), std::string("42"));
    CHECK(drawn(pause.runtime(), du::pause_paths::kTrickNewBadge));

    CHECK(pause.request_confirm(du::PauseConfirmKind::ReturnToTitle));
    CHECK(pause.confirm_open());
    CHECK(focused_on(pause.runtime(), du::pause_paths::kConfirmCancelButton));
    CHECK(pause.activate_path(du::pause_paths::kConfirmCancelButton));
    CHECK(!pause.confirm_open());
    CHECK(pause.is_open());
    CHECK(pause.pending_action() == du::PauseAction::None);
    CHECK(focused_on(pause.runtime(), du::pause_paths::kTrickListButton));

    CHECK(pause.activate_path(du::pause_paths::kQuitButton));
    CHECK(pause.confirm_open());
    CHECK(pause.confirm_kind() == du::PauseConfirmKind::QuitGame);
    CHECK(focused_on(pause.runtime(), du::pause_paths::kConfirmCancelButton));
    CHECK(pause.activate_path(du::pause_paths::kConfirmOkButton));
    CHECK(!pause.confirm_open());
    CHECK(!pause.is_open());
    CHECK(pause.pending_action() == du::PauseAction::QuitGame);
    CHECK(pause.take_action() == du::PauseAction::QuitGame);
    CHECK(pause.take_action() == du::PauseAction::None);

    // Separate root with a corrupt settings file: opening embedded settings
    // through Pause enters read-only refusal mode; pause input is blocked
    // while active; closing the settings screen restores focus to Settings.
    TempDir tmp2("pause_corrupt");
    const dp::PersistencePaths paths2 = dp::persistence_paths_for_root(tmp2.sub("app"));
    dp::PersistenceService service2(paths2);
    REQUIRE(service2.ensure_directories().ok());
    const std::string garbage = "corrupt-settings-primary";
    REQUIRE(write_bytes(paths2.settings_path(), garbage));

    dg::audio::Mixer mixer2;
    du::SettingsUiController settings2(service2, &loc, &mixer2);
    du::PauseMenuController pause2(&loc);
    pause2.set_settings_controller(&settings2);
    REQUIRE(pause2.open());
    CHECK(pause2.activate_path(du::pause_paths::kSettingsButton));
    CHECK(pause2.settings_active());
    CHECK(settings2.is_open());
    CHECK(!settings2.is_editable());
    CHECK(settings2.load_status() == ds::LoadStatus::DefaultsAfterCorruption);
    CHECK_EQ(read_bytes(paths2.settings_path() + ".corrupt"), garbage);
    CHECK(!path_exists(paths2.settings_path()));

    // While embedded settings is active, pause ignores navigation/actions.
    CHECK(!pause2.activate_path(du::pause_paths::kQuitButton));
    CHECK(!pause2.move_focus(dg::ui::NavDirection::Down));
    CHECK(!pause2.activate_focused());
    CHECK(!pause2.confirm_open());
    CHECK(pause2.pending_action() == du::PauseAction::None);

    CHECK(settings2.back());
    CHECK(!settings2.is_open());
    CHECK(pause2.sync_embedded_settings());
    CHECK(!pause2.settings_active());
    CHECK(!pause2.sync_embedded_settings());
    CHECK(pause2.is_open());
    CHECK(focused_on(pause2.runtime(), du::pause_paths::kSettingsButton));
    CHECK_EQ(text_of(pause2.runtime(), du::pause_paths::kTitle), std::string("MENU"));
    CHECK(!path_exists(paths2.settings_path()));

    CHECK(pause2.activate_path(du::pause_paths::kBackButton));
    CHECK(!pause2.is_open());
    CHECK(pause2.pending_action() == du::PauseAction::Resume);
}

// ===========================================================================
// 4. Search counter/resume boundaries + persisted level advance
// ===========================================================================

TEST_CASE("p20_edge.search_counters_resume_and_persisted_level_advance") {
    sr::SearchRuntime counters;
    ds::ProfileSave profile;
    profile.search.in_progress = true;
    profile.search.win = true;
    profile.search.remaining_search_count = 0;
    profile.search.max_search_count = 4;
    counters.import_profile(profile);
    CHECK(counters.can_resume_from_save(7));
    CHECK(counters.can_resume_from_save(8));
    CHECK(!counters.can_resume_from_save(6));

    counters.set_search_counts(0, 4);
    search::NativeCounterOutcome out = counters.reduce_search_count();
    CHECK(!out.skipped);
    CHECK(out.changed);
    CHECK_EQ(out.new_current, -1);
    CHECK_EQ(counters.progress().remaining_search_count, -1);
    CHECK_EQ(counters.export_profile().search.remaining_search_count, -1);

    // Skip-once flag consumes without decrementing, then is cleared.
    counters.set_skip_next_search_cost_reduction(true);
    out = counters.reduce_search_count();
    CHECK(out.skipped);
    CHECK(!out.changed);
    CHECK_EQ(counters.progress().remaining_search_count, -1);
    CHECK(!counters.progress().skip_next_search_cost_reduction);

    // ClearSearchCount is a no-op at <= 0, then zeroes a positive count.
    out = counters.clear_search_count();
    CHECK(out.skipped);
    CHECK(!out.changed);
    CHECK_EQ(counters.progress().remaining_search_count, -1);
    counters.set_search_counts(2, 4);
    out = counters.clear_search_count();
    CHECK(!out.skipped);
    CHECK(out.changed);
    CHECK_EQ(out.new_current, 0);
    CHECK_EQ(counters.progress().remaining_search_count, 0);
    out = counters.clear_search_count();
    CHECK(out.skipped);

    // Counter/setter operations record no event-log entries by themselves;
    // a subsequent state mutation does and the rolling hash matches the log.
    CHECK_EQ(counters.event_count(), static_cast<std::size_t>(0));
    CHECK(counters.event_log_hash() == search::hash_event_log(counters.event_log()));
    CHECK(counters.grant_key_item("KEY_SILVER").granted);
    CHECK(counters.event_count() > 0);
    CHECK(counters.event_log_hash() == search::hash_event_log(counters.event_log()));

    // Suspending a search still counts as in-progress for CanResumeFromSave.
    counters.suspend_search();
    CHECK(counters.can_resume_from_save(7));
    sr::SearchRuntime idle;
    CHECK(!idle.can_resume_from_save(7));
    ds::ProfileSave idle_profile = profile;
    idle_profile.search.in_progress = false;
    idle.import_profile(idle_profile);
    CHECK(!idle.can_resume_from_save(7));
    CHECK(!search::native_can_resume_from_save(false, 7, true));
    CHECK(!search::native_can_resume_from_save(true, 6, true));
    CHECK(!search::native_can_resume_from_save(true, 7, false));

    // Level progression persisted across a real service save/load boundary.
    TempDir tmp("level");
    const dp::PersistencePaths paths = dp::persistence_paths_for_root(tmp.sub("app"));
    dp::PersistenceService service(paths);

    sr::SearchRuntime runtime;
    ds::ProfileSave start;
    start.coins = 300;
    start.game_level = 1;
    start.level_win_count = 0;
    start.clear_round_index = 0;
    start.search.in_progress = true;
    start.search.win = true;
    runtime.import_profile(start);
    CHECK_EQ(runtime.record_level_win().level_win_count, 1);
    CHECK_EQ(runtime.record_level_win().level_win_count, 2);
    CHECK(runtime.grant_key_item("KEY_SILVER").granted);
    CHECK(runtime.check_level_advance().can_advance);
    const search::LevelAdvanceResult to_two = runtime.advance_level();
    CHECK(to_two.ok);
    CHECK_EQ(to_two.to_level, 2);
    const ds::ProfileSave at_level2 = runtime.export_profile();
    CHECK_EQ(at_level2.game_level, 2);
    CHECK_EQ(at_level2.level_win_count, 0);
    CHECK_EQ(at_level2.clear_round_index, 0);
    CHECK(contains_str(at_level2.owned_key_item_ids, "KEY_SILVER"));
    CHECK(at_level2.each_round_win_counts ==
          (std::map<std::string, int>{{"0", 2}}));
    REQUIRE(service.save_profile(at_level2).ok());

    const dp::ProfileLoadResult loaded = service.load_profile();
    REQUIRE(loaded.usable());
    CHECK(loaded.status == ds::LoadStatus::Loaded);
    CHECK(loaded.value == at_level2);

    sr::SearchRuntime reloaded;
    const sr::ImportReport reload_report = reloaded.import_profile(loaded.value);
    CHECK(!reload_report.game_level_clamped);
    CHECK(!reload_report.round_index_clamped);
    CHECK_EQ(reloaded.state().game_level, 2);
    CHECK_EQ(reloaded.state().level_win_count, 0);
    CHECK_EQ(reloaded.state().current_round_index, 0);
    CHECK(reloaded.state().owns_key_item("KEY_SILVER"));
    CHECK(!reloaded.state().owns_key_item("KEY_GOLD"));
    CHECK(reloaded.progress().wins_total == 2);

    // Round sync bounds leave state unchanged; level 2 requires 1 win + GOLD.
    CHECK(!reloaded.sync_round_from_level(-1));
    CHECK(!reloaded.sync_round_from_level(99));
    CHECK_EQ(reloaded.state().current_round_index, 0);
    CHECK(reloaded.sync_round_from_level(1));
    CHECK_EQ(reloaded.state().current_round_index, 1);
    CHECK_EQ(reloaded.record_level_win().level_win_count, 1);
    search::LevelAdvanceCheck check = reloaded.check_level_advance();
    CHECK(!check.can_advance);
    CHECK(check.reason == search::LevelAdvanceDeny::MissingKeyItem);
    CHECK(contains_sv(check.missing_key_items, "KEY_GOLD"));
    CHECK(reloaded.grant_key_item("KEY_GOLD").granted);
    check = reloaded.check_level_advance();
    CHECK(check.can_advance);
    CHECK_EQ(check.next_level, 3);
    const search::LevelAdvanceResult to_three = reloaded.advance_level();
    CHECK(to_three.ok);
    CHECK_EQ(to_three.from_level, 2);
    CHECK_EQ(to_three.to_level, 3);
    CHECK(to_three.lost_key_items ==
          (std::vector<std::string_view>{"KEY_SILVER", "KEY_GOLD"}));

    const ds::ProfileSave at_level3 = reloaded.export_profile();
    CHECK_EQ(at_level3.game_level, 3);
    CHECK(at_level3.owned_key_item_ids.empty());
    CHECK(contains_str(at_level3.ever_acquired_key_item_ids, "KEY_SILVER"));
    CHECK(contains_str(at_level3.ever_acquired_key_item_ids, "KEY_GOLD"));
    CHECK(at_level3.each_round_win_counts ==
          (std::map<std::string, int>{{"0", 2}, {"1", 1}}));
    REQUIRE(service.save_profile(at_level3).ok());
    const dp::ProfileLoadResult loaded3 = service.load_profile();
    REQUIRE(loaded3.usable());
    CHECK(loaded3.value == at_level3);

    sr::SearchRuntime reloaded3;
    reloaded3.import_profile(loaded3.value);
    CHECK_EQ(reloaded3.state().game_level, 3);
    CHECK(!reloaded3.state().owns_key_item("KEY_SILVER"));
    CHECK(!reloaded3.state().owns_key_item("KEY_GOLD"));
    CHECK(reloaded3.export_profile() == at_level3);
    CHECK(reloaded3.progress().wins_total == 3);
}

// ===========================================================================
// 5. Boot harness persistence replay determinism (real converted data)
// ===========================================================================

TEST_CASE("p20_edge.boot_harness_persistence_replay_deterministic") {
    std::vector<bh::Scenario> scenarios;
    std::string error;
    REQUIRE(bh::load_scenarios_from_repo(kRepoRoot, &scenarios, &error));
    const bh::Scenario* found = bh::find_scenario(scenarios, "replay_boot_flow");
    REQUIRE(found != nullptr);
    const bh::Scenario scenario = *found;

    TempDir tmp("boot_harness");
    bh::BootHarnessOptions options;
    options.repo_root = kRepoRoot;
    options.fresh = true;
    options.write_outputs = true;
    options.emit_snapshots = false;
    options.use_persistence_boot_save = true;
    options.scenario = "replay_boot_flow";
    options.scenarios = {scenario};

    options.output_dir = tmp.sub("run1");
    const bh::BootHarnessResult first = bh::run_boot_harness(options);
    options.output_dir = tmp.sub("run2");
    const bh::BootHarnessResult second = bh::run_boot_harness(options);

    CHECK(first.ok);
    CHECK_EQ(first.error, std::string(""));
    CHECK(second.ok);
    CHECK_EQ(second.error, std::string(""));
    REQUIRE(first.ok && second.ok);
    CHECK_EQ(first.scenario, std::string("replay_boot_flow"));
    CHECK_EQ(first.result, std::string("quit"));
    CHECK_EQ(first.final_state, std::string("title"));
    CHECK_EQ(first.save_mode, std::string("persistence"));
    CHECK_EQ(first.active_language, std::string("en"));
    CHECK(first.title_continue_enabled);
    CHECK_EQ(first.system_save_sha256.size(), static_cast<std::size_t>(64));
    CHECK(first.system_save_present);
    // The replay scenario enters pause/settings but never confirms a settings
    // change, so only the system save is materialised.
    CHECK(!first.settings_save_present);
    CHECK(first.settings_save_sha256.empty());
    CHECK_EQ(first.settings_save_bytes, static_cast<std::size_t>(0));
    CHECK(!first.state_sequence.empty());
    CHECK_EQ(first.state_sequence.front(), std::string("boot_checks"));
    CHECK(contains_str(first.state_sequence, "title"));
    CHECK(contains_str(first.state_sequence, "pause"));
    CHECK(contains_str(first.state_sequence, "settings"));

    // Two independently materialised persistence runs must be byte-identical
    // (trace text, digest, tick budget, state sequence, generated saves).
    CHECK_EQ(first.trace_sha256.size(), static_cast<std::size_t>(64));
    CHECK_EQ(first.trace_sha256, second.trace_sha256);
    CHECK_EQ(first.trace_text, second.trace_text);
    CHECK_EQ(first.trace_records, second.trace_records);
    CHECK_EQ(first.trace_lines, second.trace_lines);
    CHECK_EQ(first.ticks, second.ticks);
    CHECK_EQ(first.last_tick, second.last_tick);
    CHECK(first.state_sequence == second.state_sequence);
    CHECK_EQ(first.system_save_sha256, second.system_save_sha256);
    CHECK_EQ(first.settings_save_sha256, second.settings_save_sha256);
    CHECK_EQ(first.system_save_bytes, second.system_save_bytes);
    CHECK_EQ(first.settings_save_bytes, second.settings_save_bytes);
    CHECK_EQ(first.golden_text, second.golden_text);

    // Trace envelope sanity (canonical dg-parity-trace-v1 JSONL, header first,
    // summary last, deterministic tick order).
    const std::vector<std::string> lines = split_lines(first.trace_text);
    REQUIRE(lines.size() >= 2);
    CHECK_EQ(static_cast<int>(lines.size()), first.trace_lines);
    CHECK_EQ(static_cast<int>(lines.size()), first.trace_records);
    CHECK_EQ(top_level_type(lines.front()), std::string("header"));
    CHECK(contains_text(lines.front(), "\"schema\":\"dg-parity-trace-v1\""));
    CHECK(contains_text(lines.front(), "\"source\":\"port\""));
    CHECK(contains_text(lines.front(), "\"tick_rate\":60"));
    CHECK(contains_text(lines.front(), "\"scenario\":\"replay_boot_flow\""));
    CHECK_EQ(top_level_type(lines.back()), std::string("summary"));
    CHECK(contains_text(lines.back(), "\"result\":\"quit\""));
    CHECK(contains_text(lines.back(), "\"counters\":{"));
    CHECK(contains_text(first.trace_text, "\"type\":\"state\""));
    CHECK(contains_text(first.trace_text, "\"type\":\"save\""));

    // Written outputs under each run directory match the in-memory results.
    CHECK_EQ(read_bytes(tmp.sub("run1") + "/trace.jsonl"), first.trace_text);
    CHECK_EQ(read_bytes(tmp.sub("run2") + "/trace.jsonl"), second.trace_text);
    CHECK_EQ(read_bytes(tmp.sub("run1") + "/golden.txt"), first.golden_text);
    CHECK_EQ(read_bytes(tmp.sub("run2") + "/golden.txt"), second.golden_text);
    const std::string summary1 = read_bytes(tmp.sub("run1") + "/summary.json");
    const std::string summary2 = read_bytes(tmp.sub("run2") + "/summary.json");
    CHECK(contains_text(summary1, "\"schema\":\"dgps4.boot_harness_summary/1\""));
    CHECK(contains_text(summary1, "\"trace_sha256\":\"" + first.trace_sha256 + "\""));
    CHECK(contains_text(summary2, "\"trace_sha256\":\"" + second.trace_sha256 + "\""));
    CHECK(contains_text(summary1, "\"system_present\":true"));
    CHECK(contains_text(summary1, "\"settings_present\":false"));
}
