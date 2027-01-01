#include "dg/save/save_io.hpp"

#include <algorithm>
#include <cerrno>
#include <climits>
#include <cstdio>
#include <cstring>
#include <vector>

#ifdef _WIN32
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#else
#include <dirent.h>
#include <fcntl.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <unistd.h>
#endif

namespace dg {
namespace save {

namespace {

enum class DirState { Missing, Directory, Error };

std::string parent_of(const std::string& path) {
    size_t pos = path.find_last_of("/\\");
    if (pos == std::string::npos) return std::string();
    if (pos == 0) return path.substr(0, 1);
    std::string parent = path.substr(0, pos);
    if (parent.size() == 2 && parent[1] == ':') {
        parent.push_back(path[pos]);  // keep "C:/" or "C:\" as drive root
    }
    return parent;
}

#ifdef _WIN32

bool utf8_to_wide(const std::string& s, std::wstring& out) {
    out.clear();
    if (s.empty()) return true;
    if (s.size() > static_cast<size_t>(INT_MAX)) return false;
    int needed = MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, s.data(),
                                     static_cast<int>(s.size()), nullptr, 0);
    if (needed <= 0) return false;
    out.resize(static_cast<size_t>(needed));
    int written = MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, s.data(),
                                      static_cast<int>(s.size()), &out[0], needed);
    return written == needed;
}

std::string win_error(const std::string& what, DWORD code) {
    return what + " (Win32 error " + std::to_string(static_cast<unsigned long>(code)) + ")";
}

bool wide_to_utf8(const std::wstring& w, std::string& out) {
    out.clear();
    if (w.empty()) return true;
    if (w.size() > static_cast<size_t>(INT_MAX)) return false;
    int needed = WideCharToMultiByte(CP_UTF8, 0, w.data(), static_cast<int>(w.size()),
                                     nullptr, 0, nullptr, nullptr);
    if (needed <= 0) return false;
    out.resize(static_cast<size_t>(needed));
    int written = WideCharToMultiByte(CP_UTF8, 0, w.data(), static_cast<int>(w.size()),
                                      &out[0], needed, nullptr, nullptr);
    return written == needed;
}

DirState query_directory(const std::string& dir, std::string& detail) {
    std::wstring wdir;
    if (!utf8_to_wide(dir, wdir)) {
        detail = "path is not valid UTF-8: " + dir;
        return DirState::Error;
    }
    DWORD attrs = GetFileAttributesW(wdir.c_str());
    if (attrs == INVALID_FILE_ATTRIBUTES) {
        DWORD e = GetLastError();
        if (e == ERROR_FILE_NOT_FOUND || e == ERROR_PATH_NOT_FOUND) {
            return DirState::Missing;
        }
        detail = win_error("GetFileAttributesW failed: " + dir, e);
        return DirState::Error;
    }
    if (attrs & FILE_ATTRIBUTE_DIRECTORY) return DirState::Directory;
    detail = "path exists and is not a directory: " + dir;
    return DirState::Error;
}

bool create_directory(const std::string& dir, std::string& detail) {
    std::wstring wdir;
    if (!utf8_to_wide(dir, wdir)) {
        detail = "path is not valid UTF-8: " + dir;
        return false;
    }
    if (CreateDirectoryW(wdir.c_str(), nullptr)) return true;
    DWORD e = GetLastError();
    if (e == ERROR_ALREADY_EXISTS) return true;
    detail = win_error("CreateDirectoryW failed: " + dir, e);
    return false;
}

#else

std::string posix_error(const std::string& what, int code) {
    return what + ": " + std::strerror(code);
}

DirState query_directory(const std::string& dir, std::string& detail) {
    struct stat st;
    if (::stat(dir.c_str(), &st) == 0) {
        if (S_ISDIR(st.st_mode)) return DirState::Directory;
        detail = "path exists and is not a directory: " + dir;
        return DirState::Error;
    }
    int e = errno;
    if (e == ENOENT || e == ENOTDIR) return DirState::Missing;
    detail = posix_error("stat failed: " + dir, e);
    return DirState::Error;
}

bool create_directory(const std::string& dir, std::string& detail) {
    if (::mkdir(dir.c_str(), 0755) == 0) return true;
    int e = errno;
    if (e == EEXIST) return true;
    detail = posix_error("mkdir failed: " + dir, e);
    return false;
}

#endif

bool ensure_directory_tree(const std::string& dir, std::string& detail) {
    if (dir.empty()) return true;
    DirState state = query_directory(dir, detail);
    if (state == DirState::Directory) return true;
    if (state == DirState::Error) return false;

    std::string d = dir;
    while (d.size() > 1 && (d.back() == '/' || d.back() == '\\')) {
        if (d.size() == 3 && d[1] == ':') break;  // drive root "C:\" or "C:/"
        d.pop_back();
    }
    if (d != dir) {
        state = query_directory(d, detail);
        if (state == DirState::Directory) return true;
        if (state == DirState::Error) return false;
    }

    size_t pos = d.find_last_of("/\\");
    if (pos != std::string::npos && pos > 0) {
        std::string parent = d.substr(0, pos);
        if (parent.size() == 2 && parent[1] == ':') parent.push_back(d[pos]);
        if (!ensure_directory_tree(parent, detail)) return false;
    }

    if (!create_directory(d, detail)) {
        DirState again = query_directory(d, detail);
        if (again == DirState::Directory) return true;
        return false;
    }
    return true;
}

bool ensure_parent_directory(const std::string& path, std::string& detail) {
    std::string parent = parent_of(path);
    if (parent.empty()) return true;
    return ensure_directory_tree(parent, detail);
}

}  // namespace

FileReadResult read_file(const std::string& path, size_t max_bytes) {
    FileReadResult result;
    if (path.empty()) {
        result.code = ErrorCode::IoError;
        result.detail = "empty path";
        return result;
    }

#ifdef _WIN32
    std::wstring wpath;
    if (!utf8_to_wide(path, wpath)) {
        result.code = ErrorCode::IoError;
        result.detail = "path is not valid UTF-8: " + path;
        return result;
    }
    HANDLE h = CreateFileW(wpath.c_str(), GENERIC_READ,
                           FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE, nullptr,
                           OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, nullptr);
    if (h == INVALID_HANDLE_VALUE) {
        DWORD e = GetLastError();
        if (e == ERROR_FILE_NOT_FOUND || e == ERROR_PATH_NOT_FOUND) {
            result.code = ErrorCode::NotFound;
            result.detail = "file not found: " + path;
        } else {
            result.code = ErrorCode::IoError;
            result.detail = win_error("open failed: " + path, e);
        }
        return result;
    }
    LARGE_INTEGER size;
    if (!GetFileSizeEx(h, &size)) {
        DWORD e = GetLastError();
        CloseHandle(h);
        result.code = ErrorCode::IoError;
        result.detail = win_error("GetFileSizeEx failed: " + path, e);
        return result;
    }
    if (size.QuadPart < 0 ||
        static_cast<unsigned long long>(size.QuadPart) > static_cast<unsigned long long>(max_bytes)) {
        CloseHandle(h);
        result.code = ErrorCode::IoError;
        result.detail = "file exceeds maximum allowed size (" + std::to_string(max_bytes) +
                        " bytes): " + path;
        return result;
    }
    result.bytes.resize(static_cast<size_t>(size.QuadPart));
    size_t total = 0;
    while (total < result.bytes.size()) {
        size_t remaining = result.bytes.size() - total;
        DWORD chunk = static_cast<DWORD>(remaining > (1u << 30) ? (1u << 30) : remaining);
        DWORD got = 0;
        if (!ReadFile(h, &result.bytes[total], chunk, &got, nullptr)) {
            DWORD e = GetLastError();
            CloseHandle(h);
            result.bytes.clear();
            result.code = ErrorCode::IoError;
            result.detail = win_error("ReadFile failed: " + path, e);
            return result;
        }
        if (got == 0) break;
        total += got;
    }
    CloseHandle(h);
    result.bytes.resize(total);
    result.code = ErrorCode::Ok;
    return result;
#else
    int fd = ::open(path.c_str(), O_RDONLY);
    if (fd < 0) {
        int e = errno;
        if (e == ENOENT || e == ENOTDIR) {
            result.code = ErrorCode::NotFound;
            result.detail = "file not found: " + path;
        } else {
            result.code = ErrorCode::IoError;
            result.detail = posix_error("open failed: " + path, e);
        }
        return result;
    }
    struct stat st;
    if (::fstat(fd, &st) != 0) {
        int e = errno;
        ::close(fd);
        result.code = ErrorCode::IoError;
        result.detail = posix_error("fstat failed: " + path, e);
        return result;
    }
    if (st.st_size < 0 || static_cast<unsigned long long>(st.st_size) >
                              static_cast<unsigned long long>(max_bytes)) {
        ::close(fd);
        result.code = ErrorCode::IoError;
        result.detail = "file exceeds maximum allowed size (" + std::to_string(max_bytes) +
                        " bytes): " + path;
        return result;
    }
    result.bytes.resize(static_cast<size_t>(st.st_size));
    size_t total = 0;
    while (total < result.bytes.size()) {
        ssize_t got = ::read(fd, &result.bytes[total], result.bytes.size() - total);
        if (got < 0) {
            if (errno == EINTR) continue;
            int e = errno;
            ::close(fd);
            result.bytes.clear();
            result.code = ErrorCode::IoError;
            result.detail = posix_error("read failed: " + path, e);
            return result;
        }
        if (got == 0) break;
        total += static_cast<size_t>(got);
    }
    ::close(fd);
    result.bytes.resize(total);
    result.code = ErrorCode::Ok;
    return result;
#endif
}

Result<void> atomic_write_file(const std::string& path, const std::string& bytes) {
    if (path.empty()) {
        return Result<void>::failure(ErrorCode::IoError, "atomic_write_file: empty path");
    }
    std::string dir_detail;
    if (!ensure_parent_directory(path, dir_detail)) {
        return Result<void>::failure(ErrorCode::IoError, "atomic_write_file: " + dir_detail);
    }
    const std::string tmp = path + ".tmp";

#ifdef _WIN32
    std::wstring wdest;
    std::wstring wtmp;
    if (!utf8_to_wide(path, wdest) || !utf8_to_wide(tmp, wtmp)) {
        return Result<void>::failure(ErrorCode::IoError,
                                     "atomic_write_file: path is not valid UTF-8: " + path);
    }
    HANDLE h = CreateFileW(wtmp.c_str(), GENERIC_WRITE, 0, nullptr, CREATE_ALWAYS,
                           FILE_ATTRIBUTE_NORMAL, nullptr);
    if (h == INVALID_HANDLE_VALUE) {
        DWORD e = GetLastError();
        return Result<void>::failure(ErrorCode::IoError,
                                     win_error("atomic_write_file: open temp failed: " + tmp, e));
    }
    size_t total = 0;
    while (total < bytes.size()) {
        size_t remaining = bytes.size() - total;
        DWORD chunk = static_cast<DWORD>(remaining > (1u << 30) ? (1u << 30) : remaining);
        DWORD wrote = 0;
        if (!WriteFile(h, bytes.data() + total, chunk, &wrote, nullptr) || wrote == 0) {
            DWORD e = GetLastError();
            CloseHandle(h);
            DeleteFileW(wtmp.c_str());
            return Result<void>::failure(ErrorCode::IoError,
                                         win_error("atomic_write_file: write temp failed: " + tmp, e));
        }
        total += wrote;
    }
    if (!FlushFileBuffers(h)) {
        DWORD e = GetLastError();
        CloseHandle(h);
        DeleteFileW(wtmp.c_str());
        return Result<void>::failure(ErrorCode::IoError,
                                     win_error("atomic_write_file: flush temp failed: " + tmp, e));
    }
    if (!CloseHandle(h)) {
        DWORD e = GetLastError();
        DeleteFileW(wtmp.c_str());
        return Result<void>::failure(ErrorCode::IoError,
                                     win_error("atomic_write_file: close temp failed: " + tmp, e));
    }
    if (!MoveFileExW(wtmp.c_str(), wdest.c_str(),
                     MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH)) {
        DWORD e = GetLastError();
        DeleteFileW(wtmp.c_str());
        return Result<void>::failure(
            ErrorCode::IoError,
            win_error("atomic_write_file: rename temp failed: " + tmp + " -> " + path, e));
    }
    return Result<void>::success();
#else
    int fd = ::open(tmp.c_str(), O_WRONLY | O_CREAT | O_TRUNC, 0644);
    if (fd < 0) {
        int e = errno;
        return Result<void>::failure(ErrorCode::IoError,
                                     posix_error("atomic_write_file: open temp failed: " + tmp, e));
    }
    size_t total = 0;
    while (total < bytes.size()) {
        ssize_t wrote = ::write(fd, bytes.data() + total, bytes.size() - total);
        if (wrote < 0) {
            if (errno == EINTR) continue;
            int e = errno;
            ::close(fd);
            ::unlink(tmp.c_str());
            return Result<void>::failure(
                ErrorCode::IoError,
                posix_error("atomic_write_file: write temp failed: " + tmp, e));
        }
        total += static_cast<size_t>(wrote);
    }
    if (::fsync(fd) != 0) {
        int e = errno;
        ::close(fd);
        ::unlink(tmp.c_str());
        return Result<void>::failure(ErrorCode::IoError,
                                     posix_error("atomic_write_file: fsync failed: " + tmp, e));
    }
    if (::close(fd) != 0) {
        int e = errno;
        ::unlink(tmp.c_str());
        return Result<void>::failure(ErrorCode::IoError,
                                     posix_error("atomic_write_file: close failed: " + tmp, e));
    }
    if (std::rename(tmp.c_str(), path.c_str()) != 0) {
        int e = errno;
        ::unlink(tmp.c_str());
        return Result<void>::failure(
            ErrorCode::IoError,
            posix_error("atomic_write_file: rename failed: " + tmp + " -> " + path, e));
    }
    // Best-effort directory fsync so the rename itself is durable.
    std::string parent = parent_of(path);
    if (parent.empty()) parent = ".";
#ifdef O_DIRECTORY
    int dfd = ::open(parent.c_str(), O_RDONLY | O_DIRECTORY);
    if (dfd >= 0) {
        (void)::fsync(dfd);
        ::close(dfd);
    }
#else
    (void)parent;
#endif
    return Result<void>::success();
#endif
}

Result<void> rename_replace(const std::string& from, const std::string& to) {
    if (from.empty() || to.empty()) {
        return Result<void>::failure(ErrorCode::IoError, "rename_replace: empty path");
    }
#ifdef _WIN32
    std::wstring wfrom;
    std::wstring wto;
    if (!utf8_to_wide(from, wfrom) || !utf8_to_wide(to, wto)) {
        return Result<void>::failure(ErrorCode::IoError,
                                     "rename_replace: path is not valid UTF-8");
    }
    if (!MoveFileExW(wfrom.c_str(), wto.c_str(),
                     MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH)) {
        DWORD e = GetLastError();
        ErrorCode code =
            (e == ERROR_FILE_NOT_FOUND || e == ERROR_PATH_NOT_FOUND) ? ErrorCode::NotFound
                                                                     : ErrorCode::IoError;
        return Result<void>::failure(
            code, win_error("rename failed: " + from + " -> " + to, e));
    }
    return Result<void>::success();
#else
    if (std::rename(from.c_str(), to.c_str()) != 0) {
        int e = errno;
        ErrorCode code = (e == ENOENT || e == ENOTDIR) ? ErrorCode::NotFound : ErrorCode::IoError;
        return Result<void>::failure(code, posix_error("rename failed: " + from + " -> " + to, e));
    }
    return Result<void>::success();
#endif
}

Result<void> remove_file(const std::string& path) {
    if (path.empty()) {
        return Result<void>::failure(ErrorCode::IoError, "remove_file: empty path");
    }
#ifdef _WIN32
    std::wstring wpath;
    if (!utf8_to_wide(path, wpath)) {
        return Result<void>::failure(ErrorCode::IoError, "remove_file: path is not valid UTF-8");
    }
    if (DeleteFileW(wpath.c_str())) return Result<void>::success();
    DWORD e = GetLastError();
    if (e == ERROR_FILE_NOT_FOUND || e == ERROR_PATH_NOT_FOUND) {
        return Result<void>::success();
    }
    return Result<void>::failure(ErrorCode::IoError, win_error("remove failed: " + path, e));
#else
    if (::unlink(path.c_str()) == 0) return Result<void>::success();
    int e = errno;
    if (e == ENOENT || e == ENOTDIR) return Result<void>::success();
    return Result<void>::failure(ErrorCode::IoError, posix_error("remove failed: " + path, e));
#endif
}

bool path_exists(const std::string& path) {
    if (path.empty()) return false;
#ifdef _WIN32
    std::wstring wpath;
    if (!utf8_to_wide(path, wpath)) return false;
    DWORD attrs = GetFileAttributesW(wpath.c_str());
    return attrs != INVALID_FILE_ATTRIBUTES;
#else
    struct stat st;
    return ::stat(path.c_str(), &st) == 0;
#endif
}

std::string join_path(const std::string& base, const std::string& child) {
    if (base.empty()) return child;
    if (child.empty()) return base;
    bool base_slash = base.back() == '/' || base.back() == '\\';
    bool child_slash = child.front() == '/' || child.front() == '\\';
    if (base_slash && child_slash) return base + child.substr(1);
    if (!base_slash && !child_slash) return base + "/" + child;
    return base + child;
}

bool directory_exists(const std::string& path) {
    if (path.empty()) return false;
#ifdef _WIN32
    std::wstring wpath;
    if (!utf8_to_wide(path, wpath)) return false;
    DWORD attrs = GetFileAttributesW(wpath.c_str());
    return attrs != INVALID_FILE_ATTRIBUTES && (attrs & FILE_ATTRIBUTE_DIRECTORY) != 0;
#else
    struct stat st;
    return ::stat(path.c_str(), &st) == 0 && S_ISDIR(st.st_mode);
#endif
}

DirectoryListResult list_directory(const std::string& dir) {
    DirectoryListResult result;
    if (dir.empty()) {
        result.code = ErrorCode::NotFound;
        result.detail = "empty directory path";
        return result;
    }
#ifdef _WIN32
    std::wstring wdir;
    if (!utf8_to_wide(dir, wdir)) {
        result.code = ErrorCode::IoError;
        result.detail = "path is not valid UTF-8: " + dir;
        return result;
    }
    DWORD attrs = GetFileAttributesW(wdir.c_str());
    if (attrs == INVALID_FILE_ATTRIBUTES) {
        DWORD e = GetLastError();
        if (e == ERROR_FILE_NOT_FOUND || e == ERROR_PATH_NOT_FOUND || e == ERROR_DIRECTORY) {
            result.code = ErrorCode::NotFound;
            result.detail = "directory not found: " + dir;
        } else {
            result.code = ErrorCode::IoError;
            result.detail = win_error("GetFileAttributesW failed: " + dir, e);
        }
        return result;
    }
    if ((attrs & FILE_ATTRIBUTE_DIRECTORY) == 0) {
        result.code = ErrorCode::NotFound;
        result.detail = "path exists and is not a directory: " + dir;
        return result;
    }
    std::wstring pattern = wdir;
    if (!pattern.empty() && pattern.back() != L'/' && pattern.back() != L'\\') {
        pattern.push_back(L'\\');
    }
    pattern.push_back(L'*');
    WIN32_FIND_DATAW data;
    HANDLE h = FindFirstFileW(pattern.c_str(), &data);
    if (h == INVALID_HANDLE_VALUE) {
        DWORD e = GetLastError();
        if (e == ERROR_FILE_NOT_FOUND || e == ERROR_PATH_NOT_FOUND || e == ERROR_DIRECTORY) {
            // Empty directory: FindFirstFileW reports ERROR_FILE_NOT_FOUND.
            result.code = ErrorCode::Ok;
            return result;
        }
        result.code = ErrorCode::IoError;
        result.detail = win_error("FindFirstFileW failed: " + dir, e);
        return result;
    }
    do {
        std::string name;
        if (!wide_to_utf8(data.cFileName, name)) continue;
        if (name == "." || name == "..") continue;
        result.names.push_back(std::move(name));
    } while (FindNextFileW(h, &data));
    DWORD last = GetLastError();
    FindClose(h);
    if (last != ERROR_NO_MORE_FILES) {
        result.names.clear();
        result.code = ErrorCode::IoError;
        result.detail = win_error("FindNextFileW failed: " + dir, last);
        return result;
    }
    std::sort(result.names.begin(), result.names.end());
    result.code = ErrorCode::Ok;
    return result;
#else
    struct stat st;
    if (::stat(dir.c_str(), &st) != 0) {
        int e = errno;
        if (e == ENOENT || e == ENOTDIR) {
            result.code = ErrorCode::NotFound;
            result.detail = "directory not found: " + dir;
        } else {
            result.code = ErrorCode::IoError;
            result.detail = posix_error("stat failed: " + dir, e);
        }
        return result;
    }
    if (!S_ISDIR(st.st_mode)) {
        result.code = ErrorCode::NotFound;
        result.detail = "path exists and is not a directory: " + dir;
        return result;
    }
    DIR* d = ::opendir(dir.c_str());
    if (d == nullptr) {
        int e = errno;
        if (e == ENOENT || e == ENOTDIR) {
            result.code = ErrorCode::NotFound;
            result.detail = "directory not found: " + dir;
        } else {
            result.code = ErrorCode::IoError;
            result.detail = posix_error("opendir failed: " + dir, e);
        }
        return result;
    }
    errno = 0;
    while (struct dirent* entry = ::readdir(d)) {
        std::string name(entry->d_name);
        if (name == "." || name == "..") continue;
        result.names.push_back(std::move(name));
        errno = 0;
    }
    int read_err = errno;
    ::closedir(d);
    if (read_err != 0) {
        result.names.clear();
        result.code = ErrorCode::IoError;
        result.detail = posix_error("readdir failed: " + dir, read_err);
        return result;
    }
    std::sort(result.names.begin(), result.names.end());
    result.code = ErrorCode::Ok;
    return result;
#endif
}

Result<void> create_directories(const std::string& dir) {
    if (dir.empty()) {
        return Result<void>::failure(ErrorCode::IoError, "create_directories: empty path");
    }
    std::string detail;
    if (!ensure_directory_tree(dir, detail)) {
        return Result<void>::failure(ErrorCode::IoError, "create_directories: " + detail);
    }
    return Result<void>::success();
}

Result<void> remove_directory(const std::string& dir) {
    if (dir.empty()) {
        return Result<void>::failure(ErrorCode::IoError, "remove_directory: empty path");
    }
#ifdef _WIN32
    std::wstring wdir;
    if (!utf8_to_wide(dir, wdir)) {
        return Result<void>::failure(ErrorCode::IoError,
                                     "remove_directory: path is not valid UTF-8");
    }
    if (RemoveDirectoryW(wdir.c_str())) return Result<void>::success();
    DWORD e = GetLastError();
    if (e == ERROR_FILE_NOT_FOUND || e == ERROR_PATH_NOT_FOUND) {
        return Result<void>::success();
    }
    // ERROR_DIR_NOT_EMPTY (145), ERROR_DIRECTORY (267) and access errors are
    // genuine failures; callers expect non-empty directories to be IoError.
    return Result<void>::failure(ErrorCode::IoError,
                                 win_error("RemoveDirectoryW failed: " + dir, e));
#else
    if (::rmdir(dir.c_str()) == 0) return Result<void>::success();
    int e = errno;
    if (e == ENOENT || e == ENOTDIR) return Result<void>::success();
    return Result<void>::failure(ErrorCode::IoError,
                                 posix_error("rmdir failed: " + dir, e));
#endif
}

}  // namespace save
}  // namespace dg
