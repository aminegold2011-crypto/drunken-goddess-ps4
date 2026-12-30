// AV cue sequence runtime tests (task p19 helper slice, agent-33).
//
// Exercises the compact p13-derived table (126 scripts / 1782 events / 830
// assets / 42 commands), every recovered command rule vector mirrored from
// tests/gameplay/test_av_cues.py, event evaluation over all scripts, the
// deterministic sequence trace digest, and strict malformed-table rejection.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <map>
#include <set>
#include <sstream>
#include <string>
#include <utility>
#include <vector>

#include "runtime/av_cue_sequence.h"
#include "runtime/sha256.h"
#include "../test_harness.h"

#ifndef DG_AV_CUE_TABLE_PATH
#define DG_AV_CUE_TABLE_PATH "data/av/av_cue_table.json"
#endif

namespace {

using namespace dg::runtime;

struct TableFixture {
  AvCueTable table;
  bool ok = false;
  std::string error;

  TableFixture() {
    ok = AvCueTable::loadFromFile(DG_AV_CUE_TABLE_PATH, &table, &error);
  }
};

const TableFixture& fixture() {
  static TableFixture value;
  return value;
}

const AvCueTable& table() {
  const TableFixture& value = fixture();
  DG_CHECK(value.ok);
  return value.table;
}

bool nullField(const AvCueDecision& decision, const char* key) {
  const AvValue* value = decision.find(key);
  return value != nullptr && value->isNull();
}

std::string read_file(const std::string& path) {
  std::ifstream in(path, std::ios::binary);
  std::ostringstream buffer;
  buffer << in.rdbuf();
  return buffer.str();
}

void replace_once(std::string& text, const std::string& from,
                  const std::string& to) {
  const std::size_t pos = text.find(from);
  DG_CHECK(pos != std::string::npos);
  if (pos != std::string::npos) {
    text.replace(pos, from.size(), to);
  }
}

int count_outcome(
    const std::map<std::pair<std::string, std::string>, int>& counts,
    const std::string& command, const std::string& outcome) {
  const auto it = counts.find({command, outcome});
  return it == counts.end() ? 0 : it->second;
}

DG_TEST(table_loads_counts_and_provenance) {
  const TableFixture& f = fixture();
  DG_CHECK(f.ok);
  if (!f.ok) {
    DG_CHECK(f.error.empty());
    return;
  }
  const AvCueTable& t = table();
  DG_CHECK_EQ(t.schema(), std::string(kAvCueTableSchema));
  DG_CHECK_EQ(t.generator(), std::string("tools/gameplay/gen_av_cue_table.py"));
  DG_CHECK_EQ(t.source().schema, std::string("dgps4.av-cues-recovered/1"));
  DG_CHECK_EQ(t.source().task, std::string("p13"));
  DG_CHECK_EQ(
      t.source().canonicalSha256,
      std::string(
          "25f47d646129ac437d171a33358c6ec7e9cf89024f5481737607dd5f15f73b73"));
  DG_CHECK(t.source().canonicalBytes == 6852781);
  DG_CHECK(t.source().bytes == 6852781);
  DG_CHECK(!t.source().voiceLinkHypothesisNote.empty());

  const AvSummary& s = t.summary();
  DG_CHECK_EQ(s.scriptsTotal, 126);
  DG_CHECK_EQ(s.scriptsWithCueEvents, 106);
  DG_CHECK_EQ(s.scriptsWithoutCueEvents, 20);
  DG_CHECK_EQ(s.cueEventsTotal, 1782);
  DG_CHECK_EQ(s.commandsTotal, 42);
  DG_CHECK_EQ(s.commandsModelled, 22);
  DG_CHECK_EQ(s.commandsRecordedOnly, 20);
  DG_CHECK_EQ(s.assetEntries, 830);
  DG_CHECK_EQ(s.assetRefsTotal, 1521);
  DG_CHECK_EQ(s.branchTrailStepsTotal, 6069);
  DG_CHECK_EQ(static_cast<int>(s.modelledCommands.size()), 22);
  DG_CHECK_EQ(static_cast<int>(s.recordedOnlyCommands.size()), 20);

  DG_CHECK_EQ(static_cast<int>(t.scripts().size()), 126);
  DG_CHECK_EQ(static_cast<int>(t.assets().size()), 830);
  DG_CHECK_EQ(static_cast<int>(t.commands().size()), 42);

  int total_events = 0;
  int total_refs = 0;
  int branch_steps = 0;
  int event_cursor = 0;
  std::set<std::string> node_ids;
  std::map<std::string, int> categories;
  std::map<std::string, int> command_counts;
  for (const AvCueScript& script : t.scripts()) {
    DG_CHECK_EQ(script.firstEvent, event_cursor);
    DG_CHECK_EQ(script.cueEventCount, static_cast<int>(script.events.size()));
    DG_CHECK_EQ(static_cast<int>(script.events.size()),
                static_cast<int>(script.cueEventCount));
    categories[script.category] += 1;
    int script_counts = 0;
    for (const auto& item : script.cueCountsByCommand) {
      script_counts += item.second;
    }
    DG_CHECK_EQ(script_counts, script.cueEventCount);
    for (const AvCueEvent& event : script.events) {
      ++total_events;
      ++event_cursor;
      DG_CHECK(node_ids.insert(event.nodeId).second);
      DG_CHECK(t.findCommand(event.command) != nullptr);
      command_counts[event.command] += 1;
      const AvCommandSemantics* sem = t.findCommand(event.command);
      if (sem != nullptr) {
        DG_CHECK_EQ(event.handlerConfidence, sem->confidence);
      }
      for (const int id : event.assetRefs) {
        DG_CHECK(t.findAsset(id) != nullptr);
        ++total_refs;
      }
      branch_steps += static_cast<int>(event.branchTrail.size());
    }
  }
  DG_CHECK_EQ(total_events, 1782);
  DG_CHECK_EQ(total_refs, 1521);
  DG_CHECK_EQ(branch_steps, 6069);
  DG_CHECK_EQ(node_ids.size(), static_cast<std::size_t>(1782));
  DG_CHECK(s.countsByCommand == command_counts);

  const std::map<std::string, int> expected_categories = {
      {"Battle", 20}, {"Comic", 9},  {"Event", 37}, {"FamAnim", 8},
      {"Menu", 1},    {"Search", 27}, {"Title", 4},  {"Trick", 20},
  };
  DG_CHECK(categories == expected_categories);
  DG_CHECK(t.findScript("cs_battle_bottle_cancel") != nullptr);
  DG_CHECK(t.findScript("nonexistent_script") == nullptr);
  DG_CHECK(t.findAsset(-1) == nullptr);
  DG_CHECK(t.findAsset(830) == nullptr);
  DG_CHECK(t.findCommand("NotACommand") == nullptr);
  DG_CHECK_EQ(command_counts["Dialogue"], 978);
  DG_CHECK_EQ(command_counts["PlaySearchFamAnim"], 309);
  DG_CHECK_EQ(command_counts["PlaySE"], 116);
  DG_CHECK_EQ(command_counts["PlayFamAnim"], 95);
  DG_CHECK_EQ(command_counts["SetBGMVolume"], 59);
  DG_CHECK_EQ(command_counts["DialogueNoVoice"], 42);
  DG_CHECK_EQ(command_counts["PlayBGM"], 38);
  DG_CHECK_EQ(command_counts["StopBGM"], 24);

  const AvCommandSemantics* bgm = t.findCommand("PlayBGM");
  DG_CHECK(bgm != nullptr);
  if (bgm != nullptr) {
    DG_CHECK(bgm->modelled);
    DG_CHECK_EQ(bgm->avKind, std::string("audio"));
    DG_CHECK_EQ(bgm->action, std::string("play"));
    DG_CHECK_EQ(bgm->confidence, std::string("confirmed_exe"));
    DG_CHECK_EQ(bgm->ctor, std::string("0x144d646d0"));
    DG_CHECK_EQ(bgm->execute, std::string("0x144d64890"));
    DG_CHECK_EQ(bgm->rules.size(), static_cast<std::size_t>(5));
    auto fade_it = bgm->defaults.find("FadeInTime");
    DG_CHECK(fade_it != bgm->defaults.end());
    if (fade_it != bgm->defaults.end()) {
      DG_CHECK_NEAR(fade_it->second.asNumber(), 1.0, 1e-12);
    }
  }
  const AvCommandSemantics* show_ending = t.findCommand("ShowEnding");
  DG_CHECK(show_ending != nullptr);
  if (show_ending != nullptr) {
    DG_CHECK(!show_ending->modelled);
    DG_CHECK_EQ(show_ending->confidence,
                std::string("confirmed_exe_ctor_defaults"));
  }
  int modelled_count = 0;
  int recorded_count = 0;
  for (const auto& item : t.commands()) {
    if (item.second.modelled) {
      ++modelled_count;
    } else {
      ++recorded_count;
    }
  }
  DG_CHECK_EQ(modelled_count, 22);
  DG_CHECK_EQ(recorded_count, 20);
}

DG_TEST(asset_catalog_statuses_and_metadata) {
  const AvCueTable& t = table();
  std::map<std::string, int> kinds;
  int loop_waves = 0;
  int wave_assets = 0;
  int prepared_movies = 0;
  int uniform_movies = 0;
  std::map<std::string, int> tag_statuses;
  for (const AvAsset& asset : t.assets()) {
    kinds[asset.kind] += 1;
    if (asset.kind == "audio_wave") {
      ++wave_assets;
      if (asset.boolField("loop", false)) {
        ++loop_waves;
      }
    }
    if (asset.kind == "video_movie") {
      if (asset.has("prepared")) {
        ++prepared_movies;
      }
      if (asset.has("uniform720")) {
        ++uniform_movies;
      }
    }
    if (asset.kind == "fam_gameplay_tag") {
      tag_statuses[asset.status] += 1;
    }
  }
  const std::map<std::string, int> expected_kinds = {
      {"asset_other", 1},          {"audio_sound_cue", 3},
      {"audio_wave", 748},         {"data_asset", 3},
      {"event_script", 5},         {"fam_animation", 25},
      {"fam_gameplay_tag", 16},    {"flipbook", 3},
      {"video_movie", 20},         {"voice_effect_preset_candidates", 1},
      {"voice_key_candidate", 5},
  };
  DG_CHECK(kinds == expected_kinds);
  DG_CHECK_EQ(wave_assets, 748);
  DG_CHECK_EQ(loop_waves, 12);
  DG_CHECK_EQ(prepared_movies, 20);
  DG_CHECK_EQ(uniform_movies, 20);
  DG_CHECK_EQ(tag_statuses["candidates"], 14);
  DG_CHECK_EQ(tag_statuses["resolved"], 2);

  std::map<std::string, int> refs_by_kind;
  std::map<std::string, int> refs_by_status;
  std::map<std::string, int> refs_by_confidence;
  for (const AvCueScript& script : t.scripts()) {
    for (const AvCueEvent& event : script.events) {
      for (const int id : event.assetRefs) {
        const AvAsset* asset = t.findAsset(id);
        DG_CHECK(asset != nullptr);
        if (asset == nullptr) {
          continue;
        }
        refs_by_kind[asset->kind] += 1;
        refs_by_status[asset->status] += 1;
        refs_by_confidence[asset->confidence] += 1;
      }
    }
  }
  const std::map<std::string, int> expected_ref_kinds = {
      {"asset_other", 1},
      {"audio_sound_cue", 6},
      {"audio_wave", 1051},
      {"data_asset", 4},
      {"event_script", 6},
      {"fam_animation", 388},
      {"fam_gameplay_tag", 26},
      {"flipbook", 4},
      {"video_movie", 26},
      {"voice_effect_preset_candidates", 4},
      {"voice_key_candidate", 5},
  };
  const std::map<std::string, int> expected_ref_statuses = {
      {"candidates", 26},
      {"path_only_unresolved_hash", 1},
      {"resolved", 1489},
      {"unresolved", 5},
  };
  const std::map<std::string, int> expected_ref_confidence = {
      {"blocker", 6},
      {"confirmed_asset", 597},
      {"context_dependent", 30},
      {"hypothesis_name_convention", 888},
  };
  DG_CHECK(refs_by_kind == expected_ref_kinds);
  DG_CHECK(refs_by_status == expected_ref_statuses);
  DG_CHECK(refs_by_confidence == expected_ref_confidence);
  DG_CHECK(t.summary().assetRefsByKind == expected_ref_kinds);
  DG_CHECK(t.summary().assetRefsByStatus == expected_ref_statuses);

  // Sound cue members and hashes.
  int sound_cue_count = 0;
  int member_count = 0;
  bool found_count_up = false;
  for (const AvAsset& asset : t.assets()) {
    if (asset.kind != "audio_sound_cue") {
      continue;
    }
    ++sound_cue_count;
    const std::vector<AvValue>* members = asset.members();
    DG_CHECK(members != nullptr);
    if (members == nullptr) {
      continue;
    }
    member_count += static_cast<int>(members->size());
    for (const AvValue& member : *members) {
      DG_CHECK(member.isObject());
      const AvValue* name = member.find("asset_name");
      const AvValue* sha = member.find("sha256");
      const AvValue* logical = member.find("logical_path");
      DG_CHECK(name != nullptr && name->isString());
      DG_CHECK(sha != nullptr && sha->isString() &&
               sha->asString().size() == 64);
      DG_CHECK(logical != nullptr && logical->isString());
    }
    if (asset.logicalPath ==
        "/Game/Bacchus/Audio/SE/SoundCue/SC_MainGame_Board_Count_Up") {
      found_count_up = true;
      DG_CHECK_EQ(static_cast<int>(members->size()), 9);
      for (std::size_t i = 0; i < members->size(); ++i) {
        const AvValue* name = (*members)[i].find("asset_name");
        DG_CHECK(name != nullptr);
        if (name != nullptr) {
          DG_CHECK_EQ(name->asString(),
                      std::string("Baccuhs_NumberUp_") +
                          std::to_string(i + 1));
        }
      }
      const AvValue* switches = asset.find("cue_switch_params");
      DG_CHECK(switches != nullptr && switches->isArray() &&
               switches->arrayItems().size() == 1 &&
               switches->arrayItems()[0].asString() == "Index");
    }
  }
  DG_CHECK_EQ(sound_cue_count, 3);
  DG_CHECK_EQ(member_count, 11);
  DG_CHECK(found_count_up);

  // Video metadata retained (prepared + uniform720).
  bool found_movie = false;
  for (const AvAsset& asset : t.assets()) {
    if (asset.kind != "video_movie") {
      continue;
    }
    const AvValue* prepared = asset.find("prepared");
    const AvValue* uniform = asset.find("uniform720");
    DG_CHECK(prepared != nullptr && uniform != nullptr);
    if (prepared != nullptr && prepared->isObject()) {
      const AvValue* sha = prepared->find("sha256");
      DG_CHECK(sha != nullptr && sha->isString() &&
               sha->asString().size() == 64);
    }
    if (!found_movie) {
      found_movie = true;
      DG_CHECK(asset.stringField("asset_name").size() > 0);
    }
  }
  DG_CHECK(found_movie);

  // Voice auto-link metadata preserved for hypothesis-labelled voice waves.
  const AvAsset* voice = nullptr;
  for (const AvAsset& asset : t.assets()) {
    if (asset.logicalPath ==
        "/Game/Bacchus/Audio/Voice/BATTLE_B-CANCEL_PHASE000_000") {
      voice = &asset;
      break;
    }
  }
  DG_CHECK(voice != nullptr);
  if (voice != nullptr) {
    DG_CHECK_EQ(voice->status, std::string("resolved"));
    DG_CHECK_EQ(voice->confidence, std::string("hypothesis_name_convention"));
    DG_CHECK_EQ(voice->role, std::string("voice_auto_text_key"));
    DG_CHECK(!voice->boolField("loop", true));
    DG_CHECK_EQ(static_cast<int>(voice->numberField("duration_ms")), 827);
    DG_CHECK_EQ(voice->stringField("fragment_path"),
                std::string("audio/voice/battle_b-cancel_phase000_000"));
    const AvValue* link = voice->find("voice_link");
    DG_CHECK(link != nullptr && link->isObject());
    if (link != nullptr && link->isObject()) {
      const AvValue* key = link->find("text_key");
      const AvValue* conf = link->find("confidence");
      DG_CHECK(key != nullptr && key->isString() &&
               key->asString() == "BATTLE_B-CANCEL_PHASE000_000");
      DG_CHECK(conf != nullptr && conf->isString() &&
               conf->asString() == "hypothesis_name_convention");
    }
  }
  const AvAsset* ls = nullptr;
  for (const AvAsset& asset : t.assets()) {
    if (asset.kind == "asset_other") {
      ls = &asset;
      break;
    }
  }
  DG_CHECK(ls != nullptr);
  if (ls != nullptr) {
    DG_CHECK_EQ(ls->logicalPath,
                std::string("/Game/Bacchus/Art/LevelSequence/LS_PukePlayer"));
    DG_CHECK_EQ(ls->status, std::string("path_only_unresolved_hash"));
    DG_CHECK_EQ(ls->confidence, std::string("blocker"));
  }
  int voice_candidates = 0;
  for (const AvAsset& asset : t.assets()) {
    if (asset.kind == "voice_key_candidate") {
      ++voice_candidates;
      DG_CHECK_EQ(asset.status, std::string("unresolved"));
      DG_CHECK_EQ(asset.confidence, std::string("blocker"));
    }
  }
  DG_CHECK_EQ(voice_candidates, 5);
}

DG_TEST(rule_vectors_bgm_se_stop_volume) {
  // PlayBGM
  AvCueDecision p = selectPlayBgm();
  DG_CHECK_EQ(p.outcome(), std::string("play_bgm"));
  DG_CHECK_NEAR(p.numberField("fade_in_effective"), 1.0, 1e-12);
  DG_CHECK_NEAR(p.numberField("fade_out_effective"), 1.0, 1e-12);
  DG_CHECK(p.boolField("lifetime_bound"));
  DG_CHECK(!p.boolField("returns"));
  DG_CHECK_EQ(p.stringField("audio_director_call"),
              std::string("0x144d4f700"));
  DG_CHECK_EQ(p.numberField("channel"), 1.0);
  DG_CHECK_EQ(p.confidence(), std::string(kConfirmedExe));

  PlayBgmArgs skip_args;
  skip_args.fadeInTime = 2.0;
  skip_args.fadeOutTime = 0.5;
  skip_args.skip = true;
  p = selectPlayBgm(skip_args);
  DG_CHECK_NEAR(p.numberField("fade_in_effective"), 0.0, 1e-12);
  DG_CHECK_NEAR(p.numberField("fade_out_effective"), 0.0, 1e-12);

  PlayBgmArgs keep_args;
  keep_args.keepAfterScriptEnd = true;
  keep_args.fadeInTime = 0.5;
  keep_args.fadeOutTime = 0.5;
  keep_args.ownerPresent = false;
  p = selectPlayBgm(keep_args);
  DG_CHECK_EQ(p.outcome(), std::string("play_bgm"));
  DG_CHECK(!p.boolField("lifetime_bound"));

  PlayBgmArgs no_owner;
  no_owner.ownerPresent = false;
  p = selectPlayBgm(no_owner);
  DG_CHECK_EQ(p.outcome(), std::string("no_play"));
  DG_CHECK_EQ(p.reason(), std::string("missing_script_owner"));
  DG_CHECK(nullField(p, "fade_in_effective"));
  DG_CHECK(nullField(p, "fade_out_effective"));
  DG_CHECK(!p.boolField("returns"));

  PlayBgmArgs neg;
  neg.fadeInTime = -2.0;
  neg.fadeOutTime = -1.0;
  p = selectPlayBgm(neg);
  DG_CHECK_NEAR(p.numberField("fade_in_effective"), 0.0, 1e-12);
  DG_CHECK_NEAR(p.numberField("fade_out_effective"), 0.0, 1e-12);

  // PlaySE
  AvCueDecision se = selectPlaySe();
  DG_CHECK_EQ(se.outcome(), std::string("simple_oneshot"));
  DG_CHECK_EQ(se.stringField("play_api"), std::string("0x144d4ec80"));
  DG_CHECK_EQ(se.numberField("fade_in_effective"), 0.0);
  DG_CHECK_EQ(se.stringField("route"), std::string("normal"));
  DG_CHECK(se.boolField("lifetime_bound"));
  DG_CHECK_EQ(se.stringField("name"), std::string(""));

  PlaySeArgs se_skip;
  se_skip.skip = true;
  se = selectPlaySe(se_skip);
  DG_CHECK_EQ(se.outcome(), std::string("no_play"));
  DG_CHECK_EQ(se.reason(), std::string("skip_plain_oneshot"));
  DG_CHECK_EQ(se.stringField("route"), std::string("skip_drop"));
  DG_CHECK_EQ(se.numberField("fade_in_effective"), 0.0);
  DG_CHECK(!se.has("blocks"));

  for (int variant = 0; variant < 4; ++variant) {
    PlaySeArgs args;
    args.skip = true;
    args.fadeInTime = 1.0;
    if (variant == 0) {
      args.loop = true;
    } else if (variant == 1) {
      args.soundCueLoop = true;
    } else if (variant == 2) {
      args.name = "EndNoise";
    } else {
      args.keepAfterScriptEnd = true;
    }
    se = selectPlaySe(args);
    DG_CHECK(se.outcome() != std::string("no_play"));
    DG_CHECK_EQ(se.numberField("fade_in_effective"), 0.0);
    DG_CHECK_EQ(se.stringField("route"),
                std::string("skip_continue_forced_fade_zero"));
  }
  PlaySeArgs ext;
  ext.name = "OverkillVoice";
  se = selectPlaySe(ext);
  DG_CHECK_EQ(se.stringField("play_api"), std::string("0x144d4e820"));
  DG_CHECK_EQ(se.outcome(), std::string("extended"));
  ext = PlaySeArgs();
  ext.fadeInTime = 0.25;
  se = selectPlaySe(ext);
  DG_CHECK_EQ(se.stringField("play_api"), std::string("0x144d4e820"));
  ext = PlaySeArgs();
  ext.soundCueLoop = true;
  se = selectPlaySe(ext);
  DG_CHECK_EQ(se.stringField("play_api"), std::string("0x144d4e820"));
  ext = PlaySeArgs();
  ext.keepAfterScriptEnd = true;
  se = selectPlaySe(ext);
  DG_CHECK_EQ(se.stringField("play_api"), std::string("0x144d4e820"));

  PlaySeArgs se_no_owner;
  se_no_owner.ownerPresent = false;
  se = selectPlaySe(se_no_owner);
  DG_CHECK_EQ(se.outcome(), std::string("no_play"));
  DG_CHECK_EQ(se.reason(), std::string("missing_script_owner"));
  DG_CHECK(nullField(se, "fade_in_effective"));

  se_no_owner.keepAfterScriptEnd = true;
  se = selectPlaySe(se_no_owner);
  DG_CHECK_EQ(se.outcome(), std::string("extended"));

  PlaySeArgs se_vol;
  se_vol.volume = 0.0;
  se = selectPlaySe(se_vol);
  DG_CHECK_EQ(se.numberField("volume"), 0.0);
  DG_CHECK(se.boolField("loop") == false);
  DG_CHECK(se.boolField("sound_cue_loop") == false);
  DG_CHECK(!se.boolField("keep_after_script_end"));

  // StopBGM / StopSE
  StopBgmArgs stop_bgm;
  stop_bgm.fadeOutTime = -1.0;
  AvCueDecision sb = selectStopBgm(stop_bgm);
  DG_CHECK_EQ(sb.outcome(), std::string("stop_bgm"));
  DG_CHECK_EQ(sb.numberField("fade_out_effective"), 0.0);
  DG_CHECK_EQ(sb.stringField("target"), std::string("current_bgm_track"));
  DG_CHECK_EQ(sb.stringField("audio_director_call"),
              std::string("0x144d4d070"));
  DG_CHECK(!sb.boolField("returns"));
  const AvValue* call_args = sb.find("args");
  DG_CHECK(call_args != nullptr && call_args->isObject());
  if (call_args != nullptr && call_args->isObject()) {
    const AvValue* tag = call_args->find("tag");
    const AvValue* immediate = call_args->find("immediate");
    DG_CHECK(tag != nullptr && tag->asNumber() == 1.0);
    DG_CHECK(immediate != nullptr && immediate->isBool() &&
             !immediate->asBool());
  }
  stop_bgm.directorPresent = false;
  sb = selectStopBgm(stop_bgm);
  DG_CHECK_EQ(sb.outcome(), std::string("noop"));
  DG_CHECK_EQ(sb.reason(), std::string("missing_audio_director"));

  StopSeArgs stop_se;
  stop_se.name = "Painful";
  stop_se.fadeOutTime = 0.2;
  AvCueDecision ss = selectStopSe(stop_se);
  DG_CHECK_EQ(ss.outcome(), std::string("stop_se"));
  DG_CHECK_EQ(ss.stringField("name"), std::string("Painful"));
  DG_CHECK(!ss.boolField("targets_untagged_se"));
  DG_CHECK_NEAR(ss.numberField("fade_out_time"), 0.2, 1e-12);
  DG_CHECK_EQ(ss.stringField("audio_director_call"),
              std::string("0x144d4fe20"));
  ss = selectStopSe();
  DG_CHECK(ss.boolField("targets_untagged_se"));
  DG_CHECK(nullField(ss, "name"));

  // SetBGMVolume
  AvCueDecision vol = selectSetBgmVolume();
  DG_CHECK_EQ(vol.outcome(), std::string("set_bgm_volume"));
  DG_CHECK(!vol.boolField("blocks"));
  DG_CHECK_NEAR(vol.numberField("duration_effective"), 0.5, 1e-12);
  DG_CHECK(nullField(vol, "timer_seconds"));
  DG_CHECK(!vol.boolField("abort_cancels_timer"));
  DG_CHECK_EQ(vol.stringField("audio_director_call"),
              std::string("0x144d4fae0"));

  SetBgmVolumeArgs vargs;
  vargs.wait = true;
  vargs.duration = 0.3;
  vol = selectSetBgmVolume(vargs);
  DG_CHECK(vol.boolField("blocks"));
  DG_CHECK_NEAR(vol.numberField("timer_seconds"), 0.3, 1e-12);
  DG_CHECK(vol.boolField("abort_cancels_timer"));
  vargs.duration = 0.0;
  vol = selectSetBgmVolume(vargs);
  DG_CHECK(!vol.boolField("blocks"));
  DG_CHECK(nullField(vol, "timer_seconds"));
  vargs.duration = 0.3;
  vargs.skip = true;
  vol = selectSetBgmVolume(vargs);
  DG_CHECK(!vol.boolField("blocks"));
  DG_CHECK_EQ(vol.numberField("duration_effective"), 0.0);
  DG_CHECK(!vol.boolField("abort_cancels_timer"));
}

DG_TEST(rule_vectors_movies_time_and_preload) {
  // PlayFullscreenMovie
  AvCueDecision d = selectPlayFullscreenMovie();
  DG_CHECK_EQ(d.outcome(), std::string("play_fullscreen_movie"));
  DG_CHECK(d.boolField("blocks"));
  DG_CHECK(!d.boolField("bind_script_delegate"));
  DG_CHECK_EQ(d.stringField("finish_callback"), std::string("0x144d81550"));
  DG_CHECK(nullField(d, "script_delegate"));
  DG_CHECK_EQ(d.numberField("timer_seconds"), 15.0);
  DG_CHECK_EQ(d.stringField("timeout_reason"), std::string("Timeout"));
  DG_CHECK_EQ(d.stringField("abort_reason"), std::string("Abort"));
  DG_CHECK_EQ(d.stringField("hide_reason"), std::string("Hidden"));
  DG_CHECK_EQ(d.stringField("chroma_material_path"),
              std::string("non_chroma"));
  DG_CHECK(!d.boolField("replaces_active"));
  DG_CHECK(nullField(d, "replaced_reason"));
  DG_CHECK_EQ(d.confidence(), std::string(kConfirmedExe));

  PlayFullscreenMovieArgs args;
  args.wait = false;
  args.keepOnEnd = true;
  d = selectPlayFullscreenMovie(args);
  DG_CHECK(!d.boolField("blocks"));
  DG_CHECK(d.boolField("bind_script_delegate"));
  DG_CHECK_EQ(d.stringField("script_delegate"), std::string("0x144d80dc0"));
  DG_CHECK(nullField(d, "finish_callback"));
  DG_CHECK(nullField(d, "timer_seconds"));
  DG_CHECK(nullField(d, "timeout_reason"));
  DG_CHECK_EQ(d.stringField("timeout_reason"), std::string(""));

  args.keepOnEnd = false;
  d = selectPlayFullscreenMovie(args);
  DG_CHECK(!d.boolField("blocks"));
  DG_CHECK(d.boolField("bind_script_delegate"));
  DG_CHECK(nullField(d, "finish_callback"));

  args.chromaKey = true;
  d = selectPlayFullscreenMovie(args);
  DG_CHECK(d.boolField("chroma_key"));
  DG_CHECK_EQ(d.stringField("chroma_material_path"),
              std::string("chroma_key_material"));

  args.anotherMovieActive = true;
  d = selectPlayFullscreenMovie(args);
  DG_CHECK(d.boolField("replaces_active"));
  DG_CHECK_EQ(d.stringField("replaced_reason"), std::string("Replaced"));

  // WaitFullscreenMovie
  WaitFullscreenMovieArgs wf;
  d = selectWaitFullscreenMovie(wf);
  DG_CHECK_EQ(d.outcome(), std::string("immediate_return_false"));
  DG_CHECK(!d.boolField("blocks"));
  DG_CHECK_EQ(d.reason(), std::string("no_active_fullscreen_movie"));
  wf.active = true;
  wf.handleId = 0;
  d = selectWaitFullscreenMovie(wf);
  DG_CHECK_EQ(d.outcome(), std::string("immediate_return_false"));
  wf.handleId = 5;
  wf.maxWaitSeconds = 15.0;
  d = selectWaitFullscreenMovie(wf);
  DG_CHECK_EQ(d.outcome(), std::string("wait_fullscreen_movie"));
  DG_CHECK(d.boolField("blocks"));
  DG_CHECK(d.boolField("returns"));
  DG_CHECK_EQ(d.numberField("timer_seconds"), 15.0);
  DG_CHECK_EQ(d.stringField("timeout_reason"), std::string("Timeout"));
  DG_CHECK_EQ(d.stringField("timeout_stop_api"),
              std::string("0x144d5a840"));
  DG_CHECK_EQ(d.stringField("finish_callback"), std::string("0x144d8e800"));

  // HideFullscreenMovie
  HideFullscreenMovieArgs hf;
  hf.active = true;
  d = selectHideFullscreenMovie(hf);
  DG_CHECK_EQ(d.outcome(), std::string("hide_active_movie"));
  DG_CHECK_EQ(d.stringField("emit_reason"), std::string("Hidden"));
  DG_CHECK(!d.boolField("cleanup"));
  DG_CHECK(d.boolField("keeps_active_handle"));
  hf.active = false;
  hf.hidden = true;
  d = selectHideFullscreenMovie(hf);
  DG_CHECK_EQ(d.outcome(), std::string("hide_already_hidden_movie"));
  DG_CHECK(nullField(d, "emit_reason"));
  DG_CHECK(!d.boolField("cleanup"));
  DG_CHECK(d.boolField("keeps_active_handle"));
  hf.hidden = false;
  d = selectHideFullscreenMovie(hf);
  DG_CHECK_EQ(d.outcome(), std::string("cleanup_no_active_movie"));
  DG_CHECK(nullField(d, "emit_reason"));
  DG_CHECK(d.boolField("cleanup"));
  DG_CHECK_EQ(d.stringField("cleanup_api"), std::string("0x144d5a750"));
  DG_CHECK(!d.boolField("keeps_active_handle"));

  // PreloadMovie
  AvCueDecision pre = selectPreloadMovie();
  DG_CHECK_EQ(pre.outcome(),
              std::string("preload_started_fire_and_forget"));
  DG_CHECK_EQ(pre.stringField("preload_call"),
              std::string("0x144d55af0"));
  DG_CHECK(!pre.boolField("blocks"));
  DG_CHECK(!pre.boolField("returns"));
  PreloadMovieArgs pa;
  pa.wait = true;
  pa.alreadyOpenFinished = true;
  pre = selectPreloadMovie(pa);
  DG_CHECK_EQ(pre.outcome(), std::string("preload_already_finished"));
  DG_CHECK(!pre.boolField("blocks"));
  DG_CHECK(!pre.boolField("returns"));
  pa.alreadyOpenFinished = false;
  pa.maxWaitSeconds = 10.0;
  pre = selectPreloadMovie(pa);
  DG_CHECK_EQ(pre.outcome(), std::string("wait_for_open_finished"));
  DG_CHECK(pre.boolField("blocks"));
  DG_CHECK(pre.boolField("returns"));
  DG_CHECK_EQ(pre.numberField("timer_seconds"), 10.0);
  DG_CHECK(pre.boolField("timeout_cancels_and_finishes"));
  const AvValue* delegates = pre.find("bind_delegates");
  DG_CHECK(delegates != nullptr && delegates->isArray() &&
           delegates->arrayItems().size() == 1 &&
           delegates->arrayItems()[0].asString() == "HandleOpenFinished");

  // Movie time conversion + WaitMovieTime + tick callback.
  DG_CHECK_EQ(movieTimeSeconds(0), 0.0);
  DG_CHECK_NEAR(movieTimeSeconds(19000000), 1.9, 1e-12);
  DG_CHECK_NEAR(movieTimeSeconds(10000000), 1.0, 1e-12);

  AvCueDecision wt = selectWaitMovieTime();
  DG_CHECK_EQ(wt.outcome(), std::string("immediate_return_false"));
  DG_CHECK(!wt.boolField("blocks"));
  DG_CHECK_EQ(wt.reason(), std::string("player_not_playing_or_paused"));
  WaitMovieTimeArgs wa;
  wa.skip = true;
  wt = selectWaitMovieTime(wa);
  DG_CHECK_EQ(wt.outcome(), std::string("immediate_return_false"));
  DG_CHECK_EQ(wt.reason(), std::string("skip_flag"));
  wa = WaitMovieTimeArgs();
  wa.playing = true;
  wa.currentSeconds = 2.0;
  wa.seconds = 1.5;
  wt = selectWaitMovieTime(wa);
  DG_CHECK_EQ(wt.outcome(), std::string("immediate_return_false"));
  DG_CHECK_EQ(wt.reason(), std::string("target_time_already_reached"));
  wa = WaitMovieTimeArgs();
  wa.playing = true;
  wa.currentSeconds = 0.5;
  wa.seconds = 2.0;
  wa.maxWaitSeconds = 10.0;
  wt = selectWaitMovieTime(wa);
  DG_CHECK_EQ(wt.outcome(), std::string("wait_media_time"));
  DG_CHECK(wt.boolField("blocks"));
  DG_CHECK(wt.boolField("returns"));
  DG_CHECK_EQ(wt.numberField("timer_seconds"), 10.0);
  DG_CHECK_EQ(wt.stringField("tick_callback"), std::string("0x144d8ec40"));
  DG_CHECK_EQ(wt.numberField("target_seconds"), 2.0);
  DG_CHECK_EQ(wt.numberField("current_seconds"), 0.5);
  wa.playing = false;
  wa.paused = true;
  wt = selectWaitMovieTime(wa);
  DG_CHECK_EQ(wt.outcome(), std::string("wait_media_time"));

  WaitMovieTimeTickArgs ta;
  ta.seconds = 2.0;
  DG_CHECK(!waitMovieTimeTickDone(ta));
  ta.active = true;
  ta.playing = true;
  DG_CHECK(!waitMovieTimeTickDone(ta));
  ta.currentSeconds = 2.0;
  ta.seconds = 2.0;
  DG_CHECK(waitMovieTimeTickDone(ta));
  ta.currentSeconds = 0.0;
  ta.skip = true;
  DG_CHECK(waitMovieTimeTickDone(ta));
  ta.skip = false;
  ta.playing = false;
  ta.paused = false;
  DG_CHECK(waitMovieTimeTickDone(ta));
  ta.playing = true;
  ta.currentSeconds = 1.0;
  ta.seconds = 2.0;
  DG_CHECK(!waitMovieTimeTickDone(ta));
  ta.paused = true;
  ta.playing = false;
  DG_CHECK(!waitMovieTimeTickDone(ta));

  // PauseMovie
  PauseMovieArgs pause;
  pause.playing = true;
  AvCueDecision pm = selectPauseMovie(pause);
  DG_CHECK_EQ(pm.outcome(), std::string("pause"));
  DG_CHECK_EQ(pm.stringField("call"), std::string("0x143c2ef70"));
  DG_CHECK(!pm.boolField("has_resume_command"));
  pm = selectPauseMovie();
  DG_CHECK_EQ(pm.outcome(), std::string("noop"));
  DG_CHECK_EQ(pm.reason(), std::string("not_playing"));
  DG_CHECK(!pm.boolField("has_resume_command"));
}

DG_TEST(rule_vectors_hide_fam_and_dialogue) {
  // HideDeathCall
  AvCueDecision hd = selectHideDeathCall();
  DG_CHECK_EQ(hd.outcome(), std::string("dismiss_and_wait"));
  DG_CHECK(hd.boolField("apply_fade"));
  DG_CHECK(hd.boolField("blocks"));
  DG_CHECK(hd.boolField("returns"));
  DG_CHECK_EQ(hd.numberField("fade_effective"), 1.0);
  DG_CHECK_EQ(hd.numberField("timer_seconds"), 1.0);
  DG_CHECK_EQ(hd.stringField("entry_lookup"), std::string("0x142f072e0"));
  DG_CHECK_EQ(hd.stringField("apply_fade_call"),
              std::string("0x144d57dc0"));
  DG_CHECK_EQ(hd.stringField("abort_call"), std::string("0x144d563a0"));
  DG_CHECK_EQ(hd.confidence(), std::string(kConfirmedExe));

  HideDeathCallArgs hda;
  hda.skip = true;
  hd = selectHideDeathCall(hda);
  DG_CHECK_EQ(hd.outcome(), std::string("dismiss_immediately"));
  DG_CHECK_EQ(hd.numberField("fade_effective"), 0.0);
  DG_CHECK(hd.boolField("apply_fade"));
  DG_CHECK(!hd.boolField("blocks"));
  DG_CHECK(!hd.boolField("returns"));
  DG_CHECK(nullField(hd, "timer_seconds"));
  hda = HideDeathCallArgs();
  hda.wait = false;
  DG_CHECK(!selectHideDeathCall(hda).boolField("blocks"));
  hda = HideDeathCallArgs();
  hda.fadeSeconds = 0.0;
  DG_CHECK(!selectHideDeathCall(hda).boolField("blocks"));
  for (int variant = 0; variant < 3; ++variant) {
    hda = HideDeathCallArgs();
    if (variant == 0) {
      hda.worldPresent = false;
    } else if (variant == 1) {
      hda.handlePresent = false;
    } else {
      hda.entryFound = false;
    }
    AvCueDecision noop = selectHideDeathCall(hda);
    DG_CHECK_EQ(noop.outcome(), std::string("noop"));
    DG_CHECK(!noop.boolField("apply_fade"));
    DG_CHECK(!noop.boolField("blocks"));
    DG_CHECK(!noop.boolField("returns"));
    DG_CHECK_EQ(noop.reason(),
                std::string(variant == 2 ? "death_call_entry_not_found"
                                         : "missing_world_or_death_call_handle"));
  }

  // HideEnding
  AvCueDecision he = selectHideEnding();
  DG_CHECK_EQ(he.outcome(), std::string("apply_hide_and_wait"));
  DG_CHECK(he.boolField("apply_hide"));
  DG_CHECK(he.boolField("blocks"));
  DG_CHECK(he.boolField("returns"));
  DG_CHECK_EQ(he.numberField("timer_seconds"), 0.0);
  DG_CHECK(nullField(he, "reason"));
  DG_CHECK_EQ(he.stringField("apply_hide_call"),
              std::string("0x144d99770"));
  DG_CHECK_EQ(he.stringField("finish_callback"),
              std::string("0x144d7f1f0"));
  DG_CHECK_EQ(he.stringField("finish_jump"), std::string("0x144d56700"));
  DG_CHECK_EQ(he.stringField("abort_call"), std::string("0x144d7efc0"));
  DG_CHECK_EQ(he.stringField("base_cancel_call"),
              std::string("0x144d563a0"));

  HideEndingArgs hea;
  hea.wait = false;
  hea.fadeSeconds = 0.3;
  hea.keepBackSeconds = 0.7;
  he = selectHideEnding(hea);
  DG_CHECK_EQ(he.outcome(), std::string("apply_hide_and_return_false"));
  DG_CHECK_EQ(he.reason(), std::string("wait_false"));
  DG_CHECK(he.boolField("apply_hide"));
  DG_CHECK(!he.boolField("blocks"));
  DG_CHECK(!he.boolField("returns"));
  DG_CHECK(nullField(he, "timer_seconds"));
  DG_CHECK(nullField(he, "finish_callback"));
  DG_CHECK_EQ(he.numberField("fade_seconds"), 0.3);
  DG_CHECK_EQ(he.numberField("keep_back_seconds"), 0.7);

  hea = HideEndingArgs();
  hea.alreadyHiding = true;
  he = selectHideEnding(hea);
  DG_CHECK_EQ(he.outcome(), std::string("apply_hide_and_return_false"));
  DG_CHECK_EQ(he.reason(),
              std::string("ending_already_hiding_obj_flag_0x3b4"));
  DG_CHECK(he.boolField("apply_hide"));
  DG_CHECK(!he.boolField("blocks"));
  for (int variant = 0; variant < 2; ++variant) {
    hea = HideEndingArgs();
    if (variant == 0) {
      hea.targetFound = false;
    } else {
      hea.objectFound = false;
    }
    he = selectHideEnding(hea);
    DG_CHECK_EQ(he.outcome(), std::string("noop"));
    DG_CHECK(!he.boolField("apply_hide"));
    DG_CHECK(!he.boolField("returns"));
    DG_CHECK_EQ(he.reason(),
                std::string(variant == 0
                                ? "hide_ending_target_not_found"
                                : "hide_ending_world_object_not_found"));
  }

  // Fam animation timers and selection.
  DG_CHECK_EQ(famAnimWaitTimerSeconds(true, 30.0, 0.0), 30.0);
  DG_CHECK_EQ(famAnimWaitTimerSeconds(true, 30.0, 2.5), 32.5);
  DG_CHECK_EQ(famAnimWaitTimerSeconds(true, 30.0, -1.0), 30.0);
  DG_CHECK_EQ(famAnimWaitTimerSeconds(false, 30.0, 5.0), 30.0);
  DG_CHECK_EQ(famAnimWaitTimerSeconds(true, 0.0, 5.0), 0.0);

  AvCueDecision fam = selectPlayFamAnim();
  DG_CHECK_EQ(fam.outcome(), std::string("play_by_asset"));
  DG_CHECK_EQ(fam.stringField("play_call"), std::string("0x144daf620"));
  DG_CHECK_EQ(fam.stringField("selector"), std::string("direct_asset"));
  DG_CHECK(fam.boolField("returns"));
  DG_CHECK(fam.boolField("active"));
  DG_CHECK(fam.boolField("waiting"));
  DG_CHECK_EQ(fam.numberField("timer_seconds"), 30.0);
  const AvValue* callbacks = fam.find("callbacks");
  DG_CHECK(callbacks != nullptr && callbacks->isArray() &&
           callbacks->arrayItems().size() == 2 &&
           callbacks->arrayItems()[0].asString() == "HandlePlayed" &&
           callbacks->arrayItems()[1].asString() == "HandleFinished");

  PlayFamAnimArgs fa;
  fa.tagInstancedStruct = true;
  fa.wait = false;
  fa.maxWaitSeconds = 30.0;
  fa.holdFirstFrame = 1.0;
  fa.handleCreated = true;
  fam = selectPlayFamAnim(fa);
  DG_CHECK_EQ(fam.outcome(), std::string("play_by_tag"));
  DG_CHECK_EQ(fam.stringField("play_call"), std::string("0x144daf560"));
  DG_CHECK_EQ(fam.stringField("selector"),
              std::string("runtime_tag_chooser"));
  DG_CHECK(!fam.boolField("waiting"));
  DG_CHECK_EQ(fam.numberField("timer_seconds"), 30.0);

  fa = PlayFamAnimArgs();
  fa.hasAnimData = false;
  fam = selectPlayFamAnim(fa);
  DG_CHECK_EQ(fam.outcome(), std::string("no_play"));
  DG_CHECK_EQ(fam.reason(), std::string("missing_anim_instanced_struct"));
  DG_CHECK(!fam.boolField("returns"));
  fa = PlayFamAnimArgs();
  fa.handleCreated = false;
  fam = selectPlayFamAnim(fa);
  DG_CHECK_EQ(fam.outcome(), std::string("no_handle"));
  DG_CHECK(!fam.boolField("returns"));

  // Dialogue voice routing.
  DialogueVoiceArgs dv;
  dv.noVoiceFlag = true;
  AvCueDecision voice = selectDialogueVoice(dv);
  DG_CHECK_EQ(voice.stringField("voice_route"),
              std::string("suppressed_no_voice"));
  DG_CHECK(nullField(voice, "voice_asset"));
  DG_CHECK_EQ(voice.confidence(), std::string(kConfirmedExe));

  dv = DialogueVoiceArgs();
  dv.outerSkip = true;
  voice = selectDialogueVoice(dv);
  DG_CHECK_EQ(voice.stringField("voice_route"),
              std::string("skipped_voice_branch"));
  dv = DialogueVoiceArgs();
  dv.activeInstanceValid = false;
  voice = selectDialogueVoice(dv);
  DG_CHECK_EQ(voice.stringField("voice_route"),
              std::string("skipped_voice_branch"));

  dv = DialogueVoiceArgs();
  dv.explicitVoice = true;
  dv.textKey = "EVE_000_000";
  voice = selectDialogueVoice(dv);
  DG_CHECK_EQ(voice.stringField("voice_route"),
              std::string("explicit_voice_instanced_struct"));
  const AvValue* explicit_asset = voice.find("voice_asset");
  DG_CHECK(explicit_asset != nullptr && explicit_asset->isBool() &&
           explicit_asset->asBool());
  DG_CHECK_EQ(voice.confidence(), std::string(kConfirmedExe));

  dv = DialogueVoiceArgs();
  dv.textKey = "EVE_000_000";
  voice = selectDialogueVoice(dv);
  DG_CHECK_EQ(voice.stringField("voice_route"),
              std::string("auto_voice_by_text_key_hypothesis"));
  DG_CHECK_EQ(voice.stringField("voice_asset"),
              std::string("/Game/Bacchus/Audio/Voice/EVE_000_000"));
  DG_CHECK_EQ(voice.confidence(), std::string(kHypothesisNameConvention));

  dv = DialogueVoiceArgs();
  voice = selectDialogueVoice(dv);
  DG_CHECK_EQ(voice.stringField("voice_route"), std::string("none"));
  DG_CHECK(nullField(voice, "voice_asset"));
}

DG_TEST(sequence_evaluates_all_scripts_and_recovered_semantics) {
  const AvCueTable& t = table();
  int total_events = 0;
  int total_modelled = 0;
  int total_recorded = 0;
  int total_blocking = 0;
  std::map<std::string, int> outcomes;
  std::map<std::string, int> voice_routes;
  std::map<std::pair<std::string, std::string>, int> by_command_outcome;
  for (const AvCueScript& script : t.scripts()) {
    const AvCueSequenceTrace trace = runAvCueSequence(t, script);
    DG_CHECK_EQ(trace.scriptId, script.scriptId);
    DG_CHECK_EQ(static_cast<int>(trace.eventCount),
                static_cast<int>(script.events.size()));
    DG_CHECK_EQ(static_cast<int>(trace.steps.size()),
                static_cast<int>(script.events.size()));
    DG_CHECK_EQ(trace.digest.size(), static_cast<std::size_t>(64));
    DG_CHECK_EQ(trace.digest, sha256Hex(trace.canonical));
    if (!script.events.empty()) {
      DG_CHECK_EQ(trace.canonical.back(), '\n');
    } else {
      DG_CHECK(trace.canonical.empty());
    }
    total_events += static_cast<int>(trace.eventCount);
    total_modelled += static_cast<int>(trace.modelledCount);
    total_recorded += static_cast<int>(trace.recordedOnlyCount);
    total_blocking += static_cast<int>(trace.blockingCount);
    for (const AvCueSequenceStep& step : trace.steps) {
      const AvCueDecision& decision = step.decision;
      DG_CHECK(!step.nodeId.empty());
      if (decision.modelled) {
        DG_CHECK(!decision.recordedOnly);
      } else {
        DG_CHECK(decision.recordedOnly);
      }
      std::string outcome;
      if (decision.has("outcome")) {
        outcome = decision.outcome();
      } else if (decision.has("voice_route")) {
        outcome = decision.stringField("voice_route");
      }
      outcomes[outcome] += 1;
      by_command_outcome[{step.command, outcome}] += 1;
      if (decision.has("voice_route")) {
        voice_routes[decision.stringField("voice_route")] += 1;
      }
    }
  }
  DG_CHECK_EQ(total_events, 1782);
  DG_CHECK_EQ(total_modelled, 1722);
  DG_CHECK_EQ(total_recorded, 60);
  DG_CHECK_EQ(total_blocking, 12);

  const std::map<std::string, int> expected_outcomes = {
      {"apply_hide_and_wait", 11},
      {"auto_voice_by_text_key_hypothesis", 882},
      {"cleanup_no_active_movie", 3},
      {"dismiss_and_wait", 1},
      {"explicit_voice_instanced_struct", 5},
      {"extended", 12},
      {"immediate_return_false", 6},
      {"none", 107},
      {"noop", 1},
      {"play_bgm", 38},
      {"play_by_asset", 388},
      {"play_by_tag", 24},
      {"play_fullscreen_movie", 9},
      {"preload_started_fire_and_forget", 2},
      {"recorded_only", 60},
      {"set_bgm_volume", 59},
      {"simple_oneshot", 104},
      {"stop_bgm", 24},
      {"stop_se", 4},
      {"suppressed_no_voice", 42},
  };
  DG_CHECK(outcomes == expected_outcomes);
  const std::map<std::string, int> expected_voice = {
      {"auto_voice_by_text_key_hypothesis", 882},
      {"explicit_voice_instanced_struct", 5},
      {"none", 107},
      {"suppressed_no_voice", 42},
  };
  DG_CHECK(voice_routes == expected_voice);
  DG_CHECK_EQ(count_outcome(by_command_outcome, "PlayBGM", "play_bgm"), 38);
  DG_CHECK_EQ(count_outcome(by_command_outcome, "PlaySE", "simple_oneshot"), 104);
  DG_CHECK_EQ(count_outcome(by_command_outcome, "PlaySE", "extended"), 12);
  DG_CHECK_EQ(count_outcome(by_command_outcome, "PlayFamAnim", "play_by_asset"), 77);
  DG_CHECK_EQ(count_outcome(by_command_outcome, "PlayFamAnim", "play_by_tag"), 18);
  DG_CHECK_EQ(count_outcome(by_command_outcome, "PlaySearchFamAnim", "play_by_asset"), 308);
  DG_CHECK_EQ(count_outcome(by_command_outcome, "PlaySearchFamAnim", "play_by_tag"), 1);
  DG_CHECK_EQ(count_outcome(by_command_outcome, "PlayFamAnimNoVoice", "play_by_asset"), 3);
  DG_CHECK_EQ(count_outcome(by_command_outcome, "PlayFamAnimNoVoice", "play_by_tag"), 3);
  DG_CHECK_EQ(count_outcome(by_command_outcome, "PlayFamAnimKeepCamera", "play_by_tag"), 2);
  DG_CHECK_EQ(count_outcome(by_command_outcome, "Dialogue", "auto_voice_by_text_key_hypothesis"), 870);
  DG_CHECK_EQ(count_outcome(by_command_outcome, "Dialogue", "explicit_voice_instanced_struct"), 1);
  DG_CHECK_EQ(count_outcome(by_command_outcome, "Dialogue", "none"), 107);
  DG_CHECK_EQ(count_outcome(by_command_outcome, "AcceptDialogue", "explicit_voice_instanced_struct"), 3);
  DG_CHECK_EQ(count_outcome(by_command_outcome, "ChoiceDialogue", "explicit_voice_instanced_struct"), 1);
  DG_CHECK_EQ(count_outcome(by_command_outcome, "DialogueNoVoice", "suppressed_no_voice"), 42);
  DG_CHECK_EQ(count_outcome(by_command_outcome, "VoiceSyncDialogue", "auto_voice_by_text_key_hypothesis"), 12);

  // Determinism: rerun one multi-event script and compare digest/canonical.
  const AvCueScript* script = t.findScript("cs_event_end03_00");
  DG_CHECK(script != nullptr);
  if (script != nullptr) {
    const AvCueSequenceTrace first = runAvCueSequence(t, *script);
    const AvCueSequenceTrace second = runAvCueSequence(t, *script);
    DG_CHECK_EQ(first.digest, second.digest);
    DG_CHECK(first.canonical == second.canonical);
    DG_CHECK_EQ(first.digest, sha256Hex(first.canonical));
  }

  // Evaluate one script and spot-check the auto-voice event.
  const AvCueEvent* event = t.findEvent("cs_battle_bottle_cancel#0");
  DG_CHECK(event != nullptr);
  if (event != nullptr) {
    const AvCueDecision decision = evaluateCueEvent(t, *event);
    DG_CHECK(decision.modelled);
    DG_CHECK_EQ(decision.command, std::string("Dialogue"));
    DG_CHECK_EQ(decision.stringField("voice_route"),
                std::string("auto_voice_by_text_key_hypothesis"));
    DG_CHECK_EQ(decision.stringField("voice_asset"),
                std::string("/Game/Bacchus/Audio/Voice/"
                            "BATTLE_B-CANCEL_PHASE000_000"));
    DG_CHECK_EQ(decision.confidence(),
                std::string(kHypothesisNameConvention));
  }
}

DG_TEST(context_changes_event_decisions) {
  const AvCueTable& t = table();
  const AvCueScript* end03 = t.findScript("cs_event_end03_00");
  DG_CHECK(end03 != nullptr);
  if (end03 == nullptr) {
    return;
  }

  const AvCueEvent* wait_movie_time = nullptr;
  const AvCueEvent* wait_fullscreen = nullptr;
  const AvCueEvent* pause_movie = nullptr;
  const AvCueEvent* preload_movie = nullptr;
  for (const AvCueEvent& event : end03->events) {
    if (event.command == "WaitMovieTime" && wait_movie_time == nullptr) {
      wait_movie_time = &event;
    } else if (event.command == "PauseMovie") {
      pause_movie = &event;
    } else if (event.command == "PreloadMovie") {
      preload_movie = &event;
    }
  }
  for (const AvCueScript& script : t.scripts()) {
    for (const AvCueEvent& event : script.events) {
      if (event.command == "WaitFullscreenMovie" &&
          wait_fullscreen == nullptr) {
        wait_fullscreen = &event;
        break;
      }
    }
    if (wait_fullscreen != nullptr) {
      break;
    }
  }
  DG_CHECK(wait_movie_time != nullptr);
  DG_CHECK(wait_fullscreen != nullptr);
  DG_CHECK(pause_movie != nullptr);
  DG_CHECK(preload_movie != nullptr);
  if (wait_movie_time != nullptr) {
    AvCueContext ctx;
    AvCueDecision d = evaluateCueEvent(t, *wait_movie_time, ctx);
    DG_CHECK_EQ(d.outcome(), std::string("immediate_return_false"));
    DG_CHECK_EQ(d.reason(), std::string("player_not_playing_or_paused"));
    ctx.moviePlaying = true;
    ctx.movieCurrentSeconds = 0.0;
    d = evaluateCueEvent(t, *wait_movie_time, ctx);
    DG_CHECK_EQ(d.outcome(), std::string("wait_media_time"));
    DG_CHECK(d.boolField("blocks"));
    DG_CHECK_EQ(d.numberField("timer_seconds"), 10.0);
    DG_CHECK_EQ(d.numberField("target_seconds"), 1.9);
    ctx.movieCurrentSeconds = 2.0;
    d = evaluateCueEvent(t, *wait_movie_time, ctx);
    DG_CHECK_EQ(d.outcome(), std::string("immediate_return_false"));
    DG_CHECK_EQ(d.reason(), std::string("target_time_already_reached"));
    ctx.skip = true;
    d = evaluateCueEvent(t, *wait_movie_time, ctx);
    DG_CHECK_EQ(d.reason(), std::string("skip_flag"));
  }
  if (wait_fullscreen != nullptr) {
    AvCueContext ctx;
    AvCueDecision d = evaluateCueEvent(t, *wait_fullscreen, ctx);
    DG_CHECK_EQ(d.outcome(), std::string("immediate_return_false"));
    ctx.movieActive = true;
    ctx.movieHandleId = 4;
    d = evaluateCueEvent(t, *wait_fullscreen, ctx);
    DG_CHECK_EQ(d.outcome(), std::string("wait_fullscreen_movie"));
    DG_CHECK(d.boolField("blocks"));
    DG_CHECK_EQ(d.numberField("timer_seconds"), 15.0);
  }
  if (pause_movie != nullptr) {
    AvCueContext ctx;
    AvCueDecision d = evaluateCueEvent(t, *pause_movie, ctx);
    DG_CHECK_EQ(d.outcome(), std::string("noop"));
    ctx.moviePlaying = true;
    d = evaluateCueEvent(t, *pause_movie, ctx);
    DG_CHECK_EQ(d.outcome(), std::string("pause"));
  }
  if (preload_movie != nullptr) {
    AvCueContext ctx;
    AvCueDecision d = evaluateCueEvent(t, *preload_movie, ctx);
    DG_CHECK_EQ(d.outcome(),
                std::string("preload_started_fire_and_forget"));
    ctx.movieOpenFinished = true;
    d = evaluateCueEvent(t, *preload_movie, ctx);
    // Event has Wait=false, so it stays fire-and-forget regardless.
    DG_CHECK_EQ(d.outcome(),
                std::string("preload_started_fire_and_forget"));
  }

  // Find events across all scripts for the remaining context toggles.
  const AvCueEvent* simple_se = nullptr;
  const AvCueEvent* play_bgm = nullptr;
  const AvCueEvent* play_movie = nullptr;
  const AvCueEvent* hide_movie = nullptr;
  const AvCueEvent* hide_death = nullptr;
  const AvCueEvent* hide_ending = nullptr;
  const AvCueEvent* fam_event = nullptr;
  const AvCueEvent* dialogue_event = nullptr;
  const AvCueEvent* dialogue_no_voice = nullptr;
  for (const AvCueScript& script : t.scripts()) {
    for (const AvCueEvent& event : script.events) {
      if (event.command == "PlaySE" && simple_se == nullptr) {
        simple_se = &event;
      } else if (event.command == "PlayBGM" && play_bgm == nullptr) {
        play_bgm = &event;
      } else if (event.command == "PlayFullscreenMovie" &&
                 play_movie == nullptr) {
        play_movie = &event;
      } else if (event.command == "HideFullscreenMovie" &&
                 hide_movie == nullptr) {
        hide_movie = &event;
      } else if (event.command == "HideDeathCall" &&
                 hide_death == nullptr) {
        hide_death = &event;
      } else if (event.command == "HideEnding" && hide_ending == nullptr) {
        hide_ending = &event;
      } else if (event.command == "PlayFamAnim" && fam_event == nullptr) {
        fam_event = &event;
      } else if (event.command == "Dialogue" && dialogue_event == nullptr) {
        dialogue_event = &event;
      } else if (event.command == "DialogueNoVoice" &&
                 dialogue_no_voice == nullptr) {
        dialogue_no_voice = &event;
      }
    }
  }
  DG_CHECK(simple_se != nullptr);
  DG_CHECK(play_bgm != nullptr);
  DG_CHECK(play_movie != nullptr);
  DG_CHECK(hide_movie != nullptr);
  DG_CHECK(hide_death != nullptr);
  DG_CHECK(hide_ending != nullptr);
  DG_CHECK(fam_event != nullptr);
  DG_CHECK(dialogue_event != nullptr);
  DG_CHECK(dialogue_no_voice != nullptr);

  if (simple_se != nullptr) {
    AvCueContext ctx;
    AvCueDecision d = evaluateCueEvent(t, *simple_se, ctx);
    DG_CHECK(d.outcome() == "simple_oneshot" ||
             d.outcome() == "extended");
    ctx.skip = true;
    AvCueDecision skipped = evaluateCueEvent(t, *simple_se, ctx);
    DG_CHECK_EQ(skipped.outcome(), std::string("no_play"));
    DG_CHECK_EQ(skipped.reason(), std::string("skip_plain_oneshot"));
    ctx = AvCueContext();
    ctx.ownerPresent = false;
    AvCueDecision no_owner = evaluateCueEvent(t, *simple_se, ctx);
    DG_CHECK_EQ(no_owner.outcome(), std::string("no_play"));
    DG_CHECK_EQ(no_owner.reason(), std::string("missing_script_owner"));
  }
  if (play_bgm != nullptr) {
    AvCueContext ctx;
    AvCueDecision d = evaluateCueEvent(t, *play_bgm, ctx);
    DG_CHECK_EQ(d.outcome(), std::string("play_bgm"));
    ctx.ownerPresent = false;
    d = evaluateCueEvent(t, *play_bgm, ctx);
    DG_CHECK_EQ(d.outcome(),
                std::string(play_bgm->findProperty("bKeepAfterScriptEnd") !=
                                    nullptr &&
                                play_bgm->findProperty("bKeepAfterScriptEnd")
                                    ->asBool()
                            ? "play_bgm"
                            : "no_play"));
  }
  if (play_movie != nullptr) {
    AvCueContext ctx;
    ctx.anotherMovieActive = true;
    AvCueDecision d = evaluateCueEvent(t, *play_movie, ctx);
    DG_CHECK_EQ(d.outcome(), std::string("play_fullscreen_movie"));
    DG_CHECK(d.boolField("replaces_active"));
    DG_CHECK_EQ(d.stringField("replaced_reason"), std::string("Replaced"));
  }
  if (hide_movie != nullptr) {
    AvCueContext ctx;
    AvCueDecision d = evaluateCueEvent(t, *hide_movie, ctx);
    DG_CHECK_EQ(d.outcome(), std::string("cleanup_no_active_movie"));
    ctx.movieActive = true;
    d = evaluateCueEvent(t, *hide_movie, ctx);
    DG_CHECK_EQ(d.outcome(), std::string("hide_active_movie"));
    DG_CHECK(d.boolField("keeps_active_handle"));
    ctx.movieActive = false;
    ctx.movieHidden = true;
    d = evaluateCueEvent(t, *hide_movie, ctx);
    DG_CHECK_EQ(d.outcome(), std::string("hide_already_hidden_movie"));
  }
  if (hide_death != nullptr) {
    AvCueContext ctx;
    AvCueDecision d = evaluateCueEvent(t, *hide_death, ctx);
    DG_CHECK_EQ(d.outcome(), std::string("dismiss_and_wait"));
    ctx.skip = true;
    d = evaluateCueEvent(t, *hide_death, ctx);
    DG_CHECK_EQ(d.outcome(), std::string("dismiss_immediately"));
    ctx = AvCueContext();
    ctx.deathCallEntryFound = false;
    d = evaluateCueEvent(t, *hide_death, ctx);
    DG_CHECK_EQ(d.outcome(), std::string("noop"));
    DG_CHECK_EQ(d.reason(), std::string("death_call_entry_not_found"));
  }
  if (hide_ending != nullptr) {
    AvCueContext ctx;
    AvCueDecision d = evaluateCueEvent(t, *hide_ending, ctx);
    DG_CHECK_EQ(d.outcome(), std::string("apply_hide_and_wait"));
    ctx.endingAlreadyHiding = true;
    d = evaluateCueEvent(t, *hide_ending, ctx);
    DG_CHECK_EQ(d.outcome(), std::string("apply_hide_and_return_false"));
    DG_CHECK_EQ(d.reason(),
                std::string("ending_already_hiding_obj_flag_0x3b4"));
    ctx = AvCueContext();
    ctx.endingTargetFound = false;
    d = evaluateCueEvent(t, *hide_ending, ctx);
    DG_CHECK_EQ(d.outcome(), std::string("noop"));
  }
  if (fam_event != nullptr) {
    AvCueContext ctx;
    AvCueDecision d = evaluateCueEvent(t, *fam_event, ctx);
    DG_CHECK(d.outcome() == "play_by_asset" ||
             d.outcome() == "play_by_tag");
    ctx.famHandleCreated = false;
    d = evaluateCueEvent(t, *fam_event, ctx);
    DG_CHECK_EQ(d.outcome(), std::string("no_handle"));
    ctx = AvCueContext();
    ctx.famHasAnimData = false;
    d = evaluateCueEvent(t, *fam_event, ctx);
    DG_CHECK_EQ(d.outcome(), std::string("no_play"));
    DG_CHECK_EQ(d.reason(), std::string("missing_anim_instanced_struct"));
  }
  if (dialogue_event != nullptr) {
    AvCueContext ctx;
    ctx.skip = true;
    AvCueDecision d = evaluateCueEvent(t, *dialogue_event, ctx);
    DG_CHECK_EQ(d.stringField("voice_route"),
                std::string("skipped_voice_branch"));
    ctx = AvCueContext();
    ctx.dialogueActiveInstanceValid = false;
    d = evaluateCueEvent(t, *dialogue_event, ctx);
    DG_CHECK_EQ(d.stringField("voice_route"),
                std::string("skipped_voice_branch"));
  }
  if (dialogue_no_voice != nullptr) {
    AvCueContext ctx;
    ctx.skip = true;
    AvCueDecision d = evaluateCueEvent(t, *dialogue_no_voice, ctx);
    DG_CHECK_EQ(d.stringField("voice_route"),
                std::string("suppressed_no_voice"));
    DG_CHECK(nullField(d, "voice_asset"));
  }
}

DG_TEST(recorded_only_commands_are_not_fabricated) {
  const AvCueTable& t = table();
  std::set<std::string> recorded_commands(
      t.summary().recordedOnlyCommands.begin(),
      t.summary().recordedOnlyCommands.end());
  int recorded_events = 0;
  for (const AvCueScript& script : t.scripts()) {
    for (const AvCueEvent& event : script.events) {
      if (recorded_commands.count(event.command) == 0) {
        continue;
      }
      ++recorded_events;
      const AvCommandSemantics* sem = t.findCommand(event.command);
      DG_CHECK(sem != nullptr);
      const AvCueDecision d = evaluateCueEvent(t, event);
      DG_CHECK(!d.modelled);
      DG_CHECK(d.recordedOnly);
      DG_CHECK_EQ(d.outcome(), std::string("recorded_only"));
      DG_CHECK_EQ(d.reason(), std::string("handler_not_modelled"));
      if (sem != nullptr) {
        DG_CHECK_EQ(d.confidence(), sem->confidence);
        DG_CHECK_EQ(d.stringField("av_kind"), sem->avKind);
        DG_CHECK_EQ(d.stringField("action"), sem->action);
      }
      DG_CHECK(!d.has("blocks"));
      DG_CHECK(!d.has("play_api"));
      DG_CHECK(!d.has("voice_route"));
    }
  }
  DG_CHECK_EQ(recorded_events, 60);
  for (const auto& name : recorded_commands) {
    bool has_event = false;
    for (const AvCueScript& script : t.scripts()) {
      for (const AvCueEvent& event : script.events) {
        if (event.command == name) {
          has_event = true;
          break;
        }
      }
      if (has_event) {
        break;
      }
    }
    DG_CHECK(has_event);
  }
}

DG_TEST(loader_rejects_malformed_tables) {
  AvCueTable bad;
  std::string error;
  DG_CHECK(!AvCueTable::parseFromJson("{\"schema\":\"not-a-table\"}", "bad",
                                      &bad, &error));
  DG_CHECK(error.find("schema") != std::string::npos);

  error.clear();
  DG_CHECK(!AvCueTable::parseFromJson("{\"schema\":", "bad-json", &bad,
                                      &error));
  DG_CHECK(error.find("JSON parse error") != std::string::npos);

  const std::string good = read_file(DG_AV_CUE_TABLE_PATH);
  DG_CHECK(good.size() > 1000);

  std::string wrong_schema = good;
  replace_once(wrong_schema, "\"schema\":\"dgps4.av-cue-table/v1\"",
               "\"schema\":\"dgps4.av-cue-table/v0\"");
  error.clear();
  DG_CHECK(!AvCueTable::parseFromJson(wrong_schema, "wrong-schema", &bad,
                                      &error));
  DG_CHECK(error.find("unexpected schema") != std::string::npos);

  std::string wrong_count = good;
  replace_once(wrong_count, "\"scripts_total\":126",
               "\"scripts_total\":125");
  error.clear();
  DG_CHECK(!AvCueTable::parseFromJson(wrong_count, "wrong-count", &bad,
                                      &error));
  DG_CHECK(error.find("summary counts do not match") != std::string::npos);

  std::string wrong_events = good;
  replace_once(wrong_events, "\"cue_events_total\":1782",
               "\"cue_events_total\":1781");
  error.clear();
  DG_CHECK(!AvCueTable::parseFromJson(wrong_events, "wrong-events", &bad,
                                      &error));
  DG_CHECK(error.find("summary counts do not match") != std::string::npos);

  std::string truncated = good.substr(0, good.size() - 25);
  error.clear();
  DG_CHECK(!AvCueTable::parseFromJson(truncated, "truncated", &bad, &error));
  DG_CHECK(error.find("JSON parse error") != std::string::npos);

  error.clear();
  DG_CHECK(!AvCueTable::loadFromFile("definitely_missing_av_table.json", &bad,
                                     &error));
  DG_CHECK(error.find("cannot open") != std::string::npos);

  error.clear();
  DG_CHECK(AvCueTable::loadFromFile(DG_AV_CUE_TABLE_PATH, &bad, &error));
  DG_CHECK(error.empty());
}

}  // namespace

int main() {
  const auto& tests = dg::test::registry();
  int failed_tests = 0;
  std::printf("Running %llu dg_av_cue_sequence tests\n",
              static_cast<unsigned long long>(tests.size()));
  for (const auto& test : tests) {
    const int before = dg::test::failure_count();
    std::printf("[ RUN  ] %s\n", test.name.c_str());
    test.fn();
    const int after = dg::test::failure_count();
    if (after == before) {
      std::printf("[  OK  ] %s\n", test.name.c_str());
    } else {
      std::printf("[ FAIL ] %s (%d failed checks)\n", test.name.c_str(),
                  after - before);
      ++failed_tests;
    }
  }
  const int total = static_cast<int>(tests.size());
  std::printf("Summary: %d/%d tests passed, %d failed checks\n",
              total - failed_tests, total, dg::test::failure_count());
  return failed_tests == 0 ? 0 : 1;
}
