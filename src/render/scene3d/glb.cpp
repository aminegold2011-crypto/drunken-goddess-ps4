#include <algorithm>
#include <cmath>
#include <cstring>
#include <fstream>
#include <map>
#include <set>
#include <sstream>

#include <stb_image.h>

#include "render/scene3d/scene3d.h"

namespace dg::render::scene3d {
namespace {

struct BufferView {
  std::size_t byte_offset = 0;
  std::size_t byte_length = 0;
  std::size_t byte_stride = 0;
};

struct Accessor {
  int buffer_view = -1;
  std::size_t byte_offset = 0;
  int component_type = 0;
  bool normalized = false;
  std::size_t count = 0;
  std::string type;
  int components = 0;
  bool has_min_max = false;
  float min_v[4] = {0, 0, 0, 0};
  float max_v[4] = {0, 0, 0, 0};
};

std::size_t component_size(int component_type) {
  switch (component_type) {
    case 5120:  // BYTE
    case 5121:  // UNSIGNED_BYTE
      return 1;
    case 5122:  // SHORT
    case 5123:  // UNSIGNED_SHORT
      return 2;
    case 5125:  // UNSIGNED_INT
    case 5126:  // FLOAT
      return 4;
    default:
      return 0;
  }
}

int type_components(const std::string& type) {
  if (type == "SCALAR") return 1;
  if (type == "VEC2") return 2;
  if (type == "VEC3") return 3;
  if (type == "VEC4") return 4;
  if (type == "MAT2") return 4;
  if (type == "MAT3") return 9;
  if (type == "MAT4") return 16;
  return 0;
}

bool read_uint(const std::uint8_t* p, int component_type, std::uint32_t* out) {
  switch (component_type) {
    case 5121: *out = *p; return true;
    case 5123: {
      std::uint16_t v = 0;
      std::memcpy(&v, p, 2);
      *out = v;
      return true;
    }
    case 5125: {
      std::uint32_t v = 0;
      std::memcpy(&v, p, 4);
      *out = v;
      return true;
    }
    default: return false;
  }
}

bool read_float_component(const std::uint8_t* p, int component_type, bool normalized,
                          float* out) {
  switch (component_type) {
    case 5126: {
      float v = 0.0f;
      std::memcpy(&v, p, 4);
      *out = v;
      return true;
    }
    case 5121: *out = normalized ? static_cast<float>(*p) / 255.0f : static_cast<float>(*p); return true;
    case 5120: {
      std::int8_t v = 0;
      std::memcpy(&v, p, 1);
      *out = normalized ? std::max(-1.0f, static_cast<float>(v) / 127.0f) : static_cast<float>(v);
      return true;
    }
    case 5123: {
      std::uint16_t v = 0;
      std::memcpy(&v, p, 2);
      *out = normalized ? static_cast<float>(v) / 65535.0f : static_cast<float>(v);
      return true;
    }
    case 5122: {
      std::int16_t v = 0;
      std::memcpy(&v, p, 2);
      *out = normalized ? std::max(-1.0f, static_cast<float>(v) / 32767.0f) : static_cast<float>(v);
      return true;
    }
    default: return false;
  }
}

struct GltfDoc {
  Json root;
  const std::uint8_t* bin = nullptr;
  std::size_t bin_size = 0;
  std::vector<BufferView> views;
  std::vector<Accessor> accessors;
};

bool parse_gltf_doc(const std::vector<std::uint8_t>& bytes, GltfDoc* doc, std::string* error) {
  if (bytes.size() < 20) {
    if (error) *error = "file too small to be a GLB";
    return false;
  }
  std::uint32_t magic = 0, version = 0, total = 0;
  std::memcpy(&magic, bytes.data(), 4);
  std::memcpy(&version, bytes.data() + 4, 4);
  std::memcpy(&total, bytes.data() + 8, 4);
  if (magic != 0x46546C67u) {
    if (error) *error = "bad GLB magic";
    return false;
  }
  if (version != 2) {
    if (error) *error = "unsupported GLB version";
    return false;
  }
  if (total > bytes.size()) {
    if (error) *error = "GLB length exceeds file size";
    return false;
  }
  std::size_t pos = 12;
  bool got_json = false, got_bin = false;
  while (pos + 8 <= total) {
    std::uint32_t chunk_len = 0, chunk_type = 0;
    std::memcpy(&chunk_len, bytes.data() + pos, 4);
    std::memcpy(&chunk_type, bytes.data() + pos + 4, 4);
    pos += 8;
    if (pos + chunk_len > total) {
      if (error) *error = "GLB chunk exceeds file length";
      return false;
    }
    if (chunk_type == 0x4E4F534Au) {
      std::string json_text(reinterpret_cast<const char*>(bytes.data() + pos), chunk_len);
      if (!Json::parse(json_text, &doc->root, error)) return false;
      got_json = true;
    } else if (chunk_type == 0x004E4942u) {
      doc->bin = bytes.data() + pos;
      doc->bin_size = chunk_len;
      got_bin = true;
    }
    pos += chunk_len;
  }
  if (!got_json) {
    if (error) *error = "GLB has no JSON chunk";
    return false;
  }
  if (!got_bin) {
    if (error) *error = "GLB has no BIN chunk";
    return false;
  }
  const Json& bvs = doc->root.get_array("bufferViews");
  doc->views.resize(bvs.size());
  for (std::size_t i = 0; i < bvs.size(); ++i) {
    const Json& bv = bvs.at(i);
    doc->views[i].byte_offset = static_cast<std::size_t>(bv.get_number("byteOffset", 0));
    doc->views[i].byte_length = static_cast<std::size_t>(bv.get_number("byteLength", 0));
    doc->views[i].byte_stride = static_cast<std::size_t>(bv.get_number("byteStride", 0));
    if (doc->views[i].byte_offset > doc->bin_size ||
        doc->views[i].byte_offset + doc->views[i].byte_length > doc->bin_size) {
      if (error) *error = "GLB bufferView out of BIN bounds";
      return false;
    }
  }
  const Json& accs = doc->root.get_array("accessors");
  doc->accessors.resize(accs.size());
  for (std::size_t i = 0; i < accs.size(); ++i) {
    const Json& a = accs.at(i);
    Accessor& out = doc->accessors[i];
    out.buffer_view = static_cast<int>(a.get_number("bufferView", -1));
    out.byte_offset = static_cast<std::size_t>(a.get_number("byteOffset", 0));
    out.component_type = static_cast<int>(a.get_number("componentType", 0));
    out.normalized = a.get_bool("normalized", false);
    out.count = static_cast<std::size_t>(a.get_number("count", 0));
    out.type = a.get_string("type");
    out.components = type_components(out.type);
    if (a.contains("min") && a.contains("max")) {
      const Json& mn = a["min"];
      const Json& mx = a["max"];
      if (mn.size() >= 3 && mx.size() >= 3 && mn.is_array() && mx.is_array()) {
        out.has_min_max = true;
        for (int k = 0; k < 4; ++k) {
          out.min_v[k] = static_cast<float>(mn.at(static_cast<std::size_t>(k)).as_number(0.0));
          out.max_v[k] = static_cast<float>(mx.at(static_cast<std::size_t>(k)).as_number(0.0));
        }
      }
    }
  }
  return true;
}

bool accessor_element_ptr(const GltfDoc& doc, std::size_t accessor_index, std::size_t element,
                          const std::uint8_t** out_ptr, std::size_t* out_elem_bytes,
                          std::string* error) {
  if (accessor_index >= doc.accessors.size()) {
    if (error) *error = "accessor index out of range";
    return false;
  }
  const Accessor& a = doc.accessors[accessor_index];
  if (a.buffer_view < 0 || static_cast<std::size_t>(a.buffer_view) >= doc.views.size()) {
    if (error) *error = "accessor has no valid bufferView";
    return false;
  }
  if (element >= a.count) {
    if (error) *error = "accessor element out of range";
    return false;
  }
  const std::size_t csize = component_size(a.component_type);
  if (csize == 0 || a.components == 0) {
    if (error) *error = "unsupported accessor component type";
    return false;
  }
  const BufferView& bv = doc.views[static_cast<std::size_t>(a.buffer_view)];
  const std::size_t elem_bytes = csize * static_cast<std::size_t>(a.components);
  const std::size_t stride = bv.byte_stride != 0 ? bv.byte_stride : elem_bytes;
  const std::size_t offset = bv.byte_offset + a.byte_offset + element * stride;
  if (offset + elem_bytes > bv.byte_offset + bv.byte_length || offset + elem_bytes > doc.bin_size) {
    if (error) *error = "accessor data out of bounds";
    return false;
  }
  *out_ptr = doc.bin + offset;
  *out_elem_bytes = elem_bytes;
  return true;
}

bool read_accessor_floats(const GltfDoc& doc, std::size_t accessor_index,
                          std::vector<float>* out, std::string* error) {
  if (accessor_index >= doc.accessors.size()) {
    if (error) *error = "accessor index out of range";
    return false;
  }
  const Accessor& a = doc.accessors[accessor_index];
  const std::size_t csize = component_size(a.component_type);
  if (csize == 0 || a.components == 0) {
    if (error) *error = "unsupported accessor component type";
    return false;
  }
  out->assign(a.count * static_cast<std::size_t>(a.components), 0.0f);
  for (std::size_t i = 0; i < a.count; ++i) {
    const std::uint8_t* ptr = nullptr;
    std::size_t elem_bytes = 0;
    if (!accessor_element_ptr(doc, accessor_index, i, &ptr, &elem_bytes, error)) return false;
    for (int c = 0; c < a.components; ++c) {
      if (!read_float_component(ptr + static_cast<std::size_t>(c) * csize, a.component_type,
                                a.normalized,
                                &(*out)[i * static_cast<std::size_t>(a.components) + c])) {
        if (error) *error = "unsupported accessor component for float read";
        return false;
      }
    }
  }
  return true;
}

bool read_accessor_bytes(const GltfDoc& doc, std::size_t accessor_index, int components,
                         std::vector<std::uint8_t>* out, std::string* error) {
  if (accessor_index >= doc.accessors.size()) {
    if (error) *error = "accessor index out of range";
    return false;
  }
  const Accessor& a = doc.accessors[accessor_index];
  const std::size_t csize = component_size(a.component_type);
  if (csize != 1 || a.components != components) {
    if (error) *error = "accessor is not an 8-bit vector as expected";
    return false;
  }
  out->assign(a.count * static_cast<std::size_t>(components), 0);
  for (std::size_t i = 0; i < a.count; ++i) {
    const std::uint8_t* ptr = nullptr;
    std::size_t elem_bytes = 0;
    if (!accessor_element_ptr(doc, accessor_index, i, &ptr, &elem_bytes, error)) return false;
    for (int c = 0; c < components; ++c) {
      (*out)[i * static_cast<std::size_t>(components) + c] = ptr[c];
    }
  }
  return true;
}

bool read_accessor_indices(const GltfDoc& doc, std::size_t accessor_index,
                           std::vector<std::uint32_t>* out, std::string* error) {
  if (accessor_index >= doc.accessors.size()) {
    if (error) *error = "index accessor out of range";
    return false;
  }
  const Accessor& a = doc.accessors[accessor_index];
  if (a.components != 1) {
    if (error) *error = "index accessor must be SCALAR";
    return false;
  }
  const std::size_t csize = component_size(a.component_type);
  out->assign(a.count, 0);
  for (std::size_t i = 0; i < a.count; ++i) {
    const std::uint8_t* ptr = nullptr;
    std::size_t elem_bytes = 0;
    if (!accessor_element_ptr(doc, accessor_index, i, &ptr, &elem_bytes, error)) return false;
    if (!read_uint(ptr, a.component_type, &(*out)[i])) {
      if (error) *error = "unsupported index component type";
      return false;
    }
  }
  return true;
}

bool decode_png_rgba8(const std::uint8_t* data, std::size_t size, Texture* out,
                      std::string* error) {
  int w = 0, h = 0, channels = 0;
  stbi_uc* pixels = stbi_load_from_memory(data, static_cast<int>(size), &w, &h, &channels, 4);
  if (pixels == nullptr || w <= 0 || h <= 0) {
    if (error) {
      *error = std::string("PNG decode failed: ") + (stbi_failure_reason() ? stbi_failure_reason() : "unknown");
    }
    if (pixels) stbi_image_free(pixels);
    return false;
  }
  out->width = static_cast<std::uint32_t>(w);
  out->height = static_cast<std::uint32_t>(h);
  out->rgba.assign(pixels, pixels + static_cast<std::size_t>(w) * h * 4);
  stbi_image_free(pixels);
  return true;
}

}  // namespace

bool MaterialLibrary::load_runtime_root(const std::string& assets_root, std::string* error) {
  by_name.clear();
  loaded_json_files = 0;
  failed_json_files = 0;
  const std::string index_path = assets_root + "/data/models/materials/index.json";
  Json index;
  std::string parse_error;
  if (!Json::parse_file(index_path, &index, &parse_error)) {
    if (error) *error = index_path + ": " + parse_error;
    return false;
  }
  const Json& by_name_json = index["by_name"];
  if (!by_name_json.is_object()) {
    if (error) *error = index_path + ": missing by_name object";
    return false;
  }
  for (const auto& kv : by_name_json.members()) {
    const std::string& name = kv.first;
    if (!kv.second.is_string()) continue;
    // by_name values are logical runtime paths (data/models/materials/<slug>);
    // the converter appends ".json" for the payload file.
    const std::string rel = kv.second.as_string();
    const std::string path = assets_root + "/" + rel + ".json";
    Json doc;
    std::string perr;
    if (!Json::parse_file(path, &doc, &perr)) {
      ++failed_json_files;
      continue;
    }
    MaterialDesc desc;
    desc.name = doc.get_string("name", name);
    if (desc.name.empty()) desc.name = name;
    const Json& blend = doc["blend_mode"];
    desc.source_blend_code = static_cast<int>(blend.get_number("code", 0));
    switch (desc.source_blend_code) {
      case 1: desc.blend = BlendMode::Masked; break;
      case 2: desc.blend = BlendMode::Translucent; break;
      case 3: desc.blend = BlendMode::Additive; break;
      default: desc.blend = BlendMode::Opaque; break;
    }
    const Json& props = doc["properties"];
    const Json& overrides = props["BasePropertyOverrides"];
    if (overrides["OpacityMaskClipValue"].is_number()) {
      desc.alpha_cutoff = static_cast<float>(overrides["OpacityMaskClipValue"].as_number());
    }
    desc.two_sided = overrides.get_bool("TwoSided", false) || props.get_bool("TwoSided", false) ||
                     props.get_bool("bIsTwoSided", false) || props.get_bool("bTwoSided", false);
    // Static colour tint parameter (first recognised key among the explicit
    // material instance colour parameters). Values are stored as {R,G,B,A}.
    const Json& colors = doc["colors"];
    if (colors.is_object()) {
      const char* keys[] = {"Color Map Tint", "Color map Tint", "Tint", "Base Color", "BaseColor",
                            "Base Color Tint", "Diffuse Tint", "Color"};
      for (const char* key : keys) {
        const Json& c = colors[key];
        if (c.is_object() && c.contains("R") && c.contains("G") && c.contains("B")) {
          desc.tint.x = static_cast<float>(c.get_number("R", 1.0));
          desc.tint.y = static_cast<float>(c.get_number("G", 1.0));
          desc.tint.z = static_cast<float>(c.get_number("B", 1.0));
          desc.tint.w = static_cast<float>(c.get_number("A", 1.0));
          desc.has_tint = true;
          break;
        }
      }
    }
    by_name[desc.name] = desc;
    ++loaded_json_files;
  }
  return true;
}

const MaterialDesc* MaterialLibrary::find(const std::string& name) const {
  auto it = by_name.find(name);
  return it == by_name.end() ? nullptr : &it->second;
}

bool load_glb_file(const std::string& path, const MaterialLibrary& materials, Mesh* out,
                   std::string* error) {
  if (out == nullptr) {
    if (error) *error = "null mesh output";
    return false;
  }
  *out = Mesh{};
  out->source_path = path;
  std::ifstream in(path, std::ios::binary);
  if (!in) {
    if (error) *error = "cannot open GLB: " + path;
    return false;
  }
  std::vector<std::uint8_t> bytes((std::istreambuf_iterator<char>(in)),
                                  std::istreambuf_iterator<char>());
  GltfDoc doc;
  if (!parse_gltf_doc(bytes, &doc, error)) return false;

  out->generator = doc.root["asset"].get_string("generator");
  const Json& meshes = doc.root.get_array("meshes");
  if (meshes.size() != 1) {
    if (error) *error = "expected exactly one glTF mesh, got " + std::to_string(meshes.size());
    return false;
  }
  const Json& mesh_json = meshes.at(0);
  out->name = mesh_json.get_string("name");
  const Json& gltf_materials = doc.root.get_array("materials");
  const Json& gltf_textures = doc.root.get_array("textures");
  const Json& gltf_images = doc.root.get_array("images");
  const Json& bvs = doc.root.get_array("bufferViews");

  std::map<int, int> image_to_texture;  // glTF image index -> Mesh::textures index

  const Json& primitives = mesh_json.get_array("primitives");
  for (std::size_t pi = 0; pi < primitives.size(); ++pi) {
    const Json& prim = primitives.at(pi);
    const Json& attrs = prim["attributes"];
    if (!attrs["POSITION"].is_number()) {
      if (error) *error = "primitive has no POSITION";
      return false;
    }
    const std::size_t pos_idx = static_cast<std::size_t>(attrs["POSITION"].as_number());
    if (pos_idx >= doc.accessors.size()) {
      if (error) *error = "POSITION accessor out of range";
      return false;
    }
    const std::size_t vcount = doc.accessors[pos_idx].count;
    std::vector<float> pos, normal, uv0, tangent, uv1;
    if (!read_accessor_floats(doc, pos_idx, &pos, error)) return false;
    if (pos.size() != vcount * 3) {
      if (error) *error = "POSITION accessor is not VEC3";
      return false;
    }
    if (attrs["NORMAL"].is_number()) {
      if (!read_accessor_floats(doc, static_cast<std::size_t>(attrs["NORMAL"].as_number()), &normal, error))
        return false;
      if (normal.size() != vcount * 3) {
        if (error) *error = "NORMAL accessor is not VEC3";
        return false;
      }
    } else {
      normal.assign(vcount * 3, 0.0f);
    }
    if (attrs["TEXCOORD_0"].is_number()) {
      if (!read_accessor_floats(doc, static_cast<std::size_t>(attrs["TEXCOORD_0"].as_number()), &uv0, error))
        return false;
      if (uv0.size() != vcount * 2) {
        if (error) *error = "TEXCOORD_0 accessor is not VEC2";
        return false;
      }
    } else {
      uv0.assign(vcount * 2, 0.0f);
    }
    if (attrs["TEXCOORD_1"].is_number()) {
      if (!read_accessor_floats(doc, static_cast<std::size_t>(attrs["TEXCOORD_1"].as_number()), &uv1, error))
        return false;
      if (uv1.size() != vcount * 2) uv1.assign(vcount * 2, 0.0f);
    } else {
      uv1.assign(vcount * 2, 0.0f);
    }
    if (attrs["TANGENT"].is_number()) {
      if (!read_accessor_floats(doc, static_cast<std::size_t>(attrs["TANGENT"].as_number()), &tangent, error))
        return false;
      if (tangent.size() != vcount * 4) tangent.assign(vcount * 4, 0.0f);
    } else {
      tangent.assign(vcount * 4, 0.0f);
    }
    std::vector<std::uint8_t> colors;
    if (attrs["_UE_COLOR_0"].is_number()) {
      if (!read_accessor_bytes(doc, static_cast<std::size_t>(attrs["_UE_COLOR_0"].as_number()), 4,
                               &colors, error))
        return false;
      if (colors.size() != vcount * 4) {
        if (error) *error = "_UE_COLOR_0 accessor is not VEC4 u8";
        return false;
      }
    } else {
      colors.assign(vcount * 4, 255);
    }

    const std::uint32_t base_vertex = static_cast<std::uint32_t>(out->vertices.size());
    out->vertices.resize(base_vertex + vcount);
    for (std::size_t i = 0; i < vcount; ++i) {
      Gnm3DVertex& v = out->vertices[base_vertex + i];
      std::memset(&v, 0, sizeof(v));
      v.pos[0] = pos[i * 3 + 0];
      v.pos[1] = pos[i * 3 + 1];
      v.pos[2] = pos[i * 3 + 2];
      v.normal[0] = normal[i * 3 + 0];
      v.normal[1] = normal[i * 3 + 1];
      v.normal[2] = normal[i * 3 + 2];
      v.uv0[0] = uv0[i * 2 + 0];
      v.uv0[1] = uv0[i * 2 + 1];
      v.tangent[0] = tangent[i * 4 + 0];
      v.tangent[1] = tangent[i * 4 + 1];
      v.tangent[2] = tangent[i * 4 + 2];
      v.tangent[3] = tangent[i * 4 + 3];
      v.color[0] = colors[i * 4 + 0];
      v.color[1] = colors[i * 4 + 1];
      v.color[2] = colors[i * 4 + 2];
      v.color[3] = colors[i * 4 + 3];
      v.uv1[0] = uv1[i * 2 + 0];
      v.uv1[1] = uv1[i * 2 + 1];
    }

    Primitive out_prim;
    out_prim.vertex_count = static_cast<std::uint32_t>(vcount);
    std::vector<std::uint32_t> indices;
    if (prim["indices"].is_number()) {
      if (!read_accessor_indices(doc, static_cast<std::size_t>(prim["indices"].as_number()), &indices,
                                 error))
        return false;
    } else {
      indices.resize(vcount);
      for (std::size_t i = 0; i < vcount; ++i) indices[i] = static_cast<std::uint32_t>(i);
    }
    if (indices.size() % 3 != 0) {
      if (error) *error = "primitive index count is not a multiple of 3";
      return false;
    }
    for (std::uint32_t index : indices) {
      if (index >= vcount) {
        if (error) *error = "primitive index out of vertex range";
        return false;
      }
    }
    out_prim.first_index = static_cast<std::uint32_t>(out->indices.size());
    out_prim.index_count = static_cast<std::uint32_t>(indices.size());
    out->indices.reserve(out->indices.size() + indices.size());
    for (std::uint32_t index : indices) out->indices.push_back(base_vertex + index);

    out_prim.aabb_min = Vec3{doc.accessors[pos_idx].min_v[0], doc.accessors[pos_idx].min_v[1],
                             doc.accessors[pos_idx].min_v[2]};
    out_prim.aabb_max = Vec3{doc.accessors[pos_idx].max_v[0], doc.accessors[pos_idx].max_v[1],
                             doc.accessors[pos_idx].max_v[2]};

    // Resolve material + base-colour texture.
    const int gltf_mat_idx = prim["material"].is_number() ? static_cast<int>(prim["material"].as_number()) : -1;
    MeshMaterial mm;
    mm.glb_material_index = gltf_mat_idx;
    int texture_index = -1;
    if (gltf_mat_idx >= 0 && static_cast<std::size_t>(gltf_mat_idx) < gltf_materials.size()) {
      const Json& gm = gltf_materials.at(static_cast<std::size_t>(gltf_mat_idx));
      mm.name = gm.get_string("name");
      if (const MaterialDesc* lib = materials.find(mm.name)) {
        mm.desc = *lib;
      } else {
        mm.desc.name = mm.name;
        mm.desc.blend = BlendMode::Opaque;
      }
      const Json& pbr = gm["pbrMetallicRoughness"];
      const Json& bcf = pbr["baseColorFactor"];
      if (bcf.is_array() && bcf.size() >= 3) {
        mm.desc.tint.x *= static_cast<float>(bcf.at(0).as_number(1.0));
        mm.desc.tint.y *= static_cast<float>(bcf.at(1).as_number(1.0));
        mm.desc.tint.z *= static_cast<float>(bcf.at(2).as_number(1.0));
        mm.desc.tint.w *= static_cast<float>(bcf.at(3).as_number(1.0));
        if (mm.desc.tint.x != 1.0f || mm.desc.tint.y != 1.0f || mm.desc.tint.z != 1.0f ||
            mm.desc.tint.w != 1.0f) {
          mm.desc.has_tint = true;
        }
      }
      const Json& bct = pbr["baseColorTexture"];
      if (bct["index"].is_number() && gltf_textures.is_array()) {
        const std::size_t ti = static_cast<std::size_t>(bct["index"].as_number());
        if (ti < gltf_textures.size() && gltf_textures.at(ti)["source"].is_number()) {
          const int src = static_cast<int>(gltf_textures.at(ti)["source"].as_number());
          auto found = image_to_texture.find(src);
          if (found != image_to_texture.end()) {
            texture_index = found->second;
          } else if (src >= 0 && static_cast<std::size_t>(src) < gltf_images.size()) {
            const Json& img = gltf_images.at(static_cast<std::size_t>(src));
            const int bv_idx = static_cast<int>(img.get_number("bufferView", -1));
            if (bv_idx >= 0 && static_cast<std::size_t>(bv_idx) < bvs.size()) {
              const BufferView& bv = doc.views[static_cast<std::size_t>(bv_idx)];
              Texture tex;
              if (!decode_png_rgba8(doc.bin + bv.byte_offset, bv.byte_length, &tex, error)) {
                if (error) *error = "image '" + img.get_string("name") + "': " + *error;
                return false;
              }
              ++out->embedded_png_count;
              out->embedded_png_bytes += bv.byte_length;
              texture_index = static_cast<int>(out->textures.size());
              out->textures.push_back(std::move(tex));
              out->image_names.push_back(img.get_string("name"));
              image_to_texture[src] = texture_index;
            }
          }
        }
      }
    } else {
      mm.name = "<none>";
      mm.desc.name = mm.name;
    }
    mm.texture_index = texture_index;
    out_prim.material_slot = static_cast<int>(out->materials.size());
    out->materials.push_back(mm);
    out->primitives.push_back(out_prim);
  }
  return true;
}

}  // namespace dg::render::scene3d
