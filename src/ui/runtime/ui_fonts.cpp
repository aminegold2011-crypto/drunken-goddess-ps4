#include "ui/runtime/ui_fonts.h"

#include <algorithm>
#include <cctype>

#include "ui/runtime/ui_json.h"
#include "ui/runtime/ui_sha256.h"

namespace dg::ui {

namespace {

std::string lower_ascii(std::string s)
{
    for (char& c : s) {
        c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
    }
    return s;
}

std::string join_path(const std::string& a, const std::string& b)
{
    if (a.empty()) {
        return b;
    }
    if (b.empty()) {
        return a;
    }
    if (a.back() == '/' || a.back() == '\\') {
        return a + b;
    }
    return a + "/" + b;
}

void parse_typeface_list(const JsonValue* arr,
                         std::vector<std::pair<std::string, std::string>>* out)
{
    if (!arr || !arr->is_array()) {
        return;
    }
    for (const JsonValue& item : arr->array_items) {
        if (!item.is_object()) {
            continue;
        }
        const std::string name = item.get_string("name");
        std::string face = item.get_string("face");
        if (face.empty()) {
            face = item.get_string("face_id");
        }
        if (!name.empty() && !face.empty()) {
            out->emplace_back(name, face);
        }
    }
}

}  // namespace

UiFontLibrary::~UiFontLibrary() = default;

const char* UiFontLibrary::default_font_root()
{
    return "C:/dgps4-cache/analysis/fonts";
}

bool UiFontLibrary::load_repo_manifest(const std::string& repo_root, std::string* error)
{
    return load_manifest_file(join_path(repo_root, "data/ui/font_manifest.json"), error);
}

bool UiFontLibrary::load_manifest_file(const std::string& path, std::string* error)
{
    JsonValue doc;
    std::string err;
    if (!load_json_file(path, &doc, &err)) {
        if (error) {
            *error = err;
        }
        return false;
    }
    if (!doc.is_object()) {
        if (error) {
            *error = path + ": font manifest is not an object";
        }
        return false;
    }
    faces_.clear();
    roles_.clear();
    wrappers_.clear();
    stacks_.clear();
    languages_.clear();
    loaded_faces_.clear();
    instances_.clear();
    errors_.clear();
    warnings_.clear();
    loaded_ = false;

    if (const JsonValue* jf = doc.find("faces")) {
        if (jf->is_object()) {
            for (const auto& kv : jf->object_items) {
                if (!kv.second.is_object()) {
                    continue;
                }
                const JsonValue& f = kv.second;
                FontFaceInfo info;
                info.id = kv.first;
                info.stem = f.get_string("stem");
                info.asset_path = f.get_string("asset_path");
                info.format = f.get_string("format");
                info.kind = f.get_string("kind");
                info.family = f.get_string("family");
                info.style = f.get_string("style");
                info.sha256 = f.get_string("sha256");
                info.source_payload = f.get_string("source_payload");
                info.source_asset = f.get_string("source_asset");
                info.residency = f.get_string("residency");
                info.bytes = static_cast<uint64_t>(std::max(0.0, f.get_number("bytes", 0.0)));
                info.glyph_count = static_cast<uint32_t>(std::max(0, f.get_int("glyph_count", 0)));
                info.cmap_codepoints =
                    static_cast<uint32_t>(std::max(0, f.get_int("cmap_codepoints", 0)));
                info.priority = f.get_int("priority", 0);
                if (info.source_payload.empty()) {
                    warnings_.push_back("font face " + info.id + ": missing source_payload");
                }
                faces_[info.id] = info;
            }
        }
    }

    if (const JsonValue* jr = doc.find("roles")) {
        if (jr->is_object()) {
            for (const auto& kv : jr->object_items) {
                if (!kv.second.is_object()) {
                    continue;
                }
                const JsonValue& r = kv.second;
                FontRoleInfo info;
                info.name = kv.first;
                info.kind = r.get_string("kind");
                info.source_composite = r.get_string("source_composite");
                info.wrapper = r.get_string("wrapper");
                info.default_face = r.get_string("default_face");
                if (const JsonValue* fb = r.find("fallback_faces")) {
                    if (fb->is_array()) {
                        for (const JsonValue& f : fb->array_items) {
                            if (f.is_string()) {
                                info.fallback_faces.push_back(f.string_value);
                            }
                        }
                    }
                }
                parse_typeface_list(r.find("default_typeface"), &info.default_typeface);
                parse_typeface_list(r.find("fallback_typeface"), &info.fallback_typeface);
                roles_[info.name] = std::move(info);
            }
        }
    }

    if (const JsonValue* jw = doc.find("wrappers")) {
        if (jw->is_object()) {
            for (const auto& kv : jw->object_items) {
                if (kv.second.is_string()) {
                    wrappers_[kv.first] = kv.second.string_value;
                } else if (kv.second.is_object()) {
                    std::string face = kv.second.get_string("face");
                    if (face.empty()) {
                        face = kv.second.get_string("face_id");
                    }
                    if (face.empty()) {
                        face = kv.second.get_string("default_face");
                    }
                    if (!face.empty()) {
                        wrappers_[kv.first] = face;
                    }
                }
            }
        }
    }

    if (const JsonValue* js = doc.find("stacks")) {
        if (js->is_object()) {
            for (const auto& rkv : js->object_items) {
                if (!rkv.second.is_object()) {
                    continue;
                }
                auto& cultures = stacks_[rkv.first];
                for (const auto& ckv : rkv.second.object_items) {
                    if (!ckv.second.is_array()) {
                        continue;
                    }
                    std::vector<FontStackSlot> slots;
                    for (const JsonValue& item : ckv.second.array_items) {
                        if (!item.is_object()) {
                            continue;
                        }
                        FontStackSlot slot;
                        slot.face_id = item.get_string("face");
                        slot.origin = item.get_string("origin");
                        slot.load = item.get_string("load");
                        if (!slot.face_id.empty()) {
                            slots.push_back(std::move(slot));
                        }
                    }
                    cultures[ckv.first] = std::move(slots);
                }
            }
        }
    }

    if (const JsonValue* jl = doc.find("languages")) {
        if (jl->is_array()) {
            for (const JsonValue& item : jl->array_items) {
                if (!item.is_object()) {
                    continue;
                }
                FontLanguageInfo lang;
                lang.id = item.get_string("id");
                lang.table_code = item.get_string("table_code");
                lang.composite_culture = item.get_string("composite_culture");
                lang.stack_key = item.get_string("stack_key", "default");
                lang.smoke_text = item.get_string("smoke_text");
                if (!lang.stack_key.empty()) {
                    languages_.push_back(std::move(lang));
                }
            }
        }
    }

    if (faces_.empty() || stacks_.empty()) {
        if (error) {
            *error = path + ": font manifest has no faces/stacks";
        }
        return false;
    }
    loaded_ = true;
    return true;
}

const FontFaceInfo* UiFontLibrary::find_face(const std::string& id) const
{
    const auto it = faces_.find(id);
    return it == faces_.end() ? nullptr : &it->second;
}

const FontRoleInfo* UiFontLibrary::find_role(const std::string& name) const
{
    const auto it = roles_.find(name);
    return it == roles_.end() ? nullptr : &it->second;
}

std::vector<const FontFaceInfo*> UiFontLibrary::faces_sorted() const
{
    std::vector<const FontFaceInfo*> out;
    out.reserve(faces_.size());
    for (const auto& kv : faces_) {
        out.push_back(&kv.second);
    }
    std::sort(out.begin(), out.end(),
              [](const FontFaceInfo* a, const FontFaceInfo* b) { return a->id < b->id; });
    return out;
}

FontResolution UiFontLibrary::describe(const std::string& font_name,
                                       const std::string& typeface,
                                       const std::string& language) const
{
    FontResolution res;
    res.requested_font_name = font_name;
    res.requested_typeface = typeface;
    res.requested_language = language;

    // Normalize the requested language to a manifest stack culture.
    std::string stack_key = "default";
    const std::string req_lower = lower_ascii(language);
    if (!language.empty()) {
        bool matched_language = false;
        for (const FontLanguageInfo& lang : languages_) {
            if (lower_ascii(lang.id) == req_lower || lower_ascii(lang.table_code) == req_lower) {
                stack_key = lang.stack_key.empty() ? "default" : lang.stack_key;
                matched_language = true;
                break;
            }
        }
        if (!matched_language) {
            // Accept culture column names directly ("en", "ja", "zh-Hans",
            // "zh-Hant", "default") even if a manifest omits the language row.
            for (const auto& rkv : stacks_) {
                for (const auto& ckv : rkv.second) {
                    if (lower_ascii(ckv.first) == req_lower) {
                        stack_key = ckv.first;
                        matched_language = true;
                        break;
                    }
                }
                if (matched_language) {
                    break;
                }
            }
        }
    } else {
        stack_key = "default";
    }
    res.stack_key = stack_key;
    res.language_mapped_to_default = (stack_key == "default");

    // Resolve the font name to a composite role, a wrapper face, or the
    // default composite (Font_Main) with a recorded fallback.
    const FontRoleInfo* role = nullptr;
    std::string wrapper_name;
    std::string wrapper_face;
    if (font_name.empty()) {
        role = find_role("main");
        res.unknown_font_fallback = role == nullptr;
    } else {
        for (const auto& kv : roles_) {
            if (kv.second.source_composite == font_name) {
                role = &kv.second;
                break;
            }
        }
        if (!role) {
            for (const auto& kv : roles_) {
                if (kv.second.wrapper == font_name || kv.first == font_name) {
                    wrapper_name = kv.second.wrapper.empty() ? kv.first : kv.second.wrapper;
                    wrapper_face = kv.second.default_face;
                    break;
                }
            }
        }
        if (!role && wrapper_name.empty()) {
            const auto wit = wrappers_.find(font_name);
            if (wit != wrappers_.end()) {
                wrapper_name = font_name;
                wrapper_face = wit->second;
            }
        }
        if (!role && wrapper_name.empty()) {
            // Unknown FName: fall back to the main composite and flag it.
            role = find_role("main");
            res.unknown_font_fallback = true;
        }
    }

    if (!wrapper_name.empty()) {
        if (wrapper_face.empty()) {
            const auto wit = wrappers_.find(wrapper_name);
            if (wit != wrappers_.end()) {
                wrapper_face = wit->second;
            }
        }
        if (wrapper_face.empty()) {
            res.error = "wrapper font has no face: " + wrapper_name;
            return res;
        }
        res.resolved_kind = "wrapper";
        res.resolved_role = wrapper_name;
        res.stack_id = "wrapper:" + wrapper_name;
        FontStackSlot slot;
        slot.face_id = wrapper_face;
        slot.origin = "wrapper";
        slot.load = "ondemand";
        res.slots.push_back(slot);
        return res;
    }

    if (!role) {
        res.error = "font manifest has no main composite role";
        return res;
    }
    res.resolved_kind = "composite";
    res.resolved_role = role->name;

    // Culture column with fallback to the default stack.
    const auto sit = stacks_.find(role->name);
    if (sit == stacks_.end() || sit->second.empty()) {
        res.error = "font role has no stack: " + role->name;
        return res;
    }
    const auto cit = sit->second.find(stack_key);
    if (cit != sit->second.end() && !cit->second.empty()) {
        res.slots = cit->second;
    } else {
        const auto dit = sit->second.find("default");
        if (dit == sit->second.end()) {
            res.error = "font role has no default stack: " + role->name;
            return res;
        }
        res.slots = dit->second;
        res.stack_key = "default";
        res.language_mapped_to_default = true;
    }

    // Typeface overrides: "Default"/"Main"/"None" map to the head of the
    // culture stack; a named fallback typeface (SC/JA/...) is moved to front.
    const std::string tf = typeface;
    if (!tf.empty() && tf != "Default" && tf != "Main" && tf != "None" &&
        tf != "default" && tf != "main" && tf != "none") {
        std::string face;
        for (const auto& kv : role->default_typeface) {
            if (kv.first == tf) {
                face = kv.second;
                break;
            }
        }
        if (face.empty()) {
            for (const auto& kv : role->fallback_typeface) {
                if (kv.first == tf) {
                    face = kv.second;
                    break;
                }
            }
        }
        if (!face.empty() && !res.slots.empty() && res.slots.front().face_id != face) {
            auto it = std::find_if(res.slots.begin(), res.slots.end(),
                                   [&](const FontStackSlot& s) { return s.face_id == face; });
            if (it != res.slots.end()) {
                FontStackSlot slot = *it;
                res.slots.erase(it);
                slot.origin = "typeface_override";
                res.slots.insert(res.slots.begin(), slot);
            } else {
                FontStackSlot slot;
                slot.face_id = face;
                slot.origin = "typeface_override";
                slot.load = "ondemand";
                res.slots.insert(res.slots.begin(), slot);
            }
            res.typeface_reordered = true;
        }
    }

    res.stack_id = "role:" + role->name + ":" + res.stack_key;
    if (res.typeface_reordered) {
        res.stack_id += ":tf=" + tf;
    }
    if (res.unknown_font_fallback) {
        res.stack_id += ":fallback";
    }
    return res;
}

std::shared_ptr<FontFace> UiFontLibrary::ensure_face(const std::string& face_id,
                                                     LoadedFace** out_info)
{
    auto it = loaded_faces_.find(face_id);
    if (it != loaded_faces_.end()) {
        if (out_info) {
            *out_info = &it->second;
        }
        return it->second.face;
    }
    LoadedFace info;
    info.face_id = face_id;
    const FontFaceInfo* fi = find_face(face_id);
    if (!fi) {
        info.error = "font face not in manifest: " + face_id;
        errors_.push_back(info.error);
        auto inserted = loaded_faces_.emplace(face_id, std::move(info));
        if (out_info) {
            *out_info = &inserted.first->second;
        }
        return nullptr;
    }
    info.source_payload = fi->source_payload;
    info.sha256_manifest = fi->sha256;
    info.bytes_manifest = fi->bytes;
    info.full_path = join_path(font_root_, fi->source_payload);
    std::vector<uint8_t> bytes;
    if (!read_file_bytes(info.full_path, &bytes) || bytes.empty()) {
        info.error = "font file missing/unreadable: " + info.full_path;
        errors_.push_back(info.error);
        auto inserted = loaded_faces_.emplace(face_id, std::move(info));
        if (out_info) {
            *out_info = &inserted.first->second;
        }
        return nullptr;
    }
    info.bytes_actual = static_cast<uint64_t>(bytes.size());
    info.sha256_actual = sha256_hex(bytes);
    if (!info.sha256_manifest.empty() && info.sha256_actual != info.sha256_manifest) {
        info.error = "font sha256 mismatch for " + face_id + " (" + info.full_path +
                     "): manifest " + info.sha256_manifest + " actual " + info.sha256_actual;
        errors_.push_back(info.error);
        auto inserted = loaded_faces_.emplace(face_id, std::move(info));
        if (out_info) {
            *out_info = &inserted.first->second;
        }
        return nullptr;
    }
    if (info.bytes_manifest > 0 && info.bytes_actual != info.bytes_manifest) {
        info.error = "font byte size mismatch for " + face_id + ": manifest " +
                     std::to_string(info.bytes_manifest) + " actual " +
                     std::to_string(info.bytes_actual);
        errors_.push_back(info.error);
        auto inserted = loaded_faces_.emplace(face_id, std::move(info));
        if (out_info) {
            *out_info = &inserted.first->second;
        }
        return nullptr;
    }
    info.hash_verified = true;
    std::string parse_error;
    info.face = FontFace::from_memory(std::move(bytes), 0, face_id, &parse_error);
    if (!info.face) {
        info.error = "font parse failed for " + face_id + " (" + info.full_path + "): " +
                     parse_error;
        errors_.push_back(info.error);
    } else {
        info.loaded = true;
    }
    auto inserted = loaded_faces_.emplace(face_id, std::move(info));
    if (out_info) {
        *out_info = &inserted.first->second;
    }
    return inserted.first->second.face;
}

FontStackInstance* UiFontLibrary::get_or_create_instance(const FontResolution& resolution)
{
    const auto existing = instances_.find(resolution.stack_id);
    if (existing != instances_.end()) {
        return existing->second.get();
    }
    auto inst = std::make_unique<FontStackInstance>();
    inst->stack_id = resolution.stack_id;
    inst->resolution = resolution;
    std::vector<std::string> slot_errors;
    for (const FontStackSlot& slot : resolution.slots) {
        LoadedFace* info = nullptr;
        std::shared_ptr<FontFace> face = ensure_face(slot.face_id, &info);
        if (!face) {
            const std::string why = info && !info->error.empty()
                                        ? info->error
                                        : ("font face unavailable: " + slot.face_id);
            slot_errors.push_back(why);
            continue;
        }
        inst->face_ids.push_back(slot.face_id);
        inst->stack.add_face(face, slot.face_id);
    }
    if (!slot_errors.empty()) {
        std::string joined;
        for (const std::string& e : slot_errors) {
            if (!joined.empty()) {
                joined += "; ";
            }
            joined += e;
        }
        inst->resolution.error = joined;
    }
    FontStackInstance* ptr = inst.get();
    instances_.emplace(resolution.stack_id, std::move(inst));
    return ptr;
}

FontStackInstance* UiFontLibrary::acquire(const std::string& font_name,
                                          const std::string& typeface,
                                          const std::string& language, std::string* error)
{
    if (!loaded_) {
        if (error) {
            *error = "font manifest not loaded";
        }
        return nullptr;
    }
    const FontResolution res = describe(font_name, typeface, language);
    if (!res.error.empty() && res.slots.empty()) {
        if (error) {
            *error = res.error;
        }
        return nullptr;
    }
    FontStackInstance* inst = get_or_create_instance(res);
    if (error && !inst->resolution.error.empty()) {
        *error = inst->resolution.error;
    }
    return inst;
}

const LoadedFace* UiFontLibrary::loaded_face(const std::string& face_id) const
{
    const auto it = loaded_faces_.find(face_id);
    return it == loaded_faces_.end() ? nullptr : &it->second;
}

const LoadedFace* UiFontLibrary::find_loaded_face_by_path(const std::string& full_path) const
{
    for (const auto& kv : loaded_faces_) {
        if (kv.second.full_path == full_path) {
            return &kv.second;
        }
    }
    return nullptr;
}

std::size_t UiFontLibrary::verified_face_count() const
{
    std::size_t n = 0;
    for (const auto& kv : loaded_faces_) {
        if (kv.second.hash_verified && kv.second.loaded) {
            ++n;
        }
    }
    return n;
}

std::vector<const FontStackInstance*> UiFontLibrary::instances() const
{
    std::vector<const FontStackInstance*> out;
    out.reserve(instances_.size());
    for (const auto& kv : instances_) {
        out.push_back(kv.second.get());
    }
    std::sort(out.begin(), out.end(), [](const FontStackInstance* a, const FontStackInstance* b) {
        return a->stack_id < b->stack_id;
    });
    return out;
}

void UiFontLibrary::release_textures(RenderSink& sink)
{
    for (auto& kv : instances_) {
        kv.second->renderer.release_textures(sink);
    }
}

}  // namespace dg::ui
