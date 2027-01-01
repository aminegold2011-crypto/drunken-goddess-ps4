#include "ui/system_fonts.h"

#include <cstdlib>
#include <filesystem>
#include <system_error>

namespace dg::ui {
namespace {

std::string get_env(const char* name)
{
#ifdef _MSC_VER
    // MSVC/clang-cl deprecate getenv under /W4 -Werror; _dupenv_s is the CRT
    // equivalent and does not require _CRT_SECURE_NO_WARNINGS.
    char* buffer = nullptr;
    std::size_t length = 0;
    if (_dupenv_s(&buffer, &length, name) == 0 && buffer != nullptr) {
        std::string value(buffer);
        std::free(buffer);
        return value;
    }
    return std::string();
#else
    const char* value = std::getenv(name);
    return value ? std::string(value) : std::string();
#endif
}

void add_if_exists(std::vector<FontCandidate>& out, const std::string& path, int face_index,
                   const std::string& label)
{
    if (path.empty()) {
        return;
    }
    std::error_code ec;
    if (!std::filesystem::is_regular_file(path, ec)) {
        return;
    }
    for (const FontCandidate& existing : out) {
        if (existing.path == path && existing.face_index == face_index) {
            return;
        }
    }
    out.push_back(FontCandidate{path, face_index, label});
}

std::string windows_fonts_dir()
{
    std::string dir = get_env("WINDIR");
    if (dir.empty()) {
        dir = "C:\\Windows";
    }
    return dir + "\\Fonts\\";
}

void add_windows_fonts(std::vector<FontCandidate>& out, const std::vector<std::string>& names,
                       int face_index = 0)
{
    const std::string dir = windows_fonts_dir();
    for (const std::string& name : names) {
        add_if_exists(out, dir + name, face_index, name);
    }
}

#ifndef _WIN32
void add_unix_fonts(std::vector<FontCandidate>& out, const std::vector<std::string>& paths)
{
    for (const std::string& p : paths) {
        add_if_exists(out, p, 0, std::filesystem::path(p).filename().string());
    }
}
#endif

}  // namespace

bool file_exists(const std::string& path)
{
    std::error_code ec;
    return !path.empty() && std::filesystem::is_regular_file(path, ec);
}

SystemFontSet discover_system_fonts()
{
    SystemFontSet set;

    const std::string env_primary = get_env("DG_UI_FONT_PRIMARY");
    const std::string env_bold = get_env("DG_UI_FONT_BOLD");
    const std::string env_cjk = get_env("DG_UI_FONT_CJK");
    const std::string env_symbols = get_env("DG_UI_FONT_SYMBOLS");

    if (file_exists(env_primary)) {
        set.latin.push_back(FontCandidate{env_primary, 0, "DG_UI_FONT_PRIMARY"});
    }
    if (file_exists(env_bold)) {
        set.bold.push_back(FontCandidate{env_bold, 0, "DG_UI_FONT_BOLD"});
    }
    if (file_exists(env_cjk)) {
        set.cjk.push_back(FontCandidate{env_cjk, 0, "DG_UI_FONT_CJK"});
    }
    if (file_exists(env_symbols)) {
        set.symbols.push_back(FontCandidate{env_symbols, 0, "DG_UI_FONT_SYMBOLS"});
    }

#ifdef _WIN32
    add_windows_fonts(set.latin, {"arial.ttf", "segoeui.ttf", "tahoma.ttf", "verdana.ttf",
                                  "calibri.ttf", "consola.ttf"});
    add_windows_fonts(set.bold, {"arialbd.ttf", "segoeuib.ttf", "tahomabd.ttf", "verdanab.ttf",
                                 "calibrib.ttf"});
    add_windows_fonts(set.cjk, {"YuGothM.ttc", "msgothic.ttc", "msyh.ttc", "simsun.ttc",
                                "malgun.ttf", "meiryo.ttc"});
    add_windows_fonts(set.symbols, {"seguisym.ttf", "segoeui.ttf"});
#else
    add_unix_fonts(set.latin,
                   {"/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                    "/usr/share/fonts/dejavu/DejaVuSans.ttf",
                    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
                    "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
                    "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
                    "/usr/share/fonts/noto/NotoSans-Regular.ttf",
                    "/usr/share/fonts/TTF/DejaVuSans.ttf",
                    "/System/Library/Fonts/Supplemental/Arial.ttf",
                    "/Library/Fonts/Arial.ttf"});
    add_unix_fonts(set.bold,
                   {"/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                    "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf",
                    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
                    "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf",
                    "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
                    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
                    "/Library/Fonts/Arial Bold.ttf"});
    add_unix_fonts(set.cjk,
                   {"/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
                    "/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc",
                    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
                    "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc",
                    "/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf",
                    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
                    "/usr/share/fonts/truetype/msttcorefonts/msgothic.ttc",
                    "/usr/share/fonts/truetype/unfonts-core/UnDotum.ttf",
                    "/usr/share/fonts/truetype/vlgothic/VL-Gothic-Regular.ttf"});
    add_unix_fonts(set.symbols,
                   {"/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                    "/usr/share/fonts/dejavu/DejaVuSans.ttf",
                    "/usr/share/fonts/truetype/noto/NotoSansSymbols-Regular.ttf",
                    "/usr/share/fonts/truetype/noto/NotoSansSymbols2-Regular.ttf",
                    "/usr/share/fonts/TTF/DejaVuSans.ttf"});
    // Bounded scan of common font roots when the well-known paths missed.
    if (set.latin.empty() || set.cjk.empty()) {
        const char* roots[] = {"/usr/share/fonts", "/usr/local/share/fonts"};
        for (const char* root : roots) {
            std::error_code ec;
            if (!std::filesystem::is_directory(root, ec)) {
                continue;
            }
            std::size_t examined = 0;
            for (std::filesystem::recursive_directory_iterator it(
                     root, std::filesystem::directory_options::skip_permission_denied, ec),
                 end;
                 it != end && !ec && examined < 4000; it.increment(ec), ++examined) {
                if (!it->is_regular_file(ec)) {
                    continue;
                }
                const std::string name = it->path().filename().string();
                const std::string lower = [&] {
                    std::string s = name;
                    for (char& ch : s) {
                        if (ch >= 'A' && ch <= 'Z') {
                            ch = static_cast<char>(ch - 'A' + 'a');
                        }
                    }
                    return s;
                }();
                if (!lower.empty() && lower.back() != 'f' && lower.back() != 'c') {
                    continue;
                }
                if (lower.find(".ttf") == std::string::npos &&
                    lower.find(".ttc") == std::string::npos &&
                    lower.find(".otf") == std::string::npos) {
                    continue;
                }
                if (set.latin.empty() &&
                    (lower.find("dejavusans.ttf") != std::string::npos ||
                     lower.find("liberationsans-regular") != std::string::npos ||
                     lower.find("notosans-regular") != std::string::npos)) {
                    add_if_exists(set.latin, it->path().string(), 0, name);
                }
                if (set.cjk.empty() &&
                    (lower.find("cjk") != std::string::npos ||
                     lower.find("droidsansfallback") != std::string::npos ||
                     lower.find("wqy") != std::string::npos ||
                     lower.find("unifont") != std::string::npos)) {
                    add_if_exists(set.cjk, it->path().string(), 0, name);
                }
            }
        }
    }
#endif
    return set;
}

}  // namespace dg::ui
