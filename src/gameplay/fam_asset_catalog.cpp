// r19 Fam integration asset catalog implementation.
#include "gameplay/fam_asset_catalog.h"

#include <algorithm>
#include <cctype>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <fstream>
#include <set>
#include <sstream>
#include <stdexcept>
#include <utility>

#include "text/json_lite.h"

namespace dg::gameplay::fam::integration {
namespace {

using dg::text::JsonValue;

class CatalogError : public std::runtime_error {
 public:
  using std::runtime_error::runtime_error;
};

[[noreturn]] void fail_at(const std::string& ctx, const std::string& message) {
  throw CatalogError(ctx + ": " + message);
}

std::string ascii_lower(std::string_view text) {
  std::string out;
  out.reserve(text.size());
  for (char c : text) {
    out.push_back(static_cast<char>(
        std::tolower(static_cast<unsigned char>(c))));
  }
  return out;
}

bool starts_with(std::string_view text, std::string_view prefix) {
  return text.size() >= prefix.size() &&
         text.compare(0, prefix.size(), prefix) == 0;
}

bool ends_with(std::string_view text, std::string_view suffix) {
  return text.size() >= suffix.size() &&
         text.compare(text.size() - suffix.size(), suffix.size(), suffix) == 0;
}

std::string read_text_file(const std::string& path, const std::string& what) {
  std::ifstream in(path, std::ios::binary);
  if (!in) {
    throw CatalogError(what + ": cannot open file '" + path + "'");
  }
  std::ostringstream buffer;
  buffer << in.rdbuf();
  if (in.bad()) {
    throw CatalogError(what + ": failed reading file '" + path + "'");
  }
  return buffer.str();
}

const JsonValue& need_object(const JsonValue& value, const std::string& ctx) {
  if (!value.is_object()) {
    fail_at(ctx, "expected object");
  }
  return value;
}

const JsonValue& need_array(const JsonValue& value, const std::string& ctx) {
  if (!value.is_array()) {
    fail_at(ctx, "expected array");
  }
  return value;
}

const JsonValue& need_field(const JsonValue& object, const char* key,
                            const std::string& ctx) {
  const JsonValue* value = object.find(key);
  if (value == nullptr) {
    fail_at(ctx, std::string("missing field '") + key + "'");
  }
  return *value;
}

std::string need_string(const JsonValue& object, const char* key,
                        const std::string& ctx) {
  const JsonValue& value = need_field(object, key, ctx);
  if (!value.is_string()) {
    fail_at(ctx, std::string("field '") + key + "' must be a string");
  }
  return value.string_value;
}

std::string opt_string(const JsonValue& object, const char* key,
                       const std::string& fallback, const std::string& ctx) {
  const JsonValue* value = object.find(key);
  if (value == nullptr) {
    return fallback;
  }
  if (!value->is_string()) {
    fail_at(ctx, std::string("field '") + key + "' must be a string");
  }
  return value->string_value;
}

bool need_bool(const JsonValue& object, const char* key,
               const std::string& ctx) {
  const JsonValue& value = need_field(object, key, ctx);
  if (!value.is_bool()) {
    fail_at(ctx, std::string("field '") + key + "' must be a boolean");
  }
  return value.bool_value;
}

bool opt_bool(const JsonValue& object, const char* key, bool fallback,
              const std::string& ctx) {
  const JsonValue* value = object.find(key);
  if (value == nullptr) {
    return fallback;
  }
  if (!value->is_bool()) {
    fail_at(ctx, std::string("field '") + key + "' must be a boolean");
  }
  return value->bool_value;
}

double opt_number(const JsonValue& object, const char* key, double fallback,
                  const std::string& ctx) {
  const JsonValue* value = object.find(key);
  if (value == nullptr || value->is_null()) {
    return fallback;
  }
  if (!value->is_number() || !std::isfinite(value->number_value)) {
    fail_at(ctx, std::string("field '") + key + "' must be a number");
  }
  return value->number_value;
}

std::uint32_t to_u32(const JsonValue& value, const std::string& ctx,
                     const char* what) {
  if (!value.is_number() || !std::isfinite(value.number_value)) {
    fail_at(ctx, std::string(what) + " must be an unsigned integer");
  }
  const double number = value.number_value;
  if (number < 0.0 || number > 4294967295.0 || std::floor(number) != number) {
    fail_at(ctx, std::string(what) + " must be an unsigned 32-bit integer");
  }
  return static_cast<std::uint32_t>(number);
}

std::uint64_t to_u64(const JsonValue& value, const std::string& ctx,
                     const char* what) {
  if (!value.is_number() || !std::isfinite(value.number_value)) {
    fail_at(ctx, std::string(what) + " must be an unsigned integer");
  }
  const double number = value.number_value;
  if (number < 0.0 || number > 9007199254740992.0 ||
      std::floor(number) != number) {
    fail_at(ctx, std::string(what) + " must be an unsigned 64-bit integer");
  }
  return static_cast<std::uint64_t>(number);
}

std::uint32_t need_u32(const JsonValue& object, const char* key,
                       const std::string& ctx) {
  return to_u32(need_field(object, key, ctx), ctx, key);
}

std::uint32_t opt_u32(const JsonValue& object, const char* key,
                      std::uint32_t fallback, const std::string& ctx) {
  const JsonValue* value = object.find(key);
  if (value == nullptr || value->is_null()) {
    return fallback;
  }
  return to_u32(*value, ctx, key);
}

std::uint64_t need_u64(const JsonValue& object, const char* key,
                       const std::string& ctx) {
  return to_u64(need_field(object, key, ctx), ctx, key);
}

std::uint64_t opt_u64(const JsonValue& object, const char* key,
                      std::uint64_t fallback, const std::string& ctx) {
  const JsonValue* value = object.find(key);
  if (value == nullptr || value->is_null()) {
    return fallback;
  }
  return to_u64(*value, ctx, key);
}

FamRational parse_rational(const JsonValue& value, const std::string& ctx) {
  need_object(value, ctx);
  FamRational out;
  out.num = need_u32(value, "num", ctx);
  out.den = need_u32(value, "den", ctx);
  if (out.den == 0) {
    fail_at(ctx, "denominator must be non-zero");
  }
  return out;
}

FamRect parse_rect(const JsonValue& value, const std::string& ctx) {
  need_object(value, ctx);
  FamRect out;
  out.x = need_u32(value, "x", ctx);
  out.y = need_u32(value, "y", ctx);
  out.width = need_u32(value, "width", ctx);
  out.height = need_u32(value, "height", ctx);
  return out;
}

// ---------------------------------------------------------------------------
// x09 flipbook manifest
// ---------------------------------------------------------------------------

FamFlipbookDescriptor parse_descriptor(const JsonValue& root, std::size_t index) {
  const std::string ctx =
      "flipbook_manifest.flipbooks[" + std::to_string(index) + "]";
  need_object(root, ctx);
  FamFlipbookDescriptor d;
  d.schema = opt_string(root, "schema", "", ctx);
  d.id = need_string(root, "id", ctx);
  d.asset_path = need_string(root, "asset_path", ctx);
  d.asset_name = need_string(root, "asset_name", ctx);
  d.group = need_string(root, "group", ctx);
  d.category = need_string(root, "category", ctx);
  if (d.id.empty() || d.asset_name.empty()) {
    fail_at(ctx, "id and asset_name must be non-empty");
  }

  const JsonValue& canvas = need_field(root, "canvas", ctx);
  need_object(canvas, ctx + ".canvas");
  d.canvas_width = need_u32(canvas, "width", ctx + ".canvas");
  d.canvas_height = need_u32(canvas, "height", ctx + ".canvas");
  if (d.canvas_width == 0 || d.canvas_height == 0) {
    fail_at(ctx + ".canvas", "width and height must be positive");
  }

  d.content_rect = parse_rect(need_field(root, "content_rect", ctx),
                              ctx + ".content_rect");
  if (d.content_rect.width == 0 || d.content_rect.height == 0) {
    fail_at(ctx + ".content_rect", "width and height must be positive");
  }
  if (static_cast<std::uint64_t>(d.content_rect.x) + d.content_rect.width >
          d.canvas_width ||
      static_cast<std::uint64_t>(d.content_rect.y) + d.content_rect.height >
          d.canvas_height) {
    fail_at(ctx + ".content_rect", "content_rect exceeds canvas");
  }

  d.pixel_format = need_string(root, "pixel_format", ctx);
  if (d.pixel_format != "rgba8") {
    fail_at(ctx, "unsupported pixel_format '" + d.pixel_format + "'");
  }
  d.srgb = need_bool(root, "srgb", ctx);

  d.fps = parse_rational(need_field(root, "fps", ctx), ctx + ".fps");
  if (d.fps.num == 0) {
    fail_at(ctx + ".fps", "numerator must be positive");
  }
  d.frame_count = need_u32(root, "frame_count", ctx);
  if (d.frame_count == 0) {
    fail_at(ctx, "frame_count must be positive");
  }
  d.duration_ms = need_u32(root, "duration_ms", ctx);
  d.duration_seconds = parse_rational(need_field(root, "duration_seconds", ctx),
                                      ctx + ".duration_seconds");
  if (d.duration_seconds.num == 0) {
    fail_at(ctx + ".duration_seconds", "numerator must be positive");
  }
  d.loop = need_bool(root, "loop", ctx);
  d.loop_source = opt_string(root, "loop_source", "", ctx);

  const JsonValue* material = root.find("default_material");
  if (material != nullptr && !material->is_null()) {
    if (!material->is_string() || material->string_value.empty()) {
      fail_at(ctx + ".default_material", "must be null or a non-empty string");
    }
    d.has_default_material = true;
    d.default_material = material->string_value;
  }

  const JsonValue& hints = need_field(root, "render_hints", ctx);
  need_object(hints, ctx + ".render_hints");
  d.render_hints.overlay = opt_bool(hints, "overlay", false, ctx + ".render_hints");
  d.render_hints.depth_test =
      opt_bool(hints, "depth_test", false, ctx + ".render_hints");
  d.render_hints.alpha_test =
      opt_bool(hints, "alpha_test", false, ctx + ".render_hints");

  if (const JsonValue* bindings = root.find("fam_bindings");
      bindings != nullptr && !bindings->is_null()) {
    need_array(*bindings, ctx + ".fam_bindings");
    for (std::size_t b = 0; b < bindings->array_items.size(); ++b) {
      const std::string bctx =
          ctx + ".fam_bindings[" + std::to_string(b) + "]";
      const JsonValue& item = need_object(bindings->array_items[b], bctx);
      FamFlipbookBinding binding;
      binding.asset_name = need_string(item, "asset_name", bctx);
      binding.side = need_string(item, "side", bctx);
      binding.looping = opt_bool(item, "looping", false, bctx);
      binding.keep_loaded = opt_bool(item, "keep_loaded", false, bctx);
      if (binding.asset_name.empty() ||
          (binding.side != "front" && binding.side != "back")) {
        fail_at(bctx, "invalid asset_name or side");
      }
      d.fam_bindings.push_back(std::move(binding));
    }
  }

  const JsonValue& atlas = need_field(root, "atlas", ctx);
  need_object(atlas, ctx + ".atlas");
  const std::string atlas_pixel_format =
      opt_string(atlas, "pixel_format", "", ctx + ".atlas");
  if (!atlas_pixel_format.empty() && atlas_pixel_format != "rgba8") {
    fail_at(ctx + ".atlas", "unsupported pixel_format '" +
                                atlas_pixel_format + "'");
  }
  const std::uint32_t cell_width = need_u32(atlas, "cell_width", ctx + ".atlas");
  const std::uint32_t cell_height =
      need_u32(atlas, "cell_height", ctx + ".atlas");
  const std::uint32_t page_count = need_u32(atlas, "page_count", ctx + ".atlas");
  if (cell_width == 0 || cell_height == 0 || page_count == 0) {
    fail_at(ctx + ".atlas", "cell size and page_count must be positive");
  }
  if (cell_width != d.content_rect.width ||
      cell_height != d.content_rect.height) {
    fail_at(ctx + ".atlas", "cell size does not match content_rect");
  }

  const JsonValue& pages = need_field(atlas, "pages", ctx + ".atlas");
  need_array(pages, ctx + ".atlas.pages");
  if (pages.array_items.size() != page_count) {
    fail_at(ctx + ".atlas.pages", "pages count does not match page_count");
  }
  std::uint64_t total_slots = 0;
  std::set<std::string> page_paths;
  for (std::size_t p = 0; p < pages.array_items.size(); ++p) {
    const std::string pctx =
        ctx + ".atlas.pages[" + std::to_string(p) + "]";
    const JsonValue& item = need_object(pages.array_items[p], pctx);
    FamAtlasPage page;
    page.page = need_u32(item, "page", pctx);
    if (page.page != p) {
      fail_at(pctx, "page index must equal array position");
    }
    page.path = need_string(item, "path", pctx);
    page.width = need_u32(item, "width", pctx);
    page.height = need_u32(item, "height", pctx);
    page.columns = opt_u32(item, "columns", 0, pctx);
    page.rows = opt_u32(item, "rows", 0, pctx);
    page.slots = need_u32(item, "slots", pctx);
    page.bytes = need_u64(item, "bytes", pctx);
    page.sha256 = opt_string(item, "sha256", "", pctx);
    page.codec = opt_string(item, "codec", "", pctx);
    if (page.path.empty() || page.width == 0 || page.height == 0 ||
        page.slots == 0) {
      fail_at(pctx, "path, dimensions and slots must be non-empty");
    }
    if (!page_paths.insert(page.path).second) {
      fail_at(pctx, "duplicate atlas page path '" + page.path + "'");
    }
    total_slots += page.slots;
    d.pages.push_back(std::move(page));
  }

  // x09 serializes `frames` and `keyframes` at the descriptor root (siblings
  // of `atlas`), not inside `atlas`.
  const JsonValue& frames = need_field(root, "frames", ctx);
  need_array(frames, ctx + ".frames");
  if (frames.array_items.empty()) {
    fail_at(ctx + ".frames", "frames must be non-empty");
  }
  if (total_slots != frames.array_items.size()) {
    fail_at(ctx + ".frames",
            "frames count does not equal total page slots");
  }
  d.frames.assign(frames.array_items.size(), FamAtlasFrame{});
  std::vector<bool> slot_seen(frames.array_items.size(), false);
  for (std::size_t f = 0; f < frames.array_items.size(); ++f) {
    const std::string fctx =
        ctx + ".frames[" + std::to_string(f) + "]";
    const JsonValue& item = need_object(frames.array_items[f], fctx);
    const std::uint32_t slot = need_u32(item, "slot", fctx);
    if (slot >= d.frames.size()) {
      fail_at(fctx, "slot out of range");
    }
    if (slot_seen[slot]) {
      fail_at(fctx, "duplicate slot " + std::to_string(slot));
    }
    slot_seen[slot] = true;
    FamAtlasFrame frame;
    frame.slot = slot;
    frame.sprite = need_string(item, "sprite", fctx);
    if (frame.sprite.empty()) {
      fail_at(fctx, "sprite must be non-empty");
    }
    frame.page = need_u32(item, "page", fctx);
    if (frame.page >= d.pages.size()) {
      fail_at(fctx, "page out of range");
    }
    frame.rect = parse_rect(need_field(item, "rect", fctx), fctx + ".rect");
    if (frame.rect.width != cell_width || frame.rect.height != cell_height) {
      fail_at(fctx + ".rect", "cell rect size does not match atlas cell size");
    }
    const FamAtlasPage& page = d.pages[frame.page];
    if (static_cast<std::uint64_t>(frame.rect.x) + frame.rect.width >
            page.width ||
        static_cast<std::uint64_t>(frame.rect.y) + frame.rect.height >
            page.height) {
      fail_at(fctx + ".rect", "cell rect exceeds atlas page bounds");
    }
    frame.pixel_sha256 = opt_string(item, "pixel_sha256", "", fctx);
    frame.canvas_sha256 = opt_string(item, "canvas_sha256", "", fctx);
    d.frames[slot] = std::move(frame);
  }

  const JsonValue& keyframes = need_field(root, "keyframes", ctx);
  need_array(keyframes, ctx + ".keyframes");
  if (keyframes.array_items.size() != d.frame_count) {
    fail_at(ctx + ".keyframes", "keyframes count does not equal frame_count");
  }
  d.keyframes.reserve(keyframes.array_items.size());
  for (std::size_t k = 0; k < keyframes.array_items.size(); ++k) {
    const std::string kctx =
        ctx + ".keyframes[" + std::to_string(k) + "]";
    const JsonValue& item = need_object(keyframes.array_items[k], kctx);
    FamKeyframe kf;
    kf.slot = need_u32(item, "slot", kctx);
    if (kf.slot >= d.frames.size()) {
      fail_at(kctx, "slot out of range");
    }
    kf.pixel_sha256 = opt_string(item, "pixel_sha256", "", kctx);
    d.keyframes.push_back(std::move(kf));
  }
  return d;
}

std::vector<FamFlipbookDescriptor> parse_flipbook_manifest(
    const std::string& json_text, const std::string& source_name) {
  const JsonValue root = dg::text::parse_json(json_text, source_name);
  const std::string ctx = "flipbook_manifest";
  need_object(root, ctx);
  const std::string schema = need_string(root, "schema", ctx);
  if (schema != "dgps4.flipbook_manifest.v1") {
    fail_at(ctx, "unsupported schema '" + schema + "'");
  }
  const JsonValue& flipbooks = need_field(root, "flipbooks", ctx);
  need_array(flipbooks, ctx + ".flipbooks");
  std::vector<FamFlipbookDescriptor> out;
  out.reserve(flipbooks.array_items.size());
  for (std::size_t i = 0; i < flipbooks.array_items.size(); ++i) {
    out.push_back(parse_descriptor(flipbooks.array_items[i], i));
  }
  return out;
}

// ---------------------------------------------------------------------------
// x08 model fragment manifest
// ---------------------------------------------------------------------------

struct ModelFragment {
  std::string schema;
  std::string notes;
  std::vector<FamModelEntry> entries;
};

ModelFragment parse_model_fragment(const std::string& json_text,
                                   const std::string& source_name) {
  const JsonValue root = dg::text::parse_json(json_text, source_name);
  const std::string ctx = "model_fragment";
  need_object(root, ctx);
  ModelFragment out;
  out.schema = need_string(root, "schema", ctx);
  if (out.schema != "dg.asset-fragment/1") {
    fail_at(ctx, "unsupported schema '" + out.schema + "'");
  }
  out.notes = opt_string(root, "notes", "", ctx);
  const JsonValue& entries = need_field(root, "entries", ctx);
  need_array(entries, ctx + ".entries");
  out.entries.reserve(entries.array_items.size());
  for (std::size_t i = 0; i < entries.array_items.size(); ++i) {
    const std::string ectx = ctx + ".entries[" + std::to_string(i) + "]";
    const JsonValue& item = need_object(entries.array_items[i], ectx);
    FamModelEntry e;
    e.path = need_string(item, "path", ectx);
    if (e.path.empty()) {
      fail_at(ectx, "path must be non-empty");
    }
    e.source = opt_string(item, "source", "", ectx);
    e.type = opt_string(item, "type", "", ectx);
    e.format = opt_string(item, "format", "", ectx);
    e.sha256 = opt_string(item, "sha256", "", ectx);
    e.raw_size = opt_u64(item, "raw_size", 0, ectx);
    if (const JsonValue* meta = item.find("meta");
        meta != nullptr && meta->is_object()) {
      e.dataset = opt_string(*meta, "dataset", "", ectx + ".meta");
      e.schema = opt_string(*meta, "schema", "", ectx + ".meta");
      e.encoding = opt_string(*meta, "encoding", "", ectx + ".meta");
    }
    out.entries.push_back(std::move(e));
  }
  return out;
}

// ---------------------------------------------------------------------------
// x05 audio metadata (optional)
// ---------------------------------------------------------------------------

std::vector<FamAudioCue> parse_audio_metadata(const std::string& json_text,
                                              const std::string& source_name) {
  const JsonValue root = dg::text::parse_json(json_text, source_name);
  const std::string ctx = "audio_metadata";
  need_object(root, ctx);
  const std::string schema = need_string(root, "schema", ctx);
  if (schema != "dgps4.gameplay.audio_metadata/1") {
    fail_at(ctx, "unsupported schema '" + schema + "'");
  }
  const JsonValue& data = need_field(root, "data", ctx);
  need_object(data, ctx + ".data");
  const JsonValue& cues = need_field(data, "cues", ctx + ".data");
  need_array(cues, ctx + ".data.cues");
  std::vector<FamAudioCue> out;
  out.reserve(cues.array_items.size());
  for (std::size_t i = 0; i < cues.array_items.size(); ++i) {
    const std::string cctx = ctx + ".data.cues[" + std::to_string(i) + "]";
    const JsonValue& item = need_object(cues.array_items[i], cctx);
    FamAudioCue cue;
    cue.name = need_string(item, "name", cctx);
    if (cue.name.empty()) {
      fail_at(cctx, "name must be non-empty");
    }
    cue.id = opt_string(item, "id", cue.name, cctx);
    cue.asset = opt_string(item, "asset", "", cctx);
    cue.audio_category = opt_string(item, "audioCategory", "", cctx);
    cue.class_name = opt_string(item, "className", "", cctx);
    if (const JsonValue* props = item.find("properties");
        props != nullptr && props->is_object()) {
      cue.duration_seconds =
          opt_number(*props, "durationSeconds", 0.0, cctx + ".properties");
      const double channels =
          opt_number(*props, "channels", 0.0, cctx + ".properties");
      const double sample_rate =
          opt_number(*props, "sampleRate", 0.0, cctx + ".properties");
      if (channels < 0.0 || channels > 4294967295.0 ||
          sample_rate < 0.0 || sample_rate > 4294967295.0) {
        fail_at(cctx + ".properties", "channel/sample-rate out of range");
      }
      cue.channels = static_cast<std::uint32_t>(channels);
      cue.sample_rate = static_cast<std::uint32_t>(sample_rate);
      cue.looping = opt_bool(*props, "looping", false, cctx + ".properties");
    }
    if (const JsonValue* stream = item.find("stream");
        stream != nullptr && stream->is_object()) {
      cue.has_stream = true;
      cue.stream_format = opt_string(*stream, "format", "", cctx + ".stream");
      cue.stream_data_bytes =
          opt_u64(*stream, "dataBytes", 0, cctx + ".stream");
    }
    out.push_back(std::move(cue));
  }
  return out;
}

}  // namespace

// ---------------------------------------------------------------------------
// Descriptor helpers
// ---------------------------------------------------------------------------

const FamAtlasPage* FamFlipbookDescriptor::find_page(
    std::uint32_t page_index) const noexcept {
  for (const FamAtlasPage& page : pages) {
    if (page.page == page_index) {
      return &page;
    }
  }
  return nullptr;
}

const FamAtlasFrame* FamFlipbookDescriptor::find_frame(
    std::uint32_t slot) const noexcept {
  if (slot >= frames.size()) {
    return nullptr;
  }
  return &frames[slot];
}

const FamAtlasFrame* FamFlipbookDescriptor::frame_for_playback(
    std::uint32_t frame_index, const FamAtlasPage** page_out) const noexcept {
  if (frame_index >= keyframes.size()) {
    return nullptr;
  }
  const std::uint32_t slot = keyframes[frame_index].slot;
  if (slot >= frames.size()) {
    return nullptr;
  }
  const FamAtlasFrame& frame = frames[slot];
  const FamAtlasPage* page = find_page(frame.page);
  if (page == nullptr) {
    return nullptr;
  }
  if (page_out != nullptr) {
    *page_out = page;
  }
  return &frame;
}

// ---------------------------------------------------------------------------
// Catalog
// ---------------------------------------------------------------------------

bool FamAssetCatalog::load(const FamCatalogPaths& paths, FamAssetCatalog* out,
                           std::string* error) {
  const auto fail = [error](const std::string& message) {
    if (error != nullptr) {
      *error = message;
    }
    return false;
  };
  if (out == nullptr) {
    return fail("FamAssetCatalog output pointer is null");
  }
  if (paths.fam_manifest.empty() || paths.flipbook_manifest.empty() ||
      paths.prepared_movies_manifest.empty() || paths.model_fragment.empty()) {
    return fail(
        "FamCatalogPaths requires fam_manifest, flipbook_manifest, "
        "prepared_movies_manifest and model_fragment");
  }
  try {
    FamAssetCatalog catalog;
    catalog.paths_ = paths;

    // --- g04 runtime manifest --------------------------------------------
    catalog.fam_ = load_fam_manifest_file(paths.fam_manifest);
    if (!catalog.fam_.validation_issues.empty()) {
      return fail("fam_manifest: g04 manifest reports " +
                  std::to_string(catalog.fam_.validation_issues.size()) +
                  " validation issue(s); first: " +
                  catalog.fam_.validation_issues.front());
    }

    // --- x09 flipbook manifest -------------------------------------------
    catalog.flipbooks_ = parse_flipbook_manifest(
        read_text_file(paths.flipbook_manifest, "flipbook_manifest"),
        paths.flipbook_manifest);
    for (std::size_t i = 0; i < catalog.flipbooks_.size(); ++i) {
      const FamFlipbookDescriptor& d = catalog.flipbooks_[i];
      if (!catalog.flipbook_by_name_.emplace(d.asset_name, i).second) {
        return fail("flipbook_manifest: duplicate asset_name '" +
                    d.asset_name + "'");
      }
    }

    // --- x10 prepared movies ---------------------------------------------
    {
      dg::runtime::PreparedManifest prepared;
      dg::runtime::ManifestValidationReport report;
      std::string manifest_error;
      if (!dg::runtime::loadPreparedMovieManifest(
              paths.prepared_movies_manifest, &prepared, &report, {},
              &manifest_error)) {
        return fail("prepared_movies_manifest: " +
                    (manifest_error.empty() ? "validation failed"
                                            : manifest_error));
      }
      std::string build_error;
      if (!dg::runtime::MovieCatalog::build(std::move(prepared),
                                            &catalog.movies_, &build_error)) {
        return fail("prepared_movies_manifest: catalog build failed: " +
                    build_error);
      }
    }

    // --- x08 model fragment ----------------------------------------------
    const ModelFragment models = parse_model_fragment(
        read_text_file(paths.model_fragment, "model_fragment"),
        paths.model_fragment);
    catalog.model_notes_ = models.notes;
    catalog.models_ = models.entries;
    for (std::size_t i = 0; i < catalog.models_.size(); ++i) {
      const FamModelEntry& entry = catalog.models_[i];
      if (!catalog.model_by_path_.emplace(entry.path, i).second) {
        return fail("model_fragment: duplicate entry path '" + entry.path +
                    "'");
      }
    }

    // --- x05 audio metadata (optional) -----------------------------------
    if (!paths.audio_metadata.empty()) {
      catalog.audio_cues_ = parse_audio_metadata(
          read_text_file(paths.audio_metadata, "audio_metadata"),
          paths.audio_metadata);
      for (std::size_t i = 0; i < catalog.audio_cues_.size(); ++i) {
        catalog.audio_by_name_[catalog.audio_cues_[i].name].push_back(i);
      }
    }

    // --- summary: g04 animations -----------------------------------------
    FamCatalogSummary& summary = catalog.summary_;
    summary.animations = catalog.fam_.animations.size();
    for (const FamAnimation& anim : catalog.fam_.animations) {
      if (anim.backend == Backend::Media) {
        ++summary.media_animations;
      } else {
        ++summary.flipbook_animations;
      }
    }
    summary.g04_flipbooks = catalog.fam_.flipbooks.size();
    summary.flipbook_descriptors = catalog.flipbooks_.size();
    summary.media_sources = catalog.fam_.media_sources.size();
    summary.prepared_movies = catalog.movies_.size();
    summary.trick_cutins = catalog.fam_.trick.cutins.size();
    summary.trick_skill_items = catalog.fam_.trick.skill_items.size();

    // --- join: g04 flipbooks <-> x09 descriptors --------------------------
    for (const FamFlipbook& fb : catalog.fam_.flipbooks) {
      const auto it = catalog.flipbook_by_name_.find(fb.name);
      if (it == catalog.flipbook_by_name_.end()) {
        return fail("flipbook join: g04 flipbook '" + fb.name +
                    "' has no x09 descriptor");
      }
      const FamFlipbookDescriptor& d = catalog.flipbooks_[it->second];
      const std::string jctx = "flipbook join '" + fb.name + "'";
      if (d.frame_count != fb.num_frames) {
        return fail(jctx + ": frame_count mismatch (g04 " +
                    std::to_string(fb.num_frames) + ", x09 " +
                    std::to_string(d.frame_count) + ")");
      }
      if (std::fabs(d.fps_value() - fb.fps) > 1e-6) {
        return fail(jctx + ": fps mismatch");
      }
      if (static_cast<std::size_t>(fb.unique_sprite_count) !=
          d.frames.size()) {
        return fail(jctx + ": unique sprite count mismatch (" +
                    std::to_string(fb.unique_sprite_count) + " vs " +
                    std::to_string(d.frames.size()) + ")");
      }
      if (std::fabs(d.duration_value() - fb.duration_seconds) > 1e-6) {
        return fail(jctx + ": duration mismatch");
      }
      for (std::uint32_t frame = 0; frame < fb.num_frames; ++frame) {
        const FamFlipbookRun* run = fb.run_for_frame(frame);
        const FamAtlasFrame* cell = d.frame_for_playback(frame);
        if (run == nullptr || cell == nullptr) {
          return fail(jctx + ": missing run/cell for frame " +
                      std::to_string(frame));
        }
        if (cell->sprite != run->sprite) {
          return fail(jctx + ": sprite mismatch at frame " +
                      std::to_string(frame) + " ('" + run->sprite + "' vs '" +
                      cell->sprite + "')");
        }
      }
      ++summary.flipbook_joins_matched;
    }

    // --- join: flipbook pages/material references -------------------------
    for (const FamModelEntry& entry : catalog.models_) {
      if (entry.type == "data") {
        ++summary.model_data_entries;
      } else if (entry.type == "raw") {
        ++summary.model_raw_entries;
      }
      if (entry.dataset != "model_material") {
        continue;
      }
      const std::string prefix = "data/models/materials/";
      if (!starts_with(entry.path, prefix)) {
        continue;
      }
      const std::string short_name =
          ascii_lower(std::string_view(entry.path).substr(prefix.size()));
      if (short_name.empty()) {
        continue;
      }
      if (!catalog.material_paths_.emplace(short_name, entry.path).second) {
        return fail("model_fragment: duplicate material '" + short_name + "'");
      }
      if (short_name.find("fam") != std::string::npos) {
        ++summary.fam_model_materials;
      }
    }
    summary.model_entries = catalog.models_.size();
    summary.model_materials = catalog.material_paths_.size();

    for (FamFlipbookDescriptor& d : catalog.flipbooks_) {
      summary.total_flipbook_pages += d.pages.size();
      if (d.pages.size() > 1) {
        ++summary.multi_page_flipbooks;
      }
      if (!d.has_default_material) {
        ++summary.flipbook_materials_unset;
        continue;
      }
      const std::string key = ascii_lower(d.default_material);
      const auto it = catalog.material_paths_.find(key);
      if (it == catalog.material_paths_.end()) {
        return fail("material join: flipbook '" + d.asset_name +
                    "' default_material '" + d.default_material +
                    "' has no x08 material entry");
      }
      d.default_material_entry_path = it->second;
      ++summary.resolved_flipbook_materials;
    }

    // --- join: x09 fam_bindings <-> g04 flipbook animations ---------------
    std::set<std::string> seen_bindings;
    for (const FamFlipbookDescriptor& d : catalog.flipbooks_) {
      for (const FamFlipbookBinding& binding : d.fam_bindings) {
        const FamAnimation* anim =
            catalog.fam_.find_animation(binding.asset_name);
        if (anim == nullptr) {
          return fail("binding join: '" + d.asset_name +
                      "' references unknown animation '" +
                      binding.asset_name + "'");
        }
        if (anim->backend != Backend::Flipbook || !anim->has_flipbook) {
          return fail("binding join: animation '" + binding.asset_name +
                      "' is not flipbook backed");
        }
        const std::string expected =
            binding.side == "front" ? anim->flipbook.front
                                    : anim->flipbook.back;
        if (expected != d.asset_name) {
          return fail("binding join: animation '" + binding.asset_name +
                      "' side " + binding.side + " expects '" + expected +
                      "' but binding names '" + d.asset_name + "'");
        }
        if (!seen_bindings.insert(binding.asset_name + "/" + binding.side)
                 .second) {
          return fail("binding join: duplicate binding for '" +
                      binding.asset_name + "' side " + binding.side);
        }
        ++summary.flipbook_bindings_matched;
      }
    }
    for (const FamAnimation& anim : catalog.fam_.animations) {
      if (anim.backend != Backend::Flipbook || !anim.has_flipbook) {
        continue;
      }
      if (seen_bindings.find(anim.name + "/front") == seen_bindings.end()) {
        return fail("binding join: flipbook animation '" + anim.name +
                    "' front side has no x09 fam_binding");
      }
      if (!anim.flipbook.back.empty() &&
          seen_bindings.find(anim.name + "/back") == seen_bindings.end()) {
        return fail("binding join: flipbook animation '" + anim.name +
                    "' back side has no x09 fam_binding");
      }
    }

    // --- join: g04 media sources <-> x10 prepared movies -------------------
    std::set<std::string> matched_fam_filenames;
    for (const FamMediaSource& media : catalog.fam_.media_sources) {
      const dg::runtime::PreparedMovieInfo* movie =
          catalog.movies_.byFilename(media.mp4_filename);
      const std::string jctx = "media join '" + media.name + "'";
      if (movie == nullptr) {
        return fail(jctx + ": no x10 prepared movie for filename '" +
                    media.mp4_filename + "'");
      }
      if (movie->category != "Fam") {
        return fail(jctx + ": prepared movie category is '" + movie->category +
                    "', expected 'Fam'");
      }
      std::string relative = media.file_path;
      if (starts_with(relative, "./")) {
        relative.erase(0, 2);
      }
      if (relative.empty() || !ends_with(movie->sourceRelpath, relative)) {
        return fail(jctx + ": source_relpath '" + movie->sourceRelpath +
                    "' does not end with g04 file_path '" + relative + "'");
      }
      if (movie->input.sha256 != media.sha256) {
        return fail(jctx + ": input sha256 mismatch");
      }
      if (movie->input.width != media.width ||
          movie->input.height != media.height) {
        return fail(jctx + ": input dimensions mismatch");
      }
      if (movie->input.nbFrames != media.frame_count) {
        return fail(jctx + ": input frame_count mismatch");
      }
      if (std::fabs(movie->input.durationSeconds - media.duration_seconds) >
          1e-6) {
        return fail(jctx + ": input duration mismatch");
      }
      if (std::fabs(movie->input.fps - media.fps) > 1e-6) {
        return fail(jctx + ": input fps mismatch");
      }
      if (movie->input.hasAudio != media.has_audio ||
          movie->input.faststart != media.faststart) {
        return fail(jctx + ": input has_audio/faststart mismatch");
      }
      if (movie->output.nbFrames != media.frame_count) {
        return fail(jctx + ": output frame_count mismatch");
      }
      if (std::fabs(movie->output.durationSeconds - media.duration_seconds) >
          1e-3) {
        return fail(jctx + ": output duration mismatch");
      }
      if (!matched_fam_filenames.insert(media.mp4_filename).second) {
        return fail(jctx + ": duplicate g04 media filename '" +
                    media.mp4_filename + "'");
      }
      FamMediaJoin join;
      join.media_name = media.name;
      join.mp4_filename = media.mp4_filename;
      join.file_path = media.file_path;
      join.source_relpath = movie->sourceRelpath;
      join.output_relpath = movie->outputRelpath;
      join.app0_path = movie->app0Path;
      join.prepared_action = movie->action;
      join.logical_id = movie->logicalId;
      join.prepared_index = movie->index;
      join.width = media.width;
      join.height = media.height;
      join.frame_count = media.frame_count;
      join.fps = media.fps;
      join.duration_seconds = media.duration_seconds;
      join.input_sha256 = movie->input.sha256;
      join.input_bytes = movie->input.bytes;
      join.output_sha256 = movie->output.sha256;
      join.output_bytes = movie->output.bytes;
      join.output_width = movie->output.width;
      join.output_height = movie->output.height;
      if (join.prepared_index >= catalog.movies_.movies().size() ||
          &catalog.movies_.movies()[join.prepared_index] != movie) {
        return fail(jctx + ": prepared index " +
                    std::to_string(join.prepared_index) +
                    " is not contiguous with catalog order");
      }
      if (!catalog.media_by_name_.emplace(join.media_name,
                                          catalog.media_joins_.size())
               .second) {
        return fail(jctx + ": duplicate media name");
      }
      catalog.media_joins_.push_back(std::move(join));
    }
    for (const dg::runtime::PreparedMovieInfo& movie :
         catalog.movies_.movies()) {
      if (movie.category != "Fam") {
        continue;
      }
      ++summary.prepared_fam_movies;
      if (matched_fam_filenames.find(movie.filename) ==
          matched_fam_filenames.end()) {
        return fail("media join: x10 Fam movie '" + movie.filename +
                    "' is not referenced by any g04 media_source");
      }
    }
    summary.media_joins_matched = catalog.media_joins_.size();

    // --- join: trick cut-in flipbooks -------------------------------------
    for (const FamTrickCutInEntry& cutin : catalog.fam_.trick.cutins) {
      const auto it = catalog.flipbook_by_name_.find(cutin.flipbook);
      if (it == catalog.flipbook_by_name_.end()) {
        return fail("trick join: cutin '" + cutin.enum_key +
                    "' flipbook '" + cutin.flipbook +
                    "' has no x09 descriptor");
      }
      const FamFlipbookDescriptor& d = catalog.flipbooks_[it->second];
      if (d.frame_count != cutin.num_frames ||
          std::fabs(d.fps_value() - cutin.fps) > 1e-6) {
        return fail("trick join: cutin '" + cutin.enum_key +
                    "' timing differs from x09 descriptor");
      }
    }

    // --- chooser table integrity ------------------------------------------
    if (catalog.fam_.find_animation(
            catalog.fam_.chooser.fallback_animation) == nullptr) {
      return fail("chooser: fallback animation '" +
                  catalog.fam_.chooser.fallback_animation +
                  "' does not exist");
    }
    summary.chooser_phases = catalog.fam_.chooser.phase_mapping.size();
    for (const auto& entry : catalog.fam_.chooser.phase_mapping) {
      const FamPhaseTable& table = entry.second;
      summary.chooser_rows += table.results.size();
      for (const std::string& name : table.results) {
        if (catalog.fam_.find_animation(name) == nullptr) {
          return fail("chooser: phase '" + entry.first +
                      "' references missing animation '" + name + "'");
        }
      }
    }

    // --- audio metadata and trick sound cues ------------------------------
    if (catalog.audio_cues_.empty()) {
      catalog.issues_.push_back(
          "audio metadata not configured: trick sound cues are traced without "
          "audio metadata enrichment");
    } else {
      summary.audio_cues = catalog.audio_cues_.size();
      summary.audio_unique_names = catalog.audio_by_name_.size();
      std::set<std::string> trick_cues;
      for (const auto& entry : catalog.fam_.trick.single_sounds) {
        if (!entry.second.empty()) {
          trick_cues.insert(entry.second);
        }
      }
      if (!catalog.fam_.trick.combo_then_sound.empty()) {
        trick_cues.insert(catalog.fam_.trick.combo_then_sound);
      }
      if (!catalog.fam_.trick.combo_else_sound.empty()) {
        trick_cues.insert(catalog.fam_.trick.combo_else_sound);
      }
      for (const std::string& cue_name : trick_cues) {
        if (catalog.find_audio_cue(cue_name) == nullptr) {
          return fail("audio join: trick sound cue '" + cue_name +
                      "' not found in audio metadata");
        }
        ++summary.trick_audio_cues_resolved;
      }
    }

    catalog.loaded_ = true;
    *out = std::move(catalog);
    return true;
  } catch (const std::exception& e) {
    return fail(e.what());
  }
}

const FamFlipbookDescriptor* FamAssetCatalog::find_flipbook(
    std::string_view asset_name) const noexcept {
  const auto it = flipbook_by_name_.find(std::string(asset_name));
  if (it == flipbook_by_name_.end()) {
    return nullptr;
  }
  return &flipbooks_[it->second];
}

const FamFlipbookDescriptor* FamAssetCatalog::descriptor_for_flipbook(
    std::string_view flipbook_name) const noexcept {
  return find_flipbook(flipbook_name);
}

const FamMediaJoin* FamAssetCatalog::find_media(
    std::string_view media_name) const noexcept {
  const auto it = media_by_name_.find(std::string(media_name));
  if (it == media_by_name_.end()) {
    return nullptr;
  }
  return &media_joins_[it->second];
}

const dg::runtime::PreparedMovieInfo* FamAssetCatalog::prepared_movie_for(
    const FamMediaJoin& join) const noexcept {
  return movies_.byIndex(join.prepared_index);
}

const FamModelEntry* FamAssetCatalog::find_model(
    std::string_view path) const noexcept {
  const auto it = model_by_path_.find(std::string(path));
  if (it == model_by_path_.end()) {
    return nullptr;
  }
  return &models_[it->second];
}

bool FamAssetCatalog::has_model_material(
    std::string_view material_name) const noexcept {
  return material_paths_.find(ascii_lower(material_name)) !=
         material_paths_.end();
}

std::string FamAssetCatalog::model_material_path(
    std::string_view material_name) const {
  const auto it = material_paths_.find(ascii_lower(material_name));
  if (it == material_paths_.end()) {
    return std::string();
  }
  return it->second;
}

const FamAudioCue* FamAssetCatalog::find_audio_cue(
    std::string_view name) const noexcept {
  const auto it = audio_by_name_.find(std::string(name));
  if (it == audio_by_name_.end() || it->second.empty()) {
    return nullptr;
  }
  return &audio_cues_[it->second.front()];
}

FamChosenAnimation FamAssetCatalog::choose(std::string_view phase_key,
                                          std::uint32_t row_index) const {
  FamChosenAnimation chosen;
  chosen.phase_key = std::string(phase_key);
  chosen.row_index = row_index;
  chosen.animation = fam_.chooser.resolve(phase_key, row_index);
  const FamPhaseTable* table = fam_.chooser.find_phase(phase_key);
  chosen.fallback_used =
      (table == nullptr || row_index >= table->results.size());
  const FamAnimation* anim = fam_.find_animation(chosen.animation);
  if (anim != nullptr) {
    chosen.animation_exists = true;
    chosen.backend = anim->backend;
    chosen.media_source = anim->media_source;
    chosen.flipbook_front = anim->flipbook.front;
    chosen.flipbook_back = anim->flipbook.back;
  }
  return chosen;
}

}  // namespace dg::gameplay::fam::integration
