// r19 host tests for the Fam integration layer: compiled manifest catalog
// joins (g04/x09/x10/x08/x05), x09 -> d04 render bridge, and the deterministic
// headless Fam runtime host (chooser branches, representative trick sequences,
// fullscreen movie branch, fixed-step trace).
//
// All atlas pages, DGFV clips and prepared-movie payloads are synthetic
// fixtures created in temp directories during the test run; the committed
// manifests are read-only inputs. No original game payload is read or written.
#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <memory>
#include <sstream>
#include <stdexcept>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "fam_test_support.h"
#include "gameplay/fam_asset_catalog.h"
#include "gameplay/fam_render_bridge.h"
#include "gameplay/fam_runtime.h"
#include "gameplay/fam_runtime_host.h"
#include "render/renderer.h"
#include "test_framework.h"
#include "video/host_sources.h"
#include "video/video_player.h"
#include "video/video_types.h"

using namespace dg::fam_test;
using namespace dg::gameplay::fam::integration;

namespace {

// ---------------------------------------------------------------------------
// Shared helpers
// ---------------------------------------------------------------------------

FamCatalogPaths shipped_paths() {
  FamCatalogPaths paths;
  paths.fam_manifest = DG_FAM_MANIFEST_PATH;
  paths.flipbook_manifest = DG_FAM_FLIPBOOK_MANIFEST_PATH;
  paths.prepared_movies_manifest = DG_FAM_MOVIES_MANIFEST_PATH;
  paths.model_fragment = DG_FAM_MODEL_FRAGMENT_PATH;
  paths.audio_metadata = DG_FAM_AUDIO_METADATA_PATH;
  return paths;
}

// Loads the committed manifests once per test binary. Throws on failure (the
// TEST_CASE wrapper would abort the process; a load failure is a hard bug).
const FamAssetCatalog& shipped_catalog() {
  static const FamAssetCatalog catalog = [] {
    FamAssetCatalog loaded;
    std::string error;
    if (!FamAssetCatalog::load(shipped_paths(), &loaded, &error)) {
      throw std::runtime_error("shipped catalog load failed: " + error);
    }
    return loaded;
  }();
  return catalog;
}

void write_text_file(const std::string& path, const std::string& text) {
  std::ofstream out(path, std::ios::binary | std::ios::trunc);
  out.write(text.data(), static_cast<std::streamsize>(text.size()));
}

std::uint64_t fnv1a64(const std::vector<std::uint8_t>& data) {
  std::uint64_t hash = 14695981039346656037ull;
  for (std::uint8_t byte : data) {
    hash ^= static_cast<std::uint64_t>(byte);
    hash *= 1099511628211ull;
  }
  return hash;
}

std::string hex64(std::uint64_t value) {
  char buffer[32];
  std::snprintf(buffer, sizeof(buffer), "%016llx",
                static_cast<unsigned long long>(value));
  return std::string(buffer);
}

bool near_f(float actual, double expected, double eps = 1e-3) {
  return std::fabs(static_cast<double>(actual) - expected) <= eps;
}

bool trace_has(const FamRuntimeHost& host, std::string_view kind,
               std::string_view needle) {
  for (const FamTraceEntry& entry : host.trace()) {
    if (entry.kind == kind &&
        entry.detail.find(std::string(needle)) != std::string::npos) {
      return true;
    }
  }
  return false;
}

std::size_t trace_count_containing(const FamRuntimeHost& host,
                                   std::string_view kind,
                                   std::string_view needle) {
  std::size_t count = 0;
  for (const FamTraceEntry& entry : host.trace()) {
    if (entry.kind == kind &&
        entry.detail.find(std::string(needle)) != std::string::npos) {
      ++count;
    }
  }
  return count;
}

// Deterministic opaque synthetic RGBA8 atlas page: each slot band gets a
// distinct solid color derived from its band index.
FamAtlasPageProvider patterned_atlas_provider(std::uint64_t* calls = nullptr) {
  return [calls](const FamAtlasPage& page, FamLoadedAtlasPage* out,
                 std::string* error) -> bool {
    if (calls != nullptr) {
      ++*calls;
    }
    if (out == nullptr || page.width == 0 || page.height == 0) {
      if (error != nullptr) {
        *error = "invalid synthetic page request";
      }
      return false;
    }
    const std::uint64_t bytes =
        static_cast<std::uint64_t>(page.width) * page.height * 4u;
    out->width = page.width;
    out->height = page.height;
    out->rgba.resize(static_cast<std::size_t>(bytes));
    const std::uint32_t slots = page.slots == 0 ? 1 : page.slots;
    for (std::uint32_t y = 0; y < page.height; ++y) {
      const std::uint32_t band = static_cast<std::uint32_t>(
          (static_cast<std::uint64_t>(y) * slots) / page.height);
      const std::uint8_t r = static_cast<std::uint8_t>((band * 37u + 20u) & 0xFFu);
      const std::uint8_t g = static_cast<std::uint8_t>((band * 91u + 70u) & 0xFFu);
      const std::uint8_t b = static_cast<std::uint8_t>((band * 53u + 140u) & 0xFFu);
      std::uint8_t* row =
          out->rgba.data() + static_cast<std::size_t>(y) * page.width * 4u;
      for (std::uint32_t x = 0; x < page.width; ++x) {
        row[x * 4u + 0u] = r;
        row[x * 4u + 1u] = g;
        row[x * 4u + 2u] = b;
        row[x * 4u + 3u] = 255u;
      }
    }
    return true;
  };
}

struct Pixel {
  int r = 0;
  int g = 0;
  int b = 0;
  int a = 0;
};

Pixel read_pixel(const std::vector<std::uint8_t>& fb, std::uint32_t width,
                 std::uint32_t x, std::uint32_t y) {
  const std::size_t index =
      (static_cast<std::size_t>(y) * width + x) * 4u;
  Pixel p;
  p.r = fb[index + 0];
  p.g = fb[index + 1];
  p.b = fb[index + 2];
  p.a = fb[index + 3];
  return p;
}

bool pixel_near(const Pixel& p, int r, int g, int b, int a, int tol = 2) {
  return std::abs(p.r - r) <= tol && std::abs(p.g - g) <= tol &&
         std::abs(p.b - b) <= tol && std::abs(p.a - a) <= tol;
}

bool init_software_renderer(dg::render::Renderer* renderer, std::uint32_t width,
                            std::uint32_t height, std::string* error) {
  dg::render::RendererConfig config;
  config.backend = dg::render::BackendKind::Software;
  config.width = width;
  config.height = height;
  return renderer->initialize(config, error);
}

}  // namespace

// ---------------------------------------------------------------------------
// Catalog: load + joins against the committed compiled manifests
// ---------------------------------------------------------------------------

TEST_CASE("fam_integration.catalog_loads_and_joins_compiled_manifests") {
  const FamAssetCatalog& cat = shipped_catalog();
  CHECK(cat.loaded());
  CHECK(cat.issues().empty());
  CHECK(cat.paths().fam_manifest == std::string(DG_FAM_MANIFEST_PATH));
  CHECK(cat.paths().flipbook_manifest ==
        std::string(DG_FAM_FLIPBOOK_MANIFEST_PATH));
  CHECK(cat.paths().prepared_movies_manifest ==
        std::string(DG_FAM_MOVIES_MANIFEST_PATH));
  CHECK(cat.paths().model_fragment == std::string(DG_FAM_MODEL_FRAGMENT_PATH));
  CHECK(cat.paths().audio_metadata == std::string(DG_FAM_AUDIO_METADATA_PATH));

  const FamCatalogSummary& s = cat.summary();
  CHECK_EQ(s.animations, static_cast<std::size_t>(72));
  CHECK_EQ(s.media_animations, static_cast<std::size_t>(62));
  CHECK_EQ(s.flipbook_animations, static_cast<std::size_t>(10));
  CHECK_EQ(s.g04_flipbooks, static_cast<std::size_t>(30));
  CHECK_EQ(s.flipbook_descriptors, static_cast<std::size_t>(74));
  CHECK_EQ(s.flipbook_joins_matched, static_cast<std::size_t>(30));
  CHECK_EQ(s.flipbook_bindings_matched, static_cast<std::size_t>(20));
  CHECK_EQ(s.total_flipbook_pages, static_cast<std::size_t>(77));
  CHECK_EQ(s.multi_page_flipbooks, static_cast<std::size_t>(2));
  CHECK_EQ(s.resolved_flipbook_materials, static_cast<std::size_t>(45));
  CHECK_EQ(s.flipbook_materials_unset, static_cast<std::size_t>(29));
  CHECK_EQ(s.media_sources, static_cast<std::size_t>(54));
  CHECK_EQ(s.media_joins_matched, static_cast<std::size_t>(54));
  CHECK_EQ(s.prepared_movies, static_cast<std::size_t>(85));
  CHECK_EQ(s.prepared_fam_movies, static_cast<std::size_t>(54));
  CHECK_EQ(s.chooser_phases, static_cast<std::size_t>(9));
  CHECK_EQ(s.chooser_rows, static_cast<std::size_t>(110));
  CHECK_EQ(s.trick_cutins, static_cast<std::size_t>(9));
  CHECK_EQ(s.trick_skill_items, static_cast<std::size_t>(19));
  CHECK_EQ(s.trick_audio_cues_resolved, static_cast<std::size_t>(5));
  CHECK_EQ(s.audio_cues, static_cast<std::size_t>(890));
  CHECK_EQ(s.audio_unique_names, static_cast<std::size_t>(886));
  CHECK_EQ(s.model_entries, static_cast<std::size_t>(354));
  CHECK_EQ(s.model_data_entries, static_cast<std::size_t>(265));
  CHECK_EQ(s.model_raw_entries, static_cast<std::size_t>(89));
  CHECK_EQ(s.model_materials, static_cast<std::size_t>(263));
  CHECK_EQ(s.fam_model_materials, static_cast<std::size_t>(4));

  CHECK_EQ(cat.flipbooks().size(), static_cast<std::size_t>(74));
  CHECK_EQ(cat.media_joins().size(), static_cast<std::size_t>(54));
  CHECK_EQ(cat.movies().size(), static_cast<std::size_t>(85));
  CHECK_EQ(cat.models().size(), static_cast<std::size_t>(354));
  CHECK_EQ(cat.audio_cues().size(), static_cast<std::size_t>(890));
  CHECK(!cat.model_notes().empty());
  CHECK(contains(cat.model_notes(), "2D-only"));

  // --- x09 flipbook descriptor + g04 join (trick cut-in Bottle) ----------
  const FamFlipbookDescriptor* bottle =
      cat.descriptor_for_flipbook("PF_FAM_TRICK_TYPE-BOTTLE");
  REQUIRE(bottle != nullptr);
  CHECK_EQ(bottle->id, std::string("pf_fam_trick_type-bottle"));
  CHECK_EQ(bottle->asset_name, std::string("PF_FAM_TRICK_TYPE-BOTTLE"));
  CHECK_EQ(bottle->group, std::string("fam"));
  CHECK_EQ(bottle->category, std::string("fam_trick"));
  CHECK_EQ(bottle->frame_count, 42u);
  CHECK_EQ(bottle->frames.size(), static_cast<std::size_t>(11));
  CHECK_EQ(bottle->keyframes.size(), static_cast<std::size_t>(42));
  CHECK_EQ(bottle->pages.size(), static_cast<std::size_t>(1));
  CHECK_EQ(bottle->duration_ms, 1750u);
  CHECK(near(bottle->fps_value(), 24.0, 1e-9));
  CHECK(near(bottle->duration_value(), 1.75, 1e-9));
  CHECK(!bottle->loop);
  CHECK(!bottle->has_default_material);
  CHECK(bottle->default_material.empty());
  CHECK(bottle->default_material_entry_path.empty());
  CHECK(bottle->render_hints.depth_test);
  CHECK(!bottle->render_hints.overlay);
  CHECK(!bottle->render_hints.alpha_test);
  REQUIRE(bottle->pages.size() == 1u);
  const FamAtlasPage& bottle_page = bottle->pages[0];
  CHECK_EQ(bottle_page.page, 0u);
  CHECK_EQ(bottle_page.path,
           std::string("textures/anim/pf_fam_trick_type-bottle/p0"));
  CHECK_EQ(bottle_page.width, 668u);
  CHECK_EQ(bottle_page.height, 7304u);
  CHECK_EQ(bottle_page.columns, 1u);
  CHECK_EQ(bottle_page.rows, 11u);
  CHECK_EQ(bottle_page.slots, 11u);
  CHECK_EQ(bottle_page.bytes, static_cast<std::uint64_t>(668ull * 7304ull * 4ull));
  CHECK_EQ(bottle_page.codec, std::string("zlib"));
  CHECK_EQ(bottle_page.sha256.size(), static_cast<std::size_t>(64));

  const FamAtlasPage* frame_page = nullptr;
  const FamAtlasFrame* frame10 = bottle->frame_for_playback(10, &frame_page);
  REQUIRE(frame10 != nullptr);
  REQUIRE(frame_page != nullptr);
  CHECK(frame_page == &bottle_page);
  CHECK_EQ(frame10->slot, 4u);  // keyframes[10].slot == 4
  CHECK_EQ(frame10->sprite,
           std::string("T_FAM_TRICK_TYPE-BOTTLE_0010_Sprite"));
  CHECK_EQ(frame10->rect.y, 4u * 664u);
  CHECK_EQ(frame10->rect.width, 668u);
  CHECK_EQ(frame10->rect.height, 664u);
  const FamAtlasFrame* frame33 = bottle->frame_for_playback(33);
  REQUIRE(frame33 != nullptr);
  CHECK_EQ(frame33->slot, 10u);
  CHECK_EQ(frame33->rect.y, 10u * 664u);
  const FamAtlasFrame* frame41 = bottle->frame_for_playback(41);
  REQUIRE(frame41 != nullptr);
  CHECK_EQ(frame41->slot, 0u);
  CHECK(bottle->frame_for_playback(42) == nullptr);
  CHECK(bottle->find_page(0) != nullptr);
  CHECK(bottle->find_page(1) == nullptr);
  CHECK(bottle->find_frame(10) != nullptr);
  CHECK(bottle->find_frame(11) == nullptr);
  CHECK(cat.find_flipbook("PF_FAM_TRICK_TYPE-BOTTLE") == bottle);
  CHECK(cat.find_flipbook("NO_SUCH_FLIPBOOK") == nullptr);

  // --- multi-page x09 flipbook (Win back: page 0 has 8 slots, page 1 has 1) -
  const FamFlipbookDescriptor* win_back =
      cat.descriptor_for_flipbook("PF_FAM_WIN_A_TYPEA_BACK");
  REQUIRE(win_back != nullptr);
  CHECK_EQ(win_back->pages.size(), static_cast<std::size_t>(2));
  CHECK_EQ(win_back->frame_count, 32u);
  CHECK_EQ(win_back->frames.size(), static_cast<std::size_t>(9));
  CHECK_EQ(win_back->pages[0].width, 3840u);
  CHECK_EQ(win_back->pages[0].height, 4320u);
  CHECK_EQ(win_back->pages[1].path,
           std::string("textures/anim/pf_fam_win_a_typea_back/p1"));
  CHECK_EQ(win_back->pages[1].slots, 1u);
  CHECK_EQ(win_back->pages[1].bytes,
           static_cast<std::uint64_t>(3840ull * 1080ull * 4ull));
  int pages_seen_lo = 0;
  int pages_seen_hi = 0;
  for (std::uint32_t frame_index = 0; frame_index < win_back->frame_count;
       ++frame_index) {
    const FamAtlasPage* p = nullptr;
    const FamAtlasFrame* cell = win_back->frame_for_playback(frame_index, &p);
    REQUIRE(cell != nullptr);
    REQUIRE(p != nullptr);
    if (p->page == 0) {
      ++pages_seen_lo;
    } else if (p->page == 1) {
      ++pages_seen_hi;
    }
  }
  CHECK(pages_seen_lo > 0);
  CHECK(pages_seen_hi > 0);
  CHECK_EQ(pages_seen_lo + pages_seen_hi, 32);
  const FamAtlasPage* last_page = nullptr;
  const FamAtlasFrame* last_cell = win_back->frame_for_playback(31, &last_page);
  REQUIRE(last_cell != nullptr);
  REQUIRE(last_page != nullptr);
  CHECK_EQ(last_page->page, 1u);
  CHECK_EQ(last_cell->slot, 8u);
  CHECK_EQ(last_cell->rect.x, 0u);
  CHECK_EQ(last_cell->rect.y, 0u);
  CHECK(win_back->frame_for_playback(32) == nullptr);

  // --- x08 material join ------------------------------------------------
  const FamFlipbookDescriptor* puke_front =
      cat.descriptor_for_flipbook("PF_FAM_PUKE_A_01_FRONT");
  REQUIRE(puke_front != nullptr);
  CHECK(puke_front->has_default_material);
  CHECK_EQ(puke_front->default_material, std::string("BaseM_SpriteMaterial"));
  CHECK_EQ(puke_front->default_material_entry_path,
           std::string("data/models/materials/basem_spritematerial"));
  CHECK(puke_front->render_hints.depth_test);
  CHECK(cat.has_model_material("BaseM_SpriteMaterial"));
  CHECK(cat.has_model_material("basem_spritematerial"));
  CHECK(!cat.has_model_material("NoSuchMaterial"));
  CHECK_EQ(cat.model_material_path("BaseM_SpriteMaterial"),
           std::string("data/models/materials/basem_spritematerial"));
  CHECK(cat.model_material_path("NoSuchMaterial").empty());
  const FamModelEntry* material =
      cat.find_model("data/models/materials/basem_spritematerial");
  REQUIRE(material != nullptr);
  CHECK_EQ(material->dataset, std::string("model_material"));
  CHECK_EQ(material->type, std::string("data"));
  CHECK(cat.find_model("data/models/materials/mi_fam_movie") != nullptr);
  CHECK(cat.find_model("data/models/materials/m_event000_famwave") != nullptr);
  CHECK(cat.find_model("data/models/nope") == nullptr);

  // --- x10 prepared movie join + g04 media source match ------------------
  const FamMediaJoin* rule_join = cat.find_media("T_FAM_RULE_CUTIN");
  REQUIRE(rule_join != nullptr);
  CHECK_EQ(rule_join->media_name, std::string("T_FAM_RULE_CUTIN"));
  CHECK_EQ(rule_join->mp4_filename, std::string("T_FAM_RULE_CUTIN.mp4"));
  CHECK_EQ(rule_join->file_path,
           std::string("./Bacchus/Movie/Fam/T_FAM_RULE_CUTIN.mp4"));
  CHECK_EQ(rule_join->prepared_index, 51u);
  CHECK_EQ(rule_join->output_relpath, std::string("movies/movie_51.mp4"));
  CHECK_EQ(rule_join->app0_path, std::string("/app0/movies/movie_51.mp4"));
  // Canonical uniform720 manifest: e04 action was remux_faststart but the
  // prepared output is a 1280x720 High@L4.0 transcode.
  CHECK_EQ(rule_join->prepared_action, std::string("transcode"));
  CHECK_EQ(rule_join->width, 1920u);
  CHECK_EQ(rule_join->height, 1080u);
  CHECK_EQ(rule_join->frame_count, 42u);
  CHECK(near(rule_join->fps, 24.0, 1e-9));
  CHECK(near(rule_join->duration_seconds, 1.749958, 1e-6));
  CHECK_EQ(rule_join->output_width, 1280u);
  CHECK_EQ(rule_join->output_height, 720u);
  CHECK_EQ(rule_join->input_bytes, static_cast<std::uint64_t>(653707));
  CHECK_EQ(rule_join->input_sha256.size(), static_cast<std::size_t>(64));
  CHECK_EQ(rule_join->output_sha256.size(), static_cast<std::size_t>(64));
  CHECK(rule_join->output_bytes > 0);
  CHECK(rule_join->source_relpath.size() > rule_join->file_path.size());
  CHECK(rule_join->source_relpath.find(
            "Bacchus/Movie/Fam/T_FAM_RULE_CUTIN.mp4") != std::string::npos);
  const dg::runtime::PreparedMovieInfo* rule_movie =
      cat.prepared_movie_for(*rule_join);
  REQUIRE(rule_movie != nullptr);
  CHECK_EQ(rule_movie->index, 51u);
  CHECK_EQ(rule_movie->filename, std::string("T_FAM_RULE_CUTIN.mp4"));
  CHECK_EQ(rule_movie->category, std::string("Fam"));
  CHECK_EQ(rule_movie->outputRelpath, std::string("movies/movie_51.mp4"));
  CHECK_EQ(rule_movie->e04Action, std::string("remux_faststart"));
  CHECK_EQ(rule_movie->action, std::string("transcode"));
  CHECK(rule_movie->ok);
  CHECK(cat.movies().byFilename("T_FAM_RULE_CUTIN.mp4") == rule_movie);
  CHECK(cat.movies().byIndex(51) == rule_movie);

  const FamMediaJoin* standby_join =
      cat.find_media("T_FAM_STANDBY_A_TYPEA_01");
  REQUIRE(standby_join != nullptr);
  CHECK_EQ(standby_join->prepared_index, 14u);
  CHECK_EQ(standby_join->output_relpath, std::string("movies/movie_14.mp4"));
  CHECK_EQ(standby_join->prepared_action, std::string("transcode"));
  CHECK_EQ(standby_join->width, 2560u);
  CHECK_EQ(standby_join->height, 1440u);
  CHECK_EQ(standby_join->output_width, 1280u);
  CHECK_EQ(standby_join->output_height, 720u);
  CHECK_EQ(standby_join->frame_count, 48u);
  CHECK(cat.find_media("NO_SUCH_MEDIA") == nullptr);

  // --- x05 audio metadata enrichment -------------------------------------
  const FamAudioCue* bottle_cue = cat.find_audio_cue("FemmeTrick_Bottle");
  REQUIRE(bottle_cue != nullptr);
  CHECK_EQ(bottle_cue->name, std::string("FemmeTrick_Bottle"));
  CHECK_EQ(bottle_cue->channels, 2u);
  CHECK_EQ(bottle_cue->sample_rate, 48000u);
  CHECK(near(bottle_cue->duration_seconds, 1.0933334, 1e-6));
  CHECK(!bottle_cue->looping);
  CHECK(bottle_cue->has_stream);
  CHECK_EQ(bottle_cue->stream_format, std::string("BINKA"));
  CHECK_EQ(bottle_cue->stream_data_bytes, static_cast<std::uint64_t>(28419));
  const FamAudioCue* combo2_cue = cat.find_audio_cue("FemmeTrick_Combo2");
  REQUIRE(combo2_cue != nullptr);
  CHECK_EQ(combo2_cue->stream_data_bytes, static_cast<std::uint64_t>(44131));
  CHECK(cat.find_audio_cue("BATTLE_TRICK_PUKEYKISS_000") != nullptr);
  CHECK(cat.find_audio_cue("NO_SUCH_CUE") == nullptr);

  // --- chooser table integrity + representative branches ------------------
  const auto& phases = cat.fam().chooser.phase_mapping;
  CHECK_EQ(phases.size(), static_cast<std::size_t>(9));
  std::size_t rows_checked = 0;
  for (const auto& entry : phases) {
    const FamPhaseTable& table = entry.second;
    CHECK_EQ(table.results.size(), static_cast<std::size_t>(table.row_count));
    for (std::uint32_t row = 0;
         row < static_cast<std::uint32_t>(table.results.size()); ++row) {
      const FamChosenAnimation chosen = cat.choose(entry.first, row);
      CHECK_EQ(chosen.phase_key, entry.first);
      CHECK_EQ(chosen.row_index, row);
      CHECK_EQ(chosen.animation, table.results[row]);
      CHECK(!chosen.fallback_used);
      CHECK(chosen.animation_exists);
      ++rows_checked;
    }
  }
  CHECK_EQ(rows_checked, static_cast<std::size_t>(110));

  const FamChosenAnimation idle0 = cat.choose("Idle", 0);
  CHECK_EQ(idle0.animation, std::string("DA_FamAnim_Idle_A_00"));
  CHECK(!idle0.fallback_used);
  CHECK(idle0.animation_exists);
  CHECK(idle0.backend == Backend::Media);
  CHECK_EQ(idle0.media_source, std::string("T_FAM_STANDBY_A_TYPEA_01"));
  CHECK(idle0.flipbook_front.empty());

  const FamChosenAnimation result_weak1 = cat.choose("Result.Weak", 1);
  CHECK_EQ(result_weak1.animation, std::string("DA_FamAnim_Result_A_01"));
  CHECK(!result_weak1.fallback_used);
  CHECK(result_weak1.animation_exists);
  CHECK(result_weak1.backend == Backend::Flipbook);
  CHECK_EQ(result_weak1.flipbook_front,
           std::string("FP_FAM_RESULT_A_TYPEA_01_FRONT"));
  CHECK_EQ(result_weak1.flipbook_back,
           std::string("FP_FAM_RESULT_A_TYPEA_01_BACK"));
  CHECK(result_weak1.media_source.empty());

  const FamChosenAnimation puke0 = cat.choose("Puke", 0);
  CHECK_EQ(puke0.animation, std::string("DA_FamAnim_Puke_00"));
  CHECK(!puke0.fallback_used);
  CHECK(puke0.backend == Backend::Flipbook);

  // Unknown phase and out-of-range row both resolve to the manifest fallback.
  for (const auto& probe : {std::pair<std::string, std::uint32_t>{"Nope.Phase", 0},
                            {"Puke", 6},
                            {"Result.Weak", 999}}) {
    const FamChosenAnimation fallback = cat.choose(probe.first, probe.second);
    CHECK_EQ(fallback.animation, std::string("DA_FamAnim_Idle_A_00"));
    CHECK_EQ(fallback.phase_key, probe.first);
    CHECK_EQ(fallback.row_index, probe.second);
    CHECK(fallback.fallback_used);
    CHECK(fallback.animation_exists);
    CHECK(fallback.backend == Backend::Media);
    CHECK_EQ(fallback.media_source, std::string("T_FAM_STANDBY_A_TYPEA_01"));
  }
}

TEST_CASE("fam_integration.catalog_rejects_invalid_inputs") {
  const FamCatalogPaths good = shipped_paths();
  FamAssetCatalog out;
  std::string error;

  // Required path / output validation.
  CHECK(!FamAssetCatalog::load(FamCatalogPaths{}, &out, &error));
  CHECK(contains(error, "FamCatalogPaths requires"));
  CHECK(!out.loaded());

  error.clear();
  CHECK(!FamAssetCatalog::load(good, nullptr, &error));
  CHECK(contains(error, "output pointer is null"));

  // Unopenable files.
  FamCatalogPaths missing = good;
  missing.flipbook_manifest =
      (std::filesystem::temp_directory_path() / "dg_missing_r19.json").string();
  error.clear();
  CHECK(!FamAssetCatalog::load(missing, &out, &error));
  CHECK(contains(error, "flipbook_manifest"));
  CHECK(contains(error, "cannot open file"));

  TempDir tmp("catalog_bad");
  auto load_with = [&](const FamCatalogPaths& paths, std::string* message) {
    FamAssetCatalog scratch;
    return FamAssetCatalog::load(paths, &scratch, message);
  };

  // Invalid x09 flipbook manifest: bad schema and malformed JSON.
  const std::string bad_schema_flipbooks = tmp.file("bad_schema_flipbooks.json");
  write_text_file(bad_schema_flipbooks,
                  "{\"schema\":\"dgps4.flipbook_manifest.v999\",\"flipbooks\":[]}");
  FamCatalogPaths paths = good;
  paths.flipbook_manifest = bad_schema_flipbooks;
  error.clear();
  CHECK(!load_with(paths, &error));
  CHECK(contains(error, "flipbook_manifest: unsupported schema"));

  const std::string bad_json_flipbooks = tmp.file("bad_json_flipbooks.json");
  write_text_file(bad_json_flipbooks, "{not valid json");
  paths = good;
  paths.flipbook_manifest = bad_json_flipbooks;
  error.clear();
  CHECK(!load_with(paths, &error));
  CHECK(contains(error, "bad_json_flipbooks.json"));

  // Invalid x10 prepared movie manifest.
  const std::string bad_movies = tmp.file("bad_movies.json");
  write_text_file(bad_movies, "{\"schema\":\"wrong\"}");
  paths = good;
  paths.prepared_movies_manifest = bad_movies;
  error.clear();
  CHECK(!load_with(paths, &error));
  CHECK(contains(error, "prepared_movies_manifest"));

  // Invalid x08 model fragment manifest.
  const std::string bad_models = tmp.file("bad_models.json");
  write_text_file(bad_models, "{\"schema\":\"wrong\",\"entries\":[]}");
  paths = good;
  paths.model_fragment = bad_models;
  error.clear();
  CHECK(!load_with(paths, &error));
  CHECK(contains(error, "model_fragment: unsupported schema"));

  // Invalid x05 audio metadata manifest.
  const std::string bad_audio = tmp.file("bad_audio.json");
  write_text_file(bad_audio, "{\"schema\":\"wrong\"}");
  paths = good;
  paths.audio_metadata = bad_audio;
  error.clear();
  CHECK(!load_with(paths, &error));
  CHECK(contains(error, "audio_metadata: unsupported schema"));

  // Failed load must leave a previously loaded catalog untouched.
  FamAssetCatalog keep;
  error.clear();
  REQUIRE(FamAssetCatalog::load(good, &keep, &error));
  REQUIRE(keep.loaded());
  paths = good;
  paths.flipbook_manifest = bad_schema_flipbooks;
  error.clear();
  CHECK(!FamAssetCatalog::load(paths, &keep, &error));
  CHECK(keep.loaded());
  CHECK_EQ(keep.summary().animations, static_cast<std::size_t>(72));
  CHECK_EQ(keep.paths().flipbook_manifest, std::string(DG_FAM_FLIPBOOK_MANIFEST_PATH));

  // Audio metadata is optional: the catalog still loads and reports the gap.
  FamAssetCatalog no_audio;
  paths = good;
  paths.audio_metadata.clear();
  error.clear();
  REQUIRE(FamAssetCatalog::load(paths, &no_audio, &error));
  CHECK(no_audio.loaded());
  CHECK_EQ(no_audio.summary().audio_cues, static_cast<std::size_t>(0));
  CHECK_EQ(no_audio.summary().trick_audio_cues_resolved,
           static_cast<std::size_t>(0));
  CHECK_EQ(no_audio.summary().chooser_phases, static_cast<std::size_t>(9));
  CHECK_EQ(no_audio.issues().size(), static_cast<std::size_t>(1));
  CHECK(!no_audio.issues().empty());
  CHECK(contains(no_audio.issues().front(), "audio metadata not configured"));
  CHECK(no_audio.find_audio_cue("FemmeTrick_Bottle") == nullptr);
  CHECK(no_audio.find_media("T_FAM_RULE_CUTIN") != nullptr);
}

// ---------------------------------------------------------------------------
// Render bridge: flipbook mapping, UV/atlas cache, file provider, video
// ---------------------------------------------------------------------------

TEST_CASE("fam_integration.render_bridge_flipbook_mapping_and_cache") {
  const FamAssetCatalog& cat = shipped_catalog();

  dg::render::Renderer renderer;
  std::string error;
  REQUIRE(init_software_renderer(&renderer, 320, 180, &error));

  const FamFlipbookDescriptor* front =
      cat.descriptor_for_flipbook("FP_FAM_RESULT_A_TYPEA_01_FRONT");
  const FamFlipbookDescriptor* back =
      cat.descriptor_for_flipbook("FP_FAM_RESULT_A_TYPEA_01_BACK");
  REQUIRE(front != nullptr);
  REQUIRE(back != nullptr);

  // --- construction / initialize failure paths ----------------------------
  {
    FamRenderBridge no_renderer(nullptr, &cat, patterned_atlas_provider());
    std::string e;
    CHECK(!no_renderer.initialize(&e));
    CHECK(contains(e, "renderer is null"));
  }
  {
    FamRenderBridge no_catalog(&renderer, nullptr, patterned_atlas_provider());
    std::string e;
    CHECK(!no_catalog.initialize(&e));
    CHECK(contains(e, "asset catalog is not loaded"));
  }
  {
    FamRenderBridge no_provider(&renderer, &cat, FamAtlasPageProvider{});
    std::string e;
    CHECK(!no_provider.initialize(&e));
    CHECK(contains(e, "atlas page provider is not configured"));
  }
  {
    dg::render::Renderer uninitialized;
    FamRenderBridge bad(&uninitialized, &cat, patterned_atlas_provider());
    std::string e;
    CHECK(!bad.initialize(&e));
    CHECK(contains(e, "renderer is not initialized"));
  }

  // Synthetic provider: rows are colored per atlas slot band (red / green /
  // blue for the 3-slot Result pages) so UV cell selection is observable.
  enum class ProviderMode { Ok, Fail, WrongDims, ShortBuffer };
  ProviderMode mode = ProviderMode::Ok;
  int provider_calls = 0;
  const std::uint8_t palette[3][4] = {
      {255, 0, 0, 255}, {0, 255, 0, 255}, {0, 0, 255, 255}};
  FamAtlasPageProvider provider = [&](const FamAtlasPage& page,
                                      FamLoadedAtlasPage* page_out,
                                      std::string* e) -> bool {
    ++provider_calls;
    if (mode == ProviderMode::Fail) {
      if (e != nullptr) {
        *e = "synthetic provider failure";
      }
      return false;
    }
    if (mode == ProviderMode::WrongDims) {
      page_out->width = page.width + 1;
      page_out->height = page.height;
      page_out->rgba.assign(
          static_cast<std::size_t>(page_out->width) * page_out->height * 4u, 0);
      return true;
    }
    if (mode == ProviderMode::ShortBuffer) {
      page_out->width = page.width;
      page_out->height = page.height;
      page_out->rgba.assign(16, 0);
      return true;
    }
    page_out->width = page.width;
    page_out->height = page.height;
    page_out->rgba.resize(static_cast<std::size_t>(page.width) * page.height * 4u);
    const std::uint32_t slots = page.slots == 0 ? 1 : page.slots;
    for (std::uint32_t y = 0; y < page.height; ++y) {
      const std::uint32_t band = static_cast<std::uint32_t>(
          (static_cast<std::uint64_t>(y) * slots) / page.height);
      const std::uint8_t* color = palette[band % 3u];
      std::uint8_t* row =
          page_out->rgba.data() + static_cast<std::size_t>(y) * page.width * 4u;
      for (std::uint32_t x = 0; x < page.width; ++x) {
        row[x * 4u + 0u] = color[0];
        row[x * 4u + 1u] = color[1];
        row[x * 4u + 2u] = color[2];
        row[x * 4u + 3u] = color[3];
      }
    }
    return true;
  };

  FamRenderBridge bridge(&renderer, &cat, provider);
  FamDrawCommand cmd;
  std::string draw_error;
  REQUIRE(bridge.initialize(&error));
  CHECK(bridge.initialize(&error));  // idempotent
  CHECK(bridge.initialized());
  CHECK_EQ(bridge.cached_page_count(), static_cast<std::size_t>(0));

  // Drawing outside beginFrame/endFrame is rejected and traced in the command.
  CHECK(!bridge.draw_flipbook(*front, 0, "DA_FamAnim_Result_A_01",
                              FamDrawLayer::CharacterFront, &cmd, &draw_error));
  CHECK(!cmd.drawn);
  CHECK(contains(cmd.error, "not inside beginFrame/endFrame"));
  CHECK(cmd.layer == FamDrawLayer::CharacterFront);
  CHECK_EQ(cmd.asset_name, std::string("FP_FAM_RESULT_A_TYPEA_01_FRONT"));
  CHECK_EQ(bridge.draw_failures(), static_cast<std::uint64_t>(1));
  CHECK_EQ(provider_calls, 0);

  // --- Frame 1: draw slot 1 (green) then slot 2 (blue) on the same page ----
  REQUIRE(renderer.beginFrame(dg::render::Color{0, 0, 0, 0}, &error));
  draw_error.clear();
  REQUIRE(bridge.draw_flipbook(*front, 9, "DA_FamAnim_Result_A_01",
                               FamDrawLayer::CharacterFront, &cmd, &draw_error));
  CHECK(draw_error.empty());
  const std::uint64_t first_texture = cmd.texture;
  CHECK(cmd.drawn);
  CHECK(cmd.error.empty());
  CHECK(cmd.layer == FamDrawLayer::CharacterFront);
  CHECK_EQ(cmd.layer_name, std::string("character_front"));
  CHECK_EQ(cmd.descriptor_id, std::string("fp_fam_result_a_typea_01_front"));
  CHECK_EQ(cmd.asset_name, std::string("FP_FAM_RESULT_A_TYPEA_01_FRONT"));
  CHECK_EQ(cmd.animation, std::string("DA_FamAnim_Result_A_01"));
  CHECK_EQ(cmd.frame_index, 9u);
  CHECK_EQ(cmd.page_path,
           std::string("textures/anim/fp_fam_result_a_typea_01_front/p0"));
  CHECK(cmd.texture != dg::render::kInvalidTexture);
  CHECK(cmd.pipeline != dg::render::kInvalidPipeline);
  CHECK(cmd.hints.depth_test);
  CHECK(!cmd.hints.overlay);
  CHECK(!cmd.hints.alpha_test);
  CHECK_EQ(cmd.source_rect.x, 0u);
  CHECK_EQ(cmd.source_rect.y, 819u);
  CHECK_EQ(cmd.source_rect.width, 737u);
  CHECK_EQ(cmd.source_rect.height, 819u);
  // Viewport 320x180 / canvas 1920x1080 -> uniform contain scale of 1/6.
  CHECK(near_f(cmd.dst.x, 619.0 / 6.0));
  CHECK(near_f(cmd.dst.y, 235.0 / 6.0));
  CHECK(near_f(cmd.dst.width, 737.0 / 6.0));
  CHECK(near_f(cmd.dst.height, 819.0 / 6.0));
  // Cell 1 of 3 stacked cells on a 737x2457 page -> UV v in [1/3, 2/3].
  CHECK(near_f(cmd.uv.u0, 0.0, 1e-5));
  CHECK(near_f(cmd.uv.v0, 1.0 / 3.0, 1e-5));
  CHECK(near_f(cmd.uv.u1, 1.0, 1e-5));
  CHECK(near_f(cmd.uv.v1, 2.0 / 3.0, 1e-5));
  CHECK_EQ(bridge.page_loads(), static_cast<std::uint64_t>(1));
  CHECK_EQ(bridge.page_cache_hits(), static_cast<std::uint64_t>(0));
  CHECK_EQ(bridge.textures_created(), static_cast<std::uint64_t>(1));
  CHECK_EQ(bridge.cached_page_count(), static_cast<std::size_t>(1));
  CHECK_EQ(bridge.draws(), static_cast<std::uint64_t>(1));
  CHECK_EQ(provider_calls, 1);

  // Same page again at frame 12 (slot 2, blue) hits the cache.
  draw_error.clear();
  REQUIRE(bridge.draw_flipbook(*front, 12, "DA_FamAnim_Result_A_01",
                               FamDrawLayer::CharacterFront, &cmd, &draw_error));
  CHECK(cmd.drawn);
  CHECK_EQ(cmd.texture, first_texture);
  CHECK_EQ(cmd.frame_index, 12u);
  CHECK_EQ(cmd.source_rect.y, 1638u);
  CHECK(near_f(cmd.uv.v0, 2.0 / 3.0, 1e-5));
  CHECK(near_f(cmd.uv.v1, 1.0, 1e-5));
  CHECK_EQ(bridge.page_loads(), static_cast<std::uint64_t>(1));
  CHECK_EQ(bridge.page_cache_hits(), static_cast<std::uint64_t>(1));
  CHECK_EQ(bridge.textures_created(), static_cast<std::uint64_t>(1));
  CHECK_EQ(bridge.draws(), static_cast<std::uint64_t>(2));
  CHECK_EQ(provider_calls, 1);
  REQUIRE(renderer.endFrame(&error));

  std::vector<std::uint8_t> fb;
  REQUIRE(renderer.captureFrame(fb, &error));
  REQUIRE(fb.size() == static_cast<std::size_t>(320u * 180u * 4u));
  {
    // dst center: (103.17+61.42, 39.17+68.25) -> pixel (164, 107). Last draw
    // (slot 2 blue) wins; outside the quad the framebuffer stays transparent.
    const Pixel center = read_pixel(fb, 320, 164, 107);
    if (!pixel_near(center, 0, 0, 255, 255)) {
      dg_ctx.fail(__FILE__, __LINE__,
                  "front slot-2 pixel mismatch: got (" +
                      std::to_string(center.r) + "," +
                      std::to_string(center.g) + "," +
                      std::to_string(center.b) + "," +
                      std::to_string(center.a) + ")");
    }
    const Pixel outside = read_pixel(fb, 320, 10, 10);
    CHECK(pixel_near(outside, 0, 0, 0, 0, 0));
  }

  // --- Frame 2: rejections + first load of the back page ------------------
  REQUIRE(renderer.beginFrame(dg::render::Color{0, 0, 0, 0}, &error));
  draw_error.clear();
  CHECK(!bridge.draw_flipbook(*front, 20, "DA_FamAnim_Result_A_01",
                              FamDrawLayer::CharacterFront, &cmd, &draw_error));
  CHECK(!cmd.drawn);
  CHECK(contains(cmd.error, "out of range"));
  CHECK_EQ(cmd.frame_index, 20u);
  CHECK_EQ(bridge.draw_failures(), static_cast<std::uint64_t>(2));

  mode = ProviderMode::Fail;
  draw_error.clear();
  CHECK(!bridge.draw_flipbook(*back, 0, "DA_FamAnim_Result_A_01",
                              FamDrawLayer::CharacterBack, &cmd, &draw_error));
  CHECK(!cmd.drawn);
  CHECK(contains(cmd.error, "load failed"));
  CHECK(contains(cmd.error, "synthetic provider failure"));
  CHECK_EQ(bridge.draw_failures(), static_cast<std::uint64_t>(3));
  CHECK_EQ(bridge.page_loads(), static_cast<std::uint64_t>(1));

  mode = ProviderMode::WrongDims;
  draw_error.clear();
  CHECK(!bridge.draw_flipbook(*back, 0, "DA_FamAnim_Result_A_01",
                              FamDrawLayer::CharacterBack, &cmd, &draw_error));
  CHECK(!cmd.drawn);
  CHECK(contains(cmd.error, "dimensions mismatch"));
  CHECK_EQ(bridge.draw_failures(), static_cast<std::uint64_t>(4));

  mode = ProviderMode::ShortBuffer;
  draw_error.clear();
  CHECK(!bridge.draw_flipbook(*back, 0, "DA_FamAnim_Result_A_01",
                              FamDrawLayer::CharacterBack, &cmd, &draw_error));
  CHECK(!cmd.drawn);
  CHECK(contains(cmd.error, "invalid RGBA8 buffer"));
  CHECK_EQ(bridge.draw_failures(), static_cast<std::uint64_t>(5));

  mode = ProviderMode::Ok;
  draw_error.clear();
  REQUIRE(bridge.draw_flipbook(*back, 0, "DA_FamAnim_Result_A_01",
                               FamDrawLayer::CharacterBack, &cmd, &draw_error));
  CHECK(cmd.drawn);
  CHECK(cmd.error.empty());
  CHECK(cmd.layer == FamDrawLayer::CharacterBack);
  CHECK_EQ(cmd.layer_name, std::string("character_back"));
  CHECK_EQ(cmd.descriptor_id, std::string("fp_fam_result_a_typea_01_back"));
  CHECK_EQ(cmd.asset_name, std::string("FP_FAM_RESULT_A_TYPEA_01_BACK"));
  CHECK_EQ(cmd.animation, std::string("DA_FamAnim_Result_A_01"));
  CHECK_EQ(cmd.frame_index, 0u);
  CHECK_EQ(cmd.page_path,
           std::string("textures/anim/fp_fam_result_a_typea_01_back/p0"));
  CHECK(cmd.texture != dg::render::kInvalidTexture);
  CHECK(cmd.texture != first_texture);
  CHECK_EQ(cmd.source_rect.x, 0u);
  CHECK_EQ(cmd.source_rect.y, 0u);
  CHECK_EQ(cmd.source_rect.width, 788u);
  CHECK_EQ(cmd.source_rect.height, 845u);
  CHECK(near_f(cmd.dst.x, 612.0 / 6.0));
  CHECK(near_f(cmd.dst.y, 235.0 / 6.0));
  CHECK(near_f(cmd.dst.width, 788.0 / 6.0));
  CHECK(near_f(cmd.dst.height, 845.0 / 6.0));
  CHECK(near_f(cmd.uv.u0, 0.0, 1e-5));
  CHECK(near_f(cmd.uv.v0, 0.0, 1e-5));
  CHECK(near_f(cmd.uv.u1, 1.0, 1e-5));
  CHECK(near_f(cmd.uv.v1, 1.0 / 3.0, 1e-5));
  CHECK_EQ(bridge.page_loads(), static_cast<std::uint64_t>(2));
  CHECK_EQ(bridge.page_cache_hits(), static_cast<std::uint64_t>(1));
  CHECK_EQ(bridge.textures_created(), static_cast<std::uint64_t>(2));
  CHECK_EQ(bridge.cached_page_count(), static_cast<std::size_t>(2));
  CHECK_EQ(bridge.draws(), static_cast<std::uint64_t>(3));
  CHECK_EQ(provider_calls, 5);  // 1 success + 3 rejected loads + 1 back
  REQUIRE(renderer.endFrame(&error));

  // clear() destroys cached textures + pipeline and disables the bridge.
  CHECK_EQ(renderer.stats().live_textures, 2u);
  CHECK_EQ(renderer.stats().live_pipelines, 1u);
  bridge.clear();
  CHECK(!bridge.initialized());
  CHECK_EQ(bridge.cached_page_count(), static_cast<std::size_t>(0));
  CHECK_EQ(renderer.stats().live_textures, 0u);
  CHECK_EQ(renderer.stats().live_pipelines, 0u);
  draw_error.clear();
  CHECK(!bridge.draw_flipbook(*front, 0, "DA_FamAnim_Result_A_01",
                              FamDrawLayer::CharacterFront, &cmd, &draw_error));
  CHECK(!cmd.drawn);
  CHECK(contains(cmd.error, "render bridge is not initialized"));
  CHECK_EQ(bridge.draw_failures(), static_cast<std::uint64_t>(6));
}

TEST_CASE("fam_integration.render_bridge_video_layers") {
  const FamAssetCatalog& cat = shipped_catalog();

  dg::render::Renderer renderer;
  std::string error;
  REQUIRE(init_software_renderer(&renderer, 320, 180, &error));
  REQUIRE(renderer.capabilities().supports_textures);
  REQUIRE(renderer.capabilities().supports_capture);

  FamRenderBridge bridge(&renderer, &cat, patterned_atlas_provider());
  REQUIRE(bridge.initialize(&error));

  std::vector<std::uint8_t> pixels(2u * 2u * 4u);
  for (std::size_t i = 0; i < 4u; ++i) {
    pixels[i * 4u + 0u] = 90u;
    pixels[i * 4u + 1u] = 180u;
    pixels[i * 4u + 2u] = 30u;
    pixels[i * 4u + 3u] = 255u;
  }
  dg::render::TextureDesc desc;
  desc.width = 2;
  desc.height = 2;
  desc.format = dg::render::TextureFormat::RGBA8;
  desc.pixels = pixels.data();
  desc.pixels_size = pixels.size();
  const dg::render::TextureId video_tex = renderer.createTexture(desc, &error);
  REQUIRE(video_tex != dg::render::kInvalidTexture);
  CHECK_EQ(renderer.stats().live_textures, 1u);
  CHECK_EQ(renderer.stats().live_pipelines, 1u);

  FamDrawCommand cmd;
  std::string draw_error;

  // Outside a renderer frame.
  CHECK(!bridge.draw_character_media("DA_FamAnim_Idle_A_00",
                                     "T_FAM_STANDBY_A_TYPEA_01", video_tex, 7,
                                     false, &cmd, &draw_error));
  CHECK(!cmd.drawn);
  CHECK_EQ(cmd.layer_name, std::string("character_media"));
  CHECK_EQ(cmd.descriptor_id, std::string("T_FAM_STANDBY_A_TYPEA_01"));
  CHECK_EQ(cmd.asset_name, std::string("T_FAM_STANDBY_A_TYPEA_01"));
  CHECK_EQ(cmd.animation, std::string("DA_FamAnim_Idle_A_00"));
  CHECK_EQ(cmd.frame_index, 7u);
  CHECK(contains(cmd.error, "renderer is not inside beginFrame/endFrame"));
  CHECK_EQ(bridge.draw_failures(), static_cast<std::uint64_t>(1));

  REQUIRE(renderer.beginFrame(dg::render::Color{0, 0, 0, 0}, &error));

  // Missing video texture is rejected and recorded.
  draw_error.clear();
  CHECK(!bridge.draw_character_media("DA_FamAnim_Idle_A_00",
                                     "T_FAM_STANDBY_A_TYPEA_01",
                                     dg::render::kInvalidTexture, 7, false,
                                     &cmd, &draw_error));
  CHECK(!cmd.drawn);
  CHECK(contains(cmd.error, "video texture is not available"));
  CHECK_EQ(bridge.draw_failures(), static_cast<std::uint64_t>(2));

  // Character media layer spans the full viewport at full UVs.
  draw_error.clear();
  REQUIRE(bridge.draw_character_media("DA_FamAnim_Idle_A_00",
                                      "T_FAM_STANDBY_A_TYPEA_01", video_tex, 7,
                                      false, &cmd, &draw_error));
  CHECK(draw_error.empty());
  CHECK(cmd.drawn);
  CHECK(cmd.error.empty());
  CHECK(cmd.layer == FamDrawLayer::CharacterMedia);
  CHECK_EQ(cmd.layer_name, std::string("character_media"));
  CHECK_EQ(cmd.descriptor_id, std::string("T_FAM_STANDBY_A_TYPEA_01"));
  CHECK_EQ(cmd.asset_name, std::string("T_FAM_STANDBY_A_TYPEA_01"));
  CHECK_EQ(cmd.animation, std::string("DA_FamAnim_Idle_A_00"));
  CHECK_EQ(cmd.frame_index, 7u);
  CHECK_EQ(cmd.texture, video_tex);
  CHECK(!cmd.chroma_key);
  CHECK(!cmd.hints.overlay);
  CHECK(!cmd.hints.depth_test);
  CHECK(!cmd.hints.alpha_test);
  CHECK_EQ(cmd.source_rect.width, 0u);
  CHECK(near_f(cmd.dst.x, 0.0));
  CHECK(near_f(cmd.dst.y, 0.0));
  CHECK(near_f(cmd.dst.width, 320.0));
  CHECK(near_f(cmd.dst.height, 180.0));
  CHECK(near_f(cmd.uv.u0, 0.0));
  CHECK(near_f(cmd.uv.v0, 0.0));
  CHECK(near_f(cmd.uv.u1, 1.0));
  CHECK(near_f(cmd.uv.v1, 1.0));
  CHECK_EQ(bridge.draws(), static_cast<std::uint64_t>(1));

  // Fullscreen movie layer carries the chroma-key flag through.
  draw_error.clear();
  REQUIRE(bridge.draw_fullscreen_movie("T_FAM_RULE_CUTIN", video_tex, 3, true,
                                       &cmd, &draw_error));
  CHECK(cmd.drawn);
  CHECK(cmd.layer == FamDrawLayer::FullscreenMovie);
  CHECK_EQ(cmd.layer_name, std::string("fullscreen_movie"));
  CHECK_EQ(cmd.descriptor_id, std::string("T_FAM_RULE_CUTIN"));
  CHECK_EQ(cmd.asset_name, std::string("T_FAM_RULE_CUTIN"));
  CHECK_EQ(cmd.animation, std::string("T_FAM_RULE_CUTIN"));
  CHECK_EQ(cmd.frame_index, 3u);
  CHECK_EQ(cmd.texture, video_tex);
  CHECK(cmd.chroma_key);
  CHECK(near_f(cmd.dst.width, 320.0));
  CHECK(near_f(cmd.dst.height, 180.0));
  CHECK(near_f(cmd.uv.u0, 0.0));
  CHECK(near_f(cmd.uv.u1, 1.0));
  CHECK_EQ(bridge.draws(), static_cast<std::uint64_t>(2));
  REQUIRE(renderer.endFrame(&error));

  std::vector<std::uint8_t> fb;
  REQUIRE(renderer.captureFrame(fb, &error));
  REQUIRE(fb.size() == static_cast<std::size_t>(320u * 180u * 4u));
  const Pixel center = read_pixel(fb, 320, 160, 90);
  if (!pixel_near(center, 90, 180, 30, 255)) {
    dg_ctx.fail(__FILE__, __LINE__,
                "video layer pixel mismatch: got (" +
                    std::to_string(center.r) + "," +
                    std::to_string(center.g) + "," +
                    std::to_string(center.b) + "," +
                    std::to_string(center.a) + ")");
  }

  bridge.clear();
  CHECK_EQ(renderer.stats().live_pipelines, 0u);
  CHECK_EQ(renderer.stats().live_textures, 1u);  // caller-owned video texture
  draw_error.clear();
  CHECK(!bridge.draw_fullscreen_movie("T_FAM_RULE_CUTIN", video_tex, 3, true,
                                      &cmd, &draw_error));
  CHECK(contains(cmd.error, "render bridge is not initialized"));
  CHECK_EQ(bridge.draw_failures(), static_cast<std::uint64_t>(3));
  CHECK(renderer.destroyTexture(video_tex, &error));
  CHECK_EQ(renderer.stats().live_textures, 0u);
}

TEST_CASE("fam_integration.file_atlas_page_provider_validates_paths_and_bytes") {
  TempDir tmp("atlas_provider");
  const std::string good_root = tmp.path();
  FamFileAtlasPageProvider provider(good_root + "/");
  CHECK_EQ(provider.payload_root(), good_root);
  FamFileAtlasPageProvider backslash_root(good_root + "\\");
  CHECK_EQ(backslash_root.payload_root(), good_root);
  FamFileAtlasPageProvider empty_root("");

  auto make_page = [](std::string path, std::uint32_t w, std::uint32_t h,
                      std::uint64_t bytes) {
    FamAtlasPage page;
    page.path = std::move(path);
    page.width = w;
    page.height = h;
    page.bytes = bytes;
    return page;
  };

  FamLoadedAtlasPage out;
  std::string error;
  CHECK(!provider(make_page("p", 2, 2, 0), nullptr, &error));
  CHECK(contains(error, "output page buffer is null"));

  error.clear();
  CHECK(!empty_root(make_page("p", 2, 2, 0), &out, &error));
  CHECK(contains(error, "atlas payload root is empty"));

  error.clear();
  CHECK(!provider(make_page("", 2, 2, 0), &out, &error));
  CHECK(contains(error, "atlas page path is empty"));

  for (const char* bad : {"/abs/path", "\\abs\\path", "a/b/", "C:/x", "a:b",
                          "x/y/"}) {
    error.clear();
    CHECK(!provider(make_page(bad, 2, 2, 0), &out, &error));
    CHECK(contains(error, "must be relative"));
  }
  for (const char* bad : {"a//b", "a/./b", "a/../b", ".", "..", "a\\..\\b",
                          "a/b//c"}) {
    error.clear();
    CHECK(!provider(make_page(bad, 2, 2, 0), &out, &error));
    CHECK(contains(error, "is not normalized"));
  }

  error.clear();
  CHECK(!provider(make_page("textures/anim/demo/p0", 0, 1, 0), &out, &error));
  CHECK(contains(error, "has zero dimensions"));
  error.clear();
  CHECK(!provider(make_page("textures/anim/demo/p0", 4, 0, 0), &out, &error));
  CHECK(contains(error, "has zero dimensions"));
  error.clear();
  CHECK(!provider(make_page("textures/anim/demo/p0", 2, 2, 15), &out, &error));
  CHECK(contains(error, "descriptor bytes do not match width*height*4"));

  error.clear();
  CHECK(!provider(make_page("textures/anim/demo/p0", 2, 2, 0), &out, &error));
  CHECK(contains(error, "not found under payload root"));

  // Existing file with the wrong byte count is rejected before reading.
  const std::string wrong_path = tmp.file("bad/p0");
  std::filesystem::create_directories(std::filesystem::path(wrong_path).parent_path());
  write_text_file(wrong_path, std::string(15, '\x5a'));
  error.clear();
  CHECK(!provider(make_page("bad/p0", 2, 2, 16), &out, &error));
  CHECK(contains(error, "size mismatch"));
  error.clear();
  CHECK(!provider(make_page("bad/p0", 2, 2, 0), &out, &error));
  CHECK(contains(error, "size mismatch"));

  // Exact RGBA8 payload round-trips; backslash paths and trailing roots work.
  std::string pattern(16, '\0');
  for (std::size_t i = 0; i < pattern.size(); ++i) {
    pattern[i] = static_cast<char>((i * 7u + 3u) & 0xFFu);
  }
  const std::string good_rel = "textures/anim/demo/p0";
  const std::string good_file = tmp.file(good_rel);
  std::filesystem::create_directories(std::filesystem::path(good_file).parent_path());
  write_text_file(good_file, pattern);

  error.clear();
  out = FamLoadedAtlasPage{};
  REQUIRE(provider(make_page(good_rel, 2, 2, 16), &out, &error));
  CHECK_EQ(out.width, 2u);
  CHECK_EQ(out.height, 2u);
  REQUIRE(out.rgba.size() == 16u);
  CHECK(std::equal(out.rgba.begin(), out.rgba.end(),
                   reinterpret_cast<const std::uint8_t*>(pattern.data())));

  out = FamLoadedAtlasPage{};
  REQUIRE(provider(make_page("textures\\anim\\demo\\p0", 2, 2, 0), &out,
                   &error));
  REQUIRE(out.rgba.size() == 16u);
  CHECK(std::equal(out.rgba.begin(), out.rgba.end(),
                   reinterpret_cast<const std::uint8_t*>(pattern.data())));

  out = FamLoadedAtlasPage{};
  REQUIRE(backslash_root(make_page(good_rel, 2, 2, 16), &out, &error));
  CHECK_EQ(out.rgba.size(), static_cast<std::size_t>(16));
}

// ---------------------------------------------------------------------------
// Runtime host: initialization, lifecycle, uninitialized guards
// ---------------------------------------------------------------------------

TEST_CASE("fam_integration.host_initialize_validate_and_lifecycle") {
  const FamAssetCatalog& cat = shipped_catalog();
  TempDir tmp("host_init");
  const std::string clip = tmp.file("clip.dgfv");
  REQUIRE(write_clip_fixture(clip));

  FamRuntimeHostConfig base;
  base.renderer = nullptr;  // filled per sub-case

  // Catalog nullptr / unloaded.
  {
    dg::render::Renderer renderer;
    std::string error;
    REQUIRE(init_software_renderer(&renderer, 320, 180, &error));
    FamRuntimeHostConfig config;
    config.renderer = &renderer;
    config.atlas_provider = patterned_atlas_provider();
    config.media_resolver = fixture_resolver(clip);

    FamRuntimeHost null_catalog(nullptr, config);
    error.clear();
    CHECK(!null_catalog.initialize(&error));
    CHECK_EQ(error, std::string("FamAssetCatalog is null or not loaded"));
    CHECK(!null_catalog.initialized());

    FamAssetCatalog unloaded;
    FamRuntimeHost unloaded_catalog(&unloaded, config);
    error.clear();
    CHECK(!unloaded_catalog.initialize(&error));
    CHECK_EQ(error, std::string("FamAssetCatalog is null or not loaded"));
  }

  // Null renderer / uninitialized renderer.
  {
    FamRuntimeHostConfig config;
    config.atlas_provider = patterned_atlas_provider();
    config.media_resolver = fixture_resolver(clip);
    FamRuntimeHost host(&cat, config);
    std::string error;
    CHECK(!host.initialize(&error));
    CHECK_EQ(error, std::string("FamRuntimeHostConfig.renderer is null"));
    CHECK(!host.initialized());

    dg::render::Renderer uninitialized;
    config.renderer = &uninitialized;
    FamRuntimeHost host2(&cat, config);
    error.clear();
    CHECK(!host2.initialize(&error));
    CHECK_EQ(error, std::string("renderer is not initialized"));
    CHECK(!host2.initialized());
  }

  // Missing atlas provider/root and missing media source config.
  {
    dg::render::Renderer renderer;
    std::string error;
    REQUIRE(init_software_renderer(&renderer, 320, 180, &error));
    FamRuntimeHostConfig config;
    config.renderer = &renderer;
    config.media_resolver = fixture_resolver(clip);
    FamRuntimeHost host(&cat, config);
    CHECK(!host.initialize(&error));
    CHECK(contains(error, "atlas_provider or atlas_payload_root is required"));
    CHECK(!host.initialized());

    config.atlas_provider = patterned_atlas_provider();
    config.media_resolver = FamMediaSourceResolver{};
    FamRuntimeHost host2(&cat, config);
    error.clear();
    CHECK(!host2.initialize(&error));
    CHECK(contains(error,
                   "media_resolver, media_root or prepared_movies_root is "
                   "required to open Fam media"));
    CHECK(!host2.initialized());
  }

  // Viewport override resizes the software renderer and initialize is
  // idempotent; shutdown releases pipeline/textures and reinitialize works.
  {
    dg::render::Renderer renderer;
    std::string error;
    REQUIRE(init_software_renderer(&renderer, 160, 90, &error));
    FamRuntimeHostConfig config;
    config.renderer = &renderer;
    config.viewport_width = 320;
    config.viewport_height = 180;
    config.atlas_provider = patterned_atlas_provider();
    config.media_resolver = fixture_resolver(clip);

    FamRuntimeHost host(&cat, config);
    CHECK(!host.initialized());
    REQUIRE(host.initialize(&error));
    CHECK(host.initialized());
    CHECK_EQ(renderer.width(), 320u);
    CHECK_EQ(renderer.height(), 180u);
    CHECK_EQ(renderer.stats().resizes, static_cast<std::uint64_t>(1));
    const FamRenderBridge* bridge_ptr = &host.bridge();
    CHECK(host.initialize(&error));  // idempotent: no second resize/rebuild
    CHECK(&host.bridge() == bridge_ptr);
    CHECK_EQ(renderer.stats().resizes, static_cast<std::uint64_t>(1));
    CHECK_EQ(renderer.stats().live_pipelines, 1u);

    // Build up runtime state + loaded flipbook textures before shutdown.
    REQUIRE(host.play_chooser("Result.Weak", 1).ok);
    REQUIRE(host.render_frame(&error));
    CHECK_EQ(host.bridge().cached_page_count(), static_cast<std::size_t>(2));
    CHECK_EQ(renderer.stats().live_textures, 2u);

    host.shutdown();
    CHECK(!host.initialized());
    CHECK_EQ(renderer.stats().live_pipelines, 0u);
    CHECK_EQ(renderer.stats().live_textures, 0u);
    CHECK(host.ui_state().character_animation.empty());
    CHECK(host.ui_state().character_frame == kNoFrame);
    CHECK(host.ui_state().sequence_state.empty());

    // Calls while shut down are rejected cleanly.
    const FamPlayResult after_shutdown = host.play("DA_FamAnim_Result_A_01");
    CHECK(!after_shutdown.ok);
    CHECK_EQ(after_shutdown.error,
             std::string("FamRuntimeHost is not initialized"));
    CHECK(!host.tick(kDt));
    error.clear();
    CHECK(!host.render_frame(&error));
    CHECK_EQ(error, std::string("FamRuntimeHost is not initialized"));

    // Re-initialization after shutdown rebuilds bridge/runtime.
    error.clear();
    REQUIRE(host.initialize(&error));
    CHECK(host.initialized());
    CHECK_EQ(renderer.stats().live_pipelines, 1u);
    CHECK_EQ(host.bridge().cached_page_count(), static_cast<std::size_t>(0));
    CHECK_EQ(host.ui_state().character_state, std::string("idle"));
    CHECK_EQ(host.ui_state().sequence_state, std::string("idle"));
    error.clear();
    REQUIRE(host.render_frame(&error));  // empty scene renders and captures
    CHECK(host.draw_commands().empty());
    CHECK_EQ(host.frames_rendered(), static_cast<std::uint64_t>(2));
    CHECK(trace_has(host, "Frame", "draws=0"));
    host.shutdown();
    CHECK_EQ(renderer.stats().live_pipelines, 0u);
    CHECK_EQ(renderer.stats().live_textures, 0u);
  }

  // Default initialization failure leaves no trace entries and the destructor
  // is safe on an uninitialized host.
  {
    FamRuntimeHost host(&cat, FamRuntimeHostConfig{});
    CHECK(!host.initialized());
    host.shutdown();
    host.close_fullscreen_movie();
    host.stop_character();
    host.clear_trace();
    CHECK(host.trace().empty());
    CHECK(host.last_trace_of_kind("UiState") == nullptr);
    CHECK_EQ(host.trace_count("UiState"), static_cast<std::size_t>(0));
    CHECK(host.trace_text().empty());
  }
}

TEST_CASE("fam_integration.host_uninitialized_guards") {
  const FamAssetCatalog& cat = shipped_catalog();
  FamRuntimeHost host(&cat, FamRuntimeHostConfig{});
  REQUIRE(!host.initialized());

  int ui_calls = 0;
  host.set_ui_listener([&ui_calls](const FamUiState&) { ++ui_calls; });

  const FamPlayResult play_result = host.play("DA_FamAnim_Result_A_01");
  CHECK(!play_result.ok);
  CHECK_EQ(play_result.animation, std::string("DA_FamAnim_Result_A_01"));
  CHECK_EQ(play_result.error, std::string("FamRuntimeHost is not initialized"));
  CHECK(!play_result.started_new);
  CHECK(!play_result.replayed);

  const FamPlayResult chooser_result = host.play_chooser("Result.Weak", 1);
  CHECK(!chooser_result.ok);
  CHECK(chooser_result.animation.empty());
  CHECK_EQ(chooser_result.error,
           std::string("FamRuntimeHost is not initialized"));

  FamTrickCutInRequest request;
  request.cutin_key = "Bottle";
  request.table_level = 4;
  std::string error;
  CHECK(!host.start_trick(request, &error));
  CHECK_EQ(error, std::string("FamRuntimeHost is not initialized"));
  error.clear();
  CHECK(!host.start_sequence(FamSequence{}, &error));
  CHECK_EQ(error, std::string("FamRuntimeHost is not initialized"));
  CHECK(!host.cancel_sequence("test"));
  CHECK(!host.tick(kDt));
  error.clear();
  CHECK(!host.render_frame(&error));
  CHECK_EQ(error, std::string("FamRuntimeHost is not initialized"));
  error.clear();
  CHECK(!host.step(kDt, &error));
  CHECK_EQ(error, std::string("FamRuntimeHost is not initialized"));

  host.stop_character("test");
  host.close_fullscreen_movie("test");
  host.set_capture_frame_hash(false);
  host.set_capture_frame_hash(true);
  host.shutdown();

  CHECK_EQ(ui_calls, 0);
  CHECK(host.trace().empty());
  CHECK_EQ(host.tick_index(), static_cast<std::uint64_t>(0));
  CHECK_EQ(host.frames_rendered(), static_cast<std::uint64_t>(0));
  CHECK(!host.movie_state().active);
  CHECK(!host.movie_state().ended);
  CHECK(host.ui_state().character_animation.empty());
}

// ---------------------------------------------------------------------------
// Runtime host: chooser branches (flipbook + fallback media)
// ---------------------------------------------------------------------------

TEST_CASE("fam_integration.host_chooser_flipbook_branch") {
  const FamAssetCatalog& cat = shipped_catalog();
  TempDir tmp("chooser_fb");
  const std::string clip = tmp.file("clip.dgfv");
  REQUIRE(write_clip_fixture(clip));

  dg::render::Renderer renderer;
  std::string error;
  REQUIRE(init_software_renderer(&renderer, 320, 180, &error));
  std::uint64_t page_calls = 0;
  FamRuntimeHostConfig config;
  config.renderer = &renderer;
  config.atlas_provider = patterned_atlas_provider(&page_calls);
  config.media_resolver = fixture_resolver(clip);

  FamRuntimeHost host(&cat, config);
  REQUIRE(host.initialize(&error));
  int ui_calls = 0;
  FamUiState last_ui;
  host.set_ui_listener([&](const FamUiState& state) {
    ++ui_calls;
    last_ui = state;
  });

  FamPlayRequest request;
  request.tag = "intro";
  const FamPlayResult result = host.play_chooser("Result.Weak", 1, request);
  CHECK(result.ok);
  CHECK(result.started_new);
  CHECK(!result.replayed);
  CHECK(!result.interrupted_previous);
  CHECK(!result.reopened_media);
  CHECK_EQ(result.animation, std::string("DA_FamAnim_Result_A_01"));
  CHECK(result.error.empty());

  REQUIRE(host.trace().size() == 5u);
  CHECK_EQ(host.trace()[0].sequence_no, static_cast<std::uint64_t>(1));
  CHECK_EQ(host.trace()[0].tick, static_cast<std::uint64_t>(0));
  CHECK_EQ(host.trace()[0].kind, std::string("Chooser"));
  CHECK_EQ(host.trace()[0].detail,
           std::string("phase=Result.Weak row=1 fallback=0 "
                       "animation=DA_FamAnim_Result_A_01 exists=1 "
                       "backend=flipbook"));
  CHECK_EQ(host.trace()[1].kind, std::string("Play"));
  CHECK_EQ(host.trace()[1].detail,
           std::string("animation=DA_FamAnim_Result_A_01 phase=Result.Weak "
                       "row=1 chooser_fallback=0 ok=1 started_new=1 "
                       "replayed=0 interrupted_previous=0 tag=intro error=-"));
  CHECK_EQ(host.trace()[2].kind, std::string("Event"));
  CHECK_EQ(host.trace()[2].detail,
           std::string("source=character type=AnimationStarted "
                       "animation=DA_FamAnim_Result_A_01 "
                       "asset=FP_FAM_RESULT_A_TYPEA_01_FRONT layer=- frame=- "
                       "loop=0 step=- time_ms=0 detail=intro"));
  CHECK(contains(host.trace()[3].detail,
                 "source=character type=FrameChanged "
                 "animation=DA_FamAnim_Result_A_01 "
                 "asset=FP_FAM_RESULT_A_TYPEA_01_FRONT layer=front frame=0"));
  CHECK(contains(host.trace()[4].detail,
                 "source=character type=FrameChanged "
                 "animation=DA_FamAnim_Result_A_01 "
                 "asset=FP_FAM_RESULT_A_TYPEA_01_BACK layer=back frame=0"));

  const FamUiState& ui = host.ui_state();
  CHECK_EQ(ui.character_animation, std::string("DA_FamAnim_Result_A_01"));
  CHECK_EQ(ui.character_backend, std::string("flipbook"));
  CHECK_EQ(ui.character_state, std::string("playing"));
  CHECK(near(ui.character_duration_seconds, 20.0 / 24.0, 1e-5));
  CHECK(near(ui.character_elapsed_seconds, 0.0, 1e-12));
  CHECK(ui.character_looping);
  CHECK_EQ(ui.character_frame, 0u);
  CHECK_EQ(ui.character_back_frame, 0u);
  CHECK(!ui.character_media_active);
  CHECK(ui.character_media_name.empty());
  CHECK_EQ(ui.character_media_frame, kNoFrame);
  CHECK_EQ(ui.chooser_phase, std::string("Result.Weak"));
  CHECK_EQ(ui.chooser_row, 1u);
  CHECK(!ui.chooser_fallback);
  CHECK_EQ(ui.chooser_animation, std::string("DA_FamAnim_Result_A_01"));
  CHECK(ui.sequence_name.empty());
  CHECK(!ui.cutin_active);
  CHECK(!ui.fullscreen_movie_active);

  // Frame 0: back then front, back at slot 0 (top cell), front at slot 0.
  error.clear();
  REQUIRE(host.render_frame(&error));
  CHECK_EQ(host.frames_rendered(), static_cast<std::uint64_t>(1));
  REQUIRE(host.draw_commands().size() == 2u);
  const FamDrawCommand& back_cmd = host.draw_commands()[0];
  const FamDrawCommand& front_cmd = host.draw_commands()[1];
  CHECK(back_cmd.drawn);
  CHECK(front_cmd.drawn);
  CHECK(back_cmd.layer == FamDrawLayer::CharacterBack);
  CHECK(front_cmd.layer == FamDrawLayer::CharacterFront);
  CHECK_EQ(back_cmd.layer_name, std::string("character_back"));
  CHECK_EQ(front_cmd.layer_name, std::string("character_front"));
  CHECK_EQ(back_cmd.descriptor_id,
           std::string("fp_fam_result_a_typea_01_back"));
  CHECK_EQ(front_cmd.descriptor_id,
           std::string("fp_fam_result_a_typea_01_front"));
  CHECK_EQ(back_cmd.asset_name, std::string("FP_FAM_RESULT_A_TYPEA_01_BACK"));
  CHECK_EQ(front_cmd.asset_name,
           std::string("FP_FAM_RESULT_A_TYPEA_01_FRONT"));
  CHECK_EQ(back_cmd.animation, std::string("DA_FamAnim_Result_A_01"));
  CHECK_EQ(front_cmd.animation, std::string("DA_FamAnim_Result_A_01"));
  CHECK_EQ(back_cmd.frame_index, 0u);
  CHECK_EQ(front_cmd.frame_index, 0u);
  CHECK_EQ(back_cmd.page_path,
           std::string("textures/anim/fp_fam_result_a_typea_01_back/p0"));
  CHECK_EQ(front_cmd.page_path,
           std::string("textures/anim/fp_fam_result_a_typea_01_front/p0"));
  CHECK(back_cmd.texture != dg::render::kInvalidTexture);
  CHECK(front_cmd.texture != dg::render::kInvalidTexture);
  CHECK(back_cmd.texture != front_cmd.texture);
  CHECK(near_f(back_cmd.dst.x, 612.0 / 6.0));
  CHECK(near_f(back_cmd.dst.y, 235.0 / 6.0));
  CHECK(near_f(back_cmd.uv.v0, 0.0, 1e-5));
  CHECK(near_f(back_cmd.uv.v1, 1.0 / 3.0, 1e-5));
  CHECK(near_f(front_cmd.dst.x, 619.0 / 6.0));
  CHECK(near_f(front_cmd.dst.y, 235.0 / 6.0));
  CHECK(near_f(front_cmd.dst.width, 737.0 / 6.0));
  CHECK(near_f(front_cmd.dst.height, 819.0 / 6.0));
  CHECK_EQ(front_cmd.source_rect.y, 0u);
  CHECK_EQ(front_cmd.source_rect.height, 819u);
  const dg::render::TextureId back_tex = back_cmd.texture;
  const dg::render::TextureId front_tex = front_cmd.texture;
  CHECK_EQ(page_calls, static_cast<std::uint64_t>(2));
  CHECK_EQ(host.bridge().page_loads(), static_cast<std::uint64_t>(2));
  CHECK_EQ(host.bridge().page_cache_hits(), static_cast<std::uint64_t>(0));
  CHECK_EQ(host.bridge().textures_created(), static_cast<std::uint64_t>(2));
  CHECK_EQ(host.bridge().draws(), static_cast<std::uint64_t>(2));
  CHECK_EQ(host.bridge().cached_page_count(), static_cast<std::size_t>(2));
  CHECK_EQ(renderer.stats().live_pipelines, 1u);
  CHECK_EQ(renderer.stats().live_textures, 2u);
  CHECK_EQ(trace_count_containing(host, "Draw", "drawn=1"), static_cast<std::size_t>(2));
  CHECK(trace_has(host, "Draw", "layer=character_back"));
  CHECK(trace_has(host, "Draw", "layer=character_front"));

  REQUIRE(host.last_frame_capture().size() ==
          static_cast<std::size_t>(320u * 180u * 4u));
  const std::uint64_t hash0 = fnv1a64(host.last_frame_capture());
  CHECK_EQ(host.last_frame_hash(), hash0);
  CHECK(trace_has(host, "Frame",
                  "hash=" + hex64(hash0) + " bytes=230400 draws=2"));
  {
    const Pixel center = read_pixel(host.last_frame_capture(), 320, 164, 107);
    if (!pixel_near(center, 20, 70, 140, 255)) {
      dg_ctx.fail(__FILE__, __LINE__,
                  "chooser flipbook pixel mismatch: got (" +
                      std::to_string(center.r) + "," +
                      std::to_string(center.g) + "," +
                      std::to_string(center.b) + "," +
                      std::to_string(center.a) + ")");
    }
    const Pixel outside = read_pixel(host.last_frame_capture(), 320, 5, 5);
    CHECK(pixel_near(outside, 0, 0, 0, 0, 0));
  }

  // Fixed-step: frames advance at 24 fps (frame 1 at tick 3).
  CHECK(host.tick(kDt));
  CHECK_EQ(host.tick_index(), static_cast<std::uint64_t>(1));
  CHECK_EQ(ui_calls, 1);
  CHECK_EQ(last_ui.character_frame, 0u);
  CHECK_EQ(host.ui_state().character_frame, 0u);
  CHECK_EQ(trace_count_containing(host, "Event", "frame=1"),
           static_cast<std::size_t>(0));
  CHECK(host.tick(kDt));
  CHECK_EQ(host.ui_state().character_frame, 0u);
  CHECK(host.tick(kDt));
  CHECK_EQ(ui_calls, 3);
  CHECK_EQ(last_ui.character_frame, 1u);
  CHECK_EQ(last_ui.character_back_frame, 1u);
  CHECK_EQ(host.ui_state().character_frame, 1u);
  CHECK_EQ(host.ui_state().character_back_frame, 1u);
  CHECK(near(host.ui_state().character_elapsed_seconds, 0.05, 1e-9));
  const FamTraceEntry* last_ui_trace = host.last_trace_of_kind("UiState");
  REQUIRE(last_ui_trace != nullptr);
  CHECK_EQ(last_ui_trace->tick, static_cast<std::uint64_t>(3));
  CHECK(contains(last_ui_trace->detail,
                 "char=DA_FamAnim_Result_A_01 backend=flipbook state=playing "
                 "elapsed_ms=50 duration_ms=833 loop=1 frame=1 back_frame=1"));
  CHECK_EQ(trace_count_containing(host, "Event",
                                  "type=FrameChanged animation=DA_FamAnim_"
                                  "Result_A_01 asset=FP_FAM_RESULT_A_TYPEA_01_"
                                  "FRONT layer=front frame=1"),
           static_cast<std::size_t>(1));
  CHECK_EQ(trace_count_containing(host, "Event",
                                  "type=FrameChanged animation=DA_FamAnim_"
                                  "Result_A_01 asset=FP_FAM_RESULT_A_TYPEA_01_"
                                  "BACK layer=back frame=1"),
           static_cast<std::size_t>(1));
  CHECK_EQ(host.trace_count("UiState"), static_cast<std::size_t>(3));

  // Frame 1 reuses the cached back/front atlas textures.
  error.clear();
  REQUIRE(host.render_frame(&error));
  CHECK_EQ(host.frames_rendered(), static_cast<std::uint64_t>(2));
  REQUIRE(host.draw_commands().size() == 2u);
  CHECK_EQ(host.draw_commands()[0].frame_index, 1u);
  CHECK_EQ(host.draw_commands()[1].frame_index, 1u);
  CHECK_EQ(host.draw_commands()[0].texture, back_tex);
  CHECK_EQ(host.draw_commands()[1].texture, front_tex);
  // Frame 1 still maps to keyframe slot 0 (the 24 fps timeline holds slot 0
  // for the first keyframes), so the source rect and UVs stay on cell 0.
  CHECK_EQ(host.draw_commands()[0].source_rect.y, 0u);
  CHECK_EQ(host.draw_commands()[1].source_rect.y, 0u);
  CHECK(near_f(host.draw_commands()[0].uv.v0, 0.0, 1e-5));
  CHECK(near_f(host.draw_commands()[0].uv.v1, 1.0 / 3.0, 1e-5));
  CHECK(near_f(host.draw_commands()[1].uv.v0, 0.0, 1e-5));
  CHECK(near_f(host.draw_commands()[1].uv.v1, 1.0 / 3.0, 1e-5));
  CHECK_EQ(page_calls, static_cast<std::uint64_t>(2));
  CHECK_EQ(host.bridge().page_loads(), static_cast<std::uint64_t>(2));
  CHECK_EQ(host.bridge().page_cache_hits(), static_cast<std::uint64_t>(2));
  CHECK_EQ(host.bridge().draws(), static_cast<std::uint64_t>(4));
  CHECK(trace_has(host, "Frame", "draws=2"));

  // Tick 23 -> 23/60*24 = 9.2 -> playback frame 9, which maps to the middle
  // atlas cell (slot 1) on both back and front pages, still cached.
  for (int tick = 4; tick <= 23; ++tick) {
    REQUIRE(host.tick(kDt));
  }
  CHECK_EQ(host.ui_state().character_frame, 9u);
  CHECK_EQ(host.ui_state().character_back_frame, 9u);
  error.clear();
  REQUIRE(host.render_frame(&error));
  REQUIRE(host.draw_commands().size() == 2u);
  CHECK_EQ(host.draw_commands()[0].frame_index, 9u);
  CHECK_EQ(host.draw_commands()[1].frame_index, 9u);
  CHECK_EQ(host.draw_commands()[0].source_rect.y, 845u);  // back slot 1
  CHECK_EQ(host.draw_commands()[1].source_rect.y, 819u);  // front slot 1
  CHECK(near_f(host.draw_commands()[0].uv.v0, 1.0 / 3.0, 1e-5));
  CHECK(near_f(host.draw_commands()[0].uv.v1, 2.0 / 3.0, 1e-5));
  CHECK(near_f(host.draw_commands()[1].uv.v0, 1.0 / 3.0, 1e-5));
  CHECK(near_f(host.draw_commands()[1].uv.v1, 2.0 / 3.0, 1e-5));
  CHECK_EQ(host.draw_commands()[0].texture, back_tex);
  CHECK_EQ(host.draw_commands()[1].texture, front_tex);
  CHECK_EQ(page_calls, static_cast<std::uint64_t>(2));
  CHECK_EQ(host.bridge().page_cache_hits(), static_cast<std::uint64_t>(4));
  CHECK_EQ(host.frames_rendered(), static_cast<std::uint64_t>(3));
}

TEST_CASE("fam_integration.host_chooser_fallback_and_media_layer") {
  const FamAssetCatalog& cat = shipped_catalog();
  TempDir tmp("chooser_media");
  REQUIRE(write_clip_fixture(tmp.file("T_FAM_STANDBY_A_TYPEA_01.mp4")));

  dg::render::Renderer renderer;
  std::string error;
  REQUIRE(init_software_renderer(&renderer, 320, 180, &error));
  FamRuntimeHostConfig config;
  config.renderer = &renderer;
  config.atlas_provider = patterned_atlas_provider();
  config.media_root = tmp.path();

  {
    FamRuntimeHost host(&cat, config);
    REQUIRE(host.initialize(&error));
    const FamPlayResult result = host.play_chooser("Result.Weak", 99);
    CHECK(result.ok);
    CHECK(result.started_new);
    CHECK(!result.replayed);
    CHECK_EQ(result.animation, std::string("DA_FamAnim_Idle_A_00"));

    REQUIRE(host.trace().size() == 5u);
    CHECK_EQ(host.trace()[0].kind, std::string("Chooser"));
    CHECK_EQ(host.trace()[0].detail,
             std::string("phase=Result.Weak row=99 fallback=1 "
                         "animation=DA_FamAnim_Idle_A_00 exists=1 "
                         "backend=media"));
    CHECK_EQ(host.trace()[1].kind, std::string("Play"));
    CHECK_EQ(host.trace()[1].detail,
             std::string("animation=DA_FamAnim_Idle_A_00 "
                         "phase=Result.Weak row=99 chooser_fallback=1 ok=1 "
                         "started_new=1 replayed=0 interrupted_previous=0 "
                         "tag=- error=-"));
    CHECK_EQ(host.trace()[2].kind, std::string("Event"));
    CHECK_EQ(host.trace()[2].detail,
             std::string("source=character type=AnimationStarted "
                         "animation=DA_FamAnim_Idle_A_00 "
                         "asset=T_FAM_STANDBY_A_TYPEA_01 layer=- frame=- "
                         "loop=0 step=- time_ms=0 detail="));
    CHECK(contains(host.trace()[3].detail,
                   "source=character type=MediaOpened "
                   "animation=DA_FamAnim_Idle_A_00 "
                   "asset=T_FAM_STANDBY_A_TYPEA_01"));
    CHECK(contains(host.trace()[4].detail,
                   "source=character type=VideoFramePresented "
                   "animation=DA_FamAnim_Idle_A_00 "
                   "asset=T_FAM_STANDBY_A_TYPEA_01 layer=- frame=0"));

    const FamUiState& ui = host.ui_state();
    CHECK_EQ(ui.character_animation, std::string("DA_FamAnim_Idle_A_00"));
    CHECK_EQ(ui.character_backend, std::string("media"));
    CHECK_EQ(ui.character_state, std::string("playing"));
    CHECK(ui.character_looping);
    CHECK(near(ui.character_duration_seconds, kClipDuration, 1e-6));
    CHECK_EQ(ui.character_frame, kNoFrame);
    CHECK_EQ(ui.character_back_frame, kNoFrame);
    CHECK(ui.character_media_active);
    CHECK_EQ(ui.character_media_name, std::string("T_FAM_STANDBY_A_TYPEA_01"));
    CHECK_EQ(ui.character_media_frame, 0u);
    CHECK_EQ(ui.chooser_phase, std::string("Result.Weak"));
    CHECK_EQ(ui.chooser_row, 99u);
    CHECK(ui.chooser_fallback);
    CHECK_EQ(ui.chooser_animation, std::string("DA_FamAnim_Idle_A_00"));

    error.clear();
    REQUIRE(host.render_frame(&error));
    REQUIRE(host.draw_commands().size() == 1u);
    const FamDrawCommand& cmd = host.draw_commands()[0];
    CHECK(cmd.drawn);
    CHECK(cmd.error.empty());
    CHECK(cmd.layer == FamDrawLayer::CharacterMedia);
    CHECK_EQ(cmd.layer_name, std::string("character_media"));
    CHECK_EQ(cmd.descriptor_id, std::string("T_FAM_STANDBY_A_TYPEA_01"));
    CHECK_EQ(cmd.asset_name, std::string("T_FAM_STANDBY_A_TYPEA_01"));
    CHECK_EQ(cmd.animation, std::string("DA_FamAnim_Idle_A_00"));
    CHECK_EQ(cmd.frame_index, 0u);
    CHECK(cmd.texture != dg::render::kInvalidTexture);
    CHECK(cmd.page_path.empty());
    CHECK(!cmd.chroma_key);
    CHECK(!cmd.hints.overlay);
    CHECK(!cmd.hints.depth_test);
    CHECK(!cmd.hints.alpha_test);
    CHECK(near_f(cmd.dst.x, 0.0));
    CHECK(near_f(cmd.dst.y, 0.0));
    CHECK(near_f(cmd.dst.width, 320.0));
    CHECK(near_f(cmd.dst.height, 180.0));
    CHECK(near_f(cmd.uv.u0, 0.0));
    CHECK(near_f(cmd.uv.v0, 0.0));
    CHECK(near_f(cmd.uv.u1, 1.0));
    CHECK(near_f(cmd.uv.v1, 1.0));
    CHECK_EQ(host.bridge().draws(), static_cast<std::uint64_t>(1));
    CHECK(trace_has(host, "Draw", "layer=character_media"));
    CHECK(trace_has(host, "Draw", "chroma=0 hints=000 drawn=1"));
    CHECK(trace_has(host, "Frame", "draws=1"));
    CHECK_EQ(host.trace_count("UiState"), static_cast<std::size_t>(0));

    const Pixel center = read_pixel(host.last_frame_capture(), 320, 160, 90);
    CHECK(pixel_near(center, kClipColors[0][0], kClipColors[0][1],
                     kClipColors[0][2], 255));

    CHECK(host.tick(kDt));
    CHECK(trace_has(host, "UiState",
                    "chooser=Result.Weak:99:fallback=1:DA_FamAnim_Idle_A_00"));
    CHECK_EQ(host.ui_state().character_media_frame, 0u);
    CHECK_EQ(host.last_trace_of_kind("UiState")->tick,
             static_cast<std::uint64_t>(1));
    CHECK(contains(host.last_trace_of_kind("UiState")->detail,
                   "media=1 media_name=T_FAM_STANDBY_A_TYPEA_01 "
                   "media_frame=0"));
    host.shutdown();
    CHECK_EQ(renderer.stats().live_textures, 0u);
    CHECK_EQ(renderer.stats().live_pipelines, 0u);
  }

  // Unknown chooser phase also resolves to the manifest fallback animation.
  {
    FamRuntimeHost host(&cat, config);
    REQUIRE(host.initialize(&error));
    const FamPlayResult result = host.play_chooser("Nope.Phase", 0);
    CHECK(result.ok);
    CHECK_EQ(result.animation, std::string("DA_FamAnim_Idle_A_00"));
    REQUIRE(host.trace().size() >= 2u);
    CHECK_EQ(host.trace()[0].detail,
             std::string("phase=Nope.Phase row=0 fallback=1 "
                         "animation=DA_FamAnim_Idle_A_00 exists=1 "
                         "backend=media"));
    CHECK_EQ(host.trace()[1].detail,
             std::string("animation=DA_FamAnim_Idle_A_00 phase=Nope.Phase "
                         "row=0 chooser_fallback=1 ok=1 started_new=1 "
                         "replayed=0 interrupted_previous=0 tag=- error=-"));
    CHECK_EQ(host.ui_state().chooser_phase, std::string("Nope.Phase"));
    CHECK_EQ(host.ui_state().chooser_row, 0u);
    CHECK(host.ui_state().chooser_fallback);
    CHECK(host.ui_state().character_media_active);
    CHECK(host.tick(kDt));
    error.clear();
    REQUIRE(host.render_frame(&error));
    REQUIRE(host.draw_commands().size() == 1u);
    CHECK(host.draw_commands()[0].layer == FamDrawLayer::CharacterMedia);
  }
}

TEST_CASE("fam_integration.host_play_flipbook_completion_and_errors") {
  const FamAssetCatalog& cat = shipped_catalog();
  TempDir tmp("play_fb");
  const std::string clip = tmp.file("clip.dgfv");
  REQUIRE(write_clip_fixture(clip));

  dg::render::Renderer renderer;
  std::string error;
  REQUIRE(init_software_renderer(&renderer, 320, 180, &error));
  FamRuntimeHostConfig config;
  config.renderer = &renderer;
  config.atlas_provider = patterned_atlas_provider();
  config.media_resolver = fixture_resolver(clip);

  FamRuntimeHost host(&cat, config);
  REQUIRE(host.initialize(&error));

  const FamPlayResult result = host.play("DA_FamAnim_Event_010_01");
  CHECK(result.ok);
  CHECK(result.started_new);
  CHECK_EQ(result.animation, std::string("DA_FamAnim_Event_010_01"));
  REQUIRE(host.trace().size() == 4u);
  CHECK_EQ(host.trace()[0].kind, std::string("Play"));
  CHECK_EQ(host.trace()[0].detail,
           std::string("animation=DA_FamAnim_Event_010_01 "
                       "requested=DA_FamAnim_Event_010_01 ok=1 started_new=1 "
                       "replayed=0 interrupted_previous=0 reopened_media=0 "
                       "tag=- error=-"));
  CHECK_EQ(host.trace()[1].detail,
           std::string("source=character type=AnimationStarted "
                       "animation=DA_FamAnim_Event_010_01 "
                       "asset=PF_FAM_PUKE_A_02_FRONT_Event_010_01 layer=- "
                       "frame=- loop=0 step=- time_ms=0 detail="));
  CHECK(contains(host.trace()[2].detail,
                 "type=FrameChanged animation=DA_FamAnim_Event_010_01 "
                 "asset=PF_FAM_PUKE_A_02_FRONT_Event_010_01 layer=front "
                 "frame=0"));
  CHECK(contains(host.trace()[3].detail,
                 "type=FrameChanged animation=DA_FamAnim_Event_010_01 "
                 "asset=PF_FAM_PUKE_A_02_BACK_Event_010_01 layer=back "
                 "frame=0"));

  const FamUiState& ui = host.ui_state();
  CHECK_EQ(ui.character_animation,
           std::string("DA_FamAnim_Event_010_01"));
  CHECK_EQ(ui.character_backend, std::string("flipbook"));
  CHECK_EQ(ui.character_state, std::string("playing"));
  CHECK(!ui.character_looping);
  CHECK(near(ui.character_duration_seconds, 1.0 / 24.0, 1e-9));
  CHECK_EQ(ui.character_frame, 0u);
  CHECK_EQ(ui.character_back_frame, 0u);

  error.clear();
  REQUIRE(host.render_frame(&error));
  REQUIRE(host.draw_commands().size() == 2u);
  const FamDrawCommand& back_cmd = host.draw_commands()[0];
  const FamDrawCommand& front_cmd = host.draw_commands()[1];
  CHECK(back_cmd.drawn);
  CHECK(front_cmd.drawn);
  CHECK(back_cmd.layer == FamDrawLayer::CharacterBack);
  CHECK(front_cmd.layer == FamDrawLayer::CharacterFront);
  CHECK_EQ(back_cmd.asset_name,
           std::string("PF_FAM_PUKE_A_02_BACK_Event_010_01"));
  CHECK_EQ(front_cmd.asset_name,
           std::string("PF_FAM_PUKE_A_02_FRONT_Event_010_01"));
  CHECK(back_cmd.hints.depth_test);
  CHECK(!back_cmd.hints.overlay);
  CHECK(!back_cmd.hints.alpha_test);
  CHECK(!front_cmd.hints.depth_test);
  CHECK(front_cmd.hints.overlay);
  CHECK(!front_cmd.hints.alpha_test);
  CHECK(near_f(back_cmd.dst.x, 571.0 / 6.0));
  CHECK(near_f(back_cmd.dst.y, 178.0 / 6.0));
  CHECK(near_f(back_cmd.dst.width, 824.0 / 6.0));
  CHECK(near_f(back_cmd.dst.height, 902.0 / 6.0));
  CHECK(near_f(front_cmd.dst.x, 611.0 / 6.0));
  CHECK(near_f(front_cmd.dst.y, 919.0 / 6.0));
  CHECK(near_f(front_cmd.dst.width, 771.0 / 6.0));
  CHECK(near_f(front_cmd.dst.height, 66.0 / 6.0));
  CHECK(trace_has(host, "Draw", "layer=character_back"));
  CHECK(trace_has(host, "Draw",
                  "layer=character_front animation=DA_FamAnim_Event_010_01 "
                  "asset=PF_FAM_PUKE_A_02_FRONT_Event_010_01"));
  CHECK(trace_has(host, "Draw", "hints=100"));
  CHECK(trace_has(host, "Draw", "hints=010"));

  // 1 frame at 24 fps: completes on the third 1/60 tick.
  CHECK(host.tick(kDt));
  CHECK_EQ(host.ui_state().character_state, std::string("playing"));
  CHECK_EQ(trace_count_containing(host, "Event", "type=AnimationCompleted"),
           static_cast<std::size_t>(0));
  CHECK(host.tick(kDt));
  CHECK_EQ(host.ui_state().character_state, std::string("playing"));
  CHECK_EQ(trace_count_containing(host, "Event", "type=AnimationCompleted"),
           static_cast<std::size_t>(0));
  CHECK(host.tick(kDt));
  CHECK_EQ(host.ui_state().character_state, std::string("completed"));
  CHECK(near(host.ui_state().character_elapsed_seconds, 1.0 / 24.0, 1e-9));
  CHECK_EQ(trace_count_containing(host, "Event", "type=AnimationCompleted"),
           static_cast<std::size_t>(1));
  CHECK(trace_has(host, "Event",
                  "type=AnimationCompleted "
                  "animation=DA_FamAnim_Event_010_01 "
                  "asset=PF_FAM_PUKE_A_02_FRONT_Event_010_01 layer=- frame=0 "
                  "loop=0 step=-"));
  CHECK(host.character().state() == FamPlaybackState::Completed);

  // Completed flipbooks still draw their last frame.
  error.clear();
  REQUIRE(host.render_frame(&error));
  REQUIRE(host.draw_commands().size() == 2u);
  CHECK(host.draw_commands()[0].drawn);
  CHECK(host.draw_commands()[1].drawn);
  CHECK_EQ(host.draw_commands()[0].frame_index, 0u);
  CHECK_EQ(host.draw_commands()[1].frame_index, 0u);
  CHECK_EQ(host.bridge().page_cache_hits(), static_cast<std::uint64_t>(2));
  CHECK_EQ(host.bridge().draws(), static_cast<std::uint64_t>(4));

  // Unknown animation fails before interrupting the current animation.
  const FamPlayResult bad = host.play("NoSuchAnimation");
  CHECK(!bad.ok);
  CHECK_EQ(bad.animation, std::string("NoSuchAnimation"));
  CHECK_EQ(bad.error,
           std::string("unknown Fam animation 'NoSuchAnimation'"));
  REQUIRE(host.trace().size() >= 2u);
  const FamTraceEntry& bad_play = host.trace()[host.trace().size() - 2u];
  const FamTraceEntry& bad_event = host.trace().back();
  CHECK_EQ(bad_play.kind, std::string("Play"));
  CHECK_EQ(bad_play.detail,
           std::string("animation=NoSuchAnimation "
                       "requested=NoSuchAnimation ok=0 started_new=0 "
                       "replayed=0 interrupted_previous=0 reopened_media=0 "
                       "tag=- error=unknown Fam animation "
                       "'NoSuchAnimation'"));
  CHECK_EQ(bad_event.kind, std::string("Event"));
  CHECK_EQ(bad_event.detail,
           std::string("source=character type=PlaybackFailed "
                       "animation=NoSuchAnimation asset=- layer=- frame=- "
                       "loop=0 step=- time_ms=42 detail=unknown Fam animation "
                       "'NoSuchAnimation'"));
  CHECK_EQ(host.trace_count("Play"), static_cast<std::size_t>(2));
  REQUIRE(host.character().current_animation() != nullptr);
  CHECK_EQ(host.character().current_animation()->name,
           std::string("DA_FamAnim_Event_010_01"));
  CHECK(host.character().state() == FamPlaybackState::Completed);
  CHECK_EQ(host.ui_state().character_animation,
           std::string("DA_FamAnim_Event_010_01"));
}

// ---------------------------------------------------------------------------
// Runtime host: trick cut-in sequences (non-movie branch, fixed-step timing)
// ---------------------------------------------------------------------------

TEST_CASE("fam_integration.host_trick_cutin_non_movie_fixed_step") {
  const FamAssetCatalog& cat = shipped_catalog();
  TempDir tmp("trick_nonmovie");
  const FamMediaJoin* typec_join = cat.find_media("T_FAM_STANDBY_A_TYPEC_06");
  REQUIRE(typec_join != nullptr);
  CHECK_EQ(typec_join->mp4_filename,
           std::string("T_FAM_STANDBY_A_TYPEC_06.mp4"));
  REQUIRE(write_clip_fixture(tmp.file(typec_join->mp4_filename)));

  dg::render::Renderer renderer;
  std::string error;
  REQUIRE(init_software_renderer(&renderer, 320, 180, &error));
  std::uint64_t page_calls = 0;
  FamRuntimeHostConfig config;
  config.renderer = &renderer;
  config.atlas_provider = patterned_atlas_provider(&page_calls);
  config.media_root = tmp.path();

  FamRuntimeHost host(&cat, config);
  REQUIRE(host.initialize(&error));

  // Invalid requests are recorded as failed TrickRequest entries and do not
  // disturb the sequence player.
  FamTrickCutInRequest bad;
  bad.table_level = 4;
  CHECK(!host.start_trick(bad, &error));
  CHECK(contains(error, "cutin_key is empty"));
  REQUIRE(host.trace().size() == 1u);
  CHECK_EQ(host.trace()[0].kind, std::string("TrickRequest"));
  CHECK_EQ(host.trace()[0].detail,
           std::string("cutin=- level=4 movie_branch=0 built=0 ok=0 steps=0 "
                       "error=cutin_key is empty (skill items with "
                       "CutInCategory None do not trigger a trick cut-in)"));
  CHECK(host.sequence().state() == FamSequenceState::Idle);

  host.clear_trace();
  bad.cutin_key = "Bogus";
  bad.table_level = 0;
  error.clear();
  CHECK(!host.start_trick(bad, &error));
  CHECK_EQ(error, std::string("unknown FamTrickCutIn enum key 'Bogus'"));
  REQUIRE(host.trace().size() == 1u);
  CHECK_EQ(host.trace()[0].detail,
           std::string("cutin=Bogus level=0 movie_branch=0 built=0 ok=0 "
                       "steps=0 error=unknown FamTrickCutIn enum key "
                       "'Bogus'"));
  CHECK(host.sequence().state() == FamSequenceState::Idle);

  host.clear_trace();
  FamTrickCutInRequest request;
  request.cutin_key = "Bottle";
  request.table_level = 4;
  error.clear();
  REQUIRE(host.start_trick(request, &error));
  CHECK(error.empty());
  REQUIRE(host.trace().size() == 3u);
  CHECK_EQ(host.trace()[0].kind, std::string("TrickRequest"));
  CHECK_EQ(host.trace()[0].detail,
           std::string("cutin=Bottle level=4 movie_branch=0 built=1 ok=1 "
                       "steps=4 error=-"));
  CHECK_EQ(host.trace()[1].kind, std::string("Event"));
  CHECK_EQ(host.trace()[1].detail,
           std::string("source=sequence type=SequenceStarted "
                       "animation=CS_Battle_FamRule_CutIn asset=- layer=- "
                       "frame=- loop=0 step=- time_ms=0 detail="));
  CHECK_EQ(host.trace()[2].detail,
           std::string("source=sequence type=StepStarted "
                       "animation=CS_Battle_FamRule_CutIn asset=entry_wait "
                       "layer=- frame=- loop=0 step=0 time_ms=0 "
                       "detail=wait"));
  CHECK(host.sequence().state() == FamSequenceState::Running);
  CHECK_EQ(host.ui_state().sequence_name,
           std::string("CS_Battle_FamRule_CutIn"));
  CHECK_EQ(host.ui_state().sequence_state, std::string("running"));
  CHECK_EQ(host.ui_state().sequence_step, static_cast<std::size_t>(0));
  CHECK(!host.ui_state().cutin_active);
  CHECK(host.ui_state().cutin_frame == kNoFrame);

  // Ticks 1..124: wait 0.33 s (tick 20), sound + cut-in (ticks 20..124).
  for (int tick = 1; tick <= 124; ++tick) {
    REQUIRE(host.tick(kDt));
    const FamUiState& ui = host.ui_state();
    if (tick < 20) {
      CHECK(!ui.cutin_active);
      CHECK(ui.cutin_frame == kNoFrame);
      CHECK_EQ(ui.sequence_step, static_cast<std::size_t>(0));
      CHECK_EQ(ui.sequence_state, std::string("running"));
    } else {
      CHECK(ui.cutin_active);
      CHECK_EQ(ui.cutin_asset, std::string("PF_FAM_TRICK_TYPE-BOTTLE"));
      const std::uint32_t expected_frame = std::min<std::uint32_t>(
          41u, static_cast<std::uint32_t>(
                   std::floor((tick - 20) * kDt * 24.0 + 1e-9)));
      CHECK_EQ(ui.cutin_frame, expected_frame);
      CHECK_EQ(ui.sequence_step, static_cast<std::size_t>(2));
      CHECK_EQ(ui.sequence_state, std::string("running"));
      CHECK(ui.character_animation.empty());
      CHECK(!ui.character_media_active);
      CHECK(host.sequence().state() == FamSequenceState::Running);
    }
    if (tick == 30) {
      error.clear();
      REQUIRE(host.render_frame(&error));
      REQUIRE(host.draw_commands().size() == 1u);
      const FamDrawCommand& cmd = host.draw_commands()[0];
      CHECK(cmd.drawn);
      CHECK(cmd.error.empty());
      CHECK(cmd.layer == FamDrawLayer::SequenceCutIn);
      CHECK_EQ(cmd.layer_name, std::string("sequence_cutin"));
      CHECK_EQ(cmd.asset_name, std::string("PF_FAM_TRICK_TYPE-BOTTLE"));
      CHECK_EQ(cmd.animation, std::string("CS_Battle_FamRule_CutIn"));
      CHECK_EQ(cmd.frame_index, 4u);  // (30-20)/60*24 = 4.0
      CHECK_EQ(cmd.frame_index, host.ui_state().cutin_frame);
      CHECK_EQ(cmd.page_path,
               std::string("textures/anim/pf_fam_trick_type-bottle/p0"));
      CHECK(cmd.texture != dg::render::kInvalidTexture);
      CHECK(!cmd.chroma_key);
      CHECK_EQ(page_calls, static_cast<std::uint64_t>(1));
      CHECK_EQ(host.bridge().page_loads(), static_cast<std::uint64_t>(1));
      CHECK_EQ(host.bridge().draws(), static_cast<std::uint64_t>(1));
      CHECK(trace_has(host, "Draw", "layer=sequence_cutin"));
      CHECK(trace_has(host, "Draw",
                      "descriptor=pf_fam_trick_type-bottle frame=4"));
      CHECK(trace_has(host, "Frame", "draws=1"));
    }
  }

  CHECK_EQ(host.trace_count("Sound"), static_cast<std::size_t>(1));
  const FamTraceEntry* sound_entry = host.last_trace_of_kind("Sound");
  REQUIRE(sound_entry != nullptr);
  CHECK_EQ(sound_entry->tick, static_cast<std::uint64_t>(20));
  CHECK_EQ(sound_entry->detail,
           std::string("cue=FemmeTrick_Bottle resolved=1 duration_ms=1093 "
                       "channels=2 sample_rate=48000 format=BINKA "
                       "data_bytes=28419 looping=0 step=cutin_sound "
                       "sequence=CS_Battle_FamRule_CutIn time_ms=333"));
  const FamSoundRequest& sound = host.last_sound();
  CHECK_EQ(sound.cue, std::string("FemmeTrick_Bottle"));
  CHECK(sound.resolved);
  CHECK(near(sound.duration_seconds, 1.0933334, 1e-6));
  CHECK_EQ(sound.channels, 2u);
  CHECK_EQ(sound.sample_rate, 48000u);
  CHECK(!sound.looping);
  CHECK_EQ(sound.stream_format, std::string("BINKA"));
  CHECK_EQ(sound.stream_data_bytes, static_cast<std::uint64_t>(28419));
  CHECK_EQ(sound.step_label, std::string("cutin_sound"));
  CHECK_EQ(sound.sequence_name, std::string("CS_Battle_FamRule_CutIn"));
  CHECK_EQ(sound.tick, static_cast<std::uint64_t>(20));

  CHECK_EQ(trace_count_containing(host, "Event", "type=CutInStarted"),
           static_cast<std::size_t>(1));
  const FamTraceEntry* cutin_started = nullptr;
  const FamTraceEntry* cutin_completed = nullptr;
  const FamTraceEntry* last_cutin_frame = nullptr;
  std::size_t cutin_frames = 0;
  for (const FamTraceEntry& entry : host.trace()) {
    if (entry.kind != "Event") {
      continue;
    }
    if (entry.detail.find("type=CutInStarted") != std::string::npos) {
      cutin_started = &entry;
    }
    if (entry.detail.find("type=FrameChanged animation=CS_Battle_FamRule_"
                          "CutIn asset=PF_FAM_TRICK_TYPE-BOTTLE layer=cutin") !=
        std::string::npos) {
      ++cutin_frames;
      last_cutin_frame = &entry;
    }
  }
  REQUIRE(cutin_started != nullptr);
  CHECK_EQ(cutin_started->tick, static_cast<std::uint64_t>(20));
  CHECK_EQ(cutin_started->detail,
           std::string("source=sequence type=CutInStarted "
                       "animation=CS_Battle_FamRule_CutIn "
                       "asset=PF_FAM_TRICK_TYPE-BOTTLE layer=- frame=- "
                       "loop=0 step=2 time_ms=333 detail=cutin_flipbook"));
  CHECK_EQ(cutin_frames, static_cast<std::size_t>(42));
  REQUIRE(last_cutin_frame != nullptr);
  CHECK_EQ(last_cutin_frame->tick, static_cast<std::uint64_t>(123));
  CHECK(contains(last_cutin_frame->detail, "frame=41"));
  CHECK(cutin_completed == nullptr);  // not completed before tick 125
  CHECK_EQ(host.ui_state().cutin_frame, 41u);
  CHECK_EQ(host.ui_state().sequence_step, static_cast<std::size_t>(2));
  CHECK(host.sequence().state() == FamSequenceState::Running);
  CHECK_EQ(host.trace_count("UiState"), static_cast<std::size_t>(124));
  CHECK_EQ(host.trace_count("Event") -
               trace_count_containing(host, "Event", "type=FrameChanged"),
           static_cast<std::size_t>(7));  // started + wait/sound/cutin steps
}

TEST_CASE("fam_integration.host_trick_cutin_completion_and_trailing_threshold") {
  const FamAssetCatalog& cat = shipped_catalog();
  TempDir tmp("trick_complete");
  REQUIRE(write_clip_fixture(tmp.file("T_FAM_STANDBY_A_TYPEC_06.mp4")));

  dg::render::Renderer renderer;
  std::string error;
  REQUIRE(init_software_renderer(&renderer, 320, 180, &error));
  std::uint64_t page_calls = 0;
  FamRuntimeHostConfig config;
  config.renderer = &renderer;
  config.atlas_provider = patterned_atlas_provider(&page_calls);
  config.media_root = tmp.path();

  {
    FamRuntimeHost host(&cat, config);
    REQUIRE(host.initialize(&error));
    FamTrickCutInRequest request;
    request.cutin_key = "Bottle";
    request.table_level = 4;
    REQUIRE(host.start_trick(request, &error));
    for (int tick = 1; tick <= 124; ++tick) {
      REQUIRE(host.tick(kDt));
    }
    CHECK_EQ(trace_count_containing(host, "Event", "type=CutInCompleted"),
             static_cast<std::size_t>(0));
    error.clear();
    REQUIRE(host.render_frame(&error));  // cut-in frame 41 render
    REQUIRE(host.draw_commands().size() == 1u);
    CHECK(host.draw_commands()[0].layer == FamDrawLayer::SequenceCutIn);
    CHECK_EQ(host.draw_commands()[0].frame_index, 41u);

    REQUIRE(host.tick(kDt));  // tick 125: cut-in completes, trailing idle
    CHECK_EQ(host.tick_index(), static_cast<std::uint64_t>(125));
    CHECK(host.sequence().state() == FamSequenceState::Completed);
    const FamUiState& ui = host.ui_state();
    CHECK_EQ(ui.sequence_name, std::string("CS_Battle_FamRule_CutIn"));
    CHECK_EQ(ui.sequence_state, std::string("completed"));
    CHECK_EQ(ui.sequence_step, kNoStep);
    CHECK(!ui.cutin_active);
    CHECK(ui.cutin_asset.empty());
    CHECK(ui.cutin_frame == kNoFrame);
    CHECK_EQ(ui.character_animation,
             std::string("DA_FamAnim_Idle_C_06_Loop"));
    CHECK_EQ(ui.character_backend, std::string("media"));
    CHECK_EQ(ui.character_state, std::string("playing"));
    CHECK(ui.character_looping);
    CHECK(near(ui.character_duration_seconds, kClipDuration, 1e-6));
    CHECK(ui.character_media_active);
    CHECK_EQ(ui.character_media_name,
             std::string("T_FAM_STANDBY_A_TYPEC_06"));
    CHECK_EQ(ui.character_media_frame, 0u);

    std::size_t events_at_125 = 0;
    for (const FamTraceEntry& entry : host.trace()) {
      if (entry.kind == "Event" && entry.tick == 125) {
        ++events_at_125;
      }
    }
    CHECK_EQ(events_at_125, static_cast<std::size_t>(8));
    const FamTraceEntry* cutin_done = nullptr;
    for (const FamTraceEntry& entry : host.trace()) {
      if (entry.kind == "Event" &&
          entry.detail.find("type=CutInCompleted") != std::string::npos) {
        cutin_done = &entry;
      }
    }
    REQUIRE(cutin_done != nullptr);
    CHECK_EQ(cutin_done->tick, static_cast<std::uint64_t>(125));
    CHECK_EQ(cutin_done->detail,
             std::string("source=sequence type=CutInCompleted "
                         "animation=CS_Battle_FamRule_CutIn "
                         "asset=PF_FAM_TRICK_TYPE-BOTTLE layer=- frame=- "
                         "loop=0 step=2 time_ms=2083 detail="));
    CHECK(trace_has(host, "Event",
                    "type=StepCompleted animation=CS_Battle_FamRule_CutIn "
                    "asset=cutin_flipbook layer=- frame=- loop=0 step=2 "
                    "time_ms=2083 detail=play_cutin"));
    CHECK(trace_has(host, "Event",
                    "type=StepStarted animation=CS_Battle_FamRule_CutIn "
                    "asset=trailing_idle_loop layer=- frame=- loop=0 step=3 "
                    "time_ms=2083 detail=play_animation"));
    CHECK(trace_has(host, "Event",
                    "type=AnimationStarted "
                    "animation=DA_FamAnim_Idle_C_06_Loop "
                    "asset=T_FAM_STANDBY_A_TYPEC_06 layer=- frame=- loop=0 "
                    "step=- time_ms=0 detail="));
    CHECK(trace_has(host, "Event",
                    "type=MediaOpened animation=DA_FamAnim_Idle_C_06_Loop "
                    "asset=T_FAM_STANDBY_A_TYPEC_06 layer=- frame=- loop=0 "
                    "step=- time_ms=0 detail="));
    CHECK(trace_has(host, "Event",
                    "type=VideoFramePresented "
                    "animation=DA_FamAnim_Idle_C_06_Loop "
                    "asset=T_FAM_STANDBY_A_TYPEC_06 layer=- frame=0"));
    CHECK(trace_has(host, "Event",
                    "type=StepCompleted animation=CS_Battle_FamRule_CutIn "
                    "asset=trailing_idle_loop layer=- frame=- loop=0 step=3 "
                    "time_ms=2083 detail=play_animation"));
    CHECK(trace_has(host, "Event",
                    "type=SequenceCompleted "
                    "animation=CS_Battle_FamRule_CutIn asset=- layer=- "
                    "frame=- loop=0 step=- time_ms=2083 detail="));

    // Once the sequence completed only the trailing media layer is drawn.
    error.clear();
    REQUIRE(host.render_frame(&error));
    REQUIRE(host.draw_commands().size() == 1u);
    const FamDrawCommand& cmd = host.draw_commands()[0];
    CHECK(cmd.drawn);
    CHECK(cmd.layer == FamDrawLayer::CharacterMedia);
    CHECK_EQ(cmd.animation, std::string("DA_FamAnim_Idle_C_06_Loop"));
    CHECK_EQ(cmd.asset_name, std::string("T_FAM_STANDBY_A_TYPEC_06"));
    CHECK_EQ(cmd.frame_index, 0u);
    CHECK(!cmd.chroma_key);
    CHECK(near_f(cmd.dst.width, 320.0));
    CHECK(near_f(cmd.dst.height, 180.0));
    CHECK_EQ(host.bridge().page_loads(), static_cast<std::uint64_t>(1));
    CHECK_EQ(host.bridge().draws(), static_cast<std::uint64_t>(2));
    CHECK_EQ(host.frames_rendered(), static_cast<std::uint64_t>(2));
    const Pixel center = read_pixel(host.last_frame_capture(), 320, 160, 90);
    CHECK(pixel_near(center, kClipColors[0][0], kClipColors[0][1],
                     kClipColors[0][2], 255));
    CHECK_EQ(host.last_frame_hash(), fnv1a64(host.last_frame_capture()));
    CHECK(trace_has(host, "Draw", "layer=character_media"));

    for (int tick = 126; tick <= 130; ++tick) {
      REQUIRE(host.tick(kDt));
    }
    CHECK_EQ(host.ui_state().character_state, std::string("playing"));
    CHECK(host.ui_state().character_media_active);
    CHECK(host.ui_state().character_media_frame != kNoFrame);
    CHECK(host.ui_state().character_media_frame <= 3u);
    host.shutdown();
  }

  // table_level 3 (< trailing_level 4) builds 3 steps and leaves the
  // character idle after the cut-in.
  {
    FamRuntimeHost host(&cat, config);
    REQUIRE(host.initialize(&error));
    FamTrickCutInRequest request;
    request.cutin_key = "Bottle";
    request.table_level = 3;
    REQUIRE(host.start_trick(request, &error));
    REQUIRE(host.trace().size() == 3u);
    CHECK_EQ(host.trace()[0].detail,
             std::string("cutin=Bottle level=3 movie_branch=0 built=1 ok=1 "
                         "steps=3 error=-"));
    for (int tick = 1; tick <= 124; ++tick) {
      REQUIRE(host.tick(kDt));
    }
    REQUIRE(host.tick(kDt));
    CHECK(host.sequence().state() == FamSequenceState::Completed);
    const FamUiState& ui = host.ui_state();
    CHECK_EQ(ui.sequence_state, std::string("completed"));
    CHECK_EQ(ui.sequence_step, kNoStep);
    CHECK(!ui.cutin_active);
    CHECK(ui.character_animation.empty());
    CHECK_EQ(ui.character_state, std::string("idle"));
    CHECK(!ui.character_media_active);
    CHECK_EQ(trace_count_containing(host, "Event", "type=CutInCompleted"),
             static_cast<std::size_t>(1));
    CHECK_EQ(trace_count_containing(host, "Event", "type=SequenceCompleted"),
             static_cast<std::size_t>(1));
    CHECK_EQ(trace_count_containing(host, "Event", "type=AnimationStarted"),
             static_cast<std::size_t>(0));
    CHECK_EQ(host.trace_count("Sound"), static_cast<std::size_t>(1));
    std::size_t events_at_125 = 0;
    for (const FamTraceEntry& entry : host.trace()) {
      if (entry.kind == "Event" && entry.tick == 125) {
        ++events_at_125;
      }
    }
    CHECK_EQ(events_at_125, static_cast<std::size_t>(3));
    error.clear();
    REQUIRE(host.render_frame(&error));
    CHECK(host.draw_commands().empty());
    CHECK(trace_has(host, "Frame", "draws=0"));
  }
}

TEST_CASE("fam_integration.host_trick_movie_branch_and_resolution_methods") {
  const FamAssetCatalog& cat = shipped_catalog();
  TempDir movies("trick_movies");
  TempDir media("trick_media");
  const std::filesystem::path movie_dir =
      std::filesystem::path(movies.path()) / "movies";
  std::filesystem::create_directories(movie_dir);
  REQUIRE(write_clip_fixture((movie_dir / "movie_51.mp4").string()));
  REQUIRE(write_clip_fixture(media.file("T_FAM_STANDBY_A_TYPEC_06.mp4")));

  // --- prepared_movies_root branch (movies/movie_51.mp4) -------------------
  {
    dg::render::Renderer renderer;
    std::string error;
    REQUIRE(init_software_renderer(&renderer, 320, 180, &error));
    std::uint64_t page_calls = 0;
    FamRuntimeHostConfig config;
    config.renderer = &renderer;
    config.atlas_provider = patterned_atlas_provider(&page_calls);
    config.prepared_movies_root = movies.path();
    config.media_root = media.path();

    FamRuntimeHost host(&cat, config);
    REQUIRE(host.initialize(&error));
    FamTrickCutInRequest request;
    request.cutin_key = "Bottle";
    request.table_level = 4;
    request.cutin_movie_branch = true;
    error.clear();
    REQUIRE(host.start_trick(request, &error));
    CHECK(error.empty());
    REQUIRE(host.trace().size() == 3u);
    CHECK_EQ(host.trace()[0].detail,
             std::string("cutin=Bottle level=4 movie_branch=1 built=1 ok=1 "
                         "steps=4 error=-"));
    CHECK_EQ(host.ui_state().sequence_name,
             std::string("CS_Battle_FamRule_CutIn"));
    CHECK_EQ(host.ui_state().sequence_step, static_cast<std::size_t>(0));
    CHECK(!host.ui_state().cutin_active);
    CHECK(!host.ui_state().fullscreen_movie_active);
    CHECK(host.ui_state().character_animation.empty());

    for (int tick = 1; tick <= 19; ++tick) {
      REQUIRE(host.tick(kDt));
      CHECK(!host.ui_state().cutin_active);
      CHECK(!host.ui_state().fullscreen_movie_active);
      CHECK(host.ui_state().character_animation.empty());
      CHECK_EQ(host.ui_state().sequence_step, static_cast<std::size_t>(0));
      CHECK_EQ(host.ui_state().sequence_state, std::string("running"));
      CHECK(!host.movie_state().active);
    }

    REQUIRE(host.tick(kDt));  // tick 20: sound + fullscreen movie + trailing
    CHECK_EQ(host.tick_index(), static_cast<std::uint64_t>(20));
    CHECK(host.sequence().state() == FamSequenceState::Completed);
    const FamUiState& ui = host.ui_state();
    CHECK_EQ(ui.sequence_state, std::string("completed"));
    CHECK_EQ(ui.sequence_step, kNoStep);
    CHECK(!ui.cutin_active);
    CHECK(ui.cutin_asset.empty());
    CHECK(ui.cutin_frame == kNoFrame);
    CHECK_EQ(ui.character_animation,
             std::string("DA_FamAnim_Idle_C_06_Loop"));
    CHECK_EQ(ui.character_backend, std::string("media"));
    CHECK_EQ(ui.character_state, std::string("playing"));
    CHECK(ui.character_media_active);
    CHECK_EQ(ui.character_media_name,
             std::string("T_FAM_STANDBY_A_TYPEC_06"));
    CHECK_EQ(ui.character_media_frame, 0u);
    CHECK(ui.fullscreen_movie_active);
    CHECK_EQ(ui.fullscreen_movie_name, std::string("T_FAM_RULE_CUTIN"));
    CHECK_EQ(ui.fullscreen_movie_frame, 0u);
    CHECK(ui.fullscreen_movie_chroma_key);

    const FamMovieState& ms = host.movie_state();
    CHECK(ms.active);
    CHECK(!ms.ended);
    CHECK_EQ(ms.name, std::string("T_FAM_RULE_CUTIN"));
    CHECK_EQ(ms.media_source, std::string("T_FAM_RULE_CUTIN"));
    CHECK_EQ(ms.prepared_relpath, std::string("movies/movie_51.mp4"));
    CHECK_EQ(ms.prepared_index, 51u);
    CHECK_EQ(ms.resolution_method, std::string("prepared_movie"));
    CHECK(ms.chroma_key);
    CHECK_EQ(ms.width, 4u);
    CHECK_EQ(ms.height, 4u);
    CHECK_EQ(ms.frame_count, 4u);
    CHECK(near(ms.fps, 30.0, 1e-9));
    CHECK(near(ms.duration_seconds, kClipDuration, 1e-3));
    CHECK_EQ(ms.current_frame, 0u);
    CHECK_EQ(ms.frames_presented, static_cast<std::uint64_t>(1));
    CHECK_EQ(ms.opens, static_cast<std::uint64_t>(1));
    CHECK_EQ(ms.completed, static_cast<std::uint64_t>(0));
    CHECK(ms.last_error.empty());

    CHECK_EQ(host.trace_count("Sound"), static_cast<std::size_t>(1));
    const FamTraceEntry* sound_entry = host.last_trace_of_kind("Sound");
    REQUIRE(sound_entry != nullptr);
    CHECK_EQ(sound_entry->tick, static_cast<std::uint64_t>(20));
    CHECK(contains(sound_entry->detail,
                   "cue=FemmeTrick_Bottle resolved=1 duration_ms=1093"));

    const FamTraceEntry* movie_open = host.last_trace_of_kind("MovieOpen");
    REQUIRE(movie_open != nullptr);
    CHECK_EQ(movie_open->tick, static_cast<std::uint64_t>(20));
    CHECK_EQ(movie_open->detail,
             std::string("name=T_FAM_RULE_CUTIN "
                         "media_source=T_FAM_RULE_CUTIN "
                         "method=prepared_movie relpath=movies/movie_51.mp4 "
                         "index=51 width=4 height=4 frames=4 fps=30.000 "
                         "duration_ms=133 chroma_key=1"));
    const FamTraceEntry* movie_frame0 = host.last_trace_of_kind("MovieFrame");
    REQUIRE(movie_frame0 != nullptr);
    CHECK_EQ(movie_frame0->tick, static_cast<std::uint64_t>(20));
    CHECK_EQ(movie_frame0->detail,
             std::string("name=T_FAM_RULE_CUTIN frame=0 time_ms=0 "
                         "presented=1"));
    CHECK(trace_has(host, "Event",
                    "source=sequence type=FullscreenMovieRequested "
                    "animation=CS_Battle_FamRule_CutIn "
                    "asset=T_FAM_RULE_CUTIN layer=- frame=- loop=0 step=2 "
                    "time_ms=333 detail=chroma_key=1"));
    std::size_t requested_index = 0;
    std::size_t open_index = 0;
    for (std::size_t i = 0; i < host.trace().size(); ++i) {
      if (host.trace()[i].kind == "Event" &&
          host.trace()[i].detail.find("type=FullscreenMovieRequested") !=
              std::string::npos) {
        requested_index = i;
      }
      if (host.trace()[i].kind == "MovieOpen") {
        open_index = i;
      }
    }
    CHECK(open_index > requested_index);

    // Tick 20 render: character trailing media + fullscreen movie on top.
    error.clear();
    REQUIRE(host.render_frame(&error));
    REQUIRE(host.draw_commands().size() == 2u);
    const FamDrawCommand& char_cmd = host.draw_commands()[0];
    const FamDrawCommand& movie_cmd = host.draw_commands()[1];
    CHECK(char_cmd.drawn);
    CHECK(movie_cmd.drawn);
    CHECK(char_cmd.layer == FamDrawLayer::CharacterMedia);
    CHECK(movie_cmd.layer == FamDrawLayer::FullscreenMovie);
    CHECK_EQ(char_cmd.animation, std::string("DA_FamAnim_Idle_C_06_Loop"));
    CHECK_EQ(char_cmd.asset_name, std::string("T_FAM_STANDBY_A_TYPEC_06"));
    CHECK_EQ(movie_cmd.layer_name, std::string("fullscreen_movie"));
    CHECK_EQ(movie_cmd.descriptor_id, std::string("T_FAM_RULE_CUTIN"));
    CHECK_EQ(movie_cmd.asset_name, std::string("T_FAM_RULE_CUTIN"));
    CHECK_EQ(movie_cmd.animation, std::string("T_FAM_RULE_CUTIN"));
    CHECK_EQ(movie_cmd.frame_index, 0u);
    CHECK(movie_cmd.chroma_key);
    CHECK(!movie_cmd.hints.overlay);
    CHECK(!movie_cmd.hints.depth_test);
    CHECK(!movie_cmd.hints.alpha_test);
    CHECK(near_f(movie_cmd.dst.x, 0.0));
    CHECK(near_f(movie_cmd.dst.y, 0.0));
    CHECK(near_f(movie_cmd.dst.width, 320.0));
    CHECK(near_f(movie_cmd.dst.height, 180.0));
    CHECK(near_f(movie_cmd.uv.u0, 0.0));
    CHECK(near_f(movie_cmd.uv.v0, 0.0));
    CHECK(near_f(movie_cmd.uv.u1, 1.0));
    CHECK(near_f(movie_cmd.uv.v1, 1.0));
    CHECK(trace_has(host, "Draw",
                    "layer=fullscreen_movie animation=T_FAM_RULE_CUTIN "
                    "asset=T_FAM_RULE_CUTIN descriptor=T_FAM_RULE_CUTIN "
                    "frame=0"));
    CHECK(trace_has(host, "Draw", "chroma=1 hints=000 drawn=1"));
    CHECK(trace_has(host, "Frame", "draws=2"));
    CHECK_EQ(host.last_frame_hash(), fnv1a64(host.last_frame_capture()));
    {
      const Pixel center = read_pixel(host.last_frame_capture(), 320, 160, 90);
      CHECK(pixel_near(center, kClipColors[0][0], kClipColors[0][1],
                       kClipColors[0][2], 255));
    }

    // Advance fire-and-forget movie: frames 1..3 then ended/closed.
    bool saw_frame1_render = false;
    std::uint64_t close_tick = 0;
    for (int tick = 21; tick <= 80; ++tick) {
      REQUIRE(host.tick(kDt));
      const FamMovieState& now = host.movie_state();
      if (!saw_frame1_render && now.active && now.current_frame == 1) {
        error.clear();
        REQUIRE(host.render_frame(&error));
        REQUIRE(host.draw_commands().size() == 2u);
        CHECK(host.draw_commands()[0].layer == FamDrawLayer::CharacterMedia);
        CHECK(host.draw_commands()[1].layer ==
              FamDrawLayer::FullscreenMovie);
        CHECK_EQ(host.draw_commands()[1].frame_index, 1u);
        CHECK(host.draw_commands()[1].chroma_key);
        CHECK(host.draw_commands()[1].drawn);
        const Pixel center =
            read_pixel(host.last_frame_capture(), 320, 160, 90);
        CHECK(pixel_near(center, kClipColors[1][0], kClipColors[1][1],
                         kClipColors[1][2], 255));
        saw_frame1_render = true;
      }
      if (host.trace_count("MovieClosed") > 0) {
        close_tick = host.last_trace_of_kind("MovieClosed")->tick;
        break;
      }
    }
    CHECK(saw_frame1_render);
    REQUIRE(close_tick > 20);
    CHECK_EQ(host.tick_index(), close_tick);

    // MovieFrame entries present frames 0..3 in order, once each.
    int expected_frame = 0;
    for (const FamTraceEntry& entry : host.trace()) {
      if (entry.kind != "MovieFrame") {
        continue;
      }
      CHECK(contains(entry.detail, "name=T_FAM_RULE_CUTIN frame=" +
                                       std::to_string(expected_frame) +
                                       " time_ms="));
      CHECK(contains(entry.detail, "presented=" +
                                       std::to_string(expected_frame + 1)));
      ++expected_frame;
    }
    CHECK_EQ(expected_frame, 4);
    CHECK_EQ(host.trace_count("MovieFrame"), static_cast<std::size_t>(4));
    CHECK_EQ(host.trace_count("MovieOpen"), static_cast<std::size_t>(1));

    const FamTraceEntry* movie_ended = host.last_trace_of_kind("MovieEnded");
    REQUIRE(movie_ended != nullptr);
    CHECK_EQ(movie_ended->detail,
             std::string("name=T_FAM_RULE_CUTIN frames=4 duration_ms=133 "
                         "presented=4"));
    CHECK(movie_ended->tick >= 20);
    CHECK(movie_ended->tick <= close_tick);
    const FamTraceEntry* movie_closed = host.last_trace_of_kind("MovieClosed");
    REQUIRE(movie_closed != nullptr);
    CHECK_EQ(movie_closed->detail,
             std::string("name=T_FAM_RULE_CUTIN reason=ended"));
    CHECK_EQ(movie_closed->tick, close_tick);

    const FamMovieState& done = host.movie_state();
    CHECK(!done.active);
    CHECK(!done.ended);
    CHECK_EQ(done.completed, static_cast<std::uint64_t>(1));
    CHECK_EQ(done.opens, static_cast<std::uint64_t>(1));
    CHECK_EQ(done.frames_presented, static_cast<std::uint64_t>(4));
    CHECK_EQ(done.current_frame, kNoFrame);
    CHECK_EQ(done.resolution_method, std::string("prepared_movie"));
    CHECK_EQ(done.prepared_relpath, std::string("movies/movie_51.mp4"));
    CHECK_EQ(done.prepared_index, 51u);
    CHECK(done.last_error.empty());
    CHECK(!host.ui_state().fullscreen_movie_active);
    const FamTraceEntry* last_ui = host.last_trace_of_kind("UiState");
    REQUIRE(last_ui != nullptr);
    CHECK(contains(last_ui->detail,
                   "movie=0 movie_name=T_FAM_RULE_CUTIN movie_frame=- "
                   "movie_chroma=1"));

    // Once the movie closes only the trailing character media is drawn.
    error.clear();
    REQUIRE(host.render_frame(&error));
    REQUIRE(host.draw_commands().size() == 1u);
    CHECK(host.draw_commands()[0].layer == FamDrawLayer::CharacterMedia);
    CHECK(host.draw_commands()[0].drawn);
    CHECK(trace_count_containing(host, "Draw", "layer=fullscreen_movie") >= 2);
    CHECK(trace_count_containing(host, "Draw", "layer=character_media") >= 3);
    host.shutdown();
    CHECK_EQ(renderer.stats().live_textures, 0u);
    CHECK_EQ(renderer.stats().live_pipelines, 0u);
  }

  // --- missing movie payload: MovieOpenFailed, sequence still completes ----
  {
    TempDir empty_root("trick_movies_empty");
    dg::render::Renderer renderer;
    std::string error;
    REQUIRE(init_software_renderer(&renderer, 320, 180, &error));
    FamRuntimeHostConfig config;
    config.renderer = &renderer;
    config.atlas_provider = patterned_atlas_provider();
    config.prepared_movies_root = empty_root.path();

    FamRuntimeHost host(&cat, config);
    REQUIRE(host.initialize(&error));
    FamTrickCutInRequest request;
    request.cutin_key = "Bottle";
    request.table_level = 0;
    request.cutin_movie_branch = true;
    REQUIRE(host.start_trick(request, &error));
    REQUIRE(host.trace().size() == 3u);
    CHECK_EQ(host.trace()[0].detail,
             std::string("cutin=Bottle level=0 movie_branch=1 built=1 ok=1 "
                         "steps=3 error=-"));
    for (int tick = 1; tick <= 20; ++tick) {
      REQUIRE(host.tick(kDt));
    }
    CHECK(host.sequence().state() == FamSequenceState::Completed);
    CHECK(host.ui_state().sequence_state == "completed");
    CHECK(host.ui_state().character_animation.empty());
    CHECK_EQ(host.trace_count("MovieOpen"), static_cast<std::size_t>(0));
    CHECK_EQ(host.trace_count("MovieOpenFailed"), static_cast<std::size_t>(1));
    CHECK_EQ(host.trace_count("MovieClosed"), static_cast<std::size_t>(0));
    CHECK_EQ(host.trace_count("MovieFrame"), static_cast<std::size_t>(0));
    CHECK_EQ(host.trace_count("MovieEnded"), static_cast<std::size_t>(0));
    const FamTraceEntry* failed = host.last_trace_of_kind("MovieOpenFailed");
    REQUIRE(failed != nullptr);
    CHECK_EQ(failed->tick, static_cast<std::uint64_t>(20));
    CHECK_EQ(failed->detail,
             std::string("name=T_FAM_RULE_CUTIN method=none "
                         "error=no payload for media 'T_FAM_RULE_CUTIN' "
                         "(T_FAM_RULE_CUTIN.mp4): prepared movie "
                         "'movies/movie_51.mp4' not found under "
                         "prepared_movies_root"));
    const FamMovieState& ms = host.movie_state();
    CHECK(!ms.active);
    CHECK(!ms.ended);
    CHECK_EQ(ms.name, std::string("T_FAM_RULE_CUTIN"));
    CHECK_EQ(ms.media_source, std::string("T_FAM_RULE_CUTIN"));
    CHECK_EQ(ms.resolution_method, std::string("none"));
    CHECK_EQ(ms.prepared_relpath, std::string("movies/movie_51.mp4"));
    CHECK_EQ(ms.prepared_index, 51u);
    CHECK(ms.chroma_key);
    CHECK_EQ(ms.opens, static_cast<std::uint64_t>(0));
    CHECK_EQ(ms.completed, static_cast<std::uint64_t>(0));
    CHECK_EQ(ms.frames_presented, static_cast<std::uint64_t>(0));
    CHECK(contains(ms.last_error, "not found under prepared_movies_root"));
    CHECK(!host.ui_state().fullscreen_movie_active);

    error.clear();
    REQUIRE(host.render_frame(&error));
    CHECK(host.draw_commands().empty());
    CHECK(trace_has(host, "Frame", "draws=0"));
    REQUIRE(host.tick(kDt));
    CHECK(!host.movie_state().active);
    CHECK_EQ(host.trace_count("MovieClosed"), static_cast<std::size_t>(0));
  }

  // --- media_root movie resolution (T_FAM_RULE_CUTIN.mp4) ------------------
  {
    TempDir media_root_dir("trick_movie_media_root");
    REQUIRE(write_clip_fixture(media_root_dir.file("T_FAM_RULE_CUTIN.mp4")));
    dg::render::Renderer renderer;
    std::string error;
    REQUIRE(init_software_renderer(&renderer, 320, 180, &error));
    FamRuntimeHostConfig config;
    config.renderer = &renderer;
    config.atlas_provider = patterned_atlas_provider();
    config.media_root = media_root_dir.path();

    FamRuntimeHost host(&cat, config);
    REQUIRE(host.initialize(&error));
    FamTrickCutInRequest request;
    request.cutin_key = "Bottle";
    request.table_level = 0;
    request.cutin_movie_branch = true;
    REQUIRE(host.start_trick(request, &error));
    for (int tick = 1; tick <= 20; ++tick) {
      REQUIRE(host.tick(kDt));
    }
    CHECK(host.sequence().state() == FamSequenceState::Completed);
    const FamTraceEntry* open = host.last_trace_of_kind("MovieOpen");
    REQUIRE(open != nullptr);
    CHECK_EQ(open->tick, static_cast<std::uint64_t>(20));
    CHECK_EQ(open->detail,
             std::string("name=T_FAM_RULE_CUTIN "
                         "media_source=T_FAM_RULE_CUTIN method=media_root "
                         "relpath=movies/movie_51.mp4 index=51 width=4 "
                         "height=4 frames=4 fps=30.000 duration_ms=133 "
                         "chroma_key=1"));
    CHECK_EQ(host.movie_state().resolution_method, std::string("media_root"));
    CHECK(host.movie_state().active);

    error.clear();
    REQUIRE(host.render_frame(&error));
    REQUIRE(host.draw_commands().size() == 1u);  // no trailing at level 0
    const FamDrawCommand& cmd = host.draw_commands()[0];
    CHECK(cmd.layer == FamDrawLayer::FullscreenMovie);
    CHECK(cmd.drawn);
    CHECK_EQ(cmd.descriptor_id, std::string("T_FAM_RULE_CUTIN"));
    CHECK_EQ(cmd.frame_index, 0u);
    CHECK(cmd.chroma_key);
    const Pixel center = read_pixel(host.last_frame_capture(), 320, 160, 90);
    CHECK(pixel_near(center, kClipColors[0][0], kClipColors[0][1],
                     kClipColors[0][2], 255));
  }
}

// ---------------------------------------------------------------------------
// Runtime host: prepared movie character media, shutdown mid-movie
// ---------------------------------------------------------------------------

TEST_CASE("fam_integration.host_prepared_movie_character_media_loops") {
  const FamAssetCatalog& cat = shipped_catalog();
  TempDir tmp("prepared_char");
  const std::filesystem::path movie_dir =
      std::filesystem::path(tmp.path()) / "movies";
  std::filesystem::create_directories(movie_dir);
  REQUIRE(write_clip_fixture((movie_dir / "movie_14.mp4").string()));

  dg::render::Renderer renderer;
  std::string error;
  REQUIRE(init_software_renderer(&renderer, 320, 180, &error));
  FamRuntimeHostConfig config;
  config.renderer = &renderer;
  config.atlas_provider = patterned_atlas_provider();
  config.prepared_movies_root = tmp.path();

  FamRuntimeHost host(&cat, config);
  REQUIRE(host.initialize(&error));
  const FamPlayResult result = host.play("DA_FamAnim_Idle_A_00");
  CHECK(result.ok);
  CHECK(result.started_new);
  CHECK_EQ(result.animation, std::string("DA_FamAnim_Idle_A_00"));
  CHECK(trace_has(host, "Event",
                  "source=character type=AnimationStarted "
                  "animation=DA_FamAnim_Idle_A_00 "
                  "asset=T_FAM_STANDBY_A_TYPEA_01"));
  CHECK(trace_has(host, "Event",
                  "source=character type=MediaOpened "
                  "animation=DA_FamAnim_Idle_A_00 "
                  "asset=T_FAM_STANDBY_A_TYPEA_01"));
  CHECK_EQ(host.ui_state().character_animation,
           std::string("DA_FamAnim_Idle_A_00"));
  CHECK_EQ(host.ui_state().character_backend, std::string("media"));
  CHECK_EQ(host.ui_state().character_state, std::string("playing"));
  CHECK(host.ui_state().character_looping);
  CHECK(host.ui_state().character_media_active);
  CHECK_EQ(host.ui_state().character_media_name,
           std::string("T_FAM_STANDBY_A_TYPEA_01"));
  CHECK_EQ(host.ui_state().character_media_frame, 0u);

  error.clear();
  REQUIRE(host.render_frame(&error));
  REQUIRE(host.draw_commands().size() == 1u);
  const FamDrawCommand& cmd = host.draw_commands()[0];
  CHECK(cmd.layer == FamDrawLayer::CharacterMedia);
  CHECK(cmd.drawn);
  CHECK_EQ(cmd.asset_name, std::string("T_FAM_STANDBY_A_TYPEA_01"));
  CHECK_EQ(cmd.animation, std::string("DA_FamAnim_Idle_A_00"));
  CHECK_EQ(cmd.frame_index, 0u);
  const Pixel center = read_pixel(host.last_frame_capture(), 320, 160, 90);
  CHECK(pixel_near(center, kClipColors[0][0], kClipColors[0][1],
                   kClipColors[0][2], 255));

  // 4-frame 30 fps clip: loops while fixed-stepping.
  for (int tick = 1; tick <= 12; ++tick) {
    REQUIRE(host.tick(kDt));
  }
  CHECK_EQ(host.ui_state().character_state, std::string("playing"));
  CHECK(host.ui_state().character_media_active);
  CHECK(host.ui_state().character_media_frame != kNoFrame);
  CHECK(host.ui_state().character_media_frame <= 3u);
  CHECK(trace_count_containing(host, "Event",
                               "type=AnimationLooped "
                               "animation=DA_FamAnim_Idle_A_00 "
                               "asset=T_FAM_STANDBY_A_TYPEA_01") >= 1);
  error.clear();
  REQUIRE(host.render_frame(&error));
  REQUIRE(host.draw_commands().size() == 1u);
  CHECK(host.draw_commands()[0].drawn);
  CHECK_EQ(host.draw_commands()[0].frame_index,
           host.ui_state().character_media_frame);
}

TEST_CASE("fam_integration.host_shutdown_mid_movie_and_reinitialize") {
  const FamAssetCatalog& cat = shipped_catalog();
  TempDir movies("shutdown_movies");
  TempDir media("shutdown_media");
  const std::filesystem::path movie_dir =
      std::filesystem::path(movies.path()) / "movies";
  std::filesystem::create_directories(movie_dir);
  REQUIRE(write_clip_fixture((movie_dir / "movie_51.mp4").string()));
  REQUIRE(write_clip_fixture(media.file("T_FAM_STANDBY_A_TYPEC_06.mp4")));

  dg::render::Renderer renderer;
  std::string error;
  REQUIRE(init_software_renderer(&renderer, 320, 180, &error));
  FamRuntimeHostConfig config;
  config.renderer = &renderer;
  config.atlas_provider = patterned_atlas_provider();
  config.prepared_movies_root = movies.path();
  config.media_root = media.path();

  FamRuntimeHost host(&cat, config);
  REQUIRE(host.initialize(&error));
  FamTrickCutInRequest request;
  request.cutin_key = "Bottle";
  request.table_level = 4;
  request.cutin_movie_branch = true;
  REQUIRE(host.start_trick(request, &error));
  for (int tick = 1; tick <= 20; ++tick) {
    REQUIRE(host.tick(kDt));
  }
  REQUIRE(host.movie_state().active);
  REQUIRE(host.ui_state().fullscreen_movie_active);
  REQUIRE(host.ui_state().character_media_active);
  error.clear();
  REQUIRE(host.render_frame(&error));
  REQUIRE(host.draw_commands().size() == 2u);
  CHECK(renderer.stats().live_pipelines >= 1u);
  CHECK(renderer.stats().live_textures >= 2u);

  host.shutdown();
  CHECK(!host.initialized());
  const FamTraceEntry* closed = host.last_trace_of_kind("MovieClosed");
  REQUIRE(closed != nullptr);
  CHECK_EQ(closed->detail, std::string("name=T_FAM_RULE_CUTIN reason=shutdown"));
  CHECK_EQ(closed->tick, static_cast<std::uint64_t>(20));
  CHECK_EQ(host.trace_count("MovieClosed"), static_cast<std::size_t>(1));
  CHECK(!host.movie_state().active);
  CHECK(!host.movie_state().ended);
  CHECK_EQ(renderer.stats().live_pipelines, 0u);
  CHECK_EQ(renderer.stats().live_textures, 0u);
  CHECK(host.ui_state().character_animation.empty());
  CHECK(host.ui_state().sequence_state.empty());
  CHECK(!host.ui_state().fullscreen_movie_active);
  const FamPlayResult rejected = host.play("DA_FamAnim_Idle_A_00");
  CHECK(!rejected.ok);
  CHECK_EQ(rejected.error, std::string("FamRuntimeHost is not initialized"));
  CHECK(!host.tick(kDt));

  error.clear();
  REQUIRE(host.initialize(&error));
  CHECK(host.initialized());
  CHECK_EQ(host.ui_state().character_state, std::string("idle"));
  CHECK_EQ(host.ui_state().sequence_state, std::string("idle"));
  const std::uint64_t ticks_before = host.tick_index();
  REQUIRE(host.tick(kDt));
  CHECK_EQ(host.tick_index(), ticks_before + 1);
  error.clear();
  REQUIRE(host.render_frame(&error));
  CHECK(host.draw_commands().empty());
  CHECK_EQ(renderer.stats().live_pipelines, 1u);
}

// ---------------------------------------------------------------------------
// Runtime host: UI listener contract, trace format and determinism
// ---------------------------------------------------------------------------

TEST_CASE("fam_integration.host_ui_listener_trace_format_and_determinism") {
  const FamAssetCatalog& cat = shipped_catalog();
  TempDir tmp("trace_det");
  REQUIRE(write_clip_fixture(tmp.file("T_FAM_STANDBY_A_TYPEC_06.mp4")));

  // Runs a representative chooser + trick scenario on a fresh software
  // renderer and returns its full trace text.
  auto run_scenario = [&](std::string* trace_out, std::size_t* ui_calls_out,
                          std::chrono::microseconds* elapsed_out) -> bool {
    const auto started = std::chrono::steady_clock::now();
    dg::render::Renderer renderer;
    std::string error;
    if (!init_software_renderer(&renderer, 320, 180, &error)) {
      return false;
    }
    FamRuntimeHostConfig config;
    config.renderer = &renderer;
    config.atlas_provider = patterned_atlas_provider();
    config.media_root = tmp.path();
    FamRuntimeHost host(&cat, config);
    if (!host.initialize(&error)) {
      return false;
    }
    std::size_t ui_calls = 0;
    FamUiState last;
    host.set_ui_listener([&](const FamUiState& state) {
      ++ui_calls;
      last = state;
    });
    if (!host.play_chooser("Result.Weak", 1).ok) {
      return false;
    }
    if (!host.render_frame(&error)) {
      return false;
    }
    for (int i = 0; i < 3; ++i) {
      if (!host.tick(kDt) || !host.render_frame(&error)) {
        return false;
      }
    }
    FamTrickCutInRequest request;
    request.cutin_key = "Bottle";
    request.table_level = 4;
    if (!host.start_trick(request, &error)) {
      return false;
    }
    for (int tick = 1; tick <= 130; ++tick) {
      if (!host.tick(kDt)) {
        return false;
      }
      if (tick == 20 || tick == 30 || tick == 125 || tick == 130) {
        if (!host.render_frame(&error)) {
          return false;
        }
      }
    }
    CHECK_EQ(last.character_animation,
             host.ui_state().character_animation);
    CHECK_EQ(last.character_frame, host.ui_state().character_frame);
    CHECK_EQ(last.sequence_state, host.ui_state().sequence_state);
    CHECK_EQ(last.cutin_active, host.ui_state().cutin_active);
    CHECK_EQ(last.fullscreen_movie_active,
             host.ui_state().fullscreen_movie_active);
    *trace_out = host.trace_text();
    *ui_calls_out = ui_calls;
    const auto finished = std::chrono::steady_clock::now();
    *elapsed_out = std::chrono::duration_cast<std::chrono::microseconds>(
        finished - started);
    return host.initialized();
  };

  std::string trace_a;
  std::string trace_b;
  std::size_t ui_a = 0;
  std::size_t ui_b = 0;
  std::chrono::microseconds elapsed_a{0};
  std::chrono::microseconds elapsed_b{0};
  REQUIRE(run_scenario(&trace_a, &ui_a, &elapsed_a));
  REQUIRE(run_scenario(&trace_b, &ui_b, &elapsed_b));
  CHECK_EQ(ui_a, static_cast<std::size_t>(133));
  CHECK_EQ(ui_b, static_cast<std::size_t>(133));
  CHECK(!trace_a.empty());
  CHECK_EQ(trace_a, trace_b);
  CHECK(trace_a.back() == '\n');
  CHECK(trace_a.rfind("#1 tick=0 kind=Chooser phase=Result.Weak row=1 "
                      "fallback=0 animation=DA_FamAnim_Result_A_01 exists=1 "
                      "backend=flipbook\n",
                      0) == 0);
  CHECK(trace_a.find("kind=Sound cue=FemmeTrick_Bottle") != std::string::npos);
  CHECK(trace_a.find("kind=Draw layer=sequence_cutin") != std::string::npos);
  CHECK(trace_a.find("kind=Draw layer=character_media") != std::string::npos);
  CHECK(trace_a.find("kind=Frame hash=") != std::string::npos);

  // Live host: line format, listener cadence, clear_trace numbering, capture
  // toggle and step() composition.
  dg::render::Renderer renderer;
  std::string error;
  REQUIRE(init_software_renderer(&renderer, 320, 180, &error));
  FamRuntimeHostConfig config;
  config.renderer = &renderer;
  config.atlas_provider = patterned_atlas_provider();
  config.media_root = tmp.path();
  FamRuntimeHost host(&cat, config);
  REQUIRE(host.initialize(&error));
  int ui_calls = 0;
  FamUiState last_ui;
  host.set_ui_listener([&](const FamUiState& state) {
    ++ui_calls;
    last_ui = state;
  });
  CHECK_EQ(ui_calls, 0);
  REQUIRE(host.play_chooser("Result.Weak", 1).ok);
  CHECK_EQ(ui_calls, 0);  // listener only fires from tick()
  REQUIRE(host.tick(kDt));
  CHECK_EQ(ui_calls, 1);
  CHECK_EQ(last_ui.character_animation,
           std::string("DA_FamAnim_Result_A_01"));
  CHECK_EQ(host.trace_count("UiState"), static_cast<std::size_t>(1));
  CHECK(host.trace().back().kind == "UiState");
  const FamTraceEntry* last_ui_trace = host.last_trace_of_kind("UiState");
  REQUIRE(last_ui_trace != nullptr);
  CHECK_EQ(last_ui_trace->sequence_no, host.trace().size());

  const std::string text = host.trace_text();
  CHECK(text.back() == '\n');
  {
    std::istringstream lines(text);
    std::string line;
    std::size_t line_count = 0;
    while (std::getline(lines, line)) {
      REQUIRE(line_count < host.trace().size());
      const FamTraceEntry& entry = host.trace()[line_count];
      CHECK_EQ(entry.sequence_no, line_count + 1);
      const std::string prefix = "#" + std::to_string(entry.sequence_no) +
                                 " tick=" + std::to_string(entry.tick) +
                                 " kind=" + entry.kind + " ";
      CHECK_EQ(line.rfind(prefix, 0), static_cast<std::size_t>(0));
      ++line_count;
    }
    CHECK_EQ(line_count, host.trace().size());
  }
  CHECK(text.rfind("#1 tick=0 kind=Chooser phase=Result.Weak row=1 "
                   "fallback=0 animation=DA_FamAnim_Result_A_01 exists=1 "
                   "backend=flipbook\n",
                   0) == 0);

  host.clear_trace();
  CHECK(host.trace().empty());
  CHECK_EQ(host.trace_count("UiState"), static_cast<std::size_t>(0));
  CHECK(host.last_trace_of_kind("UiState") == nullptr);
  CHECK(host.trace_text().empty());
  REQUIRE(host.tick(kDt));
  REQUIRE(host.trace().size() == 1u);
  CHECK_EQ(host.trace()[0].sequence_no, static_cast<std::uint64_t>(1));
  CHECK_EQ(host.trace()[0].tick, static_cast<std::uint64_t>(2));
  CHECK_EQ(host.trace()[0].kind, std::string("UiState"));
  CHECK(host.trace_text().rfind("#1 tick=2 kind=UiState char=", 0) == 0);
  CHECK_EQ(ui_calls, 2);
  CHECK_EQ(last_ui.character_frame, host.ui_state().character_frame);

  // Capture disabled: frame count advances, no Frame trace/hash update.
  const std::uint64_t frames_before = host.frames_rendered();
  const std::uint64_t hash_before = host.last_frame_hash();
  host.set_capture_frame_hash(false);
  error.clear();
  REQUIRE(host.render_frame(&error));
  CHECK_EQ(host.frames_rendered(), frames_before + 1);
  CHECK_EQ(host.last_frame_hash(), hash_before);
  CHECK_EQ(host.trace_count("Frame"), static_cast<std::size_t>(0));
  CHECK(host.last_frame_capture().empty());
  CHECK_EQ(trace_count_containing(host, "Draw", "layer=character_front"),
           static_cast<std::size_t>(1));
  host.set_capture_frame_hash(true);
  REQUIRE(host.render_frame(&error));
  CHECK_EQ(host.frames_rendered(), frames_before + 2);
  CHECK_EQ(host.trace_count("Frame"), static_cast<std::size_t>(1));
  CHECK(host.last_frame_hash() != hash_before);
  CHECK_EQ(host.last_frame_hash(), fnv1a64(host.last_frame_capture()));

  // step() == tick() followed by render_frame(). Tick 3 crosses to flipbook
  // frame 1, so the FrameChanged events land before the UiState entry.
  host.clear_trace();
  error.clear();
  REQUIRE(host.step(kDt, &error));
  REQUIRE(host.trace().size() == 6u);
  CHECK_EQ(host.trace()[0].kind, std::string("Event"));
  CHECK(contains(host.trace()[0].detail,
                 "type=FrameChanged animation=DA_FamAnim_Result_A_01 "
                 "asset=FP_FAM_RESULT_A_TYPEA_01_FRONT layer=front frame=1"));
  CHECK_EQ(host.trace()[1].kind, std::string("Event"));
  CHECK(contains(host.trace()[1].detail,
                 "type=FrameChanged animation=DA_FamAnim_Result_A_01 "
                 "asset=FP_FAM_RESULT_A_TYPEA_01_BACK layer=back frame=1"));
  CHECK_EQ(host.trace()[2].kind, std::string("UiState"));
  CHECK_EQ(host.trace()[2].tick, static_cast<std::uint64_t>(3));
  CHECK_EQ(host.trace()[3].kind, std::string("Draw"));
  CHECK_EQ(host.trace()[4].kind, std::string("Draw"));
  CHECK_EQ(host.trace()[5].kind, std::string("Frame"));
  CHECK_EQ(host.trace()[5].tick, static_cast<std::uint64_t>(3));
  CHECK_EQ(ui_calls, 3);
}

// Runner matching the core dg_tests runner: --list, --filter <name>,
// --filter=<name>.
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
