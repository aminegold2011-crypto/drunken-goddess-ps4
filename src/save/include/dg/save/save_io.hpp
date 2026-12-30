// File I/O helpers for the persistence layer: bounded reads, atomic
// temp+fsync+rename writes, rename replacement and existence checks.
// Paths are UTF-8 on all platforms.
#pragma once

#include <cstddef>
#include <string>

#include "dg/save/error.hpp"

namespace dg {
namespace save {

struct FileReadResult {
    ErrorCode code = ErrorCode::Ok;
    std::string bytes;
    std::string detail;

    bool ok() const { return code == ErrorCode::Ok; }
};

// Reads a whole regular file up to max_bytes. Missing paths return
// ErrorCode::NotFound; oversized/unreadable paths return ErrorCode::IoError.
FileReadResult read_file(const std::string& path, size_t max_bytes = 4 * 1024 * 1024);

// Writes bytes to "<path>.tmp" in the same directory, flushes it to stable
// storage, then atomically replaces path (MoveFileExW on Windows, rename() on
// POSIX). Parent directories are created when missing. On failure the temp
// file is removed and the previous destination is left untouched.
Result<void> atomic_write_file(const std::string& path, const std::string& bytes);

// Atomically replaces `to` with `from` (same filesystem expected).
Result<void> rename_replace(const std::string& from, const std::string& to);

// Removes a regular file; a missing file is treated as success.
Result<void> remove_file(const std::string& path);

bool path_exists(const std::string& path);

// Joins base and child with a single '/' (no normalization beyond the join).
std::string join_path(const std::string& base, const std::string& child);

}  // namespace save
}  // namespace dg
