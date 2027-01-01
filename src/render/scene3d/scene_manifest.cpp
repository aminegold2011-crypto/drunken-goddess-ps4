#include <fstream>
#include <sstream>

#include "render/scene3d/scene3d.h"

namespace dg::render::scene3d {
namespace {

bool read_vec3(const Json& j, Vec3* out) {
  if (!j.is_array() || j.size() < 3) return false;
  out->x = static_cast<float>(j.at(0).as_number(0.0));
  out->y = static_cast<float>(j.at(1).as_number(0.0));
  out->z = static_cast<float>(j.at(2).as_number(0.0));
  return true;
}

bool read_rotator(const Json& j, Vec3* out) {
  if (!j.is_object()) return false;
  *out = Vec3{static_cast<float>(j.get_number("pitch", 0.0)),
              static_cast<float>(j.get_number("yaw", 0.0)),
              static_cast<float>(j.get_number("roll", 0.0))};
  return true;
}

}  // namespace

bool load_scene_manifest(const std::string& path, SceneManifest* out, std::string* error) {
  if (out == nullptr) {
    if (error) *error = "null manifest output";
    return false;
  }
  *out = SceneManifest{};
  Json doc;
  std::string perr;
  if (!Json::parse_file(path, &doc, &perr)) {
    if (error) *error = path + ": " + perr;
    return false;
  }
  out->schema = doc.get_string("schema");
  out->generator = doc.get_string("generator");
  if (out->schema != "dgps4.scene_manifest.v1") {
    if (error) *error = path + ": unexpected schema '" + out->schema + "'";
    return false;
  }
  for (const Json& m : doc.get_array("source_maps").items()) {
    if (m.is_string()) out->source_maps.push_back(m.as_string());
  }
  const Json& cam = doc["camera"];
  Camera& c = out->camera;
  c.name = cam.get_string("name", "camera");
  Vec3 loc_cm, rot_deg;
  if (!read_vec3(cam["location_ue_cm"], &loc_cm) || !read_rotator(cam["rotation_ue_deg"], &rot_deg)) {
    if (error) *error = path + ": camera location_ue_cm / rotation_ue_deg missing or malformed";
    return false;
  }
  c.ue_location_cm = loc_cm;
  c.ue_rotation_pitch_yaw_roll = rot_deg;
  c.hfov_deg = static_cast<float>(cam.get_number("hfov_deg", 90.0));
  c.near_cm = static_cast<float>(cam.get_number("near_cm", 5.0));
  c.far_cm = static_cast<float>(cam.get_number("far_cm", 20000.0));
  c.build(16.0f / 9.0f);

  const Json& actors = doc.get_array("actors");
  out->actors.reserve(actors.size());
  for (const Json& a : actors.items()) {
    if (!a.is_object()) continue;
    SceneActor actor;
    actor.id = a.get_string("id");
    actor.source_map = a.get_string("source_map");
    actor.component = a.get_string("component");
    actor.mesh = a.get_string("mesh");
    actor.glb_relpath = a.get_string("glb");
    Vec3 loc, rot, scale{1.0f, 1.0f, 1.0f};
    if (!read_vec3(a["location_ue_cm"], &loc)) loc = Vec3{0, 0, 0};
    if (!read_rotator(a["rotation_ue_deg"], &rot)) rot = Vec3{0, 0, 0};
    read_vec3(a["scale"], &scale);
    actor.location_cm = loc;
    actor.rotation_pitch_yaw_roll = rot;
    actor.scale = scale;
    for (const Json& mo : a.get_array("material_overrides").items()) {
      if (mo.is_string()) actor.material_overrides.push_back(mo.as_string());
    }
    actor.model = mat4_from_ue_actor(loc, rot, scale);
    const Json& wm = a["world_matrix_ue_cm"];
    if (wm.is_array() && wm.size() == 4) {
      Mat4 ue{};
      bool ok = true;
      for (int r = 0; r < 4 && ok; ++r) {
        const Json& row = wm.at(static_cast<std::size_t>(r));
        if (!row.is_array() || row.size() != 4) {
          ok = false;
          break;
        }
        for (int c = 0; c < 4; ++c) {
          ue.m[r][c] = static_cast<float>(row.at(static_cast<std::size_t>(c)).as_number(0.0));
        }
      }
      if (ok) actor.model = mat4_from_ue_matrix(ue);
    }
    out->actors.push_back(std::move(actor));
  }
  return true;
}

}  // namespace dg::render::scene3d
