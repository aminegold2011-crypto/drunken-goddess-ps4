// Compact reader for the committed x13 `dg.font-atlas/1` manifest.
//
// The manifest is a ~4 MB single-line JSON document containing ~92k glyph
// records. Parsing it into a generic JSON DOM would transiently cost hundreds
// of MiB, so this reader walks the document and keeps only the runtime glyph
// records, line metrics, tiers, page metadata and replacement policy. Unknown
// fields are validated syntactically and skipped.
#pragma once

#include <cstdint>
#include <map>
#include <string>
#include <string_view>
#include <vector>

namespace dg::ui::real {

struct AtlasGlyph {
  uint32_t codepoint = 0;
  uint32_t glyph_index = 0;
  int32_t page = -1;  // -1 = empty bitmap (whitespace advance only)
  int32_t x = 0;
  int32_t y = 0;
  int32_t w = 0;
  int32_t h = 0;
  int32_t advance_q6 = 0;
  int32_t lsb_q6 = 0;
  int32_t bearing_x = 0;
  int32_t bearing_y = 0;

  bool has_bitmap() const { return page >= 0 && w > 0 && h > 0; }
};

struct AtlasLineMetrics {
  int32_t ascent_q6 = 0;
  int32_t descent_q6 = 0;
  int32_t line_gap_q6 = 0;
  int32_t line_height_q6 = 0;
};

struct AtlasMissingBox {
  int32_t page = 0;
  int32_t x = 0;
  int32_t y = 0;
  int32_t w = 0;
  int32_t h = 0;
  int32_t advance_q6 = 0;
  int32_t lsb_q6 = 0;
  int32_t bearing_x = 0;
  int32_t bearing_y = 0;
};

struct AtlasKerningPair {
  uint32_t left_glyph = 0;
  uint32_t right_glyph = 0;
  int32_t delta_units = 0;
};

struct AtlasSizeRecord {
  int32_t size_q4 = 0;
  AtlasLineMetrics line;
  AtlasMissingBox missing;
  // Sorted ascending by codepoint, unique; binary-searchable.
  std::vector<AtlasGlyph> glyphs;

  const AtlasGlyph* find_glyph(uint32_t codepoint) const;
};

struct AtlasFaceRecord {
  std::string id;
  std::string stem;
  std::string source_sha256;
  uint32_t units_per_em = 0;
  int32_t hhea_ascent = 0;
  int32_t hhea_descent = 0;
  int32_t hhea_line_gap = 0;
  bool has_replacement = false;
  uint32_t replacement_codepoint = 0;
  std::vector<AtlasSizeRecord> sizes;  // sorted ascending size_q4
  std::vector<std::string> roles;
  std::vector<AtlasKerningPair> kerning;  // sorted by (left_glyph, right_glyph)

  const AtlasSizeRecord* find_size(int32_t size_q4) const;
  // Returns the GPOS kern PairPos delta in font units, or 0 when absent.
  int32_t kerning_delta_units(uint32_t left_glyph, uint32_t right_glyph) const;
};

struct AtlasPageRecord {
  uint32_t index = 0;
  uint32_t width = 0;
  uint32_t height = 0;
  uint64_t bytes = 0;
  std::string file;
  std::string path;
  std::string sha256;
  std::string pixel_format;
  bool srgb = false;
};

struct AtlasTierRecord {
  std::vector<int32_t> main_q4;
  std::vector<int32_t> heading_q4;
  std::map<std::string, std::vector<int32_t>> single_q4;
};

class AtlasManifestParser;

class AtlasManifest {
 public:
  bool load(std::string_view json, const std::string& source,
            std::string* error = nullptr);
  static bool load_file(const std::string& path, AtlasManifest* out,
                        std::string* error = nullptr);

  bool loaded() const { return loaded_; }
  const std::string& schema() const { return schema_; }
  const std::string& pixel_format() const { return pixel_format_; }
  int32_t page_width() const { return page_width_; }
  int32_t page_height() const { return page_height_; }
  int32_t page_count() const { return page_count_; }
  uint64_t total_page_bytes() const { return total_page_bytes_; }
  const AtlasTierRecord& tiers() const { return tiers_; }
  const std::vector<AtlasPageRecord>& pages() const { return pages_; }
  const std::map<std::string, AtlasFaceRecord>& faces() const { return faces_; }
  const std::map<std::string, std::string>& unbaked_faces() const {
    return unbaked_faces_;
  }

  const AtlasFaceRecord* find_face(std::string_view id) const;
  bool is_baked(std::string_view id) const { return find_face(id) != nullptr; }

  // Nearest tier, preferring the smaller tier on an exact-distance tie.
  static int32_t snap_to_tier(const std::vector<int32_t>& tiers,
                              int32_t requested_q4);

 private:
  friend class AtlasManifestParser;
  bool loaded_ = false;
  std::string schema_;
  std::string pixel_format_;
  int32_t page_width_ = 0;
  int32_t page_height_ = 0;
  int32_t page_count_ = 0;
  uint64_t total_page_bytes_ = 0;
  AtlasTierRecord tiers_;
  std::vector<AtlasPageRecord> pages_;
  std::map<std::string, AtlasFaceRecord> faces_;
  std::map<std::string, std::string> unbaked_faces_;
};

}  // namespace dg::ui::real
