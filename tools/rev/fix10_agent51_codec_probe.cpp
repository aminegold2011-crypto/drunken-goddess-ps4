// fix10 helper agent-51: differential codec probe.
//
// Reads a TSV manifest (id<TAB>mode<TAB>path) and runs the C++ save codec
// (strict and tolerant paths) on each file, printing one result line per case:
//   id<TAB>mode<TAB>status(OK|ERR)<TAB>code<TAB>out_len<TAB>fnv1a64<TAB>props<TAB>cls<TAB>detail
//
// Modes:
//   gvas_strict / gvas_tolerant   parse_gvas(tolerant_version) -> serialize_gvas
//   gd_strict / gd_tolerant       load/save_bcs_savegame_file[_tolerant]
//   sys_strict / sys_tolerant     load/save_bcs_system_save_file[_tolerant]
//   set_strict / set_tolerant     load/save_bcs_game_user_settings_file[_tolerant]
//   ini_parse                     IniDocument::parse -> serialize
//   ini_apply                     parse -> bcs_game_user_settings_from_ini
//                                 -> apply_bcs_game_user_settings_to_ini -> serialize
//
// Optional argv[2] = outdir; when non-empty and the case is OK, writes the
// re-serialized bytes to <outdir>/<id>__<mode>.bin. Pass "0" to skip dumps.
// Build with tools/rev/fix10_agent51_build_probe.sh.
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

#include "dg/save/bcs_save.hpp"
#include "dg/save/bcs_settings_ini.hpp"
#include "dg/save/gvas.hpp"
#include "dg/save/save_io.hpp"

using namespace dg::save;

namespace {

uint64_t fnv1a64(const std::string& bytes) {
    uint64_t h = 14695981039346656037ULL;
    for (unsigned char c : bytes) {
        h ^= static_cast<uint64_t>(c);
        h *= 1099511628211ULL;
    }
    return h;
}

std::string sanitize(std::string s) {
    for (char& c : s) {
        if (c == '\t' || c == '\n' || c == '\r') c = ' ';
    }
    if (s.size() > 240) s.resize(240);
    return s;
}

std::string hex64(uint64_t v) {
    char buf[32];
    std::snprintf(buf, sizeof(buf), "%016llx", static_cast<unsigned long long>(v));
    return std::string(buf);
}

bool read_file_bytes(const std::string& path, std::string& out) {
    std::ifstream in(path, std::ios::binary);
    if (!in) return false;
    std::ostringstream ss;
    ss << in.rdbuf();
    out = ss.str();
    return true;
}

struct Emit {
    std::string status = "ERR";
    std::string code;
    std::string detail;
    size_t len = 0;
    uint64_t fnv = 0;
    std::string props;
    std::string cls;
    std::string out;
};

Emit fail_emit(ErrorCode code, const std::string& msg) {
    Emit e;
    e.status = "ERR";
    e.code = error_code_name(code);
    e.detail = sanitize(msg);
    return e;
}

Emit run_mode(const std::string& mode, const std::string& path) {
    std::string bytes;
    if (!read_file_bytes(path, bytes)) {
        return fail_emit(ErrorCode::NotFound, "host could not read input file");
    }
    Emit e;
    if (mode == "gvas_strict" || mode == "gvas_tolerant") {
        GvasParseOptions opt;
        opt.tolerant_version = (mode == "gvas_tolerant");
        auto parsed = parse_gvas(bytes, opt);
        if (!parsed.ok()) return fail_emit(parsed.error().code, parsed.error().message);
        auto ser = serialize_gvas(parsed.value());
        if (!ser.ok()) return fail_emit(ser.error().code, ser.error().message);
        e.status = "OK";
        e.code = "Ok";
        e.len = ser.value().size();
        e.fnv = fnv1a64(ser.value());
        e.out = ser.take();
        e.cls = sanitize(parsed.value().class_name.text());
        e.props = std::to_string(parsed.value().properties.size());
        return e;
    }
    if (mode == "gd_strict" || mode == "gd_tolerant") {
        const bool tolerant = (mode == "gd_tolerant");
        auto file = tolerant ? load_bcs_savegame_file_tolerant(bytes)
                             : load_bcs_savegame_file(bytes);
        if (!file.ok()) return fail_emit(file.error().code, file.error().message);
        auto ser = save_bcs_savegame_file(file.value());
        if (!ser.ok()) return fail_emit(ser.error().code, ser.error().message);
        e.status = "OK";
        e.code = "Ok";
        e.len = ser.value().size();
        e.fnv = fnv1a64(ser.value());
        e.out = ser.take();
        e.cls = "BCS_SaveGame";
        e.props = std::to_string(file.value().unknown_fields.size());
        return e;
    }
    if (mode == "sys_strict" || mode == "sys_tolerant") {
        const bool tolerant = (mode == "sys_tolerant");
        auto file = tolerant ? load_bcs_system_save_file_tolerant(bytes)
                             : load_bcs_system_save_file(bytes);
        if (!file.ok()) return fail_emit(file.error().code, file.error().message);
        auto ser = save_bcs_system_save_file(file.value());
        if (!ser.ok()) return fail_emit(ser.error().code, ser.error().message);
        e.status = "OK";
        e.code = "Ok";
        e.len = ser.value().size();
        e.fnv = fnv1a64(ser.value());
        e.out = ser.take();
        e.cls = "BCS_SystemSaveGame";
        e.props = std::to_string(file.value().unknown_fields.size());
        return e;
    }
    if (mode == "set_strict" || mode == "set_tolerant") {
        const bool tolerant = (mode == "set_tolerant");
        auto file = tolerant ? load_bcs_game_user_settings_file_tolerant(bytes)
                             : load_bcs_game_user_settings_file(bytes);
        if (!file.ok()) return fail_emit(file.error().code, file.error().message);
        auto ser = save_bcs_game_user_settings_file(file.value());
        if (!ser.ok()) return fail_emit(ser.error().code, ser.error().message);
        e.status = "OK";
        e.code = "Ok";
        e.len = ser.value().size();
        e.fnv = fnv1a64(ser.value());
        e.out = ser.take();
        e.cls = "BCS_GameUserSettings";
        e.props = std::to_string(file.value().unknown_fields.size());
        return e;
    }
    if (mode == "ini_parse" || mode == "ini_apply") {
        auto doc = IniDocument::parse(bytes);
        if (!doc.ok()) return fail_emit(doc.error().code, doc.error().message);
        if (mode == "ini_apply") {
            std::vector<std::string> unknown;
            auto settings = bcs_game_user_settings_from_ini(doc.value(), &unknown);
            if (!settings.ok()) return fail_emit(settings.error().code, settings.error().message);
            auto applied = apply_bcs_game_user_settings_to_ini(doc.value(), settings.value(), true);
            if (!applied.ok()) return fail_emit(applied.error().code, applied.error().message);
            e.props = std::to_string(unknown.size());
        } else {
            e.props = std::to_string(doc.value().section_count());
        }
        std::string ser = doc.value().serialize();
        e.status = "OK";
        e.code = "Ok";
        e.len = ser.size();
        e.fnv = fnv1a64(ser);
        e.out = ser;
        return e;
    }
    return fail_emit(ErrorCode::ValidationFailed, "unknown mode: " + mode);
}

}  // namespace

int main(int argc, char** argv) {
    if (argc < 2) {
        std::fprintf(stderr, "usage: %s manifest.tsv [start_index]\n", argv[0]);
        return 2;
    }
    const std::string manifest_path = argv[1];
    long start = 0;
    if (argc >= 3) start = std::strtol(argv[2], nullptr, 10);
    const std::string out_dir = (argc >= 4) ? argv[3] : "";
    if (!out_dir.empty()) {
        // Caller is expected to have created out_dir.
    }
    std::ifstream in(manifest_path);
    if (!in) {
        std::fprintf(stderr, "cannot open manifest %s\n", manifest_path.c_str());
        return 2;
    }
    std::string line;
    long idx = 0;
    while (std::getline(in, line)) {
        if (!line.empty() && line.back() == '\r') line.pop_back();
        if (line.empty()) continue;
        const long cur = idx++;
        if (cur < start) continue;
        const size_t t1 = line.find('\t');
        const size_t t2 = (t1 == std::string::npos) ? std::string::npos : line.find('\t', t1 + 1);
        if (t1 == std::string::npos || t2 == std::string::npos) {
            std::printf("%ld\t?\tERR\tManifest\t0\t%016llx\t0\t\tbad manifest line\n", cur,
                        0ULL);
            std::fflush(stdout);
            continue;
        }
        const std::string id = line.substr(0, t1);
        const std::string mode = line.substr(t1 + 1, t2 - t1 - 1);
        const std::string path = line.substr(t2 + 1);
        Emit e;
        try {
            e = run_mode(mode, path);
        } catch (const std::exception& ex) {
            e = fail_emit(ErrorCode::ParseError, std::string("CPP-EXCEPTION: ") + ex.what());
        } catch (...) {
            e = fail_emit(ErrorCode::ParseError, "CPP-EXCEPTION: unknown");
        }
        if (!out_dir.empty() && e.status == "OK") {
            const std::string opath = out_dir + "/" + id + "__" + mode + ".bin";
            std::ofstream ofs(opath, std::ios::binary);
            ofs.write(e.out.data(), static_cast<std::streamsize>(e.out.size()));
        }
        std::printf("%s\t%s\t%s\t%s\t%zu\t%s\t%s\t%s\t%s\n", id.c_str(), mode.c_str(),
                    e.status.c_str(), e.code.c_str(), e.len, hex64(e.fnv).c_str(),
                    e.props.c_str(), e.cls.c_str(), e.detail.c_str());
        std::fflush(stdout);
    }
    return 0;
}
