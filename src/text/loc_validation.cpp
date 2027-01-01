#include "src/text/loc_validation.h"

#include <map>

#include "src/text/loc_formatter.h"

namespace dg::text {
namespace {

std::string format_set(const std::vector<std::string>& tokens) {
  if (tokens.empty()) {
    return "(none)";
  }
  std::string out;
  for (size_t i = 0; i < tokens.size(); ++i) {
    if (i > 0) {
      out += ", ";
    }
    out += tokens[i];
  }
  return out;
}

}  // namespace

PlaceholderAudit audit_placeholders(const LocTable& table) {
  PlaceholderAudit audit;
  const std::string& default_language = table.default_language();
  for (const auto& kv : table.entries()) {
    ++audit.keys_checked;
    const std::string& key = kv.first;
    std::map<std::string, std::vector<std::string>> per_language;
    bool key_has_placeholders = false;
    for (const auto& tr : kv.second.translations) {
      ++audit.values_checked;
      const std::string& language = tr.first;
      const PlaceholderScan scan = scan_placeholders(tr.second);
      audit.placeholder_occurrences += scan.occurrences;
      if (!scan.placeholders.empty()) {
        key_has_placeholders = true;
      }
      per_language.emplace(language, scan.placeholders);
      if (!scan.ok) {
        for (const std::string& error : scan.errors) {
          ++audit.syntax_error_count;
          PlaceholderIssue issue;
          issue.key = key;
          issue.language = language;
          issue.kind = "syntax";
          issue.message = error;
          audit.issues.push_back(std::move(issue));
        }
      }
    }
    if (key_has_placeholders) {
      ++audit.keys_with_placeholders;
    }
    if (per_language.empty()) {
      continue;
    }
    std::string reference_language;
    std::vector<std::string> reference_set;
    auto default_it = per_language.find(default_language);
    if (default_it != per_language.end()) {
      reference_language = default_it->first;
      reference_set = default_it->second;
    } else {
      reference_language = per_language.begin()->first;
      reference_set = per_language.begin()->second;
    }
    for (const auto& lang_kv : per_language) {
      if (lang_kv.first == reference_language) {
        continue;
      }
      if (lang_kv.second == reference_set) {
        continue;
      }
      ++audit.mismatch_count;
      PlaceholderIssue issue;
      issue.key = key;
      issue.language = lang_kv.first;
      issue.kind = "mismatch";
      issue.message = "placeholder set " + format_set(lang_kv.second) +
                      " differs from reference language \"" +
                      reference_language + "\" (" +
                      format_set(reference_set) + ")";
      audit.issues.push_back(std::move(issue));
    }
  }
  return audit;
}

}  // namespace dg::text
