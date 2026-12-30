#include "ui/real/font_atlas_manifest.h"

#include <algorithm>
#include <array>
#include <cstdint>
#include <fstream>
#include <limits>
#include <sstream>
#include <stdexcept>
#include <unordered_set>

namespace dg::ui::real {
namespace {

class ParseError : public std::runtime_error {
 public:
  explicit ParseError(const std::string& message) : std::runtime_error(message) {}
};

std::string make_error(const std::string& source, size_t offset,
                       const std::string& message) {
  std::ostringstream os;
  if (!source.empty()) {
    os << source << ":";
  }
  os << offset << ": " << message;
  return os.str();
}

void append_utf8(std::string& out, uint32_t cp) {
  if (cp <= 0x7Fu) {
    out.push_back(static_cast<char>(cp));
  } else if (cp <= 0x7FFu) {
    out.push_back(static_cast<char>(0xC0u | (cp >> 6)));
    out.push_back(static_cast<char>(0x80u | (cp & 0x3Fu)));
  } else if (cp <= 0xFFFFu) {
    out.push_back(static_cast<char>(0xE0u | (cp >> 12)));
    out.push_back(static_cast<char>(0x80u | ((cp >> 6) & 0x3Fu)));
    out.push_back(static_cast<char>(0x80u | (cp & 0x3Fu)));
  } else {
    out.push_back(static_cast<char>(0xF0u | (cp >> 18)));
    out.push_back(static_cast<char>(0x80u | ((cp >> 12) & 0x3Fu)));
    out.push_back(static_cast<char>(0x80u | ((cp >> 6) & 0x3Fu)));
    out.push_back(static_cast<char>(0x80u | (cp & 0x3Fu)));
  }
}

int32_t to_i32(int64_t value, const char* field, const std::string& source,
               size_t offset) {
  if (value < std::numeric_limits<int32_t>::min() ||
      value > std::numeric_limits<int32_t>::max()) {
    throw ParseError(make_error(source, offset,
                                std::string("integer out of range for ") + field));
  }
  return static_cast<int32_t>(value);
}

uint32_t to_u32(int64_t value, const char* field, const std::string& source,
                size_t offset) {
  if (value < 0 || value > static_cast<int64_t>(std::numeric_limits<uint32_t>::max())) {
    throw ParseError(make_error(source, offset,
                                std::string("integer out of range for ") + field));
  }
  return static_cast<uint32_t>(value);
}

}  // namespace

class AtlasManifestParser {
 public:
  AtlasManifestParser(std::string_view text, std::string source, AtlasManifest* out)
      : text_(text), source_(std::move(source)), out_(out) {}

  void run() {
    ws();
    parse_top_level();
    ws();
    if (pos_ != text_.size()) {
      fail("trailing data after JSON document");
    }
    validate();
  }

 private:
  [[noreturn]] void fail(const std::string& message) const {
    throw ParseError(make_error(source_, pos_, message));
  }

  void ws() {
    while (pos_ < text_.size()) {
      const char c = text_[pos_];
      if (c == ' ' || c == '\t' || c == '\n' || c == '\r') {
        ++pos_;
      } else {
        break;
      }
    }
  }

  char peek() {
    ws();
    if (pos_ >= text_.size()) {
      fail("unexpected end of JSON input");
    }
    return text_[pos_];
  }

  bool consume_char(char c) {
    ws();
    if (pos_ < text_.size() && text_[pos_] == c) {
      ++pos_;
      return true;
    }
    return false;
  }

  void expect_char(char c) {
    ws();
    if (pos_ >= text_.size() || text_[pos_] != c) {
      fail(std::string("expected '") + c + "'");
    }
    ++pos_;
  }

  uint32_t parse_hex4() {
    uint32_t value = 0;
    for (int i = 0; i < 4; ++i) {
      if (pos_ >= text_.size()) {
        fail("unexpected end of input in \\u escape");
      }
      const char c = text_[pos_++];
      value <<= 4;
      if (c >= '0' && c <= '9') {
        value |= static_cast<uint32_t>(c - '0');
      } else if (c >= 'a' && c <= 'f') {
        value |= static_cast<uint32_t>(c - 'a' + 10);
      } else if (c >= 'A' && c <= 'F') {
        value |= static_cast<uint32_t>(c - 'A' + 10);
      } else {
        fail("invalid hex digit in \\u escape");
      }
    }
    return value;
  }

  std::string parse_string() {
    ws();
    if (pos_ >= text_.size() || text_[pos_] != '"') {
      fail("expected JSON string");
    }
    ++pos_;
    std::string out;
    while (true) {
      if (pos_ >= text_.size()) {
        fail("unterminated JSON string");
      }
      const unsigned char b = static_cast<unsigned char>(text_[pos_++]);
      if (b == '"') {
        return out;
      }
      if (b == '\\') {
        if (pos_ >= text_.size()) {
          fail("unterminated escape sequence");
        }
        const char esc = text_[pos_++];
        switch (esc) {
          case '"': out.push_back('"'); break;
          case '\\': out.push_back('\\'); break;
          case '/': out.push_back('/'); break;
          case 'b': out.push_back('\b'); break;
          case 'f': out.push_back('\f'); break;
          case 'n': out.push_back('\n'); break;
          case 'r': out.push_back('\r'); break;
          case 't': out.push_back('\t'); break;
          case 'u': {
            uint32_t unit = parse_hex4();
            uint32_t cp = unit;
            if (unit >= 0xD800u && unit <= 0xDBFFu) {
              if (pos_ + 1 >= text_.size() || text_[pos_] != '\\' ||
                  text_[pos_ + 1] != 'u') {
                fail("high surrogate not followed by low surrogate");
              }
              pos_ += 2;
              const uint32_t low = parse_hex4();
              if (low < 0xDC00u || low > 0xDFFFu) {
                fail("invalid low surrogate");
              }
              cp = 0x10000u + ((unit - 0xD800u) << 10) + (low - 0xDC00u);
            } else if (unit >= 0xDC00u && unit <= 0xDFFFu) {
              fail("unpaired low surrogate");
            }
            append_utf8(out, cp);
            break;
          }
          default:
            fail("invalid escape sequence in JSON string");
        }
        continue;
      }
      if (b < 0x20u) {
        fail("unescaped control character in JSON string");
      }
      out.push_back(static_cast<char>(b));
    }
  }

  int64_t parse_integer() {
    ws();
    if (pos_ >= text_.size()) {
      fail("unexpected end of JSON input");
    }
    bool negative = false;
    if (text_[pos_] == '-') {
      negative = true;
      ++pos_;
    }
    if (pos_ >= text_.size() || text_[pos_] < '0' || text_[pos_] > '9') {
      fail("expected integer");
    }
    uint64_t magnitude = 0;
    while (pos_ < text_.size() && text_[pos_] >= '0' && text_[pos_] <= '9') {
      const unsigned digit = static_cast<unsigned>(text_[pos_] - '0');
      if (magnitude > (std::numeric_limits<uint64_t>::max() - digit) / 10u) {
        fail("integer overflow");
      }
      magnitude = magnitude * 10u + digit;
      ++pos_;
    }
    if (pos_ < text_.size() &&
        (text_[pos_] == '.' || text_[pos_] == 'e' || text_[pos_] == 'E')) {
      fail("expected integer");
    }
    if (negative) {
      if (magnitude > static_cast<uint64_t>(std::numeric_limits<int64_t>::max()) + 1u) {
        fail("integer overflow");
      }
      if (magnitude == static_cast<uint64_t>(std::numeric_limits<int64_t>::max()) + 1u) {
        return std::numeric_limits<int64_t>::min();
      }
      return -static_cast<int64_t>(magnitude);
    }
    if (magnitude > static_cast<uint64_t>(std::numeric_limits<int64_t>::max())) {
      fail("integer overflow");
    }
    return static_cast<int64_t>(magnitude);
  }

  int32_t parse_i32(const char* field) {
    const size_t offset = pos_;
    return to_i32(parse_integer(), field, source_, offset);
  }

  uint32_t parse_u32(const char* field) {
    const size_t offset = pos_;
    return to_u32(parse_integer(), field, source_, offset);
  }

  uint64_t parse_u64(const char* field) {
    ws();
    const size_t offset = pos_;
    if (pos_ < text_.size() && text_[pos_] == '-') {
      fail(std::string("negative value for ") + field);
    }
    const uint64_t value = static_cast<uint64_t>(parse_integer());
    (void)offset;
    return value;
  }

  bool parse_bool() {
    if (consume_literal("true")) {
      return true;
    }
    if (consume_literal("false")) {
      return false;
    }
    fail("expected boolean");
  }

  bool consume_literal(std::string_view literal) {
    ws();
    if (text_.substr(pos_, literal.size()) == literal) {
      pos_ += literal.size();
      return true;
    }
    return false;
  }

  void skip_number() {
    ws();
    if (pos_ < text_.size() && text_[pos_] == '-') {
      ++pos_;
    }
    if (pos_ >= text_.size() || text_[pos_] < '0' || text_[pos_] > '9') {
      fail("expected number");
    }
    while (pos_ < text_.size() && text_[pos_] >= '0' && text_[pos_] <= '9') {
      ++pos_;
    }
    if (pos_ < text_.size() && text_[pos_] == '.') {
      ++pos_;
      if (pos_ >= text_.size() || text_[pos_] < '0' || text_[pos_] > '9') {
        fail("malformed fractional number");
      }
      while (pos_ < text_.size() && text_[pos_] >= '0' && text_[pos_] <= '9') {
        ++pos_;
      }
    }
    if (pos_ < text_.size() && (text_[pos_] == 'e' || text_[pos_] == 'E')) {
      ++pos_;
      if (pos_ < text_.size() && (text_[pos_] == '+' || text_[pos_] == '-')) {
        ++pos_;
      }
      if (pos_ >= text_.size() || text_[pos_] < '0' || text_[pos_] > '9') {
        fail("malformed exponent");
      }
      while (pos_ < text_.size() && text_[pos_] >= '0' && text_[pos_] <= '9') {
        ++pos_;
      }
    }
  }

  void skip_value(int depth) {
    if (depth > 128) {
      fail("JSON nesting too deep");
    }
    const char c = peek();
    if (c == '"') {
      (void)parse_string();
      return;
    }
    if (c == '{') {
      ++pos_;
      ws();
      if (consume_char('}')) {
        return;
      }
      std::unordered_set<std::string> keys;
      while (true) {
        ws();
        std::string key = parse_string();
        if (!keys.insert(key).second) {
          fail("duplicate JSON object key \"" + key + "\"");
        }
        expect_char(':');
        skip_value(depth + 1);
        if (consume_char(',')) {
          continue;
        }
        expect_char('}');
        return;
      }
    }
    if (c == '[') {
      ++pos_;
      ws();
      if (consume_char(']')) {
        return;
      }
      while (true) {
        skip_value(depth + 1);
        if (consume_char(',')) {
          continue;
        }
        expect_char(']');
        return;
      }
    }
    if (c == 't') {
      if (!consume_literal("true")) fail("invalid literal");
      return;
    }
    if (c == 'f') {
      if (!consume_literal("false")) fail("invalid literal");
      return;
    }
    if (c == 'n') {
      if (!consume_literal("null")) fail("invalid literal");
      return;
    }
    if (c == '-' || (c >= '0' && c <= '9')) {
      skip_number();
      return;
    }
    fail("unexpected character in JSON value");
  }

  template <typename Fn>
  void parse_object(Fn&& on_member) {
    expect_char('{');
    ws();
    if (consume_char('}')) {
      return;
    }
    std::unordered_set<std::string> keys;
    while (true) {
      ws();
      const size_t key_offset = pos_;
      std::string key = parse_string();
      if (!keys.insert(key).second) {
        pos_ = key_offset;
        fail("duplicate JSON object key \"" + key + "\"");
      }
      expect_char(':');
      ws();
      on_member(key);
      if (consume_char(',')) {
        continue;
      }
      expect_char('}');
      return;
    }
  }

  template <typename Fn>
  void parse_array(Fn&& on_item) {
    expect_char('[');
    ws();
    if (consume_char(']')) {
      return;
    }
    while (true) {
      ws();
      on_item();
      if (consume_char(',')) {
        continue;
      }
      expect_char(']');
      return;
    }
  }

  std::vector<int32_t> parse_i32_array(const char* field) {
    std::vector<int32_t> out;
    parse_array([&] { out.push_back(parse_i32(field)); });
    return out;
  }

  void parse_string_array(std::vector<std::string>* out) {
    parse_array([&] { out->push_back(parse_string()); });
  }

  void parse_string_map(std::map<std::string, std::string>* out) {
    parse_object([&](const std::string& key) {
      (*out)[key] = parse_string();
    });
  }

  void parse_replacement_map(std::map<std::string, int32_t>* out) {
    parse_object([&](const std::string& key) {
      ws();
      if (consume_literal("null")) {
        (*out)[key] = -1;
      } else {
        (*out)[key] = parse_i32("replacement_codepoint");
      }
    });
  }

  void parse_line(AtlasLineMetrics* line) {
    std::vector<int32_t> values;
    parse_array([&] { values.push_back(parse_i32("line metric")); });
    if (values.size() != 4) {
      fail("line tuple must have 4 values");
    }
    line->ascent_q6 = values[0];
    line->descent_q6 = values[1];
    line->line_gap_q6 = values[2];
    line->line_height_q6 = values[3];
  }

  void parse_missing(AtlasMissingBox* box) {
    std::vector<int32_t> values;
    parse_array([&] { values.push_back(parse_i32("missing box value")); });
    if (values.size() != 9) {
      fail("missing tuple must have 9 values");
    }
    box->page = values[0];
    box->x = values[1];
    box->y = values[2];
    box->w = values[3];
    box->h = values[4];
    box->advance_q6 = values[5];
    box->lsb_q6 = values[6];
    box->bearing_x = values[7];
    box->bearing_y = values[8];
  }

  void parse_glyphs(std::vector<AtlasGlyph>* glyphs) {
    parse_array([&] {
      std::array<int64_t, 11> v{};
      size_t count = 0;
      parse_array([&] {
        if (count >= v.size()) {
          fail("glyph tuple has more than 11 values");
        }
        v[count++] = parse_integer();
      });
      if (count != v.size()) {
        fail("glyph tuple must have 11 values");
      }
      const size_t offset = pos_;
      AtlasGlyph g;
      g.codepoint = to_u32(v[0], "glyph codepoint", source_, offset);
      if (g.codepoint > 0x10FFFFu) {
        fail("glyph codepoint out of Unicode range");
      }
      g.glyph_index = to_u32(v[1], "glyph index", source_, offset);
      g.page = to_i32(v[2], "glyph page", source_, offset);
      if (g.page < -1) {
        fail("glyph page must be >= -1");
      }
      g.x = to_i32(v[3], "glyph x", source_, offset);
      g.y = to_i32(v[4], "glyph y", source_, offset);
      g.w = to_i32(v[5], "glyph w", source_, offset);
      g.h = to_i32(v[6], "glyph h", source_, offset);
      if (g.x < 0 || g.y < 0 || g.w < 0 || g.h < 0) {
        fail("glyph rect must be non-negative");
      }
      g.advance_q6 = to_i32(v[7], "glyph advance", source_, offset);
      g.lsb_q6 = to_i32(v[8], "glyph lsb", source_, offset);
      g.bearing_x = to_i32(v[9], "glyph bearing_x", source_, offset);
      g.bearing_y = to_i32(v[10], "glyph bearing_y", source_, offset);
      glyphs->push_back(g);
    });
  }

  void parse_size_record(const std::string& size_key, AtlasSizeRecord* rec) {
    ws();
    if (size_key.empty()) {
      fail("empty size key");
    }
    int64_t size_q4 = 0;
    for (char c : size_key) {
      if (c < '0' || c > '9') {
        fail("size key must be a positive decimal integer");
      }
      size_q4 = size_q4 * 10 + (c - '0');
      if (size_q4 > std::numeric_limits<int32_t>::max()) {
        fail("size key out of range");
      }
    }
    if (size_q4 <= 0) {
      fail("size key must be positive");
    }
    rec->size_q4 = static_cast<int32_t>(size_q4);
    parse_object([&](const std::string& key) {
      if (key == "glyphs") {
        parse_glyphs(&rec->glyphs);
      } else if (key == "line") {
        parse_line(&rec->line);
      } else if (key == "missing") {
        parse_missing(&rec->missing);
      } else {
        skip_value(0);
      }
    });
    std::sort(rec->glyphs.begin(), rec->glyphs.end(),
              [](const AtlasGlyph& a, const AtlasGlyph& b) {
                return a.codepoint < b.codepoint;
              });
    for (size_t i = 1; i < rec->glyphs.size(); ++i) {
      if (rec->glyphs[i - 1].codepoint == rec->glyphs[i].codepoint) {
        fail("duplicate codepoint in glyph records");
      }
    }
  }

  void parse_sizes(std::vector<AtlasSizeRecord>* out) {
    parse_object([&](const std::string& key) {
      AtlasSizeRecord rec;
      parse_size_record(key, &rec);
      out->push_back(std::move(rec));
    });
    std::sort(out->begin(), out->end(),
              [](const AtlasSizeRecord& a, const AtlasSizeRecord& b) {
                return a.size_q4 < b.size_q4;
              });
    for (size_t i = 1; i < out->size(); ++i) {
      if ((*out)[i - 1].size_q4 == (*out)[i].size_q4) {
        fail("duplicate size record");
      }
    }
  }

  void parse_hhea(AtlasFaceRecord* face) {
    parse_object([&](const std::string& key) {
      if (key == "ascent") {
        face->hhea_ascent = parse_i32("hhea.ascent");
      } else if (key == "descent") {
        face->hhea_descent = parse_i32("hhea.descent");
      } else if (key == "line_gap") {
        face->hhea_line_gap = parse_i32("hhea.line_gap");
      } else {
        skip_value(0);
      }
    });
  }

  void parse_kerning(std::vector<AtlasKerningPair>* out) {
    parse_array([&] {
      std::array<int64_t, 3> v{};
      size_t count = 0;
      parse_array([&] {
        if (count >= v.size()) {
          fail("kerning tuple has more than 3 values");
        }
        v[count++] = parse_integer();
      });
      if (count != 3) {
        fail("kerning tuple must have 3 values");
      }
      const size_t offset = pos_;
      AtlasKerningPair pair;
      pair.left_glyph = to_u32(v[0], "kerning left gid", source_, offset);
      pair.right_glyph = to_u32(v[1], "kerning right gid", source_, offset);
      pair.delta_units = to_i32(v[2], "kerning delta", source_, offset);
      out->push_back(pair);
    });
  }

  void parse_face(const std::string& id) {
    AtlasFaceRecord face;
    face.id = id;
    parse_object([&](const std::string& key) {
      if (key == "hhea") {
        parse_hhea(&face);
      } else if (key == "kerning") {
        parse_kerning(&face.kerning);
      } else if (key == "replacement_codepoint") {
        ws();
        if (consume_literal("null")) {
          face.has_replacement = false;
          face.replacement_codepoint = 0;
        } else {
          face.has_replacement = true;
          face.replacement_codepoint = parse_u32("replacement_codepoint");
        }
      } else if (key == "roles") {
        parse_string_array(&face.roles);
      } else if (key == "sizes") {
        parse_sizes(&face.sizes);
      } else if (key == "stem") {
        face.stem = parse_string();
      } else if (key == "source_sha256") {
        face.source_sha256 = parse_string();
      } else if (key == "units_per_em") {
        face.units_per_em = parse_u32("units_per_em");
      } else {
        skip_value(0);
      }
    });
    if (out_->faces_.count(id) != 0) {
      fail("duplicate face id \"" + id + "\"");
    }
    std::sort(face.kerning.begin(), face.kerning.end(),
              [](const AtlasKerningPair& a, const AtlasKerningPair& b) {
                if (a.left_glyph != b.left_glyph) {
                  return a.left_glyph < b.left_glyph;
                }
                return a.right_glyph < b.right_glyph;
              });
    for (size_t i = 1; i < face.kerning.size(); ++i) {
      if (face.kerning[i - 1].left_glyph == face.kerning[i].left_glyph &&
          face.kerning[i - 1].right_glyph == face.kerning[i].right_glyph) {
        fail("duplicate kerning pair in face \"" + id + "\"");
      }
    }
    out_->faces_.emplace(id, std::move(face));
  }

  void parse_faces() {
    parse_object([&](const std::string& id) { parse_face(id); });
  }

  void parse_tiers() {
    parse_object([&](const std::string& key) {
      if (key == "main_q4") {
        out_->tiers_.main_q4 = parse_i32_array("main_q4");
      } else if (key == "heading_q4") {
        out_->tiers_.heading_q4 = parse_i32_array("heading_q4");
      } else if (key == "single_q4") {
        parse_object([&](const std::string& face_id) {
          out_->tiers_.single_q4[face_id] =
              parse_i32_array("single_q4");
        });
      } else {
        skip_value(0);
      }
    });
  }

  void parse_pages() {
    parse_array([&] {
      AtlasPageRecord page;
      parse_object([&](const std::string& key) {
        if (key == "index") {
          page.index = parse_u32("pages[].index");
        } else if (key == "width") {
          page.width = parse_u32("pages[].width");
        } else if (key == "height") {
          page.height = parse_u32("pages[].height");
        } else if (key == "bytes") {
          page.bytes = parse_u64("pages[].bytes");
        } else if (key == "file") {
          page.file = parse_string();
        } else if (key == "path") {
          page.path = parse_string();
        } else if (key == "sha256") {
          page.sha256 = parse_string();
        } else if (key == "pixel_format") {
          page.pixel_format = parse_string();
        } else if (key == "srgb") {
          page.srgb = parse_bool();
        } else {
          skip_value(0);
        }
      });
      out_->pages_.push_back(std::move(page));
    });
  }

  void parse_top_level() {
    parse_object([&](const std::string& key) {
      if (key == "schema") {
        out_->schema_ = parse_string();
      } else if (key == "pixel_format") {
        out_->pixel_format_ = parse_string();
      } else if (key == "page_width") {
        out_->page_width_ = parse_i32("page_width");
      } else if (key == "page_height") {
        out_->page_height_ = parse_i32("page_height");
      } else if (key == "page_count") {
        out_->page_count_ = parse_i32("page_count");
      } else if (key == "total_page_bytes") {
        out_->total_page_bytes_ = parse_u64("total_page_bytes");
      } else if (key == "pages") {
        parse_pages();
      } else if (key == "tiers") {
        parse_tiers();
      } else if (key == "faces") {
        parse_faces();
      } else if (key == "unbaked_faces") {
        parse_string_map(&out_->unbaked_faces_);
      } else if (key == "replacement_codepoints") {
        parse_replacement_map(&top_replacements_);
      } else {
        skip_value(0);
      }
    });
  }

  void validate() {
    if (out_->schema_ != "dg.font-atlas/1") {
      fail("unsupported atlas schema \"" + out_->schema_ + "\"");
    }
    if (out_->page_count_ != static_cast<int32_t>(out_->pages_.size())) {
      fail("page_count does not match pages array length");
    }
    uint64_t sum_bytes = 0;
    for (const AtlasPageRecord& page : out_->pages_) {
      if (page.width != static_cast<uint32_t>(out_->page_width_) ||
          page.height != static_cast<uint32_t>(out_->page_height_)) {
        fail("page dimensions do not match page_width/page_height");
      }
      sum_bytes += page.bytes;
    }
    if (out_->total_page_bytes_ != 0 && out_->total_page_bytes_ != sum_bytes) {
      fail("total_page_bytes does not match sum of page bytes");
    }
    if (out_->total_page_bytes_ == 0) {
      out_->total_page_bytes_ = sum_bytes;
    }
    for (int32_t* value : {&out_->page_width_, &out_->page_height_}) {
      if (*value <= 0) {
        fail("page dimensions must be positive");
      }
    }
    if (out_->tiers_.main_q4.empty() || out_->tiers_.heading_q4.empty()) {
      fail("tiers.main_q4 / tiers.heading_q4 must not be empty");
    }
    std::sort(out_->tiers_.main_q4.begin(), out_->tiers_.main_q4.end());
    std::sort(out_->tiers_.heading_q4.begin(), out_->tiers_.heading_q4.end());
    for (auto& kv : out_->tiers_.single_q4) {
      std::sort(kv.second.begin(), kv.second.end());
    }
    // Fill face replacement fields from the top-level map when absent/unknown.
    for (auto& kv : out_->faces_) {
      AtlasFaceRecord& face = kv.second;
      if (!face.has_replacement) {
        const auto it = top_replacements_.find(face.id);
        if (it != top_replacements_.end() && it->second >= 0) {
          face.has_replacement = true;
          face.replacement_codepoint = static_cast<uint32_t>(it->second);
        }
      }
    }
  }

  std::string_view text_;
  std::string source_;
  AtlasManifest* out_ = nullptr;
  size_t pos_ = 0;
  std::map<std::string, int32_t> top_replacements_;
};

const AtlasGlyph* AtlasSizeRecord::find_glyph(uint32_t codepoint) const {
  const auto it = std::lower_bound(
      glyphs.begin(), glyphs.end(), codepoint,
      [](const AtlasGlyph& g, uint32_t cp) { return g.codepoint < cp; });
  if (it == glyphs.end() || it->codepoint != codepoint) {
    return nullptr;
  }
  return &*it;
}

const AtlasSizeRecord* AtlasFaceRecord::find_size(int32_t size_q4) const {
  const auto it = std::lower_bound(
      sizes.begin(), sizes.end(), size_q4,
      [](const AtlasSizeRecord& s, int32_t q4) { return s.size_q4 < q4; });
  if (it == sizes.end() || it->size_q4 != size_q4) {
    return nullptr;
  }
  return &*it;
}

int32_t AtlasFaceRecord::kerning_delta_units(uint32_t left_glyph,
                                             uint32_t right_glyph) const {
  const auto it = std::lower_bound(
      kerning.begin(), kerning.end(), std::pair<uint32_t, uint32_t>{left_glyph, right_glyph},
      [](const AtlasKerningPair& pair, const std::pair<uint32_t, uint32_t>& key) {
        if (pair.left_glyph != key.first) {
          return pair.left_glyph < key.first;
        }
        return pair.right_glyph < key.second;
      });
  if (it == kerning.end() || it->left_glyph != left_glyph ||
      it->right_glyph != right_glyph) {
    return 0;
  }
  return it->delta_units;
}

const AtlasFaceRecord* AtlasManifest::find_face(std::string_view id) const {
  const auto it = faces_.find(std::string(id));
  return it == faces_.end() ? nullptr : &it->second;
}

int32_t AtlasManifest::snap_to_tier(const std::vector<int32_t>& tiers,
                                    int32_t requested_q4) {
  if (tiers.empty()) {
    return requested_q4;
  }
  int32_t best = tiers.front();
  int64_t best_distance = -1;
  for (int32_t tier : tiers) {
    const int64_t distance = static_cast<int64_t>(tier) - requested_q4;
    const int64_t abs_distance = distance < 0 ? -distance : distance;
    if (best_distance < 0 || abs_distance < best_distance ||
        (abs_distance == best_distance && tier < best)) {
      best = tier;
      best_distance = abs_distance;
    }
  }
  return best;
}

bool AtlasManifest::load(std::string_view json, const std::string& source,
                         std::string* error) {
  try {
    AtlasManifest parsed;
    AtlasManifestParser parser(json, source, &parsed);
    parser.run();
    parsed.loaded_ = true;
    *this = std::move(parsed);
    return true;
  } catch (const std::exception& e) {
    if (error != nullptr) {
      *error = e.what();
    }
    return false;
  }
}

bool AtlasManifest::load_file(const std::string& path, AtlasManifest* out,
                              std::string* error) {
  if (out == nullptr) {
    if (error != nullptr) {
      *error = "AtlasManifest::load_file: null output";
    }
    return false;
  }
  std::ifstream in(path, std::ios::binary);
  if (!in) {
    if (error != nullptr) {
      *error = "cannot open atlas manifest: " + path;
    }
    return false;
  }
  std::ostringstream buffer;
  buffer << in.rdbuf();
  if (!in.good() && !in.eof()) {
    if (error != nullptr) {
      *error = "failed to read atlas manifest: " + path;
    }
    return false;
  }
  const std::string text = buffer.str();
  return out->load(text, path, error);
}

}  // namespace dg::ui::real
