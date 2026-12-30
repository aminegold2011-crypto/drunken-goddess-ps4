#include "src/text/loc_error.h"

namespace dg::text {
namespace {

std::string format_loc_error(const std::string& message,
                             const std::string& source, size_t line,
                             size_t column) {
  std::string out;
  if (!source.empty()) {
    out += source;
    if (line > 0) {
      out += ':';
      out += std::to_string(line);
      if (column > 0) {
        out += ':';
        out += std::to_string(column);
      }
    }
    out += ": ";
  } else if (line > 0) {
    out += std::to_string(line);
    if (column > 0) {
      out += ':';
      out += std::to_string(column);
    }
    out += ": ";
  }
  out += message;
  return out;
}

}  // namespace

LocError::LocError(const std::string& message)
    : std::runtime_error(message) {}

LocError::LocError(const std::string& message, const std::string& source,
                   size_t line, size_t column)
    : std::runtime_error(format_loc_error(message, source, line, column)),
      source_(source),
      line_(line),
      column_(column) {}

}  // namespace dg::text
