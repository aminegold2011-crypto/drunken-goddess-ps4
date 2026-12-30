// Language tag normalisation and fallback-chain helpers (BCP 47 subset).
#pragma once

#include <string>
#include <string_view>
#include <vector>

namespace dg::text {

// Normalises a language tag to canonical BCP 47-like casing:
//   "ja_jp" -> "ja-JP", "zh-hans-cn" -> "zh-Hans-CN", "EN" -> "en".
// Accepts 2-8 letter primary subtags followed by 1-8 alphanumeric subtags
// separated by '-' or '_'. Returns false (leaving *out untouched) when the tag
// is malformed.
bool try_normalize_language_tag(std::string_view input, std::string* out);

// Same as above but throws LocError on malformed input.
std::string normalize_language_tag(std::string_view input);

// Returns fallback lookup candidates for an already-normalised tag, from most
// specific to least specific:
//   "zh-Hans-CN" -> ["zh-Hans-CN", "zh-Hans", "zh"]
//   "en-US"      -> ["en-US", "en"]
// Single-letter extension subtags are dropped before truncation.
std::vector<std::string> language_truncation_chain(std::string_view normalized);

}  // namespace dg::text
