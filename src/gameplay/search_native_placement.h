// Drunken Goddess Reflux PS4 port - recovered native search placement bridge
// (task p16, helper agent-2; B02 catalog placement).
//
// Maps the cooked search catalog onto the recovered native
// DrawSearchAssignments body (0x144e2c080, p06 U02):
//
//   1. BCS_GameLevelDataAsset draw fields (exe 0x144de6870 CDO constructor,
//      p16_agent39 evidence):
//        +0x58 SoulDropCount          default 3  (DrawSearchAssignments limit)
//        +0x5c UniqueSoulDrawRate     default 80 (percent, weight cap 0..100)
//        +0x60/+0x68 SoulSpotCandidates default {8,7,3,9} (spot enum bytes)
//      The cooked DA_GameLevel_01..05 assets serialize none of these fields, so
//      every shipped level inherits the CDO values.
//   2. Each cooked soul becomes one NativeDrawSpot (native soul object):
//        id          = 1 + catalog index (stable host id; see native_soul_id)
//        weight      = DrawWeight (obj+0xf4)
//        category    = 1 iff EBCS_SoulCategory::Unique (obj+0x3c; p06 U04
//                      "only exact byte 1 (Unique) bypasses owned count").
//                      All 38 weighted cooked souls are Unique, so every
//                      weighted candidate lands in native pool B.
//        group_key   = nonzero FNV-1a 64 equality surrogate for DrawSeriesID
//                      (native pool-A grouping compares only group_key
//                      equality at obj+0xf8; pool B does not group, and no
//                      shipped weighted soul is category 0).
//        mode        = 0 omitted AppearOn (pass-2 draw pool, flag 0); 1
//                      explicit AppearOn=Lose (pass-1 Lose selection, flag 1,
//                      appear_on bytes from FixedSpotCandidates). Explicit
//                      AppearOn=Win is not present on any cooked soul asset.
//        eligibility = SoulDef::enabled, AppearCondition fields (min level,
//                      allowed levels, RequiredLevelWinCount -> +0x120,
//                      RequiredSoulIDs, RequiredUnlockedSpecialDrinkCount,
//                      RequiredTipID), AcquireEffect.GrantKeyItems.Num()
//                      (+0x198), acquired counts.
//   3. Guaranteed fixed-spot souls without explicit AppearOn (Gold01/Silver01)
//      are placed at their fixed spot only when the recovered eligibility
//      predicate 0x144e2f600 accepts them ("guaranteed when available", p06
//      U03/U04); they consume no draw RNG. Explicit AppearOn=Lose souls
//      (Ice01..03) are produced by native pass 1 on a Lose result
//      (param3_byte == 0); ordinary weighted Unique souls are produced by
//      native pass 2 on a Win result (param3_byte != 0).
//
// The record spot byte is the EBCS_SearchModeInteractPointID numeric value; the
// byte -> catalog spot_short table is supplied by the caller because the enum
// values live in the stripped executable (p16_agent39 evidence). No numeric
// fallback table is invented here; unmapped bytes are reported, never named.

#pragma once

#include <cstdint>
#include <map>
#include <string>
#include <string_view>
#include <vector>

#include "gameplay/search_collection.h"

namespace dg::gameplay::search_placement {

using search::NativeDrinkElement;
using search::NativeDrawInput;
using search::NativeDrawOutput;
using search::NativeDrawRecord;
using search::NativeDrawSpot;

// BCS_GameLevelDataAsset draw fields (+0x58/+0x5c/+0x60/+0x68), CDO defaults.
struct LevelDrawData {
  int soul_drop_count = 3;
  int unique_soul_draw_rate = 80;
  std::vector<std::uint8_t> soul_spot_candidates{8, 7, 3, 9};
};

struct CatalogDrawContext {
  int level = 1;
  int phase = 0;
  bool final_level_flag = false;
  bool is_challenge_mode = false;
  bool progress_present = true;
  bool flag_satisfied = false;
  std::vector<NativeDrinkElement> unlocked_drinks;
  // Acquired-count map keyed by catalog soul_id; absent == 0.
  std::map<std::string, int> acquired_soul_counts;
  // Native seed_pair[1] LCG state (DrawSearchAssignments evolves this dword).
  std::uint32_t seed_state = 0;
  // 0: Lose result (pass 1 only); != 0: Win result (pass 1 + pass 2).
  std::uint8_t param3_byte = 1;
  LevelDrawData level_data;
  // EBCS_SearchModeInteractPointID numeric byte -> catalog spot_short.
  std::map<std::uint8_t, std::string> spot_by_enum;
};

// Populates ctx.spot_by_enum from the recovered stripped-exe
// EBCS_SearchModeInteractPointID table (p16_agent39, exe array 0x1478d6e30):
// the 29 actor-backed enum bytes map to their exact cooked map actor
// spot_short. Values without a placed map actor (0 None, 1 BarEntrance,
// 27 FamRoomDocuments, 29 FamRoomMemo, 33 ToiletPaintingDoorSide) are omitted;
// unknown bytes are never invented.
void apply_recovered_spot_map(CatalogDrawContext& ctx);

// Populates ctx.level_data from the recovered cooked BCS_GameLevelDataAsset
// draw fields (p16_agent39; all 5 cooked levels omit the serialized fields and
// inherit the CDO defaults 3 / 80 / {8,7,3,9}). Returns false for an invalid
// 1-based level index (caller keeps existing level_data unchanged).
bool apply_recovered_level_draw_data(CatalogDrawContext& ctx,
                                     int one_based_level);

// Convenience: apply the recovered spot enum map + cooked level draw data.
// Returns false when one_based_level is outside 1..5 (spot map still applied).
bool apply_recovered_catalog_defaults(CatalogDrawContext& ctx,
                                      int one_based_level);

// Stable host id for a catalog soul: 1 + catalog index, 0 when unknown.
std::uint64_t native_soul_id(const search::Catalog& catalog, std::string_view soul_id);
// Inverse lookup; empty when unknown or 0.
std::string catalog_soul_id(const search::Catalog& catalog, std::uint64_t id);

// Builds the native soul/spot table in catalog.souls order.
std::vector<NativeDrawSpot> build_native_spots(const search::Catalog& catalog,
                                               const CatalogDrawContext& ctx);

// Builds the complete NativeDrawInput (level data bytes = SoulSpotCandidates,
// limit = SoulDropCount, weight_cap = UniqueSoulDrawRate, spots = table).
NativeDrawInput build_native_draw_input(const search::Catalog& catalog,
                                        const CatalogDrawContext& ctx);

struct PlacementAssignment {
  std::uint32_t spot_byte = 0;  // 0 for direct fixed-guaranteed placements
  std::string spot_short;
  std::string soul_id;
  std::uint64_t native_soul_id = 0;
  bool fixed_guaranteed = false;
};

struct PlacementResult {
  NativeDrawOutput draw;
  std::vector<NativeDrawSpot> native_spots;
  // Host presentation order: eligible guaranteed fixed-spot souls in catalog
  // order, followed by native draw records in record order.
  std::vector<PlacementAssignment> assignments;
  // Records whose spot byte is not in ctx.spot_by_enum or whose native soul
  // id is unknown; never silently assigned.
  std::vector<NativeDrawRecord> unmapped_records;
};

// Runs the recovered native draw once over the catalog and resolves output
// records back to catalog spot_short/soul_id strings.
PlacementResult place_catalog_souls(const search::Catalog& catalog,
                                    const CatalogDrawContext& ctx);

}  // namespace dg::gameplay::search_placement
