// Host tests for the g04 Fam runtime: manifest loading/validation, flipbook
// timelines, character animation runtime (flipbook + d11 media + d04
// uploader), and the runner main().
//
// Media fixtures are synthetic 4x4 DGFV clips written to a temp directory;
// no original game assets are read or written.
#include <cmath>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <memory>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "fam_test_support.h"
#include "gameplay/fam_runtime.h"

using namespace dg::fam_test;

// ---------------------------------------------------------------------------
// Manifest loading + structural validation
// ---------------------------------------------------------------------------

TEST_CASE("fam_manifest.shipped_manifest_loads") {
  const FamManifest& m = shipped_manifest();
  CHECK_EQ(m.schema, std::string("dgps4.fam-runtime.v1"));
  CHECK_EQ(m.generator, std::string("tools/gameplay/build_fam_runtime_manifest.py"));
  CHECK_EQ(m.generator_version, std::string("1.0.0"));
  CHECK_EQ(m.source_sha256,
           std::string("08ccdad2772c1af42df1886e4bf0f14226be2003a6ed883b9a8e5c3353ed3e7c"));
  CHECK_EQ(m.source_bytes, static_cast<std::int64_t>(3088333));
  CHECK_EQ(m.validation_issues.size(), 0u);
  CHECK_EQ(m.animations.size(), 72u);
  CHECK_EQ(m.media_sources.size(), 54u);
  CHECK_EQ(m.flipbooks.size(), 30u);
  CHECK_EQ(m.trick.cutins.size(), 9u);
  CHECK_EQ(m.trick.skill_items.size(), 19u);
  CHECK_EQ(m.gaps.size(), 20u);

  // Character rig defaults (BP_BT0000).
  CHECK_EQ(m.characters.rig_asset,
           std::string("/Game/Bacchus/Gameplay/Character/Fam/BP_BT0000"));
  CHECK_EQ(m.characters.character_types.size(), 3u);
  CHECK_EQ(m.characters.character_types[2], std::string("C"));
  CHECK(near(m.characters.root_relative_location.z, 170.0));
  CHECK(near(m.characters.root_relative_scale.x, 0.075));
  CHECK(near(m.characters.flipbook_front_rotation_yaw, -90.0));
  CHECK(near(m.characters.flipbook_back_rotation_yaw, -90.0));
  CHECK(near(m.characters.movie_plane_relative_location.z, 170.0));
  CHECK(near(m.characters.movie_plane_relative_rotation.yaw, -90.0));
  CHECK(near(m.characters.movie_plane_relative_rotation.roll, 90.0));
  CHECK(near(m.characters.movie_plane_relative_scale.x, 2.816));
  CHECK(near(m.characters.movie_plane_relative_scale.y, 1.584));
  CHECK(near(m.characters.movie_plane_relative_scale.z, 5.28));
  CHECK_EQ(m.characters.lip_sync_mouth_table, std::string("DA_FamMouthTable"));
  CHECK_EQ(m.characters.mouth_clip_count, 11u);
  CHECK_EQ(m.characters.mouth_clip_names.size(), 11u);
  CHECK_EQ(m.characters.alcohol_max, 15);
  CHECK_EQ(m.characters.level_up_threshold, 5);
  CHECK_EQ(m.characters.level_up_threshold_offset_max, 2);
  CHECK_EQ(m.characters.media_players.size(), 2u);
  CHECK_EQ(m.characters.media_players[0], std::string("MP_MainGame_Fam_00"));
  CHECK_EQ(m.characters.media_players[1], std::string("MP_MainGame_Fam_01"));

  // Animation policy distribution.
  int media_count = 0;
  int flipbook_count = 0;
  int unresolved = 0;
  int enabled = 0;
  int disabled = 0;
  int flipbook_looping = 0;
  int reopen_true = 0;
  for (const FamAnimation& a : m.animations) {
    if (a.backend == Backend::Media) {
      ++media_count;
    } else {
      ++flipbook_count;
    }
    switch (a.loop_source) {
      case LoopSource::MediaDaEnabled: ++enabled; break;
      case LoopSource::MediaDaDisabled: ++disabled; break;
      case LoopSource::MediaPlayerSettingUnresolved: ++unresolved; break;
      case LoopSource::FlipbookLooping: ++flipbook_looping; break;
      case LoopSource::Unknown: break;
    }
    if (a.has_reopen_on_replay && a.reopen_on_replay) {
      ++reopen_true;
    }
  }
  CHECK_EQ(media_count, 62);
  CHECK_EQ(flipbook_count, 10);
  CHECK_EQ(enabled, 36);
  CHECK_EQ(disabled, 3);
  CHECK_EQ(unresolved, 23);
  CHECK_EQ(flipbook_looping, 10);
  CHECK_EQ(reopen_true, 7);

  // Media DA with Loop=Enabled.
  const FamAnimation* idle_c06 = m.find_animation("DA_FamAnim_Idle_C_06_Loop");
  REQUIRE(idle_c06 != nullptr);
  CHECK(idle_c06->backend == Backend::Media);
  CHECK_EQ(idle_c06->media_source, std::string("T_FAM_STANDBY_A_TYPEC_06"));
  CHECK_EQ(idle_c06->phase_key, std::string("idle"));
  CHECK(idle_c06->loop);
  CHECK(idle_c06->loop_source == LoopSource::MediaDaEnabled);
  CHECK_EQ(idle_c06->loop_raw, std::string("Enabled"));
  CHECK(near(idle_c06->duration_seconds, 0.791667));
  CHECK(!idle_c06->has_script);
  CHECK(!idle_c06->has_modifier(ModifierKind::Offset));

  // Media DA with Loop=Disabled.
  const FamAnimation* drink_key = m.find_animation("DA_FamAnim_Drink_A_Key");
  REQUIRE(drink_key != nullptr);
  CHECK(!drink_key->loop);
  CHECK(drink_key->loop_source == LoopSource::MediaDaDisabled);
  CHECK_EQ(drink_key->loop_raw, std::string("Disabled"));
  CHECK(near(drink_key->duration_seconds, 2.875));
  CHECK(drink_key->referenced_by_script_path);

  // Media DA with Loop=UseMediaPlayerSetting and reopen-on-replay.
  const FamAnimation* cheer = m.find_animation("DA_FamAnim_Cheer_A_00");
  REQUIRE(cheer != nullptr);
  CHECK_EQ(cheer->media_source, std::string("T_FAM_CHEERS_A_TYPEA"));
  CHECK(!cheer->loop);
  CHECK(cheer->loop_source == LoopSource::MediaPlayerSettingUnresolved);
  CHECK_EQ(cheer->loop_raw, std::string("UseMediaPlayerSetting"));
  CHECK(cheer->has_reopen_on_replay);
  CHECK(cheer->reopen_on_replay);
  CHECK(near(cheer->duration_seconds, 1.0));

  // Flipbook DA with script reference and offset modifier.
  const FamAnimation* win00 = m.find_animation("DA_FamAnim_Win_00");
  REQUIRE(win00 != nullptr);
  CHECK(win00->backend == Backend::Flipbook);
  CHECK(win00->has_flipbook);
  CHECK_EQ(win00->flipbook.front, std::string("PF_FAM_WIN_A_TYPEA_FRONT"));
  CHECK_EQ(win00->flipbook.back, std::string("PF_FAM_WIN_A_TYPEA_BACK"));
  CHECK_EQ(win00->flipbook.front_frames, 32u);
  CHECK_EQ(win00->flipbook.back_frames, 32u);
  CHECK(!win00->loop);
  CHECK(!win00->has_reopen_on_replay);
  CHECK(win00->has_script);
  CHECK_EQ(win00->script_name, std::string("CS_FamAnim_Win_00"));
  CHECK(near(win00->duration_seconds, 1.333333));

  const FamAnimation* puke00 = m.find_animation("DA_FamAnim_Puke_00");
  REQUIRE(puke00 != nullptr);
  const FamModifier* offset = puke00->find_modifier(ModifierKind::Offset);
  REQUIRE(offset != nullptr);
  CHECK_EQ(offset->class_name, std::string("BP_FamAnim_Offset_C"));
  CHECK(near(offset->offset_z, 5.0));
  CHECK(!puke00->has_modifier(ModifierKind::DisplayTransform));

  // Flipbook DA with front + back timelines and loop.
  const FamAnimation* idle_c02 = m.find_animation("DA_FamAnim_Idle_C_02");
  REQUIRE(idle_c02 != nullptr);
  CHECK(idle_c02->backend == Backend::Flipbook);
  CHECK(idle_c02->loop);
  CHECK(idle_c02->loop_source == LoopSource::FlipbookLooping);
  CHECK_EQ(idle_c02->loop_raw, std::string("true"));
  CHECK_EQ(idle_c02->flipbook.front,
           std::string("PF_FAM_STANDBY_A_TYPEC_02_FRONT"));
  CHECK_EQ(idle_c02->flipbook.back,
           std::string("PF_FAM_STANDBY_A_TYPEC_02_BACK"));
  CHECK_EQ(idle_c02->flipbook.front_frames, 6u);
  CHECK(idle_c02->flipbook.keep_loaded);
  CHECK(near(idle_c02->duration_seconds, 0.4));
  const FamFlipbook* c02_front =
      m.find_flipbook("PF_FAM_STANDBY_A_TYPEC_02_FRONT");
  REQUIRE(c02_front != nullptr);
  CHECK(near(c02_front->fps, 15.0));
  CHECK(!c02_front->fps_serialized);
  CHECK(c02_front->fps_default_used);
  CHECK_EQ(c02_front->num_frames, 6u);

  // Composite modifier set on DA_FamAnim_Drink_Final_C_00.
  const FamAnimation* drink_final = m.find_animation("DA_FamAnim_Drink_Final_C_00");
  REQUIRE(drink_final != nullptr);
  CHECK_EQ(drink_final->modifiers.size(), 3u);
  CHECK(drink_final->has_modifier(ModifierKind::DrinkStrong));
  const FamModifier* timeline =
      drink_final->find_modifier(ModifierKind::Timeline);
  REQUIRE(timeline != nullptr);
  CHECK_EQ(timeline->curve_vector, std::string("CurveVector_FamAnim_DrinkStrong"));
  CHECK(timeline->timeline_loop);
  CHECK(timeline->keep_alive);
  const FamModifier* display =
      drink_final->find_modifier(ModifierKind::DisplayTransform);
  REQUIRE(display != nullptr);
  CHECK(near(display->start_time, 4.1));
  CHECK(near(display->blend_in_time, 0.0));
  CHECK(near(display->scale_multiplier, 1.2));
  CHECK(near(display->offset_y, -5.0));
  CHECK(near(display->offset_z, -12.0));
  CHECK(display->bring_to_front);
  CHECK(display->keep_alive);
  const FamModifier* run_script = nullptr;
  for (const FamAnimation& a : m.animations) {
    if (a.name == "DA_FamAnim_Drink_Strong_A_00") {
      run_script = a.find_modifier(ModifierKind::RunEventScript);
    }
  }
  REQUIRE(run_script != nullptr);
  CHECK_EQ(run_script->event_script,
           std::string("DA_EventScript_FamAnim_Drink_Strong"));

  // Media source metadata.
  const FamMediaSource* standby = m.find_media_source("T_FAM_STANDBY_A_TYPEA_01");
  REQUIRE(standby != nullptr);
  CHECK_EQ(standby->mp4_filename, std::string("T_FAM_STANDBY_A_TYPEA_01.mp4"));
  CHECK_EQ(standby->width, 2560u);
  CHECK_EQ(standby->height, 1440u);
  CHECK(near(standby->fps, 24.0));
  CHECK_EQ(standby->frame_count, 48u);
  CHECK(near(standby->duration_seconds, 2.0));
  CHECK_EQ(standby->sha256,
           std::string("c77b64ebd81599fdf07ed79bc882a9ba220524251fcc00e083448c8a9cc632ed"));
  CHECK_EQ(standby->bytes, static_cast<std::uint64_t>(1173679));
  CHECK(standby->has_audio);
  CHECK_EQ(standby->audio_streams, 1u);
  CHECK(standby->faststart);
  CHECK_EQ(standby->ps4_action, std::string("transcode_1080p_h264_l42"));
  CHECK(!standby->filename_mismatch);
  CHECK(m.find_media_source("NoSuchSource") == nullptr);
  CHECK(m.find_animation("NoSuchAnimation") == nullptr);
  CHECK(m.find_flipbook("NoSuchFlipbook") == nullptr);

  // Trick flow (CS_Battle_FamRule_CutIn).
  const FamTrickFlow& t = m.trick;
  CHECK_EQ(t.flow_script, std::string("CS_Battle_FamRule_CutIn"));
  CHECK_EQ(t.cutin_da, std::string("DA_FamTrickCutIn"));
  CHECK(near(t.entry_wait_seconds, 0.33));
  CHECK_EQ(t.fullscreen_movie, std::string("T_FAM_RULE_CUTIN"));
  CHECK(t.fullscreen_chroma_key);
  CHECK(!t.fullscreen_wait);
  CHECK_EQ(t.single_sounds.size(), 3u);
  CHECK_EQ(t.single_sounds.at("Bottle"), std::string("FemmeTrick_Bottle"));
  CHECK_EQ(t.single_sounds.at("Rule"), std::string("FemmeTrick_Rule"));
  CHECK_EQ(t.single_sounds.at("Card"), std::string("FemmeTrick_Card"));
  CHECK_EQ(t.combo_threshold, 4);
  CHECK_EQ(t.combo_then_sound, std::string("FemmeTrick_Combo2"));
  CHECK_EQ(t.combo_else_sound, std::string("FemmeTrick_Combo1"));
  CHECK_EQ(t.trailing_level_value, 4);
  CHECK(!t.trailing_op_present);
  CHECK_EQ(t.trailing_animation, std::string("DA_FamAnim_Idle_C_06_Loop"));
  CHECK_EQ(t.deck_name, std::string("DA_FamSkillItem_Deck"));
  CHECK_EQ(t.deck_slot_count, 20);
  CHECK_EQ(t.deck_populated_slot_count, 0);
  const FamTrickCutInEntry* bottle = t.find_cutin("Bottle");
  REQUIRE(bottle != nullptr);
  CHECK_EQ(bottle->flipbook, std::string("PF_FAM_TRICK_TYPE-BOTTLE"));
  CHECK_EQ(bottle->enum_key_raw, std::string("EBCS_FamTrickCutIn::Bottle"));
  CHECK_EQ(bottle->num_frames, 42u);
  CHECK(near(bottle->fps, 24.0));
  CHECK(near(bottle->duration_seconds, 1.75));
  CHECK(!bottle->is_double);
  CHECK(bottle->resolves);
  const FamTrickCutInEntry* bottle_bottle = t.find_cutin("BottleBottle");
  REQUIRE(bottle_bottle != nullptr);
  CHECK(bottle_bottle->is_double);
  CHECK_EQ(bottle_bottle->flipbook,
           std::string("PF_FAM_TRICK_TYPE-BOTTLE-BOTTLE"));
  CHECK(t.find_cutin("NoSuchTrick") == nullptr);
  CHECK_EQ(t.select_sound("Bottle", 0), std::string("FemmeTrick_Bottle"));
  CHECK_EQ(t.select_sound("Rule", 3), std::string("FemmeTrick_Rule"));
  CHECK_EQ(t.select_sound("Card", 9), std::string("FemmeTrick_Card"));
  CHECK_EQ(t.select_sound("BottleBottle", 3), std::string("FemmeTrick_Combo1"));
  CHECK_EQ(t.select_sound("BottleBottle", 4), std::string("FemmeTrick_Combo2"));
  CHECK_EQ(t.select_sound("RuleCard", 7), std::string("FemmeTrick_Combo2"));
  CHECK_EQ(t.select_cutin_flipbook("RuleCard"),
           std::string("PF_FAM_TRICK_TYPE-RULE-CARD"));
  CHECK(t.select_cutin_flipbook("NoSuchTrick").empty());
  CHECK_EQ(m.find_flipbook("T_FAM_RULE_CUTIN"), nullptr);
  const FamMediaSource* rule_cutin = m.find_media_source("T_FAM_RULE_CUTIN");
  REQUIRE(rule_cutin != nullptr);
  CHECK_EQ(rule_cutin->frame_count, 42u);
  CHECK(near(rule_cutin->duration_seconds, 1.749958));
  CHECK(!rule_cutin->has_audio);

  // Skill items: 19 entries, ids 5/10/18 have CutInCategory None.
  const FamSkillItem* item1 = t.find_skill_item(1);
  REQUIRE(item1 != nullptr);
  CHECK_EQ(item1->name, std::string("DA_FamSkillItem_0001"));
  CHECK_EQ(item1->cutin_category, std::string("Rule"));
  CHECK_EQ(item1->cutin_category_raw,
           std::string("EBCS_FamTrickCategory::Rule"));
  REQUIRE(item1->effects.size() == 2u);
  CHECK_EQ(item1->effects[0].ability_class,
           std::string("BCS_FamSkillAbility_MultiplyGlassAlcohol"));
  CHECK(near(item1->effects[0].magnitude, 2.0));
  CHECK(item1->effects[0].resolves);
  CHECK_EQ(item1->effects[1].ability_class,
           std::string("BCS_FamSkillAbility_MultiplyCostCoin"));
  const FamSkillItem* item3 = t.find_skill_item(3);
  REQUIRE(item3 != nullptr);
  CHECK_EQ(item3->cutin_category, std::string("Bottle"));
  REQUIRE(item3->effects.size() == 1u);
  CHECK_EQ(item3->effects[0].ability_class,
           std::string("GA_FamSkillEffect_Chaser"));
  CHECK(near(item3->effects[0].magnitude, 0.0));  // null magnitude -> 0.0
  const FamSkillItem* item5 = t.find_skill_item(5);
  REQUIRE(item5 != nullptr);
  CHECK_EQ(item5->cutin_category, std::string("None"));
  CHECK(item1->cutin_category == "Rule");
  CHECK_EQ(t.find_skill_item(10)->effects.size(), 0u);
  CHECK(t.find_skill_item(99) == nullptr);
  CHECK(skill_item_triggers_cutin(*item1));
  CHECK(skill_item_triggers_cutin(*item3));
  CHECK(!skill_item_triggers_cutin(*item5));
  CHECK(!skill_item_triggers_cutin(*t.find_skill_item(10)));
  CHECK(!skill_item_triggers_cutin(*t.find_skill_item(18)));
  int trigger_count = 0;
  for (const FamSkillItem& item : t.skill_items) {
    if (skill_item_triggers_cutin(item)) {
      ++trigger_count;
    }
  }
  CHECK_EQ(trigger_count, 16);

  // Chooser table CT_MovieSource_Fam_V3.
  CHECK_EQ(m.chooser.table, std::string("CT_MovieSource_Fam_V3"));
  CHECK_EQ(m.chooser.fallback_animation, std::string("DA_FamAnim_Idle_A_00"));
  CHECK_EQ(m.chooser.phase_mapping.size(), 9u);
  const FamPhaseTable* cheers_table = m.chooser.find_phase("Cheers");
  REQUIRE(cheers_table != nullptr);
  CHECK_EQ(cheers_table->row_count, 9u);
  CHECK_EQ(cheers_table->results.size(), 9u);
  CHECK_EQ(cheers_table->results[2], std::string("DA_FamAnim_Cheer_B_00"));
  CHECK_EQ(cheers_table->result_type_sequence[2], std::string("B"));
  CHECK_EQ(m.chooser.resolve("Cheers", 2), std::string("DA_FamAnim_Cheer_B_00"));
  const FamPhaseTable* idle_table = m.chooser.find_phase("Idle");
  REQUIRE(idle_table != nullptr);
  CHECK_EQ(idle_table->row_count, 33u);
  CHECK_EQ(m.chooser.resolve("Idle", 32),
           std::string("DA_FamAnim_STANDBY_A_TYPEA_MABATAKI"));
  CHECK_EQ(m.chooser.resolve("Puke", 0), std::string("DA_FamAnim_Puke_00"));
  CHECK_EQ(m.chooser.resolve("Result.Weak", 6),
           std::string("DA_FamAnim_Idle_C_02"));
  CHECK_EQ(m.chooser.resolve("Puke", 6),
           std::string("DA_FamAnim_Idle_A_00"));  // row out of range -> fallback
  CHECK_EQ(m.chooser.resolve("NoSuchPhase", 0),
           std::string("DA_FamAnim_Idle_A_00"));
  CHECK(m.chooser.find_phase("Cheer") == nullptr);
  CHECK(m.chooser.find_phase("NoSuchPhase") == nullptr);

  // Phase grouping helper.
  std::vector<const FamAnimation*> puke = m.animations_in_phase("puke");
  CHECK_EQ(puke.size(), 6u);
  for (const FamAnimation* a : puke) {
    CHECK_EQ(a->phase_key, std::string("puke"));
  }
  CHECK_EQ(m.animations_in_phase("no_such_phase").size(), 0u);
}

TEST_CASE("fam_manifest.errors_and_validation") {
  TempDir tmp("manifest");
  bool threw = false;
  try {
    (void)load_fam_manifest_file(tmp.file("missing.json"));
  } catch (const FamManifestError& error) {
    threw = true;
    CHECK(contains(error.what(), "failed to open Fam runtime manifest"));
  }
  CHECK(threw);

  threw = false;
  try {
    (void)parse_fam_manifest("{not valid json");
  } catch (const FamManifestError& error) {
    threw = true;
    CHECK(contains(error.what(), "JSON parse error"));
  }
  CHECK(threw);

  threw = false;
  try {
    (void)parse_fam_manifest(R"({"schema":"wrong-schema"})");
  } catch (const FamManifestError& error) {
    threw = true;
    CHECK(contains(error.what(), "unsupported schema 'wrong-schema'"));
  }
  CHECK(threw);

  threw = false;
  try {
    (void)parse_fam_manifest("[]");
  } catch (const FamManifestError& error) {
    threw = true;
    CHECK(contains(error.what(), "$: expected object"));
  }
  CHECK(threw);

  threw = false;
  try {
    (void)parse_fam_manifest(
        R"({"schema":"dgps4.fam-runtime.v1","animations":"nope","media_sources":[],"flipbooks":[],"trick":{"cutins":[]},"chooser":{}})");
  } catch (const FamManifestError& error) {
    threw = true;
    CHECK(contains(error.what(), "animations: expected array"));
  }
  CHECK(threw);

  // A structurally broken-but-parseable manifest collects validation issues
  // instead of throwing, so tooling can report every gap at once.
  const char* broken = R"JSON({
    "schema": "dgps4.fam-runtime.v1",
    "generator": "unit-test",
    "animations": [
      {"name":"A_Media","backend":"media","media_source":"M_Missing","loop":false,"loop_source":"media_da_disabled","loop_raw":"Disabled"},
      {"name":"A_MediaEmpty","backend":"media","media_source":"","loop":false,"loop_source":"media_da_enabled","loop_raw":"Enabled"},
      {"name":"A_MediaWithFb","backend":"media","media_source":"M_Ok","flipbook":{"front":"F_Bad"},"loop":false,"loop_source":"media_da_disabled"},
      {"name":"A_Fb","backend":"flipbook","flipbook":{"front":"F_Missing","back":"F_BackMissing"},"loop":true,"loop_raw":true,"loop_source":"flipbook_b_looping"},
      {"name":"A_FbNoFb","backend":"flipbook","loop":false,"loop_raw":false,"loop_source":"flipbook_b_looping"},
      {"name":"A_UnknownLoop","backend":"media","media_source":"M_Ok","loop":false,"loop_raw":"Bogus","loop_source":"bogus"}
    ],
    "media_sources": [{"name":"M_Ok"}],
    "flipbooks": [
      {"name":"F_Bad","fps":0,"num_frames":5,"runs":[{"sprite":"S1","texture":"T1","frames":2}]}
    ],
    "trick": {
      "trailing_animation": "Nope",
      "cutins": [{"enum_key":"Bottle","flipbook":"F_Missing"}],
      "skill_items": [{"id":1,"name":"I1","cutin_category":"Bottle","effects":[{"ability_class":"Eff","magnitude":null,"resolves":false}]}]
    },
    "chooser": {
      "fallback_animation": "GhostFallback",
      "phase_mapping": {
        "P": {"row_count":3,"results":["A_Media","Ghost"],"result_type_sequence":["A"]}
      }
    },
    "gaps": ["gap one"]
  })JSON";
  const FamManifest broken_manifest = parse_fam_manifest(broken, "broken.json");
  CHECK_EQ(broken_manifest.generator, std::string("unit-test"));
  CHECK_EQ(broken_manifest.gaps.size(), 1u);
  CHECK_EQ(broken_manifest.validation_issues.size(), 15u);
  CHECK(manifest_has_issue(broken_manifest,
                           "animation A_Media references missing media source M_Missing"));
  CHECK(manifest_has_issue(broken_manifest,
                           "media animation A_MediaEmpty has empty media_source"));
  CHECK(manifest_has_issue(broken_manifest,
                           "media animation A_MediaWithFb also carries flipbook data"));
  CHECK(manifest_has_issue(broken_manifest,
                           "animation A_Fb references missing front flipbook F_Missing"));
  CHECK(manifest_has_issue(broken_manifest,
                           "animation A_Fb references missing back flipbook F_BackMissing"));
  CHECK(manifest_has_issue(broken_manifest,
                           "flipbook animation A_FbNoFb has no flipbook object"));
  CHECK(manifest_has_issue(broken_manifest,
                           "animation A_UnknownLoop has unknown loop_source"));
  CHECK(manifest_has_issue(broken_manifest, "flipbook F_Bad has invalid fps"));
  CHECK(manifest_has_issue(broken_manifest,
                           "flipbook F_Bad run frames sum 2 != num_frames 5"));
  CHECK(manifest_has_issue(broken_manifest,
                           "cut-in Bottle references missing flipbook F_Missing"));
  CHECK(manifest_has_issue(broken_manifest,
                           "trick trailing animation Nope is not in animations"));
  CHECK(manifest_has_issue(broken_manifest,
                           "chooser phase P row_count 3 != results size 2"));
  CHECK(manifest_has_issue(broken_manifest,
                           "chooser phase P result_type_sequence size mismatch"));
  CHECK(manifest_has_issue(broken_manifest,
                           "chooser phase P result Ghost is not in animations"));
  CHECK(manifest_has_issue(broken_manifest,
                           "chooser fallback GhostFallback is not in animations"));
  const FamSkillItem* broken_item = broken_manifest.trick.find_skill_item(1);
  REQUIRE(broken_item != nullptr);
  REQUIRE(broken_item->effects.size() == 1u);
  CHECK(!broken_item->effects[0].resolves);
  CHECK(near(broken_item->effects[0].magnitude, 0.0));

  // Minimal valid manifest with defaults (loop_raw bool, null reopen, empty
  // chooser/trick).
  const char* minimal = R"JSON({
    "schema": "dgps4.fam-runtime.v1",
    "animations": [
      {"name":"A_Fb","backend":"flipbook","flipbook":{"front":"F","back":"","loop":true,"keep_loaded":true,"front_frames":2,"back_frames":0,"front_duration_seconds":0.083333,"back_duration_seconds":0},"loop":true,"loop_source":"flipbook_b_looping","loop_raw":true,"reopen_on_replay":null,"duration_seconds":0.083333,"modifiers":[{"class":"BP_FamAnim_Offset_C","offset_z":5.0}]},
      {"name":"A_Media","backend":"media","media_source":"M","loop":false,"loop_source":"media_da_disabled","loop_raw":"Disabled","duration_seconds":1.0}
    ],
    "media_sources": [{"name":"M","mp4_filename":"M.mp4","width":16,"height":8,"fps":30,"frame_count":4,"duration_seconds":0.133333,"has_audio":false,"bytes":123}],
    "flipbooks": [{"name":"F","fps":24,"num_frames":2,"runs":[{"sprite":"s1","texture":"t1","frames":1},{"sprite":"s2","texture":"t2","frames":1}]}],
    "trick": {"cutins": [], "skill_items": []},
    "chooser": {}
  })JSON";
  const FamManifest simple = parse_fam_manifest(minimal, "minimal.json");
  CHECK_EQ(simple.validation_issues.size(), 0u);
  CHECK_EQ(simple.animations.size(), 2u);
  CHECK_EQ(simple.media_sources.size(), 1u);
  CHECK_EQ(simple.flipbooks.size(), 1u);
  CHECK(simple.characters.rig_asset.empty());
  CHECK(simple.chooser.fallback_animation.empty());
  CHECK_EQ(simple.chooser.resolve("Anything", 0), std::string());
  const FamAnimation* fb_anim = simple.find_animation("A_Fb");
  REQUIRE(fb_anim != nullptr);
  CHECK_EQ(fb_anim->loop_raw, std::string("true"));
  CHECK(!fb_anim->has_reopen_on_replay);
  CHECK(!fb_anim->reopen_on_replay);
  CHECK(!fb_anim->has_script);
  CHECK_EQ(fb_anim->modifiers.size(), 1u);
  CHECK(fb_anim->has_modifier(ModifierKind::Offset));
  const FamMediaSource* m_meta = simple.find_media_source("M");
  REQUIRE(m_meta != nullptr);
  CHECK_EQ(m_meta->bytes, static_cast<std::uint64_t>(123));
  CHECK_EQ(m_meta->width, 16u);
  CHECK(!m_meta->has_audio);
  const FamFlipbook* f_meta = simple.find_flipbook("F");
  REQUIRE(f_meta != nullptr);
  CHECK(!f_meta->fps_serialized);
  CHECK_EQ(f_meta->run_frame_count(), 2u);
  REQUIRE(f_meta->run_for_frame(1) != nullptr);
  CHECK_EQ(f_meta->run_for_frame(1)->texture, std::string("t2"));
  CHECK(f_meta->run_for_frame(2) == nullptr);
  CHECK_EQ(simple.trick.select_sound("BottleBottle", 0), std::string());

  // Duplicate identifiers throw.
  threw = false;
  try {
    (void)parse_fam_manifest(
        R"({"schema":"dgps4.fam-runtime.v1","animations":[{"name":"X","backend":"media","media_source":"M","loop":false,"loop_source":"media_da_disabled"},{"name":"X","backend":"media","media_source":"M","loop":false,"loop_source":"media_da_disabled"}],"media_sources":[{"name":"M"}],"flipbooks":[],"trick":{"cutins":[]},"chooser":{}})");
  } catch (const FamManifestError& error) {
    threw = true;
    CHECK(contains(error.what(), "duplicate animation name 'X'"));
  }
  CHECK(threw);

  threw = false;
  try {
    (void)parse_fam_manifest(
        R"({"schema":"dgps4.fam-runtime.v1","animations":[],"media_sources":[],"flipbooks":[],"trick":{"cutins":[{"enum_key":"Bottle","flipbook":"F"},{"enum_key":"Bottle","flipbook":"F"}]},"chooser":{}})");
  } catch (const FamManifestError& error) {
    threw = true;
    CHECK(contains(error.what(), "duplicate cut-in enum key 'Bottle'"));
  }
  CHECK(threw);

  threw = false;
  try {
    (void)parse_fam_manifest(
        R"({"schema":"dgps4.fam-runtime.v1","animations":[],"media_sources":[],"flipbooks":[],"trick":{"cutins":[{"enum_key":"B","flipbook":"F"}],"skill_items":[{"id":7},{"id":7}]},"chooser":{}})");
  } catch (const FamManifestError& error) {
    threw = true;
    CHECK(contains(error.what(), "duplicate skill item id 7"));
  }
  CHECK(threw);

  // File load through the real filesystem.
  TempDir tmp2("manifest_ok");
  const std::string path = tmp2.file("minimal.json");
  {
    std::ofstream out(path, std::ios::binary);
    REQUIRE(out.good());
    out << minimal;
    out.close();
    REQUIRE(out.good());
  }
  const FamManifest loaded = load_fam_manifest_file(path);
  CHECK_EQ(loaded.animations.size(), 2u);
  CHECK_EQ(loaded.validation_issues.size(), 0u);

  // to_string helpers.
  CHECK_EQ(std::string(to_string(Backend::Media)), std::string("media"));
  CHECK_EQ(std::string(to_string(Backend::Flipbook)), std::string("flipbook"));
  CHECK_EQ(std::string(to_string(LoopSource::MediaDaEnabled)),
           std::string("media_da_enabled"));
  CHECK_EQ(std::string(to_string(LoopSource::MediaDaDisabled)),
           std::string("media_da_disabled"));
  CHECK_EQ(std::string(to_string(LoopSource::MediaPlayerSettingUnresolved)),
           std::string("media_player_setting_unresolved"));
  CHECK_EQ(std::string(to_string(LoopSource::FlipbookLooping)),
           std::string("flipbook_b_looping"));
  CHECK_EQ(std::string(to_string(LoopSource::Unknown)), std::string("unknown"));
  CHECK_EQ(std::string(to_string(ModifierKind::Offset)), std::string("offset"));
  CHECK_EQ(std::string(to_string(ModifierKind::Timeline)), std::string("timeline"));
  CHECK_EQ(std::string(to_string(ModifierKind::DisplayTransform)),
           std::string("display_transform"));
  CHECK_EQ(std::string(to_string(ModifierKind::RunEventScript)),
           std::string("run_event_script"));
  CHECK_EQ(std::string(to_string(ModifierKind::DrinkStrong)),
           std::string("drink_strong"));
  CHECK_EQ(std::string(to_string(ModifierKind::Unknown)), std::string("unknown"));
  CHECK_EQ(std::string(to_string(FamPlaybackState::Idle)), std::string("idle"));
  CHECK_EQ(std::string(to_string(FamPlaybackState::Playing)), std::string("playing"));
  CHECK_EQ(std::string(to_string(FamPlaybackState::Paused)), std::string("paused"));
  CHECK_EQ(std::string(to_string(FamPlaybackState::Completed)),
           std::string("completed"));
  CHECK_EQ(std::string(to_string(FamPlaybackState::Failed)), std::string("failed"));
  CHECK_EQ(std::string(to_string(FamStepKind::Wait)), std::string("wait"));
  CHECK_EQ(std::string(to_string(FamStepKind::PlayAnimation)),
           std::string("play_animation"));
  CHECK_EQ(std::string(to_string(FamStepKind::PlayFlipbook)),
           std::string("play_flipbook"));
  CHECK_EQ(std::string(to_string(FamStepKind::PlayCutIn)), std::string("play_cutin"));
  CHECK_EQ(std::string(to_string(FamStepKind::PlaySound)),
           std::string("play_sound"));
  CHECK_EQ(std::string(to_string(FamStepKind::FullscreenMovie)),
           std::string("fullscreen_movie"));
  CHECK_EQ(std::string(to_string(FamSequenceState::Idle)), std::string("idle"));
  CHECK_EQ(std::string(to_string(FamSequenceState::Running)), std::string("running"));
  CHECK_EQ(std::string(to_string(FamSequenceState::Paused)), std::string("paused"));
  CHECK_EQ(std::string(to_string(FamSequenceState::Completed)),
           std::string("completed"));
  CHECK_EQ(std::string(to_string(FamSequenceState::Interrupted)),
           std::string("interrupted"));
  CHECK_EQ(std::string(to_string(FamEventType::AnimationStarted)),
           std::string("AnimationStarted"));
  CHECK_EQ(std::string(to_string(FamEventType::FrameChanged)),
           std::string("FrameChanged"));
  CHECK_EQ(std::string(to_string(FamEventType::VideoFramePresented)),
           std::string("VideoFramePresented"));
  CHECK_EQ(std::string(to_string(FamEventType::CutInInterrupted)),
           std::string("CutInInterrupted"));
  CHECK_EQ(std::string(to_string(FamEventType::FullscreenMovieRequested)),
           std::string("FullscreenMovieRequested"));
}

// ---------------------------------------------------------------------------
// Flipbook timelines
// ---------------------------------------------------------------------------

TEST_CASE("fam_flipbook.timeline_expansion_and_timing") {
  const FamManifest& m = shipped_manifest();
  for (const FamFlipbook& fb : m.flipbooks) {
    FamFlipbookTimeline timeline(fb);
    REQUIRE(timeline.valid());
    CHECK_EQ(timeline.flipbook_name(), fb.name);
    CHECK_EQ(timeline.frame_count(), fb.num_frames);
    CHECK_EQ(fb.run_frame_count(), fb.num_frames);
    CHECK(near(timeline.fps(), fb.fps));
    CHECK(near(timeline.duration_seconds(),
               static_cast<double>(fb.num_frames) / fb.fps));
    CHECK(near(fb.duration_seconds, timeline.duration_seconds(), 1e-5));
    CHECK_EQ(timeline.runs().size(), fb.runs.size());

    // Ordered RLE expansion: each run owns a contiguous frame range and every
    // frame maps back to the run's sprite/texture.
    std::uint32_t cursor = 0;
    for (std::size_t r = 0; r < fb.runs.size(); ++r) {
      const FamFlipbookRun& run = fb.runs[r];
      CHECK(run.frames > 0u);
      for (std::uint32_t i = 0; i < run.frames; ++i) {
        const std::uint32_t frame = cursor + i;
        CHECK_EQ(timeline.run_index_at(frame), r);
        const FamFlipbookRun* mapped = timeline.run_at(frame);
        REQUIRE(mapped != nullptr);
        CHECK_EQ(mapped->texture, run.texture);
        CHECK_EQ(timeline.texture_at(frame), run.texture);
        CHECK_EQ(timeline.sprite_at(frame), run.sprite);
        // Frame k begins at k / fps.
        CHECK_EQ(timeline.frame_at(static_cast<double>(frame) / fb.fps), frame);
        if (frame > 0) {
          // frame_at applies kFamTimeEpsilon (1e-9) before floor, so probe
          // clearly below the boundary (1e-6 s is well outside that epsilon).
          const double before = static_cast<double>(frame) / fb.fps - 1e-6;
          CHECK_EQ(timeline.frame_at(before), frame - 1);
        }
      }
      cursor += run.frames;
    }
    CHECK_EQ(cursor, fb.num_frames);
    CHECK_EQ(timeline.run_index_at(fb.num_frames), fb.runs.size());
    CHECK(timeline.run_at(fb.num_frames) == nullptr);
    CHECK(timeline.texture_at(fb.num_frames).empty());
    CHECK_EQ(timeline.frame_at(-1.0), 0u);
    CHECK_EQ(timeline.frame_at(0.0), 0u);
    CHECK_EQ(timeline.frame_at(timeline.duration_seconds()), fb.num_frames - 1);
    CHECK_EQ(timeline.frame_at(1e9), fb.num_frames - 1);
  }

  // 24 fps serialized flipbook: PF_FAM_CHEERS_A_TYPEA (24 frames, 1.0 s).
  const FamFlipbook* cheers = m.find_flipbook("PF_FAM_CHEERS_A_TYPEA");
  REQUIRE(cheers != nullptr);
  CHECK(cheers->fps_serialized);
  CHECK(!cheers->fps_default_used);
  CHECK_EQ(cheers->unique_sprite_count, 7u);
  FamFlipbookTimeline cheers_tl(*cheers);
  CHECK(near(cheers_tl.duration_seconds(), 1.0));
  CHECK_EQ(cheers_tl.frame_at(0.0), 0u);
  CHECK_EQ(cheers_tl.frame_at(1.0 / 24.0 - 1e-6), 0u);
  CHECK_EQ(cheers_tl.frame_at(1.0 / 24.0), 1u);
  CHECK_EQ(cheers_tl.frame_at(0.5), 12u);
  CHECK_EQ(cheers_tl.frame_at(0.9999), 23u);
  CHECK_EQ(cheers_tl.frame_at(1.0), 23u);
  CHECK_EQ(cheers_tl.texture_at(0), std::string("T_FAM_CHEERS_A_TYPEA_0001"));
  CHECK_EQ(cheers_tl.texture_at(3), std::string("T_FAM_CHEERS_A_TYPEA_0004"));
  CHECK_EQ(cheers_tl.texture_at(6), std::string("T_FAM_CHEERS_A_TYPEA_0007"));
  CHECK_EQ(cheers_tl.texture_at(23), std::string("T_FAM_CHEERS_A_TYPEA_0017"));
  CHECK_EQ(cheers_tl.sprite_at(23), std::string("T_FAM_CHEERS_A_TYPEA_0017_Sprite"));
  const std::uint32_t expected_run_lengths[7] = {3, 3, 3, 2, 2, 3, 8};
  for (std::size_t r = 0; r < 7; ++r) {
    CHECK_EQ(cheers_tl.runs()[r].frames, expected_run_lengths[r]);
  }

  // 15 fps fallback flipbook: FP_FAM_RESULT_A_TYPEB_01_FRONT (20f -> 4/3 s).
  const FamFlipbook* result_b = m.find_flipbook("FP_FAM_RESULT_A_TYPEB_01_FRONT");
  REQUIRE(result_b != nullptr);
  CHECK(!result_b->fps_serialized);
  CHECK(result_b->fps_default_used);
  FamFlipbookTimeline result_b_tl(*result_b);
  CHECK(near(result_b_tl.fps(), 15.0));
  CHECK(near(result_b_tl.duration_seconds(), 4.0 / 3.0));
  CHECK_EQ(result_b_tl.frame_at(1.0 / 15.0 - 1e-6), 0u);
  CHECK_EQ(result_b_tl.frame_at(1.0 / 15.0), 1u);
  CHECK_EQ(result_b_tl.frame_at(1.0), 15u);
  CHECK_EQ(result_b_tl.frame_at(4.0 / 3.0), 19u);

  // 15 fps 6-frame loop: PF_FAM_STANDBY_A_TYPEC_02_FRONT (0.4 s).
  const FamFlipbook* c02 = m.find_flipbook("PF_FAM_STANDBY_A_TYPEC_02_FRONT");
  REQUIRE(c02 != nullptr);
  FamFlipbookTimeline c02_tl(*c02);
  CHECK(near(c02_tl.duration_seconds(), 0.4));
  CHECK_EQ(c02_tl.frame_at(0.3999), 5u);
  CHECK_EQ(c02_tl.frame_at(0.4), 5u);
  CHECK_EQ(c02_tl.texture_at(0), std::string("T_FAM_STANDBY_A_TYPEC_02_FRONT_0001"));
  CHECK_EQ(c02_tl.texture_at(4), std::string("T_FAM_STANDBY_A_TYPEC_02_FRONT_0005"));
  CHECK_EQ(c02_tl.run_index_at(1), 0u);
  CHECK_EQ(c02_tl.run_index_at(2), 1u);
  CHECK_EQ(c02_tl.run_index_at(4), 2u);

  // Trick cut-in flipbook: PF_FAM_TRICK_TYPE-BOTTLE 42 frames @ 24 fps.
  const FamFlipbook* trick = m.find_flipbook("PF_FAM_TRICK_TYPE-BOTTLE");
  REQUIRE(trick != nullptr);
  CHECK_EQ(trick->area, std::string("trick"));
  FamFlipbookTimeline trick_tl(*trick);
  CHECK(near(trick_tl.duration_seconds(), 1.75));
  CHECK_EQ(trick_tl.runs().size(), 12u);
  CHECK_EQ(trick_tl.frame_at(0.0), 0u);
  CHECK_EQ(trick_tl.frame_at(1.75), 41u);
  CHECK_EQ(trick_tl.texture_at(0), std::string("T_FAM_TRICK_TYPE-BOTTLE_0001"));
  CHECK_EQ(trick_tl.texture_at(5), std::string("T_FAM_TRICK_TYPE-BOTTLE_0001"));
  CHECK_EQ(trick_tl.texture_at(6), std::string("T_FAM_TRICK_TYPE-BOTTLE_0007"));
  CHECK_EQ(trick_tl.texture_at(10), std::string("T_FAM_TRICK_TYPE-BOTTLE_0010"));
  CHECK_EQ(trick_tl.texture_at(11), std::string("T_FAM_TRICK_TYPE-BOTTLE_0012"));
  CHECK_EQ(trick_tl.texture_at(26), std::string("T_FAM_TRICK_TYPE-BOTTLE_0012"));
  CHECK_EQ(trick_tl.texture_at(27), std::string("T_FAM_TRICK_TYPE-BOTTLE_0028"));
  CHECK_EQ(trick_tl.texture_at(41), std::string("T_FAM_TRICK_TYPE-BOTTLE_0001"));

  // Default-constructed / degenerate timelines stay safe.
  FamFlipbookTimeline empty;
  CHECK(!empty.valid());
  CHECK_EQ(empty.frame_count(), 0u);
  CHECK_EQ(empty.frame_at(0.5), 0u);
  CHECK(empty.run_at(0) == nullptr);
  CHECK(empty.texture_at(0).empty());
  CHECK(empty.sprite_at(0).empty());
  FamFlipbook degenerate;
  degenerate.name = "Empty";
  degenerate.fps = 0.0;
  degenerate.num_frames = 0;
  FamFlipbookTimeline degenerate_tl(degenerate);
  CHECK(!degenerate_tl.valid());
  CHECK_EQ(degenerate_tl.frame_at(1.0), 0u);
}

// ---------------------------------------------------------------------------
// Character runtime: flipbook-backed animations
// ---------------------------------------------------------------------------

TEST_CASE("fam_character.flipbook_playback_loop_complete_interrupt") {
  const FamManifest& m = shipped_manifest();
  FamCharacterRuntime rt(m);

  std::vector<std::string> started;
  std::vector<std::string> interrupted;
  std::vector<std::string> stopped;
  std::vector<std::uint32_t> looped;
  std::vector<std::string> completed;
  std::vector<std::pair<FamPlaybackState, FamPlaybackState>> transitions;
  int callback_events = 0;
  int listener_only = 0;
  FamCharacterCallbacks cbs;
  cbs.on_animation_started = [&](const FamAnimation& a) {
    started.push_back(a.name);
  };
  cbs.on_animation_interrupted = [&](const FamAnimation& a,
                                     const std::string& reason) {
    interrupted.push_back(a.name + ":" + reason);
  };
  cbs.on_animation_stopped = [&](const FamAnimation& a,
                                 const std::string& reason) {
    stopped.push_back(a.name + ":" + reason);
  };
  cbs.on_animation_looped = [&](const FamAnimation&, std::uint32_t index) {
    looped.push_back(index);
  };
  cbs.on_animation_completed = [&](const FamAnimation& a) {
    completed.push_back(a.name);
  };
  cbs.on_state_changed = [&](FamPlaybackState from, FamPlaybackState to) {
    transitions.emplace_back(from, to);
  };
  cbs.on_event = [&](const FamEvent&) { ++callback_events; };
  rt.set_callbacks(cbs);
  rt.set_event_listener([&](const FamEvent&) { ++listener_only; });

  int total_events = 0;
  const auto take = [&]() {
    std::vector<FamEvent> events = rt.take_events();
    total_events += static_cast<int>(events.size());
    return events;
  };

  // --- Fresh start: DA_FamAnim_Win_00 (32 frames @ 24 fps, non-looping). ---
  CHECK(rt.state() == FamPlaybackState::Idle);
  CHECK(rt.current_animation() == nullptr);
  CHECK(rt.current_frame() == kNoFrame);
  const FamPlayResult win_play = rt.play("DA_FamAnim_Win_00");
  CHECK(win_play.ok);
  CHECK(win_play.started_new);
  CHECK(!win_play.replayed);
  CHECK(!win_play.interrupted_previous);
  CHECK(!win_play.reopened_media);
  CHECK_EQ(win_play.animation, std::string("DA_FamAnim_Win_00"));
  CHECK(win_play.error.empty());
  CHECK(rt.state() == FamPlaybackState::Playing);
  CHECK(rt.is_playing());
  CHECK(!rt.is_paused());
  REQUIRE(rt.current_animation() != nullptr);
  CHECK_EQ(rt.current_animation()->name, std::string("DA_FamAnim_Win_00"));
  CHECK(near(rt.duration_seconds(), 32.0 / 24.0));
  CHECK(near(rt.elapsed_seconds(), 0.0));
  CHECK(!rt.loop_enabled());
  CHECK_EQ(rt.loops_completed(), 0u);
  CHECK_EQ(rt.current_frame(), 0u);
  CHECK_EQ(rt.back_frame(), 0u);
  CHECK_EQ(rt.current_texture(),
           std::string("T_FAM_WIN_A_TYPEA_FRONT_0001"));
  CHECK_EQ(rt.current_sprite(), std::string("T_FAM_WIN_A_TYPEA_FRONT_0001_Sprite"));
  REQUIRE(rt.front_timeline() != nullptr);
  REQUIRE(rt.back_timeline() != nullptr);
  CHECK_EQ(rt.front_timeline()->frame_count(), 32u);
  CHECK_EQ(rt.back_timeline()->frame_count(), 32u);
  CHECK(rt.video_player() == nullptr);
  CHECK_EQ(rt.last_error(), std::string());

  std::vector<FamEvent> events = take();
  CHECK_EVENT_TYPES(events, FamEventType::AnimationStarted,
                    FamEventType::FrameChanged, FamEventType::FrameChanged);
  CHECK_EQ(events[0].animation, std::string("DA_FamAnim_Win_00"));
  CHECK_EQ(events[0].asset, std::string("PF_FAM_WIN_A_TYPEA_FRONT"));
  CHECK_EQ(events[1].layer, std::string("front"));
  CHECK_EQ(events[1].asset, std::string("PF_FAM_WIN_A_TYPEA_FRONT"));
  CHECK_EQ(events[1].frame_index, 0u);
  CHECK_EQ(events[1].detail, std::string("T_FAM_WIN_A_TYPEA_FRONT_0001"));
  CHECK_EQ(events[2].layer, std::string("back"));
  CHECK_EQ(events[2].asset, std::string("PF_FAM_WIN_A_TYPEA_BACK"));
  CHECK_EQ(events[2].frame_index, 0u);
  CHECK_EQ(events[2].detail, std::string("T_FAM_WIN_A_TYPEA_BACK_0001"));
  CHECK_EQ(started.size(), 1u);
  CHECK_EQ(started[0], std::string("DA_FamAnim_Win_00"));
  CHECK_EQ(transitions.size(), 1u);
  CHECK(transitions[0].first == FamPlaybackState::Idle);
  CHECK(transitions[0].second == FamPlaybackState::Playing);

  // Tick through the whole clip (80 ticks = 4/3 s).
  std::uint32_t front_frames[32] = {0};
  std::uint32_t back_frames[32] = {0};
  int front_count = 1;
  int back_count = 1;
  int first_frame1_tick = -1;
  int completed_tick = -1;
  FamEvent completed_event;
  for (int tick = 1; tick <= 80; ++tick) {
    rt.tick(kDt);
    const std::vector<FamEvent> step = take();
    for (const FamEvent& event : step) {
      if (event.type == FamEventType::FrameChanged) {
        if (event.layer == "front" && front_count < 32) {
          front_frames[front_count++] = event.frame_index;
        }
        if (event.layer == "back" && back_count < 32) {
          back_frames[back_count++] = event.frame_index;
        }
        if (event.frame_index == 1u && first_frame1_tick < 0) {
          first_frame1_tick = tick;
        }
      }
      if (event.type == FamEventType::AnimationCompleted) {
        CHECK_EQ(completed_tick, -1);
        completed_tick = tick;
        completed_event = event;
      }
    }
    if (tick < 80) {
      CHECK(rt.state() == FamPlaybackState::Playing);
    }
  }
  CHECK_EQ(first_frame1_tick, 3);   // tick 3: 0.05 s * 24 fps = 1.2
  CHECK_EQ(completed_tick, 80);     // tick 80: 80/60 s >= 32/24 s
  CHECK(rt.state() == FamPlaybackState::Completed);
  CHECK(!rt.is_playing());
  CHECK(near(rt.elapsed_seconds(), 32.0 / 24.0));
  CHECK_EQ(rt.current_frame(), 31u);
  CHECK_EQ(rt.back_frame(), 31u);
  CHECK_EQ(front_count, 32);
  CHECK_EQ(back_count, 32);
  for (std::uint32_t f = 0; f < 32; ++f) {
    CHECK_EQ(front_frames[f], f);
    CHECK_EQ(back_frames[f], f);
  }
  CHECK(completed_event.type == FamEventType::AnimationCompleted);
  CHECK_EQ(completed_event.animation, std::string("DA_FamAnim_Win_00"));
  CHECK_EQ(completed_event.asset, std::string("PF_FAM_WIN_A_TYPEA_FRONT"));
  CHECK_EQ(completed_event.frame_index, 31u);
  CHECK_EQ(completed_event.loop_index, 0u);
  CHECK(near(completed_event.time_seconds, 32.0 / 24.0));
  CHECK_EQ(completed.size(), 1u);
  CHECK_EQ(completed[0], std::string("DA_FamAnim_Win_00"));
  rt.tick(0.5);  // ignored while Completed
  CHECK(rt.state() == FamPlaybackState::Completed);
  CHECK(near(rt.elapsed_seconds(), 32.0 / 24.0));
  CHECK_EQ(take().size(), 0u);

  // --- Looping flipbook: DA_FamAnim_Idle_C_02 (6 frames @ 15 fps = 0.4 s). ---
  const FamPlayResult c02_play = rt.play("DA_FamAnim_Idle_C_02");
  CHECK(c02_play.ok);
  CHECK(c02_play.started_new);
  CHECK(!c02_play.replayed);
  CHECK(!c02_play.interrupted_previous);  // Win_00 was Completed, not active
  CHECK_EQ(c02_play.animation, std::string("DA_FamAnim_Idle_C_02"));
  CHECK(rt.state() == FamPlaybackState::Playing);
  CHECK(rt.loop_enabled());
  CHECK(near(rt.duration_seconds(), 0.4));
  CHECK_EQ(rt.current_frame(), 0u);
  events = take();
  CHECK_EVENT_TYPES(events, FamEventType::AnimationStarted,
                    FamEventType::FrameChanged, FamEventType::FrameChanged);
  CHECK_EQ(events[0].asset, std::string("PF_FAM_STANDBY_A_TYPEC_02_FRONT"));
  CHECK_EQ(events[1].detail, std::string("T_FAM_STANDBY_A_TYPEC_02_FRONT_0001"));
  CHECK_EQ(events[2].detail, std::string("T_FAM_STANDBY_A_TYPEC_02_BACK_0001"));
  // Win_00 was already Completed, so no AnimationInterrupted was emitted.
  CHECK(interrupted.empty());

  // Laps are 24 ticks = 0.4 s. 6 frames @ 15 fps: a new frame every 4 ticks
  // (frames 1..5 at ticks 4, 8, 12, 16, 20), then tick 24 wraps to frame 0.
  for (int lap = 1; lap <= 2; ++lap) {
    for (int tick = 1; tick <= 24; ++tick) {
      rt.tick(kDt);
      events = take();
      if (tick == 24) {
        CHECK_EVENT_TYPES(events, FamEventType::AnimationLooped,
                          FamEventType::FrameChanged,
                          FamEventType::FrameChanged);
        REQUIRE(events.size() == 3u);
        CHECK_EQ(events[0].animation, std::string("DA_FamAnim_Idle_C_02"));
        CHECK_EQ(events[0].asset,
                 std::string("PF_FAM_STANDBY_A_TYPEC_02_FRONT"));
        CHECK_EQ(events[0].loop_index, static_cast<std::uint32_t>(lap));
        CHECK(near(events[0].time_seconds, 0.0));
        CHECK_EQ(events[1].layer, std::string("front"));
        CHECK_EQ(events[1].frame_index, 0u);
        CHECK_EQ(events[2].layer, std::string("back"));
        CHECK_EQ(events[2].frame_index, 0u);
      } else if (tick % 4 == 0) {
        const std::uint32_t frame = static_cast<std::uint32_t>(tick / 4);
        CHECK_EVENT_TYPES(events, FamEventType::FrameChanged,
                          FamEventType::FrameChanged);
        REQUIRE(events.size() == 2u);
        CHECK_EQ(events[0].layer, std::string("front"));
        CHECK_EQ(events[0].frame_index, frame);
        CHECK_EQ(events[0].loop_index,
                 static_cast<std::uint32_t>(lap - 1));
        CHECK_EQ(events[1].layer, std::string("back"));
        CHECK_EQ(events[1].frame_index, frame);
      } else {
        CHECK_EQ(events.size(), 0u);
      }
    }
    CHECK(rt.state() == FamPlaybackState::Playing);
    CHECK_EQ(rt.loops_completed(), static_cast<std::uint32_t>(lap));
    CHECK(near(rt.elapsed_seconds(), 0.0));
    CHECK_EQ(rt.current_frame(), 0u);
  }
  CHECK_EQ(rt.current_texture(),
           std::string("T_FAM_STANDBY_A_TYPEC_02_FRONT_0001"));
  REQUIRE(looped.size() == 2u);
  CHECK_EQ(looped[0], 1u);
  CHECK_EQ(looped[1], 2u);

  // --- Pause / resume. ---
  CHECK(rt.pause());
  CHECK(rt.state() == FamPlaybackState::Paused);
  CHECK(rt.is_paused());
  CHECK(!rt.is_playing());
  events = take();
  CHECK_EVENT_TYPES(events, FamEventType::AnimationPaused);
  CHECK_EQ(events[0].animation, std::string("DA_FamAnim_Idle_C_02"));
  CHECK(!rt.pause());
  CHECK_EQ(take().size(), 0u);
  rt.tick(0.2);
  CHECK(near(rt.elapsed_seconds(), 0.0));
  CHECK_EQ(rt.loops_completed(), 2u);
  CHECK(rt.resume());
  CHECK(rt.state() == FamPlaybackState::Playing);
  events = take();
  CHECK_EVENT_TYPES(events, FamEventType::AnimationResumed);
  CHECK(!rt.resume());
  CHECK(!rt.resume());
  CHECK_EQ(take().size(), 0u);
  // Idle->Playing (Win_00), Playing->Completed (Win_00), Completed->Playing
  // (Idle_C_02), Playing->Paused, Paused->Playing.
  REQUIRE(transitions.size() == 5u);
  CHECK(transitions[1].first == FamPlaybackState::Playing);
  CHECK(transitions[1].second == FamPlaybackState::Completed);
  CHECK(transitions[2].first == FamPlaybackState::Completed);
  CHECK(transitions[2].second == FamPlaybackState::Playing);
  CHECK(transitions[3].first == FamPlaybackState::Playing);
  CHECK(transitions[3].second == FamPlaybackState::Paused);
  CHECK(transitions.back().first == FamPlaybackState::Paused);
  CHECK(transitions.back().second == FamPlaybackState::Playing);

  // --- Interrupt an active animation with a different DA. ---
  rt.tick(kDt);  // 0.0167 s * 15 fps = 0.25 -> still frame 0
  CHECK_EQ(take().size(), 0u);
  const FamPlayResult puke_play = rt.play("DA_FamAnim_Puke_00");
  CHECK(puke_play.ok);
  CHECK(puke_play.started_new);
  CHECK(!puke_play.replayed);
  CHECK(puke_play.interrupted_previous);
  CHECK_EQ(puke_play.animation, std::string("DA_FamAnim_Puke_00"));
  events = take();
  CHECK_EVENT_TYPES(events, FamEventType::AnimationInterrupted,
                    FamEventType::AnimationStarted, FamEventType::FrameChanged,
                    FamEventType::FrameChanged);
  CHECK_EQ(events[0].animation, std::string("DA_FamAnim_Idle_C_02"));
  CHECK_EQ(events[0].asset, std::string("PF_FAM_STANDBY_A_TYPEC_02_FRONT"));
  CHECK_EQ(events[0].detail, std::string("replaced"));
  CHECK_EQ(events[1].animation, std::string("DA_FamAnim_Puke_00"));
  CHECK_EQ(events[1].asset, std::string("PF_FAM_PUKE_A_01_FRONT"));
  REQUIRE(interrupted.size() == 1u);
  CHECK_EQ(interrupted[0], std::string("DA_FamAnim_Idle_C_02:replaced"));
  CHECK(rt.state() == FamPlaybackState::Playing);
  CHECK(near(rt.duration_seconds(), 33.0 / 24.0));
  CHECK(near(rt.elapsed_seconds(), 0.0));
  CHECK_EQ(rt.loops_completed(), 0u);
  CHECK(!rt.loop_enabled());
  CHECK_EQ(rt.current_frame(), 0u);
  CHECK_EQ(rt.current_texture(), std::string("T_FAM_PUKE_A_01_FRONT_0001"));

  // --- Replay while Playing: same DA, no interruption, restart from 0. ---
  for (int tick = 1; tick <= 3; ++tick) {
    rt.tick(kDt);
  }
  events = take();
  CHECK_EVENT_TYPES(events, FamEventType::FrameChanged,
                    FamEventType::FrameChanged);
  CHECK_EQ(events[0].frame_index, 1u);
  CHECK(near(rt.elapsed_seconds(), 0.05));
  CHECK_EQ(rt.current_frame(), 1u);
  const FamPlayResult replay = rt.play("DA_FamAnim_Puke_00");
  CHECK(replay.ok);
  CHECK(replay.replayed);
  CHECK(!replay.started_new);
  CHECK(!replay.interrupted_previous);
  CHECK(!replay.reopened_media);
  CHECK_EQ(replay.animation, std::string("DA_FamAnim_Puke_00"));
  events = take();
  CHECK_EVENT_TYPES(events, FamEventType::AnimationReplayed,
                    FamEventType::FrameChanged, FamEventType::FrameChanged);
  CHECK_EQ(events[0].animation, std::string("DA_FamAnim_Puke_00"));
  CHECK_EQ(events[0].asset, std::string("PF_FAM_PUKE_A_01_FRONT"));
  CHECK_EQ(events[0].detail, std::string("restart"));
  CHECK_EQ(events[1].frame_index, 0u);
  CHECK_EQ(events[2].layer, std::string("back"));
  CHECK_EQ(events[2].frame_index, 0u);
  CHECK(near(rt.elapsed_seconds(), 0.0));
  CHECK_EQ(rt.current_frame(), 0u);
  CHECK_EQ(started.size(), 3u);  // Win_00, Idle_C_02, Puke_00 (replay adds none)

  // --- Complete the 33-frame non-looping clip (83 ticks = 1.3833 s). ---
  int puke_completed_tick = 0;
  for (int tick = 1; tick <= 83; ++tick) {
    rt.tick(kDt);
    events = take();
    if (has_event(events, FamEventType::AnimationCompleted)) {
      CHECK_EQ(puke_completed_tick, 0);
      puke_completed_tick = tick;
      CHECK_EVENT_TYPES(events, FamEventType::AnimationCompleted);
      CHECK_EQ(events.back().frame_index, 32u);
      CHECK_EQ(events.back().loop_index, 0u);
      CHECK(near(events.back().time_seconds, 33.0 / 24.0));
    }
  }
  CHECK_EQ(puke_completed_tick, 83);
  CHECK(rt.state() == FamPlaybackState::Completed);
  CHECK(near(rt.elapsed_seconds(), 33.0 / 24.0));
  CHECK_EQ(rt.current_frame(), 32u);
  REQUIRE(completed.size() == 2u);
  CHECK_EQ(completed[0], std::string("DA_FamAnim_Win_00"));
  CHECK_EQ(completed[1], std::string("DA_FamAnim_Puke_00"));

  // --- Replay from Completed emits AnimationStarted (not Replayed). ---
  const FamPlayResult restart = rt.play("DA_FamAnim_Puke_00");
  CHECK(restart.ok);
  CHECK(restart.replayed);
  CHECK(restart.started_new);
  CHECK(!restart.interrupted_previous);
  CHECK(rt.state() == FamPlaybackState::Playing);
  events = take();
  CHECK_EVENT_TYPES(events, FamEventType::AnimationStarted,
                    FamEventType::FrameChanged, FamEventType::FrameChanged);
  CHECK_EQ(events[0].detail, std::string("restart_from_completed"));
  CHECK_EQ(started.size(), 4u);
  CHECK_EQ(started[3], std::string("DA_FamAnim_Puke_00"));
  CHECK_EQ(completed.size(), 2u);  // replay does not add a completion

  // --- Replay options: loop override, force_restart, metadata tags. ---
  FamPlayRequest override_req;
  override_req.loop_override = true;
  override_req.tag = "tagged";
  override_req.no_voice = true;
  override_req.keep_camera = true;
  const FamPlayResult forced = rt.play("DA_FamAnim_Puke_00", override_req);
  CHECK(forced.ok);
  CHECK(forced.replayed);
  CHECK(!forced.started_new);
  CHECK(rt.loop_enabled());  // override even though manifest loop=false
  events = take();
  CHECK_EVENT_TYPES(events, FamEventType::AnimationReplayed,
                    FamEventType::FrameChanged, FamEventType::FrameChanged);
  // With loop enabled, 83 ticks wrap once and stay Playing.
  bool saw_loop = false;
  for (int tick = 1; tick <= 83; ++tick) {
    rt.tick(kDt);
    events = take();
    if (has_event(events, FamEventType::AnimationLooped)) {
      saw_loop = true;
      CHECK_EVENT_TYPES(events, FamEventType::AnimationLooped,
                        FamEventType::FrameChanged, FamEventType::FrameChanged);
      CHECK_EQ(events[0].loop_index, 1u);
    }
    CHECK(rt.state() == FamPlaybackState::Playing);
  }
  CHECK(saw_loop);
  CHECK_EQ(rt.loops_completed(), 1u);

  // --- Stop. ---
  rt.tick(kDt);
  take();
  rt.stop("test_stop");
  CHECK(rt.state() == FamPlaybackState::Idle);
  CHECK(rt.current_animation() == nullptr);
  CHECK(rt.current_frame() == kNoFrame);
  CHECK(rt.front_timeline() == nullptr);
  CHECK(rt.back_timeline() == nullptr);
  CHECK(near(rt.elapsed_seconds(), 0.0));
  CHECK(near(rt.duration_seconds(), 0.0));
  events = take();
  CHECK_EVENT_TYPES(events, FamEventType::AnimationStopped);
  CHECK_EQ(events[0].animation, std::string("DA_FamAnim_Puke_00"));
  CHECK_EQ(events[0].asset, std::string("PF_FAM_PUKE_A_01_FRONT"));
  CHECK_EQ(events[0].detail, std::string("test_stop"));
  REQUIRE(stopped.size() == 1u);
  CHECK_EQ(stopped[0], std::string("DA_FamAnim_Puke_00:test_stop"));
  rt.stop();
  CHECK_EQ(take().size(), 0u);
  CHECK(rt.state() == FamPlaybackState::Idle);

  // --- play_search: chooser lookup, fallback and failure preservation. ---
  const FamPlayResult search_ok = rt.play_search("Result.Weak", 0);
  CHECK(search_ok.ok);
  CHECK(search_ok.started_new);
  CHECK_EQ(search_ok.animation, std::string("DA_FamAnim_Result_B_01"));
  CHECK(rt.state() == FamPlaybackState::Playing);
  CHECK(rt.loop_enabled());
  CHECK(near(rt.duration_seconds(), 20.0 / 15.0));
  events = take();
  CHECK_EVENT_TYPES(events, FamEventType::AnimationStarted,
                    FamEventType::FrameChanged, FamEventType::FrameChanged);
  CHECK_EQ(events[0].asset, std::string("FP_FAM_RESULT_A_TYPEB_01_FRONT"));
  CHECK_EQ(events[1].detail, std::string("T_FAM_RESULT_A_TYPEB_01_FRONT_0001"));
  CHECK_EQ(events[2].detail, std::string("T_FAM_RESULT_A_TYPEB_01_BACK_0001"));

  // Unknown phase falls back to DA_FamAnim_Idle_A_00 (a media DA); without an
  // uploader the request fails and the current animation keeps playing.
  const FamPlayResult search_fail = rt.play_search("NoSuchPhase", 0);
  CHECK(!search_fail.ok);
  CHECK(!search_fail.started_new);
  CHECK(!search_fail.replayed);
  CHECK(!search_fail.interrupted_previous);
  CHECK_EQ(search_fail.animation, std::string("DA_FamAnim_Idle_A_00"));
  CHECK(contains(search_fail.error, "requires a video frame uploader"));
  events = take();
  CHECK_EVENT_TYPES(events, FamEventType::PlaybackFailed);
  CHECK_EQ(events[0].animation, std::string("DA_FamAnim_Idle_A_00"));
  CHECK_EQ(events[0].detail, search_fail.error);
  CHECK(contains(rt.last_error(), "requires a video frame uploader"));
  REQUIRE(rt.current_animation() != nullptr);
  CHECK_EQ(rt.current_animation()->name, std::string("DA_FamAnim_Result_B_01"));
  CHECK(rt.state() == FamPlaybackState::Playing);
  CHECK(interrupted.size() == 1u);  // unchanged
  rt.tick(kDt);
  CHECK_EQ(rt.current_frame(), 0u);
  rt.tick(kDt);
  rt.tick(kDt);  // 3/60 s * 15 fps = 0.75 -> still frame 0; tick 4 -> frame 1
  rt.tick(kDt);
  events = take();
  CHECK_EVENT_TYPES(events, FamEventType::FrameChanged,
                    FamEventType::FrameChanged);
  CHECK_EQ(events[0].frame_index, 1u);

  const FamPlayResult search_replay = rt.play_search("Result.Weak", 2);
  CHECK(search_replay.ok);
  CHECK(search_replay.replayed);
  CHECK_EQ(search_replay.animation, std::string("DA_FamAnim_Result_B_01"));
  take();

  CHECK_EQ(total_events, callback_events);
  CHECK_EQ(total_events, listener_only);
}

// Runner shared by all g04 Fam test translation units (test_fam_runtime.cpp,
// test_fam_media.cpp, test_fam_sequence.cpp). Supports the same arguments as
// the core dg_tests runner: --list, --filter <name>, --filter=<name>.
int main(int argc, char** argv) {
  std::string filter;
  bool list_only = false;
  for (int i = 1; i < argc; ++i) {
    const std::string_view arg =
        argv[i] != nullptr ? std::string_view(argv[i]) : std::string_view();
    if (arg == "--list") {
      list_only = true;
    } else if (arg == "--filter") {
      if (i + 1 >= argc || argv[i + 1] == nullptr) {
        std::cerr << "error: --filter requires a value\n";
        return 2;
      }
      filter = argv[++i];
    } else if (arg.rfind("--filter=", 0) == 0) {
      filter = std::string(arg.substr(9));
    } else {
      std::cerr << "error: unknown test argument: " << arg << "\n";
      return 2;
    }
  }
  if (list_only) {
    for (const dg::test::TestCase& test_case : dg::test::registry()) {
      std::cout << test_case.name << '\n';
    }
    return 0;
  }
  return dg::test::run_all(filter);
}

