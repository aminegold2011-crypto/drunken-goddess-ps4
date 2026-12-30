// PS4 save/data cookbook snippet: kernel file I/O with absolute paths, mkdir
// -p, atomic write (tmp + fsync + rename), read, and the OpenOrbis SaveData
// mount/unmount wrapper.
//
// Compile-checked against OpenOrbis v0.5.4 <orbis/libkernel.h>,
// <orbis/SaveData.h>, <orbis/UserService.h>, <fcntl.h> and <sys/stat.h>
// (console-PENDING). Mirrors
//   - src/platform/file_ps4.cpp (sceKernelOpen/Fstat/Read/Close error rules)
//   - src/platform/paths_ps4.cpp (sceKernelStat + sceKernelMkdir 0755, EEXIST)
//   - docs/ps4/runtime_constraints.md sections 6-7 (writable roots, save paths)
//   - src/save/include/dg/save/paths.hpp (/data/DGR-PS4, /data/drunken-goddess-reflux)
//
// Pins: OpenOrbis toolchain v0.5.4
//   SaveData.h SHA-256 5e108f65ed141a5d285d504e27c2b695408a0079c0f81604fc11104e4709ca30
//   libkernel.h SHA-256 3c9de7af9d0ec7227540fc2defbc5c08e3bcd7693caa6ff8088a125f7b35a4cf
// Link libraries: -lkernel -lSceSaveData -lSceUserService (SaveData wrapper only).
//
// PS4 filesystem facts (docs/ps4/runtime_constraints.md section 6):
//   /app0    read-only package root
//   /data    persistent writable area (CASE-SENSITIVE), used by save roots
//   /temp0   scratch area
// Relative paths are rejected by libkernel, so every helper below requires a
// leading '/'. The kernel is case-sensitive: "/data/DGR-PS4" != "/data/dgr-ps4".
#include <fcntl.h>
#include <orbis/SaveData.h>
#include <orbis/UserService.h>
#include <orbis/libkernel.h>
#include <sys/stat.h>

#include <cstddef>
#include <cstdint>
#include <cstring>

namespace {

constexpr uint32_t kMaxPath = 1024;

bool kernel_error_is(int32_t rc, uint32_t expected) {
  return rc < 0 && static_cast<uint32_t>(rc) == expected;
}

// libkernel.h declares sceKernelRead/Write as returning size_t, while the
// kernel reports failures as negative ORBIS_KERNEL_ERROR_* values in the low
// 32 bits (sign-extended on x86-64). See file_ps4.cpp for the same check.
bool io_failed(size_t n, int32_t* out_code) {
  const uint64_t raw = static_cast<uint64_t>(n);
  if ((raw & 0x80000000ULL) != 0) {
    *out_code = static_cast<int32_t>(static_cast<uint32_t>(raw & 0xFFFFFFFFULL));
    return true;
  }
  return false;
}

bool valid_abs_path(const char* path) {
  if (path == nullptr || path[0] != '/') {
    return false;
  }
  return std::strlen(path) < kMaxPath;
}

int32_t mkdir_one(const char* path) {
  const int32_t rc = sceKernelMkdir(path, static_cast<OrbisKernelMode>(0755));
  if (rc == 0) {
    return 0;
  }
  if (kernel_error_is(rc, ORBIS_KERNEL_ERROR_EEXIST)) {
    OrbisKernelStat st;
    std::memset(&st, 0, sizeof(st));
    if (sceKernelStat(path, &st) == 0 && S_ISDIR(st.st_mode)) {
      return 0;
    }
    return static_cast<int32_t>(ORBIS_KERNEL_ERROR_ENOTDIR);
  }
  return rc;
}

}  // namespace

// Creates path and every missing parent directory, like `mkdir -p`. Requires
// an absolute path; accepts existing directories (EEXIST + S_ISDIR). Returns 0
// on success or a negative ORBIS_KERNEL_ERROR_* code.
extern "C" int32_t dg_cookbook_mkdir_p(const char* abs_path) {
  if (!valid_abs_path(abs_path)) {
    return static_cast<int32_t>(ORBIS_KERNEL_ERROR_EINVAL);
  }
  char buffer[kMaxPath];
  std::memset(buffer, 0, sizeof(buffer));
  std::strncpy(buffer, abs_path, kMaxPath - 1);

  for (size_t i = 1; i < kMaxPath && buffer[i] != '\0'; ++i) {
    if (buffer[i] != '/') {
      continue;
    }
    // Collapse repeated slashes so "//" is not passed to mkdir.
    if (buffer[i - 1] == '/') {
      continue;
    }
    buffer[i] = '\0';
    const int32_t rc = mkdir_one(buffer);
    buffer[i] = '/';
    if (rc != 0) {
      return rc;
    }
  }
  return mkdir_one(buffer);
}

// Returns 1 if the path exists as a regular file, 2 if it is a directory, 0 if
// it does not exist, or a negative kernel error code for other stat failures.
extern "C" int32_t dg_cookbook_stat_kind(const char* abs_path) {
  if (!valid_abs_path(abs_path)) {
    return static_cast<int32_t>(ORBIS_KERNEL_ERROR_EINVAL);
  }
  OrbisKernelStat st;
  std::memset(&st, 0, sizeof(st));
  const int32_t rc = sceKernelStat(abs_path, &st);
  if (rc != 0) {
    return kernel_error_is(rc, ORBIS_KERNEL_ERROR_ENOENT) ? 0 : rc;
  }
  if (S_ISDIR(st.st_mode)) {
    return 2;
  }
  if (S_ISREG(st.st_mode)) {
    return 1;
  }
  return 0;
}

// Atomically replaces abs_path: writes "<abs_path>.tmp", fsyncs it, closes it
// and renames it over the destination. On any failure the temp file is
// unlinked and a negative error code (or EIO/ENOSPC as observed) is returned.
// Requires the parent directory to exist (call dg_cookbook_mkdir_p first).
extern "C" int32_t dg_cookbook_write_file_atomic(const char* abs_path,
                                                 const void* data,
                                                 size_t size) {
  if (!valid_abs_path(abs_path) || (data == nullptr && size != 0)) {
    return static_cast<int32_t>(ORBIS_KERNEL_ERROR_EINVAL);
  }
  const size_t path_len = std::strlen(abs_path);
  if (path_len + sizeof(".tmp") > kMaxPath) {
    return static_cast<int32_t>(ORBIS_KERNEL_ERROR_ENAMETOOLONG);
  }
  char tmp_path[kMaxPath];
  std::memset(tmp_path, 0, sizeof(tmp_path));
  std::memcpy(tmp_path, abs_path, path_len);
  std::memcpy(tmp_path + path_len, ".tmp", sizeof(".tmp"));

  const int32_t fd = sceKernelOpen(tmp_path,
                                   O_WRONLY | O_CREAT | O_TRUNC,
                                   static_cast<OrbisKernelMode>(0644));
  if (fd < 0) {
    return fd;
  }

  int32_t result = 0;
  const uint8_t* bytes = static_cast<const uint8_t*>(data);
  size_t offset = 0;
  while (offset < size) {
    const size_t remaining = size - offset;
    const size_t wrote = sceKernelWrite(fd, bytes + offset, remaining);
    int32_t code = 0;
    if (io_failed(wrote, &code)) {
      if (kernel_error_is(code, ORBIS_KERNEL_ERROR_EINTR)) {
        continue;
      }
      result = code;
      break;
    }
    if (wrote == 0 || wrote > remaining) {
      result = static_cast<int32_t>(ORBIS_KERNEL_ERROR_EIO);
      break;
    }
    offset += wrote;
  }

  if (result == 0) {
    result = sceKernelFsync(fd);
  }
  const int32_t close_rc = sceKernelClose(fd);
  if (result == 0) {
    result = close_rc;
  }
  if (result == 0) {
    result = sceKernelRename(tmp_path, abs_path);
  }
  if (result != 0) {
    (void)sceKernelUnlink(tmp_path);
  }
  return result;
}

// Reads at most `capacity` bytes from abs_path into `buffer`. On success
// returns 0 and sets *out_size to the byte count (short files are allowed;
// the file size is checked with fstat first so oversized files return
// ORBIS_KERNEL_ERROR_EOVERFLOW). `buffer` may be NULL only when capacity == 0.
extern "C" int32_t dg_cookbook_read_file(const char* abs_path, void* buffer,
                                         size_t capacity, size_t* out_size) {
  if (!valid_abs_path(abs_path) || out_size == nullptr ||
      (buffer == nullptr && capacity != 0)) {
    return static_cast<int32_t>(ORBIS_KERNEL_ERROR_EINVAL);
  }
  *out_size = 0;
  const int32_t fd = sceKernelOpen(abs_path, O_RDONLY, static_cast<OrbisKernelMode>(0));
  if (fd < 0) {
    return fd;
  }
  OrbisKernelStat st;
  std::memset(&st, 0, sizeof(st));
  int32_t rc = sceKernelFstat(fd, &st);
  if (rc != 0) {
    (void)sceKernelClose(fd);
    return rc;
  }
  if (!S_ISREG(st.st_mode)) {
    (void)sceKernelClose(fd);
    return static_cast<int32_t>(ORBIS_KERNEL_ERROR_EISDIR);
  }
  if (st.st_size < 0 || static_cast<uint64_t>(st.st_size) > capacity) {
    (void)sceKernelClose(fd);
    return static_cast<int32_t>(ORBIS_KERNEL_ERROR_EOVERFLOW);
  }
  const size_t total = static_cast<size_t>(st.st_size);
  uint8_t* bytes = static_cast<uint8_t*>(buffer);
  size_t offset = 0;
  while (offset < total) {
    const size_t remaining = total - offset;
    const size_t got = sceKernelRead(fd, bytes + offset, remaining);
    int32_t code = 0;
    if (io_failed(got, &code)) {
      if (kernel_error_is(code, ORBIS_KERNEL_ERROR_EINTR)) {
        continue;
      }
      (void)sceKernelClose(fd);
      return code;
    }
    if (got == 0 || got > remaining) {
      (void)sceKernelClose(fd);
      return static_cast<int32_t>(ORBIS_KERNEL_ERROR_EIO);
    }
    offset += got;
  }
  (void)sceKernelClose(fd);
  *out_size = total;
  return 0;
}

// ---------------------------------------------------------------------------
// OpenOrbis SaveData (user-visible save slots) wrapper.
//
// OpenOrbis v0.5.4 declares only a handful of SaveData entry points as real
// prototypes (SaveData.h lines 9-13); most others are `void name();` stubs.
// OrbisSaveDataMount (packed, _types/save_data.h lines 68-78) has an
// unreversed `unknown1` field and 36 reserved bytes; the mount path name
// returned in OrbisSaveDataMountResult.mountPathName[16] is driver-assigned.
// Console behaviour against GoldHEN/OpenOrbis is PENDING (device_testing.md
// gate 21/22): use /data/<App> as the fallback store and mount save data only
// around explicit save/load operations, unmounting immediately afterwards.
// ---------------------------------------------------------------------------

// Initializes the SaveData library. initParams semantics are not documented
// in OpenOrbis headers; 0 is the value used by the repo's planned path and
// must be confirmed on hardware (c04/d09/c12).
extern "C" int32_t dg_cookbook_savedata_init() {
  return sceSaveDataInitialize3(0);
}

// Mounts a save slot. `title_id` must be the 9-character title id (the
// OrbisSaveDataTitleId struct pads it to 16 bytes in the SDK); `dir_name` is
// up to 32 bytes; `blocks` is in 32 KiB units (ORBIS_SAVE_DATA_BLOCK_SIZE).
// `mount_mode` is a combination of ORBIS_SAVE_DATA_MOUNT_MODE_* (e.g. CREATE2
// to create-or-mount, RDWR for read/write). On success writes the mount point
// path to *out_mp (NUL-terminated, <= 15 chars). fingerprint is passed as NULL
// because the fingerprint field is optional in third-party usage and its exact
// contents are unverified here.
extern "C" int32_t dg_cookbook_savedata_mount(int32_t user_id,
                                               const char* title_id,
                                               const char* dir_name,
                                               uint64_t blocks,
                                               uint32_t mount_mode,
                                               OrbisSaveDataMountPoint* out_mp) {
  if (title_id == nullptr || dir_name == nullptr || out_mp == nullptr) {
    return static_cast<int32_t>(ORBIS_KERNEL_ERROR_EINVAL);
  }
  std::memset(out_mp, 0, sizeof(*out_mp));
  OrbisSaveDataMount mount;
  std::memset(&mount, 0, sizeof(mount));
  mount.userId = user_id;
  mount.unknown1 = 0;
  mount.titleId = title_id;
  mount.dirName = dir_name;
  mount.fingerprint = nullptr;
  mount.blocks = static_cast<OrbisSaveDataBlocks>(blocks);
  mount.mountMode = mount_mode;
  // mount.reserved stays zeroed (36 bytes).
  OrbisSaveDataMountResult result;
  std::memset(&result, 0, sizeof(result));
  const int32_t rc = sceSaveDataMount(&mount, &result);
  if (rc != 0) {
    return rc;
  }
  std::memcpy(out_mp->data, result.mountPathName, sizeof(out_mp->data));
  out_mp->data[sizeof(out_mp->data) - 1] = '\0';
  return 0;
}

// Unmounts a slot previously mounted by dg_cookbook_savedata_mount.
extern "C" int32_t dg_cookbook_savedata_umount(OrbisSaveDataMountPoint* mp) {
  if (mp == nullptr || mp->data[0] == '\0') {
    return static_cast<int32_t>(ORBIS_KERNEL_ERROR_EINVAL);
  }
  return sceSaveDataUmount(mp);
}
