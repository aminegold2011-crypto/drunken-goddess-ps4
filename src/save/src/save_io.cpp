#include "dg/save/save_io.hpp"

#include <cerrno>
#include <climits>
#include <cstdint>
#include <cstdio>
#include <cstring>

// Explicit switch so the Orbis <orbis/libkernel.h> code path can also be
// compiled on a host with a fake kernel (tests) without defining __ORBIS__.
#if defined(__ORBIS__) || (defined(DG_SAVE_ORBIS) && DG_SAVE_ORBIS)
#define DG_SAVE_IO_ORBIS 1
#include <fcntl.h>
#include <orbis/libkernel.h>
#include <sys/stat.h>
#include <sys/types.h>
#else
#define DG_SAVE_IO_ORBIS 0
#endif

#if defined(_WIN32) && !DG_SAVE_IO_ORBIS
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#elif !DG_SAVE_IO_ORBIS
#include <fcntl.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <unistd.h>
#endif

#if DG_SAVE_IO_ORBIS
#if !defined(S_IFMT) && defined(_S_IFMT)
#define S_IFMT _S_IFMT
#endif
#if !defined(S_IFDIR) && defined(_S_IFDIR)
#define S_IFDIR _S_IFDIR
#endif
#if !defined(S_IFREG) && defined(_S_IFREG)
#define S_IFREG _S_IFREG
#endif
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

#if defined(_WIN32) && !DG_SAVE_IO_ORBIS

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

#elif DG_SAVE_IO_ORBIS

std::string hex32(std::uint32_t value) {
    static const char kDigits[] = "0123456789ABCDEF";
    std::string text = "0x";
    for (int shift = 28; shift >= 0; shift -= 4) {
        text.push_back(kDigits[(value >> shift) & 0xFu]);
    }
    return text;
}

const char* kernel_error_name(std::uint32_t code) {
    switch (code) {
    case ORBIS_KERNEL_ERROR_EPERM: return "ORBIS_KERNEL_ERROR_EPERM";
    case ORBIS_KERNEL_ERROR_ENOENT: return "ORBIS_KERNEL_ERROR_ENOENT";
    case ORBIS_KERNEL_ERROR_EINTR: return "ORBIS_KERNEL_ERROR_EINTR";
    case ORBIS_KERNEL_ERROR_EIO: return "ORBIS_KERNEL_ERROR_EIO";
    case ORBIS_KERNEL_ERROR_EBADF: return "ORBIS_KERNEL_ERROR_EBADF";
    case ORBIS_KERNEL_ERROR_EACCES: return "ORBIS_KERNEL_ERROR_EACCES";
    case ORBIS_KERNEL_ERROR_EEXIST: return "ORBIS_KERNEL_ERROR_EEXIST";
    case ORBIS_KERNEL_ERROR_ENOTDIR: return "ORBIS_KERNEL_ERROR_ENOTDIR";
    case ORBIS_KERNEL_ERROR_EISDIR: return "ORBIS_KERNEL_ERROR_EISDIR";
    case ORBIS_KERNEL_ERROR_EINVAL: return "ORBIS_KERNEL_ERROR_EINVAL";
    case ORBIS_KERNEL_ERROR_ENOSPC: return "ORBIS_KERNEL_ERROR_ENOSPC";
    case ORBIS_KERNEL_ERROR_EROFS: return "ORBIS_KERNEL_ERROR_EROFS";
    case ORBIS_KERNEL_ERROR_ENAMETOOLONG: return "ORBIS_KERNEL_ERROR_ENAMETOOLONG";
    case ORBIS_KERNEL_ERROR_ENOSYS: return "ORBIS_KERNEL_ERROR_ENOSYS";
    default: return nullptr;
    }
}

std::string describe_kernel_error(std::int32_t code) {
    const std::uint32_t raw = static_cast<std::uint32_t>(code);
    std::string text = hex32(raw);
    const char* name = kernel_error_name(raw);
    if (name != nullptr) {
        text += " (";
        text += name;
        text += ")";
    }
    return text;
}

bool kernel_error_is(std::int32_t code, std::uint32_t expected) {
    return code < 0 && static_cast<std::uint32_t>(code) == expected;
}

std::string orbis_error(const std::string& what, std::int32_t code) {
    return what + ": " + describe_kernel_error(code);
}

// libkernel.h declares sceKernelRead/Write/Pread as returning size_t while the
// kernel reports failures as negative ORBIS_KERNEL_ERROR_* values sign-extended
// to 64 bits.  Mirror src/platform/file_ps4.cpp: inspect the high bit
// explicitly instead of trusting the unsigned declaration.
bool orbis_io_failed(std::size_t result, std::int32_t* code) {
    const std::uint64_t raw = static_cast<std::uint64_t>(result);
    if ((raw & 0x80000000ULL) == 0) return false;
    if (code != nullptr) {
        *code = static_cast<std::int32_t>(
            static_cast<std::uint32_t>(raw & 0xFFFFFFFFULL));
    }
    return true;
}

DirState query_directory(const std::string& dir, std::string& detail) {
    OrbisKernelStat st{};
    const std::int32_t rc = sceKernelStat(dir.c_str(), &st);
    if (rc == 0) {
        if ((st.st_mode & S_IFMT) == S_IFDIR) return DirState::Directory;
        detail = "path exists and is not a directory: " + dir;
        return DirState::Error;
    }
    if (kernel_error_is(rc, ORBIS_KERNEL_ERROR_ENOENT) ||
        kernel_error_is(rc, ORBIS_KERNEL_ERROR_ENOTDIR)) {
        return DirState::Missing;
    }
    detail = orbis_error("sceKernelStat failed: " + dir, rc);
    return DirState::Error;
}

bool create_directory(const std::string& dir, std::string& detail) {
    const std::int32_t rc =
        sceKernelMkdir(dir.c_str(), static_cast<OrbisKernelMode>(0755));
    if (rc == 0) return true;
    if (kernel_error_is(rc, ORBIS_KERNEL_ERROR_EEXIST)) return true;
    detail = orbis_error("sceKernelMkdir failed: " + dir, rc);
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

#if defined(_WIN32) && !DG_SAVE_IO_ORBIS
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
#elif DG_SAVE_IO_ORBIS
    // PS4: the kernel rejects relative paths (see docs/ps4/runtime_constraints.md
    // and src/platform/file_ps4.cpp); reject before touching the filesystem.
    if (path[0] != '/') {
        result.code = ErrorCode::IoError;
        result.detail = "read_file: PS4 path must be absolute: " + path;
        return result;
    }
    const std::int32_t fd = sceKernelOpen(path.c_str(), O_RDONLY, 0);
    if (fd < 0) {
        if (kernel_error_is(fd, ORBIS_KERNEL_ERROR_ENOENT) ||
            kernel_error_is(fd, ORBIS_KERNEL_ERROR_ENOTDIR)) {
            result.code = ErrorCode::NotFound;
            result.detail = "file not found: " + path;
        } else {
            result.code = ErrorCode::IoError;
            result.detail = orbis_error("sceKernelOpen failed: " + path, fd);
        }
        return result;
    }
    OrbisKernelStat st{};
    const std::int32_t stat_rc = sceKernelFstat(fd, &st);
    if (stat_rc < 0) {
        (void)sceKernelClose(fd);
        result.code = ErrorCode::IoError;
        result.detail = orbis_error("sceKernelFstat failed: " + path, stat_rc);
        return result;
    }
    if ((st.st_mode & S_IFMT) != S_IFREG) {
        (void)sceKernelClose(fd);
        result.code = ErrorCode::IoError;
        result.detail = "not a regular file: " + path;
        return result;
    }
    if (st.st_size < 0 ||
        static_cast<unsigned long long>(st.st_size) >
            static_cast<unsigned long long>(max_bytes)) {
        (void)sceKernelClose(fd);
        result.code = ErrorCode::IoError;
        result.detail = "file exceeds maximum allowed size (" +
                        std::to_string(max_bytes) + " bytes): " + path;
        return result;
    }
    result.bytes.resize(static_cast<size_t>(st.st_size));
    size_t total = 0;
    while (total < result.bytes.size()) {
        const size_t remaining = result.bytes.size() - total;
        const size_t got = sceKernelPread(fd, &result.bytes[total], remaining,
                                          static_cast<long long>(total));
        std::int32_t code = 0;
        if (orbis_io_failed(got, &code)) {
            if (kernel_error_is(code, ORBIS_KERNEL_ERROR_EINTR)) continue;
            (void)sceKernelClose(fd);
            result.bytes.clear();
            result.code = ErrorCode::IoError;
            result.detail = orbis_error("sceKernelPread failed: " + path, code);
            return result;
        }
        if (got == 0) break;
        if (got > remaining) {
            (void)sceKernelClose(fd);
            result.bytes.clear();
            result.code = ErrorCode::IoError;
            result.detail = "sceKernelPread returned an invalid byte count: " + path;
            return result;
        }
        total += got;
    }
    (void)sceKernelClose(fd);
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

#if defined(_WIN32) && !DG_SAVE_IO_ORBIS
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
#elif DG_SAVE_IO_ORBIS
    if (path[0] != '/') {
        return Result<void>::failure(
            ErrorCode::IoError,
            "atomic_write_file: PS4 path must be absolute: " + path);
    }
    const std::int32_t fd =
        sceKernelOpen(tmp.c_str(), O_WRONLY | O_CREAT | O_TRUNC, 0644);
    if (fd < 0) {
        return Result<void>::failure(
            ErrorCode::IoError,
            orbis_error("atomic_write_file: open temp failed: " + tmp, fd));
    }
    size_t total = 0;
    while (total < bytes.size()) {
        const size_t remaining = bytes.size() - total;
        const size_t wrote = sceKernelWrite(fd, bytes.data() + total, remaining);
        std::int32_t code = 0;
        if (orbis_io_failed(wrote, &code)) {
            if (kernel_error_is(code, ORBIS_KERNEL_ERROR_EINTR)) continue;
            (void)sceKernelClose(fd);
            (void)sceKernelUnlink(tmp.c_str());
            return Result<void>::failure(
                ErrorCode::IoError,
                orbis_error("atomic_write_file: write temp failed: " + tmp, code));
        }
        if (wrote == 0 || wrote > remaining) {
            (void)sceKernelClose(fd);
            (void)sceKernelUnlink(tmp.c_str());
            return Result<void>::failure(
                ErrorCode::IoError,
                "atomic_write_file: write temp returned an invalid byte count: " + tmp);
        }
        total += wrote;
    }
    const std::int32_t flush_rc = sceKernelFsync(fd);
    if (flush_rc != 0) {
        (void)sceKernelClose(fd);
        (void)sceKernelUnlink(tmp.c_str());
        return Result<void>::failure(
            ErrorCode::IoError,
            orbis_error("atomic_write_file: fsync failed: " + tmp, flush_rc));
    }
    const std::int32_t close_rc = sceKernelClose(fd);
    if (close_rc != 0) {
        (void)sceKernelUnlink(tmp.c_str());
        return Result<void>::failure(
            ErrorCode::IoError,
            orbis_error("atomic_write_file: close failed: " + tmp, close_rc));
    }
    const std::int32_t rename_rc = sceKernelRename(tmp.c_str(), path.c_str());
    if (rename_rc != 0) {
        (void)sceKernelUnlink(tmp.c_str());
        return Result<void>::failure(
            ErrorCode::IoError,
            orbis_error("atomic_write_file: rename failed: " + tmp + " -> " + path,
                        rename_rc));
    }
    // Best-effort directory fsync so the rename itself is durable.
    std::string parent = parent_of(path);
    if (parent.empty()) parent = "/";
    const std::int32_t dfd = sceKernelOpen(parent.c_str(), O_RDONLY, 0);
    if (dfd >= 0) {
        (void)sceKernelFsync(dfd);
        (void)sceKernelClose(dfd);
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
#if defined(_WIN32) && !DG_SAVE_IO_ORBIS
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
#elif DG_SAVE_IO_ORBIS
    if (from[0] != '/' || to[0] != '/') {
        return Result<void>::failure(
            ErrorCode::IoError,
            "rename_replace: PS4 paths must be absolute: " + from + " -> " + to);
    }
    const std::int32_t rc = sceKernelRename(from.c_str(), to.c_str());
    if (rc != 0) {
        const ErrorCode code =
            (kernel_error_is(rc, ORBIS_KERNEL_ERROR_ENOENT) ||
             kernel_error_is(rc, ORBIS_KERNEL_ERROR_ENOTDIR))
                ? ErrorCode::NotFound
                : ErrorCode::IoError;
        return Result<void>::failure(
            code, orbis_error("rename failed: " + from + " -> " + to, rc));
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
#if defined(_WIN32) && !DG_SAVE_IO_ORBIS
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
#elif DG_SAVE_IO_ORBIS
    if (path[0] != '/') {
        return Result<void>::failure(
            ErrorCode::IoError,
            "remove_file: PS4 path must be absolute: " + path);
    }
    const std::int32_t rc = sceKernelUnlink(path.c_str());
    if (rc == 0) return Result<void>::success();
    if (kernel_error_is(rc, ORBIS_KERNEL_ERROR_ENOENT) ||
        kernel_error_is(rc, ORBIS_KERNEL_ERROR_ENOTDIR)) {
        return Result<void>::success();
    }
    return Result<void>::failure(
        ErrorCode::IoError, orbis_error("remove failed: " + path, rc));
#else
    if (::unlink(path.c_str()) == 0) return Result<void>::success();
    int e = errno;
    if (e == ENOENT || e == ENOTDIR) return Result<void>::success();
    return Result<void>::failure(ErrorCode::IoError, posix_error("remove failed: " + path, e));
#endif
}

bool path_exists(const std::string& path) {
    if (path.empty()) return false;
#if defined(_WIN32) && !DG_SAVE_IO_ORBIS
    std::wstring wpath;
    if (!utf8_to_wide(path, wpath)) return false;
    DWORD attrs = GetFileAttributesW(wpath.c_str());
    return attrs != INVALID_FILE_ATTRIBUTES;
#elif DG_SAVE_IO_ORBIS
    if (path[0] != '/') return false;
    OrbisKernelStat st{};
    return sceKernelStat(path.c_str(), &st) == 0;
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

}  // namespace save
}  // namespace dg
