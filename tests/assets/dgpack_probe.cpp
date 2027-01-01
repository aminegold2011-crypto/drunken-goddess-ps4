// dgpack_probe.cpp - Machine-readable cross-check probe for the C++ dgpack reader.
//
// Reads one .dgpack file through the clean-room C++ reader in src/assets/,
// decodes and CRC-checks every entry, and prints a single JSON object with the
// pack header and entry table. tools/assets/check_asset_pipeline.py uses this
// to cross-check the Python packer/parser (tools/assets/dgpack.py) against the
// independent C++ implementation on freshly generated packs. It is also run as
// a CTest smoke test by the top-level and standalone CMake projects.
//
// Usage: dgpack_probe <pack.dgpack>
// Exit codes: 0 = pack parsed and all payloads decoded, 1 = reader error,
// 2 = usage error.
#include "assets/dgpack.h"

#include <cstdint>
#include <iostream>
#include <string>
#include <string_view>
#include <vector>

namespace {

using namespace dg::assets;

std::string JsonEscape(std::string_view in) {
  static const char kHex[] = "0123456789abcdef";
  std::string out;
  out.reserve(in.size() + 8);
  for (unsigned char c : in) {
    switch (c) {
      case '"':
        out += "\\\"";
        break;
      case '\\':
        out += "\\\\";
        break;
      case '\b':
        out += "\\b";
        break;
      case '\f':
        out += "\\f";
        break;
      case '\n':
        out += "\\n";
        break;
      case '\r':
        out += "\\r";
        break;
      case '\t':
        out += "\\t";
        break;
      default:
        if (c < 0x20 || c >= 0x7F) {
          out += "\\u00";
          out += kHex[(c >> 4) & 0xF];
          out += kHex[c & 0xF];
        } else {
          out += static_cast<char>(c);
        }
        break;
    }
  }
  return out;
}

int Fail(const char* code, const std::string& message) {
  std::cout << "{\"ok\":false,\"error\":\"" << JsonEscape(code)
            << "\",\"message\":\"" << JsonEscape(message) << "\"}\n";
  return 1;
}

}  // namespace

int main(int argc, char** argv) {
  if (argc != 2 || argv[1][0] == '\0') {
    std::cerr << "usage: dgpack_probe <pack.dgpack>\n";
    return 2;
  }

  AssetPack pack;
  const Status open_status = AssetPack::open_file(argv[1], pack);
  if (!open_status.ok()) {
    return Fail(error_code_name(open_status.code), open_status.message);
  }

  const PackHeader& h = pack.header();
  std::cout << "{\"ok\":true";
  std::cout << ",\"system_zlib\":"
            << (AssetPack::built_with_system_zlib() ? "true" : "false");
  std::cout << ",\"header\":{";
  std::cout << "\"version_major\":" << h.version_major;
  std::cout << ",\"version_minor\":" << h.version_minor;
  std::cout << ",\"flags\":" << h.flags;
  std::cout << ",\"entry_count\":" << h.entry_count;
  std::cout << ",\"index_offset\":" << h.index_offset;
  std::cout << ",\"index_size\":" << h.index_size;
  std::cout << ",\"total_size\":" << h.total_size;
  std::cout << ",\"index_crc32\":" << h.index_crc32;
  std::cout << ",\"alignment\":" << h.alignment;
  std::cout << "},\"entries\":[";

  bool first = true;
  for (const AssetInfo& info : pack.entries()) {
    std::vector<uint8_t> payload;
    const Status read_status = pack.read(info, payload);
    if (!read_status.ok()) {
      return Fail(error_code_name(read_status.code), read_status.message);
    }
    if (!first) {
      std::cout << ",";
    }
    first = false;
    std::cout << "{\"path\":\"" << JsonEscape(info.path) << "\"";
    std::cout << ",\"type\":\"" << JsonEscape(asset_type_name(info.type)) << "\"";
    std::cout << ",\"compression\":\""
              << JsonEscape(compression_name(info.compression)) << "\"";
    std::cout << ",\"flags\":" << info.flags;
    std::cout << ",\"offset\":" << info.offset;
    std::cout << ",\"stored_size\":" << info.stored_size;
    std::cout << ",\"raw_size\":" << info.raw_size;
    std::cout << ",\"crc32\":" << info.crc32;
    std::cout << ",\"read_size\":" << payload.size();
    std::cout << "}";
  }
  std::cout << "]}\n";
  return 0;
}
