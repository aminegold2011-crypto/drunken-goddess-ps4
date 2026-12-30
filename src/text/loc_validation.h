// Whole-table validation helpers for localization data.
//
// The runtime formatter (loc_formatter.h) only validates a string when it is
// formatted. The audit below checks every translation ahead of time so that
// malformed braces or placeholder sets that drift between languages are found
// before text reaches the UI.
#pragma once

#include <cstddef>
#include <string>
#include <vector>

#include "src/text/loc_table.h"

namespace dg::text {

struct PlaceholderIssue {
  std::string key;
  std::string language;  // empty for key-level issues
  std::string kind;      // "syntax" or "mismatch"
  std::string message;

  bool operator==(const PlaceholderIssue& other) const {
    return key == other.key && language == other.language &&
           kind == other.kind && message == other.message;
  }
  bool operator!=(const PlaceholderIssue& other) const {
    return !(*this == other);
  }
};

struct PlaceholderAudit {
  // Syntax issues for one translation, then mismatch issues for translations
  // whose placeholder set differs from the key's reference language (the
  // table default language when present for the key, otherwise the first
  // language in sorted order). Ordered by key; for each key all syntax issues
  // (language order) come first, then all mismatch issues (language order).
  std::vector<PlaceholderIssue> issues;
  size_t keys_checked = 0;
  size_t values_checked = 0;
  size_t keys_with_placeholders = 0;
  size_t placeholder_occurrences = 0;
  size_t syntax_error_count = 0;
  size_t mismatch_count = 0;

  bool ok() const { return issues.empty(); }
};

// Audits every translation of every entry in `table`.
PlaceholderAudit audit_placeholders(const LocTable& table);

}  // namespace dg::text
