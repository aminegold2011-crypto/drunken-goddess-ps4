// Real font resolution for the host UI harness (task p69).
//
// data/ui/font_manifest.json is the committed inventory of the 17 original
// font payloads (extracted from the shipping game's .ufont assets), the four
// composite/wrapper roles used by the UI layouts (Font_Main, Font_Heading,
// Amarante-Regular_Font, promptfont_Font, MiSans-Demibold_Font) and the
// ordered fallback stack for every supported UI culture. The original font
// files themselves stay outside the repo (default C:/dgps4-cache/analysis/fonts,
// overridable with --font-root).
//
// Each resolved stack gets its own FontStack + TextRenderer because
// GlyphAtlas keys are stack-relative (face_index is a slot in one stack).
#pragma once

#include <cstdint>
#include <memory>
#include <string>
#include <unordered_map>
#include <vector>

#include "ui/font_face.h"
#include "ui/font_stack.h"
#include "ui/render_sink.h"
#include "ui/text_renderer.h"

namespace dg::ui {

struct FontFaceInfo {
    std::string id;
    std::string stem;
    std::string asset_path;
    std::string format;
    std::string kind;
    std::string family;
    std::string style;
    std::string sha256;
    std::string source_payload;
    std::string source_asset;
    std::string residency;
    uint64_t bytes = 0;
    uint32_t glyph_count = 0;
    uint32_t cmap_codepoints = 0;
    int priority = 0;
};

struct FontStackSlot {
    std::string face_id;
    std::string origin;
    std::string load;
};

struct FontRoleInfo {
    std::string name;
    std::string kind;
    std::string source_composite;
    std::string wrapper;
    std::string default_face;
    std::vector<std::string> fallback_faces;
    // (typeface name, face id) pairs from the manifest.
    std::vector<std::pair<std::string, std::string>> default_typeface;
    std::vector<std::pair<std::string, std::string>> fallback_typeface;
};

struct FontLanguageInfo {
    std::string id;
    std::string table_code;
    std::string composite_culture;
    std::string stack_key;
    std::string smoke_text;
};

struct FontResolution {
    std::string requested_font_name;
    std::string requested_typeface;
    std::string requested_language;
    // Chosen culture column in the manifest stacks (default|en|ja|zh-Hans|zh-Hant).
    std::string stack_key;
    // "composite" | "wrapper" | "default".
    std::string resolved_kind;
    // Role name (main/heading/accent/...) for composite roles, wrapper name otherwise.
    std::string resolved_role;
    std::string stack_id;
    std::vector<FontStackSlot> slots;
    bool language_mapped_to_default = false;
    bool unknown_font_fallback = false;
    bool typeface_reordered = false;
    std::string error;
};

struct LoadedFace {
    std::string face_id;
    std::string source_payload;
    std::string full_path;
    std::string sha256_manifest;
    std::string sha256_actual;
    uint64_t bytes_manifest = 0;
    uint64_t bytes_actual = 0;
    bool hash_verified = false;
    bool loaded = false;
    std::string error;
    std::shared_ptr<FontFace> face;
};

struct FontStackInstance {
    std::string stack_id;
    FontStack stack;
    TextRenderer renderer;
    FontResolution resolution;
    std::vector<std::string> face_ids;
};

class UiFontLibrary {
public:
    UiFontLibrary() = default;
    ~UiFontLibrary();
    UiFontLibrary(const UiFontLibrary&) = delete;
    UiFontLibrary& operator=(const UiFontLibrary&) = delete;

    bool load_manifest_file(const std::string& path, std::string* error = nullptr);
    bool load_repo_manifest(const std::string& repo_root, std::string* error = nullptr);
    bool loaded() const { return loaded_; }

    void set_font_root(std::string root) { font_root_ = std::move(root); }
    const std::string& font_root() const { return font_root_; }
    static const char* default_font_root();

    // Resolves font name/typeface/language to an ordered stack description
    // without loading any font bytes.
    FontResolution describe(const std::string& font_name, const std::string& typeface,
                            const std::string& language) const;

    // Returns the cached stack instance, loading + sha256-verifying faces
    // lazily. Pointers stay valid for the lifetime of the library. Even when a
    // face fails to load the instance is returned with resolution.error set so
    // callers can report the failure; strict rendering treats it as fatal.
    FontStackInstance* acquire(const std::string& font_name, const std::string& typeface,
                               const std::string& language, std::string* error = nullptr);

    const LoadedFace* loaded_face(const std::string& face_id) const;
    const LoadedFace* find_loaded_face_by_path(const std::string& full_path) const;

    std::size_t face_count() const { return faces_.size(); }
    std::size_t role_count() const { return roles_.size(); }
    std::size_t wrapper_count() const { return wrappers_.size(); }
    std::size_t language_count() const { return languages_.size(); }
    std::size_t instance_count() const { return instances_.size(); }
    std::size_t verified_face_count() const;

    const FontFaceInfo* find_face(const std::string& id) const;
    const FontRoleInfo* find_role(const std::string& name) const;
    std::vector<const FontFaceInfo*> faces_sorted() const;
    std::vector<const FontStackInstance*> instances() const;
    const std::vector<std::string>& errors() const { return errors_; }
    const std::vector<std::string>& warnings() const { return warnings_; }

    // Destroys atlas textures of every stack renderer created on `sink`.
    void release_textures(RenderSink& sink);

private:
    std::shared_ptr<FontFace> ensure_face(const std::string& face_id, LoadedFace** out_info);
    FontStackInstance* get_or_create_instance(const FontResolution& resolution);

    bool loaded_ = false;
    std::string font_root_ = default_font_root();
    std::unordered_map<std::string, FontFaceInfo> faces_;
    std::unordered_map<std::string, FontRoleInfo> roles_;
    std::unordered_map<std::string, std::string> wrappers_;
    std::unordered_map<std::string,
                       std::unordered_map<std::string, std::vector<FontStackSlot>>>
        stacks_;
    std::vector<FontLanguageInfo> languages_;
    std::unordered_map<std::string, LoadedFace> loaded_faces_;
    std::unordered_map<std::string, std::unique_ptr<FontStackInstance>> instances_;
    std::vector<std::string> errors_;
    std::vector<std::string> warnings_;
};

}  // namespace dg::ui
