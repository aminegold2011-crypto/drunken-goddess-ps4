// Common error type for localization table loading/validation.
#pragma once

#include <cstddef>
#include <stdexcept>
#include <string>

namespace dg::text {

class LocError : public std::runtime_error {
 public:
  explicit LocError(const std::string& message);

  LocError(const std::string& message, const std::string& source, size_t line,
           size_t column);

  const std::string& source() const { return source_; }
  size_t line() const { return line_; }
  size_t column() const { return column_; }

 private:
  std::string source_;
  size_t line_ = 0;
  size_t column_ = 0;
};

}  // namespace dg::text
