#include "ps4_app/bcs_persistence.h"

#include <cmath>
#include <cstddef>
#include <cstdint>
#include <limits>
#include <string>
#include <utility>
#include <vector>

#include "dg/save/error.hpp"
#include "dg/save/gvas.hpp"
#include "dg/save/save_io.hpp"

namespace dg::ps4app {

namespace {

using dg::save::ErrorCode;
using dg::save::Result;

bool ends_with_sav(const std::string& name) {
  if (name.size() < 4) return false;
  const std::string tail = name.substr(name.size() - 4);
  char c0 = tail[0];
  char c1 = tail[1];
  char c2 = tail[2];
  char c3 = tail[3];
  auto lower = [](char c) {
    return (c >= 'A' && c <= 'Z') ? static_cast<char>(c - 'A' + 'a') : c;
  };
  return lower(c0) == '.' && lower(c1) == 's' && lower(c2) == 'a' &&
         lower(c3) == 'v';
}

// Strict canonical decimal int32 token (optional leading '-'; no spaces).
bool parse_i32_token(const std::string& token, int32_t& out) {
  if (token.empty()) return false;
  size_t i = 0;
  bool negative = false;
  if (token[0] == '-') {
    negative = true;
    i = 1;
    if (i >= token.size()) return false;
  }
  if (token.size() - i > 10) return false;
  int64_t value = 0;
  for (; i < token.size(); ++i) {
    const char c = token[i];
    if (c < '0' || c > '9') return false;
    value = value * 10 + (c - '0');
  }
  if (negative) value = -value;
  if (value < std::numeric_limits<int32_t>::min() ||
      value > std::numeric_limits<int32_t>::max()) {
    return false;
  }
  out = static_cast<int32_t>(value);
  return true;
}

bool parse_u64_token(const std::string& token, uint64_t& out) {
  if (token.empty() || token.size() > 20) return false;
  uint64_t value = 0;
  for (char c : token) {
    if (c < '0' || c > '9') return false;
    const uint64_t digit = static_cast<uint64_t>(c - '0');
    if (value > (std::numeric_limits<uint64_t>::max() - digit) / 10u) return false;
    value = value * 10u + digit;
  }
  out = value;
  return true;
}

// BCS string sentinel "" <-> "None" (a46 mapping audit).
std::string bcs_to_profile_token(const std::string& text) {
  return text == "None" ? std::string() : text;
}

std::string profile_to_bcs_token(const std::string& text) {
  return text.empty() ? std::string("None") : text;
}

bool fill_int_vec(const std::vector<std::string>& tokens,
                  std::vector<int32_t>* out, const char* field,
                  std::string* error) {
  out->clear();
  out->reserve(tokens.size());
  for (const std::string& token : tokens) {
    int32_t value = 0;
    if (!parse_i32_token(token, value)) {
      *error = std::string("BCS_SaveGame.") + field +
               " has non-integer token '" + token + "'";
      return false;
    }
    out->push_back(value);
  }
  return true;
}

bool fill_int_map(const std::map<std::string, int>& in,
                  dg::save::BcsMap<int32_t, int32_t>* out, const char* field,
                  std::string* error) {
  out->clear();
  for (const auto& kv : in) {
    int32_t key = 0;
    if (!parse_i32_token(kv.first, key)) {
      *error = std::string("BCS_SaveGame.") + field +
               " has non-integer key '" + kv.first + "'";
      return false;
    }
    out->set(key, static_cast<int32_t>(kv.second));
  }
  return true;
}

std::vector<std::string> int_vec_to_tokens(const std::vector<int32_t>& in) {
  std::vector<std::string> out;
  out.reserve(in.size());
  for (int32_t value : in) out.push_back(std::to_string(value));
  return out;
}

std::map<std::string, int> int_map_to_strings(
    const dg::save::BcsMap<int32_t, int32_t>& in) {
  std::map<std::string, int> out;
  for (const auto& kv : in.entries) {
    out[std::to_string(kv.first)] = static_cast<int>(kv.second);
  }
  return out;
}

dg::save::ProfileSave profile_from_bcs(const dg::save::BcsSaveGame& game) {
  dg::save::ProfileSave p = dg::save::default_profile_save();
  p.last_saved_time =
      game.last_saved_time != 0 ? std::to_string(game.last_saved_time) : "";
  p.clear_round_index = game.clear_round_index;
  p.game_level = game.game_level;
  p.player_level = game.player_level;
  p.level_win_count = game.level_win_count;
  p.coins = game.coins;
  p.total_xp = game.total_xp;
  p.one_night_count = game.one_night_count;
  p.run_alcohol_consumed = static_cast<double>(game.run_alcohol_consumed);

  p.unlocked_drink_ids = int_vec_to_tokens(game.unlocked_drink_ids);
  p.current_skill_item_ids = int_vec_to_tokens(game.current_skill_item_ids);
  p.achieved_ending_ids = int_vec_to_tokens(game.achieved_ending_ids);
  p.ending_ids_reached_this_run =
      int_vec_to_tokens(game.ending_ids_reached_this_run);
  p.skill_item_ranks = int_map_to_strings(game.skill_item_ranks);
  p.seen_skill_ranks = int_map_to_strings(game.seen_skill_ranks);
  p.each_round_win_counts = int_map_to_strings(game.each_round_win_counts);

  p.acquired_tip_ids = game.acquired_tip_ids;
  p.read_tip_ids = game.read_tip_ids;
  p.seen_painting_ids = game.seen_painting_ids;
  p.owned_key_item_ids = game.owned_key_item_ids;
  p.ever_acquired_key_item_ids = game.ever_acquired_key_item_ids;
  p.pending_next_round_soul_ids = game.pending_next_round_soul_ids;
  p.recent_acquired_soul_ids = game.recent_acquired_soul_ids;
  p.acquired_soul_counts.clear();
  for (const auto& kv : game.acquired_soul_counts.entries) {
    p.acquired_soul_counts[kv.first] = static_cast<int>(kv.second);
  }

  p.has_seen_fam_rule_suggest = game.has_seen_fam_rule_suggest;
  p.has_seen_drink_deck_help = game.has_seen_drink_deck_help;
  p.has_seen_first_play_help = game.has_seen_first_play_help;
  p.has_seen_level_help = game.has_seen_level_help;
  p.has_seen_fam_trick_help = game.has_seen_fam_trick_help;
  p.has_acquired_rabbit_memo = game.has_acquired_rabbit_memo;
  p.has_pressed_challenge_button = game.has_pressed_challenge_button;
  p.has_won_against_fam = game.has_won_against_fam;
  p.bar_drink_bonus_pending = game.bar_drink_bonus_pending;
  p.fam_room_morning_talk_pending = game.fam_room_morning_talk_pending;
  p.fam_in_room = game.fam_in_room;

  const dg::save::BcsSearchSaveState& src = game.search_state;
  dg::save::SearchState& dst = p.search;
  dst.in_progress = src.in_progress;
  dst.win = src.win;
  dst.player_alcohol = static_cast<double>(src.player_alcohol);
  dst.fam_alcohol = static_cast<double>(src.fam_alcohol);
  dst.remaining_search_count = src.remaining_search_count;
  dst.max_search_count = src.max_search_count;
  dst.lock_drink.clear();  // clean-room-only field, no native BCS property
  dst.reset_glass_location = false;
  dst.soul_assignments.clear();
  for (const auto& item : src.soul_assignments) {
    dg::save::SoulAssignment out;
    out.spot_id = bcs_to_profile_token(item.spot_name);
    out.soul_id = bcs_to_profile_token(item.soul_id);
    dst.soul_assignments.push_back(std::move(out));
  }
  dst.rabbit_spot_name = bcs_to_profile_token(src.rabbit_spot_name);
  dst.rabbit_found = src.rabbit_found;
  dst.rabbit_assignments.clear();
  for (const auto& item : src.rabbit_assignments) {
    dg::save::RabbitAssignment out;
    out.spot_name = bcs_to_profile_token(item.spot_name);
    out.memo_id = bcs_to_profile_token(item.memo_id);
    out.face_down = !item.found;  // bFound = !bFaceDown (documented mapping)
    dst.rabbit_assignments.push_back(std::move(out));
  }
  dst.fam_room_documents_read = src.fam_room_documents_read;
  dst.bar_drink_used = src.bar_drink_used;
  return p;
}

bool apply_profile_to_bcs(const dg::save::ProfileSave& p,
                          dg::save::BcsSaveGame& game, bool fresh,
                          std::string* error) {
  if (!p.last_saved_time.empty()) {
    uint64_t ticks = 0;
    if (parse_u64_token(p.last_saved_time, ticks)) game.last_saved_time = ticks;
  }
  game.clear_round_index = p.clear_round_index;
  if (p.game_level > 0) {
    game.game_level = p.game_level;
  } else if (fresh) {
    game.game_level = 1;
  }
  if (p.player_level > 0) {
    game.player_level = p.player_level;
  } else if (fresh) {
    game.player_level = 1;
  }
  game.level_win_count = p.level_win_count;
  game.coins = p.coins;
  game.total_xp = p.total_xp;
  game.one_night_count = p.one_night_count;
  game.run_alcohol_consumed =
      static_cast<int32_t>(std::llround(p.run_alcohol_consumed));

  game.has_seen_fam_rule_suggest = p.has_seen_fam_rule_suggest;
  game.has_seen_drink_deck_help = p.has_seen_drink_deck_help;
  game.has_seen_first_play_help = p.has_seen_first_play_help;
  game.has_seen_level_help = p.has_seen_level_help;
  game.has_seen_fam_trick_help = p.has_seen_fam_trick_help;
  game.has_acquired_rabbit_memo = p.has_acquired_rabbit_memo;
  game.has_pressed_challenge_button = p.has_pressed_challenge_button;
  game.has_won_against_fam = p.has_won_against_fam;
  game.bar_drink_bonus_pending = p.bar_drink_bonus_pending;
  game.fam_room_morning_talk_pending = p.fam_room_morning_talk_pending;
  game.fam_in_room = p.fam_in_room;

  if (!fill_int_vec(p.unlocked_drink_ids, &game.unlocked_drink_ids,
                    "UnlockedDrinkIDs", error) ||
      !fill_int_vec(p.current_skill_item_ids, &game.current_skill_item_ids,
                    "CurrentSkillItemIDs", error) ||
      !fill_int_vec(p.achieved_ending_ids, &game.achieved_ending_ids,
                    "AchievedEndingIDs", error) ||
      !fill_int_vec(p.ending_ids_reached_this_run,
                    &game.ending_ids_reached_this_run,
                    "EndingIDsReachedThisRun", error) ||
      !fill_int_map(p.skill_item_ranks, &game.skill_item_ranks,
                    "SkillItemRanks", error) ||
      !fill_int_map(p.seen_skill_ranks, &game.seen_skill_ranks,
                    "SeenSkillRanks", error) ||
      !fill_int_map(p.each_round_win_counts, &game.each_round_win_counts,
                    "EachRoundWinCounts", error)) {
    return false;
  }

  game.acquired_tip_ids = p.acquired_tip_ids;
  game.read_tip_ids = p.read_tip_ids;
  game.seen_painting_ids = p.seen_painting_ids;
  game.owned_key_item_ids = p.owned_key_item_ids;
  game.ever_acquired_key_item_ids = p.ever_acquired_key_item_ids;
  game.pending_next_round_soul_ids = p.pending_next_round_soul_ids;
  game.recent_acquired_soul_ids = p.recent_acquired_soul_ids;
  game.acquired_soul_counts.clear();
  for (const auto& kv : p.acquired_soul_counts) {
    game.acquired_soul_counts.set(kv.first, static_cast<int32_t>(kv.second));
  }

  const dg::save::SearchState& src = p.search;
  dg::save::BcsSearchSaveState& dst = game.search_state;
  dst.in_progress = src.in_progress;
  dst.win = src.win;
  dst.player_alcohol = static_cast<int32_t>(std::llround(src.player_alcohol));
  dst.fam_alcohol = static_cast<int32_t>(std::llround(src.fam_alcohol));
  dst.remaining_search_count = src.remaining_search_count;
  dst.max_search_count = src.max_search_count;
  dst.rabbit_spot_name = profile_to_bcs_token(src.rabbit_spot_name);
  dst.rabbit_found = src.rabbit_found;
  dst.fam_room_documents_read = src.fam_room_documents_read;
  dst.bar_drink_used = src.bar_drink_used;
  dst.soul_assignments.clear();
  for (const auto& s : src.soul_assignments) {
    dg::save::BcsSearchSavedSoulAssignment item;
    item.spot_name = profile_to_bcs_token(s.spot_id);
    item.soul_id = profile_to_bcs_token(s.soul_id);
    dst.soul_assignments.push_back(std::move(item));
  }
  dst.rabbit_assignments.clear();
  for (const auto& r : src.rabbit_assignments) {
    dg::save::BcsSearchSavedRabbitAssignment item;
    item.spot_name = profile_to_bcs_token(r.spot_name);
    item.memo_id = profile_to_bcs_token(r.memo_id);
    item.found = !r.face_down;
    dst.rabbit_assignments.push_back(std::move(item));
  }
  return true;
}

}  // namespace

BcsPersistence::BcsPersistence(dg::save::BcsPaths paths)
    : paths_(std::move(paths)) {}

dg::save::BcsPaths BcsPersistence::resolve_paths(
    const std::string& save_root_override) {
  if (!save_root_override.empty()) {
    return dg::save::bcs_paths_for_ps4(save_root_override);
  }
  return dg::save::default_bcs_paths();
}

void BcsPersistence::legacy_scan() {
  legacy_scan_detail_.clear();
  const std::string& legacy = paths_.legacy_save_root;
  if (legacy.empty()) return;
  // Copy-only legacy top-level *.sav scan into a missing active root.  On the
  // PS4 path layout (bcs_paths_for_ps4) legacy_save_root is <save_root>/save,
  // a child of the active root, so when the active root exists this scan is a
  // no-op (DGRS files under save/ are left untouched and ignored).  Real
  // DGRS->BCS migration for the nested PS4 layout is console-PENDING; this
  // scan only handles sibling legacy directories (e.g. Windows default paths).
  if (dg::save::directory_exists(paths_.save_root)) return;
  if (!dg::save::directory_exists(legacy)) return;
  const dg::save::DirectoryListResult listed = dg::save::list_directory(legacy);
  if (!listed.ok()) {
    legacy_scan_detail_ = "legacy scan skipped: " + listed.detail;
    return;
  }
  std::vector<std::string> copied;
  std::string failure;
  for (const std::string& name : listed.names) {
    if (!ends_with_sav(name)) continue;
    const std::string src = dg::save::join_path(legacy, name);
    const std::string dst = dg::save::join_path(paths_.save_root, name);
    const dg::save::FileReadResult rd = dg::save::read_file(src);
    if (!rd.ok()) {
      failure = "read " + src + ": " + rd.detail;
      break;
    }
    const Result<void> wr = dg::save::atomic_write_file(dst, rd.bytes);
    if (!wr.ok()) {
      failure = "copy " + name + ": " + wr.error().message;
      break;
    }
    copied.push_back(dst);
  }
  if (!failure.empty()) {
    for (const std::string& dst : copied) (void)dg::save::remove_file(dst);
    (void)dg::save::remove_directory(paths_.save_root);
    legacy_scan_detail_ = "legacy scan rolled back: " + failure;
    return;
  }
  if (!copied.empty()) {
    legacy_scan_detail_ = "copied " + std::to_string(copied.size()) +
                          " legacy .sav file(s) from " + legacy;
  }
}

bool BcsPersistence::ensure_system_file(std::string* detail) {
  if (has_system_file_) return true;
  dg::save::BcsSystemSaveFile file;
  file.header = dg::save::default_gvas_header();
  file.data.save_data_version = dg::save::kFreshBcsSystemSaveDataVersion;
  file.data.culture_name = dg::save::kFreshBcsSystemCulture;
  const Result<std::string> encoded = dg::save::save_bcs_system_save_file(file);
  if (!encoded.ok()) {
    if (detail != nullptr) *detail = encoded.error().message;
    return false;
  }
  const Result<void> wr =
      dg::save::atomic_write_file(paths_.system_data_path(), encoded.value());
  if (!wr.ok()) {
    if (detail != nullptr) *detail = wr.error().message;
    return false;
  }
  system_file_ = file;
  has_system_file_ = true;
  culture_name_ = file.data.culture_name;
  return true;
}

bool BcsPersistence::ensure_settings_file(std::string* detail) {
  if (has_ini_) return true;
  const std::string bytes = dg::save::fresh_bcs_game_user_settings_ini_bytes();
  const Result<void> wr =
      dg::save::atomic_write_file(paths_.game_user_settings_ini, bytes);
  if (!wr.ok()) {
    if (detail != nullptr) *detail = wr.error().message;
    return false;
  }
  const Result<dg::save::IniDocument> doc = dg::save::IniDocument::parse(bytes);
  if (!doc.ok()) {
    if (detail != nullptr) *detail = doc.error().message;
    return false;
  }
  const Result<dg::save::BcsGameUserSettings> typed =
      dg::save::bcs_game_user_settings_from_ini(doc.value());
  if (!typed.ok()) {
    if (detail != nullptr) *detail = typed.error().message;
    return false;
  }
  ini_doc_ = doc.value();
  settings_ = typed.value();
  has_ini_ = true;
  return true;
}

bool BcsPersistence::open(std::string* error) {
  if (opened_) return true;
  auto fail = [&](const std::string& detail) {
    if (error != nullptr) *error = detail;
    return false;
  };
  if (paths_.save_root.empty()) return fail("BCS save root is empty");
  if (paths_.game_user_settings_ini.empty()) {
    return fail("BCS GameUserSettings.ini path is empty");
  }

  legacy_scan();

  // SystemData.sav: valid existing file is kept byte-identical; missing or
  // corrupt file is replaced with the fresh original writer values (v1/en).
  system_present_ = false;
  has_system_file_ = false;
  system_file_ = dg::save::BcsSystemSaveFile{};
  {
    const dg::save::FileReadResult rd =
        dg::save::read_file(paths_.system_data_path());
    if (rd.ok()) {
      system_present_ = true;
      const Result<dg::save::BcsSystemSaveFile> parsed =
          dg::save::load_bcs_system_save_file(rd.bytes);
      if (parsed.ok()) {
        has_system_file_ = true;
        system_file_ = parsed.value();
        culture_name_ = system_file_.data.culture_name;
      }
    }
    if (!has_system_file_) {
      std::string detail;
      if (!ensure_system_file(&detail)) {
        return fail("SystemData.sav recovery write failed: " + detail);
      }
    }
  }

  // GameUserSettings.ini: valid existing document is kept byte-identical;
  // missing/damaged file is replaced with the live original template.
  ini_present_ = false;
  ini_recovered_ = false;
  has_ini_ = false;
  {
    const dg::save::FileReadResult rd =
        dg::save::read_file(paths_.game_user_settings_ini);
    if (rd.ok()) {
      ini_present_ = true;
      const Result<dg::save::IniDocument> parsed =
          dg::save::IniDocument::parse(rd.bytes);
      if (parsed.ok()) {
        std::vector<std::string> unknown_keys;
        const Result<dg::save::BcsGameUserSettings> typed =
            dg::save::bcs_game_user_settings_from_ini(parsed.value(),
                                                      &unknown_keys);
        if (typed.ok()) {
          ini_doc_ = parsed.value();
          settings_ = typed.value();
          has_ini_ = true;
        }
      }
    }
    if (!has_ini_) {
      ini_recovered_ = ini_present_;
      std::string detail;
      if (!ensure_settings_file(&detail)) {
        return fail("GameUserSettings.ini recovery write failed: " + detail);
      }
    }
  }

  // GameData.sav: only a file accepted by the recovered tolerant loader
  // counts as an existing save; corrupt/missing files leave has_game_save
  // false and are left untouched until an explicit save writes a new file.
  has_game_file_ = false;
  game_file_ = dg::save::BcsSaveGameFile{};
  last_game_bytes_.clear();
  {
    const dg::save::FileReadResult rd =
        dg::save::read_file(paths_.game_data_path());
    if (rd.ok()) {
      const Result<dg::save::BcsSaveGameFile> parsed =
          dg::save::load_bcs_savegame_file(rd.bytes);
      if (parsed.ok()) {
        has_game_file_ = true;
        game_file_ = parsed.value();
        last_game_bytes_ = rd.bytes;
      }
    }
  }

  opened_ = true;
  if (error != nullptr) error->clear();
  return true;
}

Result<void> BcsPersistence::write_game_file(
    const dg::save::BcsSaveGameFile& file, const std::string& bytes) {
  if (paths_.game_data_path().empty()) {
    return Result<void>::failure(ErrorCode::IoError,
                                 "GameData.sav path is empty");
  }
  const Result<void> wr =
      dg::save::atomic_write_file(paths_.game_data_path(), bytes);
  if (!wr.ok()) {
    return Result<void>::failure(wr.error().code,
                                 "write GameData.sav: " + wr.error().message);
  }
  game_file_ = file;
  last_game_bytes_ = bytes;
  has_game_file_ = true;
  return Result<void>::success();
}

Result<void> BcsPersistence::save_profile(const dg::save::ProfileSave& profile) {
  if (!opened_) {
    return Result<void>::failure(ErrorCode::IoError,
                                 "BcsPersistence::save_profile before open()");
  }
  std::string detail;
  if (!ensure_system_file(&detail)) {
    return Result<void>::failure(ErrorCode::IoError,
                                 "SystemData.sav: " + detail);
  }
  if (!ensure_settings_file(&detail)) {
    return Result<void>::failure(ErrorCode::IoError,
                                 "GameUserSettings.ini: " + detail);
  }
  if (paths_.game_data_path().empty()) {
    return Result<void>::failure(ErrorCode::IoError,
                                 "GameData.sav path is empty");
  }
  const bool fresh = !has_game_file_;
  dg::save::BcsSaveGameFile file =
      fresh ? dg::save::BcsSaveGameFile{} : game_file_;
  if (fresh) {
    file.header = dg::save::default_gvas_header();
    file.game.save_data_version = dg::save::kFreshBcsSaveGameDataVersion;
  }
  std::string map_error;
  if (!apply_profile_to_bcs(profile, file.game, fresh, &map_error)) {
    return Result<void>::failure(ErrorCode::ValidationFailed, map_error);
  }
  Result<std::string> encoded = dg::save::save_bcs_savegame_file(file);
  if (!encoded.ok()) {
    return Result<void>::failure(encoded.error().code,
                                 "GameData.sav encode: " +
                                     encoded.error().message);
  }
  if (has_game_file_ && encoded.value() == last_game_bytes_) {
    return Result<void>::success();
  }
  std::string bytes = encoded.take();
  return write_game_file(file, bytes);
}

BcsProfileLoadResult BcsPersistence::load_profile() const {
  BcsProfileLoadResult out;
  if (!has_game_file_) {
    out.value = dg::save::default_profile_save();
    out.usable = false;
    out.detail = "GameData.sav is missing or not a valid BCS_SaveGame";
    return out;
  }
  out.value = profile_from_bcs(game_file_.game);
  out.usable = true;
  return out;
}

Result<void> BcsPersistence::save_challenge(
    const dg::save::ChallengeSave& challenge) {
  if (!opened_) {
    return Result<void>::failure(ErrorCode::IoError,
                                 "BcsPersistence::save_challenge before open()");
  }
  std::string detail;
  if (!ensure_system_file(&detail)) {
    return Result<void>::failure(ErrorCode::IoError,
                                 "SystemData.sav: " + detail);
  }
  if (!ensure_settings_file(&detail)) {
    return Result<void>::failure(ErrorCode::IoError,
                                 "GameUserSettings.ini: " + detail);
  }
  const bool fresh = !has_game_file_;
  dg::save::BcsSaveGameFile file =
      fresh ? dg::save::BcsSaveGameFile{} : game_file_;
  if (fresh) {
    file.header = dg::save::default_gvas_header();
    file.game.save_data_version = dg::save::kFreshBcsSaveGameDataVersion;
  }
  if (!challenge.last_saved_time.empty()) {
    uint64_t ticks = 0;
    if (parse_u64_token(challenge.last_saved_time, ticks)) {
      file.game.last_saved_time = ticks;
    }
  }
  file.game.challenge_max_started_internal_level =
      challenge.max_started_internal_level;
  file.game.challenge_battle_round = challenge.battle_round;
  file.game.challenge_battle_uses_level4 = challenge.battle_uses_level4;
  file.game.challenge_bgm_game_level = challenge.bgm_game_level;
  Result<std::string> encoded = dg::save::save_bcs_savegame_file(file);
  if (!encoded.ok()) {
    return Result<void>::failure(encoded.error().code,
                                 "GameData.sav encode: " +
                                     encoded.error().message);
  }
  if (has_game_file_ && encoded.value() == last_game_bytes_) {
    return Result<void>::success();
  }
  std::string bytes = encoded.take();
  return write_game_file(file, bytes);
}

BcsChallengeLoadResult BcsPersistence::load_challenge() const {
  BcsChallengeLoadResult out;
  out.value = dg::save::default_challenge_save();
  if (!has_game_file_) {
    out.usable = false;
    out.detail = "GameData.sav is missing or not a valid BCS_SaveGame";
    return out;
  }
  const dg::save::BcsSaveGame& game = game_file_.game;
  out.value.last_saved_time =
      game.last_saved_time != 0 ? std::to_string(game.last_saved_time) : "";
  out.value.max_started_internal_level =
      game.challenge_max_started_internal_level;
  out.value.battle_round = game.challenge_battle_round;
  out.value.battle_uses_level4 = game.challenge_battle_uses_level4;
  out.value.bgm_game_level = game.challenge_bgm_game_level;
  out.usable = true;
  return out;
}

Result<void> BcsPersistence::save_settings(
    const dg::save::BcsGameUserSettings& settings) {
  if (!opened_) {
    return Result<void>::failure(ErrorCode::IoError,
                                 "BcsPersistence::save_settings before open()");
  }
  dg::save::IniDocument updated = ini_doc_;
  const Result<void> applied =
      dg::save::apply_bcs_game_user_settings_to_ini(updated, settings, true);
  if (!applied.ok()) {
    return applied;
  }
  const std::string bytes = updated.serialize();
  const Result<void> wr =
      dg::save::atomic_write_file(paths_.game_user_settings_ini, bytes);
  if (!wr.ok()) {
    return Result<void>::failure(wr.error().code,
                                 "write GameUserSettings.ini: " +
                                     wr.error().message);
  }
  ini_doc_ = std::move(updated);
  settings_ = settings;
  has_ini_ = true;
  return Result<void>::success();
}

BcsSettingsLoadResult BcsPersistence::load_settings() const {
  BcsSettingsLoadResult out;
  out.value = settings_;
  out.usable = has_ini_;
  if (!has_ini_) out.detail = "GameUserSettings.ini is not loaded";
  return out;
}

}  // namespace dg::ps4app
