#include <algorithm>
#include <cstdint>
#include <fstream>

#include "render/scene3d/scene3d.h"

namespace dg::render::scene3d {
namespace {

std::string normalize_slashes(std::string path) {
  for (char& ch : path) {
    if (ch == '\\') ch = '/';
  }
  while (!path.empty() && path.back() == '/') path.pop_back();
  return path;
}

}  // namespace

bool FlipbookLibrary::load_manifest(const std::string& path, std::string* error) {
  by_id.clear();
  Json doc;
  std::string perr;
  if (!Json::parse_file(path, &doc, &perr)) {
    if (error) *error = path + ": " + perr;
    return false;
  }
  const Json& list = doc.get_array("flipbooks");
  for (const Json& f : list.items()) {
    if (!f.is_object()) continue;
    Flipbook fb;
    fb.id = f.get_string("id");
    if (fb.id.empty()) continue;
    fb.asset_path = f.get_string("asset_path");
    fb.category = f.get_string("category");
    const Json& canvas = f["canvas"];
    fb.canvas_width = static_cast<std::uint32_t>(canvas.get_number("width", 0));
    fb.canvas_height = static_cast<std::uint32_t>(canvas.get_number("height", 0));
    const Json& cr = f["content_rect"];
    fb.content_x = static_cast<std::uint32_t>(cr.get_number("x", 0));
    fb.content_y = static_cast<std::uint32_t>(cr.get_number("y", 0));
    fb.content_width = static_cast<std::uint32_t>(cr.get_number("width", canvas.get_number("width", 0)));
    fb.content_height = static_cast<std::uint32_t>(cr.get_number("height", canvas.get_number("height", 0)));
    const Json& fps = f["fps"];
    fb.fps_num = static_cast<int>(fps.get_number("num", 0));
    fb.fps_den = static_cast<int>(fps.get_number("den", 1));
    fb.frame_count = static_cast<std::uint32_t>(f.get_number("frame_count", 0));
    fb.loop = f.get_bool("loop", false);
    const Json& pages = f["atlas"].get_array("pages");
    for (const Json& p : pages.items()) {
      FlipbookPage page;
      page.page = static_cast<int>(p.get_number("page", 0));
      page.path = p.get_string("path");
      page.width = static_cast<std::uint32_t>(p.get_number("width", 0));
      page.height = static_cast<std::uint32_t>(p.get_number("height", 0));
      fb.pages.push_back(std::move(page));
    }
    const Json& frames = f.get_array("frames");
    for (const Json& fr : frames.items()) {
      FlipbookFrame frame;
      frame.slot = static_cast<int>(fr.get_number("slot", 0));
      frame.page = static_cast<int>(fr.get_number("page", 0));
      const Json& rect = fr["rect"];
      frame.x = static_cast<std::uint32_t>(rect.get_number("x", 0));
      frame.y = static_cast<std::uint32_t>(rect.get_number("y", 0));
      frame.width = static_cast<std::uint32_t>(rect.get_number("width", 0));
      frame.height = static_cast<std::uint32_t>(rect.get_number("height", 0));
      fb.frames.push_back(frame);
    }
    const Json& kfs = f["keyframes"];
    if (kfs.is_array()) {
      for (const Json& kf : kfs.items()) {
        fb.keyframes.push_back(static_cast<int>(kf.get_number("slot", -1)));
      }
    }
    if (fb.frames.empty() || fb.pages.empty() || fb.canvas_width == 0 || fb.canvas_height == 0) {
      continue;
    }
    by_id[fb.id] = std::move(fb);
  }
  if (by_id.empty()) {
    if (error) *error = path + ": no usable flipbooks";
    return false;
  }
  return true;
}

const Flipbook* FlipbookLibrary::find(const std::string& id) const {
  auto it = by_id.find(id);
  return it == by_id.end() ? nullptr : &it->second;
}

bool load_raw_rgba8(const std::string& path, std::uint32_t width, std::uint32_t height,
                    Texture* out, std::string* error) {
  if (out == nullptr) {
    if (error) *error = "null texture output";
    return false;
  }
  const std::size_t expected = static_cast<std::size_t>(width) * height * 4;
  std::ifstream in(path, std::ios::binary | std::ios::ate);
  if (!in) {
    if (error) *error = "cannot open raw RGBA8 file: " + path;
    return false;
  }
  const std::streamsize size = in.tellg();
  if (size < 0 || static_cast<std::size_t>(size) != expected) {
    if (error) {
      *error = "raw RGBA8 size mismatch for " + path + ": got " + std::to_string(size) +
               " expected " + std::to_string(expected);
    }
    return false;
  }
  in.seekg(0, std::ios::beg);
  out->width = width;
  out->height = height;
  out->rgba.resize(expected);
  if (!in.read(reinterpret_cast<char*>(out->rgba.data()), static_cast<std::streamsize>(expected))) {
    if (error) *error = "failed reading raw RGBA8 file: " + path;
    return false;
  }
  return true;
}

const Texture* AtlasCache::get(const Flipbook& flipbook, int page_index, std::string* error) {
  if (page_index < 0 || static_cast<std::size_t>(page_index) >= flipbook.pages.size()) {
    if (error) *error = flipbook.id + ": page index out of range";
    return nullptr;
  }
  const FlipbookPage& page = flipbook.pages[static_cast<std::size_t>(page_index)];
  auto it = pages.find(page.path);
  if (it != pages.end()) return &it->second;
  const std::string root = normalize_slashes(payload_root);
  const std::string file = root + "/payload/" + page.path + ".raw";
  Texture tex;
  std::string lerr;
  if (!load_raw_rgba8(file, page.width, page.height, &tex, &lerr)) {
    if (error) *error = lerr;
    return nullptr;
  }
  auto inserted = pages.emplace(page.path, std::move(tex));
  return &inserted.first->second;
}

bool resolve_flipbook_frame(const Flipbook& fb, int frame, int* playback_frame,
                            int* frame_index) {
  if (fb.frames.empty()) return false;
  const std::size_t playback_count =
      fb.keyframes.empty() ? fb.frames.size() : fb.keyframes.size();
  if (playback_count == 0) return false;
  int fi = frame;
  if (fi < 0) fi = 0;
  if (fi >= static_cast<int>(playback_count)) {
    fi = fb.loop ? fi % static_cast<int>(playback_count)
                 : static_cast<int>(playback_count) - 1;
  }
  const int slot = fb.keyframes.empty() ? fi : fb.keyframes[static_cast<std::size_t>(fi)];
  int idx = static_cast<int>(fb.frames.size());
  for (std::size_t i = 0; i < fb.frames.size(); ++i) {
    if (fb.frames[i].slot == slot) {
      idx = static_cast<int>(i);
      break;
    }
  }
  if (idx >= static_cast<int>(fb.frames.size())) {
    idx = (slot >= 0 && static_cast<std::size_t>(slot) < fb.frames.size())
              ? slot
              : fi % static_cast<int>(fb.frames.size());
  }
  if (playback_frame != nullptr) *playback_frame = fi;
  if (frame_index != nullptr) *frame_index = idx;
  return true;
}

bool make_flipbook_overlay(const Flipbook& fb, int frame, std::uint32_t viewport_w,
                           std::uint32_t viewport_h, AtlasCache* cache, OverlayDraw* out,
                           std::string* error) {
  if (out == nullptr || cache == nullptr) {
    if (error) *error = "null overlay/cache";
    return false;
  }
  if (fb.frames.empty() || viewport_w == 0 || viewport_h == 0) {
    if (error) *error = fb.id + ": empty flipbook or viewport";
    return false;
  }
  int fi = 0;
  int frame_index = 0;
  if (!resolve_flipbook_frame(fb, frame, &fi, &frame_index)) {
    if (error) *error = fb.id + ": empty flipbook";
    return false;
  }
  const FlipbookFrame& fr = fb.frames[static_cast<std::size_t>(frame_index)];
  if (fr.page < 0 || static_cast<std::size_t>(fr.page) >= fb.pages.size()) {
    if (error) *error = fb.id + ": frame page index out of range";
    return false;
  }
  const Texture* tex = cache->get(fb, fr.page, error);
  if (tex == nullptr) return false;
  const std::uint32_t page_w = static_cast<std::uint32_t>(fb.pages[static_cast<std::size_t>(fr.page)].width);
  const std::uint32_t page_h = static_cast<std::uint32_t>(fb.pages[static_cast<std::size_t>(fr.page)].height);
  if (fr.x + fr.width > page_w || fr.y + fr.height > page_h) {
    if (error) *error = fb.id + ": frame rect exceeds atlas page";
    return false;
  }
  // The x09 canvas (1920x1080 for Fam layers) is fitted into the viewport with
  // uniform contain scale + centring (same mapping as the r19 render bridge).
  const float scale = std::min(static_cast<float>(viewport_w) / static_cast<float>(fb.canvas_width),
                               static_cast<float>(viewport_h) / static_cast<float>(fb.canvas_height));
  const float canvas_w_px = static_cast<float>(fb.canvas_width) * scale;
  const float canvas_h_px = static_cast<float>(fb.canvas_height) * scale;
  const float offset_x = (static_cast<float>(viewport_w) - canvas_w_px) * 0.5f;
  const float offset_y = (static_cast<float>(viewport_h) - canvas_h_px) * 0.5f;

  OverlayDraw draw;
  draw.kind = OverlayDraw::Kind::Flipbook;
  draw.id = fb.id;
  draw.frame = fi;
  draw.dst_x = (offset_x + static_cast<float>(fb.content_x) * scale) / static_cast<float>(viewport_w);
  draw.dst_y = (offset_y + static_cast<float>(fb.content_y) * scale) / static_cast<float>(viewport_h);
  draw.dst_w = static_cast<float>(fb.content_width) * scale / static_cast<float>(viewport_w);
  draw.dst_h = static_cast<float>(fb.content_height) * scale / static_cast<float>(viewport_h);
  draw.texture = tex;
  draw.u0 = static_cast<float>(fr.x) / static_cast<float>(page_w);
  draw.v0 = static_cast<float>(fr.y) / static_cast<float>(page_h);
  draw.u1 = static_cast<float>(fr.x + fr.width) / static_cast<float>(page_w);
  draw.v1 = static_cast<float>(fr.y + fr.height) / static_cast<float>(page_h);
  draw.alpha_blend = true;
  *out = draw;
  return true;
}

bool build_scene_overlays(const FlipbookLibrary& flipbooks, bool add_fam, int fam_frame,
                          const std::vector<std::pair<std::string, int>>& explicit_overlays,
                          std::uint32_t viewport_w, std::uint32_t viewport_h,
                          AtlasCache* cache, std::vector<OverlayDraw>* out,
                          std::string* error) {
  if (out == nullptr || cache == nullptr) {
    if (error) *error = "null overlay output/cache";
    return false;
  }
  out->clear();
  if (add_fam) {
    const char* sides[2] = {"back", "front"};
    for (const char* side : sides) {
      const std::string suffix = std::string("_") + side;
      std::string id;
      for (const auto& kv : flipbooks.by_id) {
        if (kv.second.asset_path.find("PF_FAM_STANDBY_A_TYPEC_02") == std::string::npos) {
          continue;
        }
        const std::string& lower = kv.first;
        if (lower.size() >= suffix.size() &&
            lower.compare(lower.size() - suffix.size(), suffix.size(), suffix) == 0) {
          id = lower;
          break;
        }
      }
      if (id.empty()) {
        if (error) {
          *error = std::string("Fam standby flipbook (PF_FAM_STANDBY_A_TYPEC_02 ") + side +
                   ") not found in flipbook manifest";
        }
        return false;
      }
      const Flipbook* fb = flipbooks.find(id);
      if (fb == nullptr) {
        if (error) *error = "unknown flipbook id: " + id;
        return false;
      }
      OverlayDraw ov;
      if (!make_flipbook_overlay(*fb, fam_frame, viewport_w, viewport_h, cache, &ov, error)) {
        return false;
      }
      out->push_back(ov);
    }
  }
  for (const auto& spec : explicit_overlays) {
    const Flipbook* fb = flipbooks.find(spec.first);
    if (fb == nullptr) {
      if (error) *error = "unknown flipbook id: " + spec.first;
      return false;
    }
    OverlayDraw ov;
    if (!make_flipbook_overlay(*fb, spec.second, viewport_w, viewport_h, cache, &ov, error)) {
      return false;
    }
    out->push_back(ov);
  }
  return true;
}

}  // namespace dg::render::scene3d
