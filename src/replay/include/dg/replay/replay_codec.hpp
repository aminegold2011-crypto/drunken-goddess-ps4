// Binary (.dgrp) and compact JSON (.json) replay serialization (r07).
//
// Both encodings carry the exact same ReplayData model. Binary uses explicit
// little-endian fields with a body CRC-32 and end marker; JSON is strict and
// round-trips doubles/floats bit-exactly (17/9 significant digits).
#pragma once

#include <cstdint>
#include <string>
#include <string_view>
#include <vector>

#include "dg/replay/replay_types.hpp"

namespace dg::replay {

struct ReplayLoadResult {
    bool ok = false;
    ReplayData data;
    std::string error;
};

// Pure in-memory codecs. Encoding validates first; on invalid data the
// returned bytes/string are empty and *error is filled when provided.
std::vector<std::uint8_t> encode_replay_binary(const ReplayData& data,
                                               std::string* error = nullptr);
std::string encode_replay_json(const ReplayData& data, std::string* error = nullptr);

ReplayLoadResult decode_replay_binary(const std::uint8_t* data, std::size_t size);
ReplayLoadResult decode_replay_binary(const std::vector<std::uint8_t>& bytes);
ReplayLoadResult decode_replay_json(std::string_view text);

// File helpers. load_replay_file auto-detects binary (magic "DGRP") vs JSON.
// save_replay_file writes bytes with binary/std::ios::binary.
ReplayLoadResult load_replay_file(const std::string& path);
bool save_replay_file(const ReplayData& data, const std::string& path, ReplayFormat format,
                      std::string* error = nullptr);
ReplayFormat detect_replay_format(const std::vector<std::uint8_t>& bytes);

} // namespace dg::replay
