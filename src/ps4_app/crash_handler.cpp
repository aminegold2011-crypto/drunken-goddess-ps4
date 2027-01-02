#include "ps4_app/crash_handler.h"

#include <atomic>
#include <csignal>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <exception>
#include <limits>
#include <new>
#include <string>
#include <typeinfo>
#include <utility>

#include "core/telemetry.h"
#include "platform/paths.h"

#if defined(_WIN32)
#include <process.h>
#else
#include <unistd.h>
#endif

#if defined(__has_include)
#if __has_include(<cxxabi.h>)
#include <cxxabi.h>
#define DG_CRASH_HANDLER_HAVE_CXXABI 1
#endif
#endif

// fix04: tracked global operator new/delete. Every C++ allocation is prefixed
// by a small header so the crash report can show live/peak heap bytes and the
// exact request size of the allocation that failed with std::bad_alloc.
// All state is constant-initialized (BSS) and lock-free: operator new may be
// called before any static constructor runs.
namespace {

constexpr std::uint64_t kHeapMagicLive = 0x4447484150303031ULL;
constexpr std::uint64_t kHeapMagicDead = 0x4447484150303032ULL;
constexpr std::size_t kHeapHeaderSize = 24;

struct HeapBlockHeader {
  void* base;
  std::uint64_t magic;
  std::uint64_t size;
};
static_assert(sizeof(HeapBlockHeader) == kHeapHeaderSize,
              "heap block header must be 24 bytes");

std::atomic<std::uint64_t> g_heap_live_bytes{0};
std::atomic<std::uint64_t> g_heap_peak_bytes{0};
std::atomic<std::uint64_t> g_heap_alloc_count{0};
std::atomic<std::uint64_t> g_heap_free_count{0};
std::atomic<std::uint64_t> g_heap_failed_count{0};
std::atomic<std::uint64_t> g_heap_failed_bytes{0};

std::size_t normalize_heap_alignment(std::size_t alignment) noexcept {
  if (alignment <= 16) {
    return 16;
  }
  std::size_t p = 16;
  while (p < alignment &&
         p <= (std::numeric_limits<std::size_t>::max() >> 1)) {
    p <<= 1;
  }
  return p < alignment ? alignment : p;
}

void record_heap_failure(std::size_t size) noexcept {
  g_heap_failed_count.fetch_add(1, std::memory_order_relaxed);
  g_heap_failed_bytes.store(static_cast<std::uint64_t>(size),
                            std::memory_order_relaxed);
}

void* tracked_allocate(std::size_t size, std::size_t alignment) noexcept {
  const std::size_t align = normalize_heap_alignment(alignment);
  const std::size_t max_size = std::numeric_limits<std::size_t>::max();
  if (align > max_size - kHeapHeaderSize ||
      size > max_size - kHeapHeaderSize - (align - 1)) {
    record_heap_failure(size);
    return nullptr;
  }
  void* raw = std::malloc(size + kHeapHeaderSize + (align - 1));
  if (raw == nullptr) {
    record_heap_failure(size);
    return nullptr;
  }
  const std::uintptr_t addr =
      reinterpret_cast<std::uintptr_t>(raw) + kHeapHeaderSize;
  const std::uintptr_t aligned =
      (addr + (align - 1)) & ~(static_cast<std::uintptr_t>(align) - 1);
  HeapBlockHeader* header =
      reinterpret_cast<HeapBlockHeader*>(aligned - kHeapHeaderSize);
  header->base = raw;
  header->magic = kHeapMagicLive;
  header->size = static_cast<std::uint64_t>(size);
  const std::uint64_t live =
      g_heap_live_bytes.fetch_add(size, std::memory_order_relaxed) + size;
  std::uint64_t peak = g_heap_peak_bytes.load(std::memory_order_relaxed);
  while (live > peak &&
         !g_heap_peak_bytes.compare_exchange_weak(
             peak, live, std::memory_order_relaxed)) {
  }
  g_heap_alloc_count.fetch_add(1, std::memory_order_relaxed);
  return reinterpret_cast<void*>(aligned);
}

void tracked_deallocate(void* pointer) noexcept {
  if (pointer == nullptr) {
    return;
  }
  const std::uintptr_t addr = reinterpret_cast<std::uintptr_t>(pointer);
  if (addr < kHeapHeaderSize) {
    return;
  }
  HeapBlockHeader* header =
      reinterpret_cast<HeapBlockHeader*>(addr - kHeapHeaderSize);
  if (header->magic != kHeapMagicLive) {
    // Not allocated by tracked_allocate (should not happen); leak rather
    // than guess at a base pointer while the process may be crashing.
    return;
  }
  header->magic = kHeapMagicDead;
  const std::uint64_t size = header->size;
  void* base = header->base;
  g_heap_live_bytes.fetch_sub(size, std::memory_order_relaxed);
  g_heap_free_count.fetch_add(1, std::memory_order_relaxed);
  std::free(base);
}

}  // namespace

namespace dg::ps4app {
namespace detail {

void* tracked_heap_allocate(std::size_t size, std::size_t alignment) noexcept {
  return tracked_allocate(size, alignment);
}

void tracked_heap_free(void* pointer) noexcept {
  tracked_deallocate(pointer);
}

}  // namespace detail
}  // namespace dg::ps4app

// The global operator new/delete overrides are PS4-only. On that target the
// C++ runtime is a static archive with weak allocator symbols, so a strong
// definition in this object interposes cleanly. Host builds deliberately keep
// the platform allocator: on Windows/MinGW libstdc++ is a DLL with its own
// operator new/delete, and overriding only the executable's copy would make
// objects allocated on one side of the DLL boundary get freed on the other
// (status 0xC0000374, heap corruption). Host tests drive the same tracking
// code through detail::tracked_heap_allocate/free instead.
#if defined(__ORBIS__)

void* operator new(std::size_t size) {
  void* p = tracked_allocate(size, 16);
  if (p == nullptr) {
#if defined(__cpp_exceptions) || defined(__EXCEPTIONS)
    throw std::bad_alloc();
#else
    std::abort();
#endif
  }
  return p;
}

void* operator new[](std::size_t size) { return ::operator new(size); }

void* operator new(std::size_t size, const std::nothrow_t&) noexcept {
  return tracked_allocate(size, 16);
}

void* operator new[](std::size_t size, const std::nothrow_t&) noexcept {
  return tracked_allocate(size, 16);
}

#if defined(__cpp_aligned_new)
void* operator new(std::size_t size, std::align_val_t alignment) {
  void* p =
      tracked_allocate(size, static_cast<std::size_t>(alignment));
  if (p == nullptr) {
#if defined(__cpp_exceptions) || defined(__EXCEPTIONS)
    throw std::bad_alloc();
#else
    std::abort();
#endif
  }
  return p;
}

void* operator new[](std::size_t size, std::align_val_t alignment) {
  return ::operator new(size, alignment);
}

void* operator new(std::size_t size, std::align_val_t alignment,
                   const std::nothrow_t&) noexcept {
  return tracked_allocate(size, static_cast<std::size_t>(alignment));
}

void* operator new[](std::size_t size, std::align_val_t alignment,
                     const std::nothrow_t&) noexcept {
  return tracked_allocate(size, static_cast<std::size_t>(alignment));
}
#endif  // __cpp_aligned_new

void operator delete(void* pointer) noexcept { tracked_deallocate(pointer); }
void operator delete[](void* pointer) noexcept {
  tracked_deallocate(pointer);
}
void operator delete(void* pointer, std::size_t) noexcept {
  tracked_deallocate(pointer);
}
void operator delete[](void* pointer, std::size_t) noexcept {
  tracked_deallocate(pointer);
}
void operator delete(void* pointer, const std::nothrow_t&) noexcept {
  tracked_deallocate(pointer);
}
void operator delete[](void* pointer, const std::nothrow_t&) noexcept {
  tracked_deallocate(pointer);
}
#if defined(__cpp_aligned_new)
void operator delete(void* pointer, std::align_val_t) noexcept {
  tracked_deallocate(pointer);
}
void operator delete[](void* pointer, std::align_val_t) noexcept {
  tracked_deallocate(pointer);
}
void operator delete(void* pointer, std::size_t, std::align_val_t) noexcept {
  tracked_deallocate(pointer);
}
void operator delete[](void* pointer, std::size_t, std::align_val_t) noexcept {
  tracked_deallocate(pointer);
}
void operator delete(void* pointer, std::align_val_t,
                     const std::nothrow_t&) noexcept {
  tracked_deallocate(pointer);
}
void operator delete[](void* pointer, std::align_val_t,
                       const std::nothrow_t&) noexcept {
  tracked_deallocate(pointer);
}
#endif  // __cpp_aligned_new

#endif  // defined(__ORBIS__)

namespace dg::ps4app {
namespace {

constexpr std::size_t kDirCap = 512;
constexpr std::size_t kPathCap = 1024;
constexpr std::size_t kFieldCap = 256;
constexpr std::size_t kCheckpointCap = 512;
constexpr std::size_t kMaxSignalSlots = 8;
constexpr int kCrashExitCode = 3;

using SignalHandler = void (*)(int);

struct SignalSlot {
  int sig = 0;
  SignalHandler prev = nullptr;
};

struct GlobalCrashState {
  bool installed = false;
  char report_dir[kDirCap] = {0};
  char fallback_dir[kDirCap] = {0};
  char version[kFieldCap] = {0};
  char log_file[kDirCap] = {0};
  char telemetry_file[kDirCap] = {0};
  char checkpoint[kCheckpointCap] = {0};
  dg::core::Telemetry* telemetry = nullptr;
  std::terminate_handler prev_terminate = nullptr;
  SignalSlot slots[kMaxSignalSlots];
  std::size_t slot_count = 0;
};

GlobalCrashState g_state;
volatile std::sig_atomic_t g_in_crash = 0;

void copy_cstr(char* dest, std::size_t cap, const char* src) noexcept {
  if (dest == nullptr || cap == 0) {
    return;
  }
  if (src == nullptr) {
    dest[0] = '\0';
    return;
  }
  std::size_t i = 0;
  while (i + 1 < cap && src[i] != '\0') {
    dest[i] = src[i];
    ++i;
  }
  dest[i] = '\0';
}

void copy_text(char* dest, std::size_t cap, const std::string& src) noexcept {
  if (dest == nullptr || cap == 0) {
    return;
  }
  const std::size_t n = src.size() < cap - 1 ? src.size() : cap - 1;
  if (n > 0) {
    std::memcpy(dest, src.data(), n);
  }
  dest[n] = '\0';
}

long current_pid() noexcept {
#if defined(_WIN32)
  return static_cast<long>(_getpid());
#else
  return static_cast<long>(getpid());
#endif
}

void format_utc(std::time_t value, char* out, std::size_t cap) noexcept {
  if (out == nullptr || cap == 0) {
    return;
  }
#if defined(_WIN32)
  std::tm* tm_value = std::gmtime(&value);
#else
  std::tm storage{};
  std::tm* tm_value = ::gmtime_r(&value, &storage);
#endif
  if (tm_value == nullptr ||
      std::strftime(out, cap, "%Y-%m-%dT%H:%M:%SZ", tm_value) == 0) {
    std::snprintf(out, cap, "%s", "1970-01-01T00:00:00Z");
  }
}

std::string sanitize_line(const std::string& input) {
  std::string out;
  out.reserve(input.size());
  for (const char c : input) {
    const unsigned char byte = static_cast<unsigned char>(c);
    if (c == '\r' || c == '\n' || c == '\t') {
      out.push_back(' ');
    } else if (byte < 0x20 || byte == 0x7f) {
      out.push_back('?');
    } else {
      out.push_back(c);
    }
  }
  return out;
}

std::string join_path(const std::string& dir, const std::string& leaf) {
  if (dir.empty()) {
    return leaf;
  }
  const char last = dir.back();
  if (last == '/' || last == '\\') {
    return dir + leaf;
  }
  return dir + "/" + leaf;
}

std::string demangle_type_name(const char* mangled) {
  if (mangled == nullptr) {
    return "unknown";
  }
#ifdef DG_CRASH_HANDLER_HAVE_CXXABI
  int status = 0;
  char* demangled = abi::__cxa_demangle(mangled, nullptr, nullptr, &status);
  if (status == 0 && demangled != nullptr) {
    std::string result(demangled);
    std::free(demangled);
    return result;
  }
  std::free(demangled);
#endif
  return std::string(mangled);
}

void fill_time_fields(CrashReport* report) {
  if (report->timestamp_unix == 0) {
    const std::time_t now = std::time(nullptr);
    report->timestamp_unix =
        now > 0 ? static_cast<std::uint64_t>(now) : 0;
  }
  if (report->timestamp_utc.empty()) {
    char buffer[32];
    format_utc(static_cast<std::time_t>(report->timestamp_unix), buffer,
               sizeof(buffer));
    report->timestamp_utc = buffer;
  }
}

// Writes one report into `dir` (creating it when needed). Returns false with
// *error on any I/O failure; out_paths is filled once the report file exists.
bool write_crash_report_in_dir(const std::string& dir, const CrashReport& input,
                               CrashReportPaths* out_paths,
                               std::string* error) {
  auto fail = [error](const std::string& message) {
    if (error != nullptr) {
      *error = message;
    }
    return false;
  };
  if (dir.empty()) {
    return fail("crash report directory is empty");
  }
  std::string dir_error;
  if (!dg::platform::createDirectories(dir, &dir_error)) {
    return fail("cannot create crash report directory '" + dir + "': " +
                dir_error);
  }
  CrashReport report = input;
  fill_time_fields(&report);

  const std::string base = "crash-" +
                           std::to_string(report.timestamp_unix) + "-" +
                           std::to_string(current_pid());
  std::string report_path;
  std::FILE* file = nullptr;
  for (int suffix = 0; suffix < 100; ++suffix) {
    const std::string name =
        base + (suffix == 0 ? std::string() : ("-" + std::to_string(suffix))) +
        ".txt";
    const std::string candidate = join_path(dir, name);
    std::FILE* existing = std::fopen(candidate.c_str(), "rb");
    if (existing != nullptr) {
      std::fclose(existing);
      continue;
    }
    file = std::fopen(candidate.c_str(), "wb");
    if (file != nullptr) {
      report_path = candidate;
      break;
    }
  }
  if (file == nullptr) {
    return fail("cannot create crash report file in '" + dir + "'");
  }
  const std::string body = formatCrashReport(report);
  const std::size_t written = std::fwrite(body.data(), 1, body.size(), file);
  const bool flush_ok = std::fflush(file) == 0;
  const bool close_ok = std::fclose(file) == 0;
  if (written != body.size() || !flush_ok || !close_ok) {
    return fail("short write while writing crash report '" + report_path +
                "'");
  }

  const std::string index_path = join_path(dir, "crash.log");
  std::FILE* index = std::fopen(index_path.c_str(), "ab");
  if (index == nullptr) {
    return fail("cannot append crash index '" + index_path + "'");
  }
  const std::string row =
      report.timestamp_utc + " [CRASH] kind=" + sanitize_line(report.kind) +
      " detail=" + sanitize_line(report.detail) + " report=" + report_path +
      "\n";
  const std::size_t row_written =
      std::fwrite(row.data(), 1, row.size(), index);
  const bool row_flush_ok = std::fflush(index) == 0;
  std::fclose(index);
  if (row_written != row.size() || !row_flush_ok) {
    return fail("short write while appending crash index '" + index_path +
                "'");
  }

  if (out_paths != nullptr) {
    out_paths->directory = dir;
    out_paths->report_file = report_path;
    out_paths->index_file = index_path;
  }
  if (error != nullptr) {
    error->clear();
  }
  return true;
}

// Signal-safe (static buffers + stdio only) report writer used by the fatal
// signal handler.
bool raw_write_report_in_dir(const char* dir, const char* kind,
                             const char* detail, char* report_path_out,
                             std::size_t report_path_cap) noexcept {
  if (dir == nullptr || dir[0] == '\0') {
    return false;
  }
  const std::time_t now = std::time(nullptr);
  char time_buf[32];
  format_utc(now, time_buf, sizeof(time_buf));
  const unsigned long long stamp =
      now > 0 ? static_cast<unsigned long long>(now) : 0ULL;
  const long pid = current_pid();
  char candidate[kPathCap];
  for (int suffix = 0; suffix < 100; ++suffix) {
    if (suffix == 0) {
      std::snprintf(candidate, sizeof(candidate), "%s/crash-%llu-%ld.txt", dir,
                    stamp, pid);
    } else {
      std::snprintf(candidate, sizeof(candidate), "%s/crash-%llu-%ld-%d.txt",
                    dir, stamp, pid, suffix);
    }
    std::FILE* existing = std::fopen(candidate, "rb");
    if (existing != nullptr) {
      std::fclose(existing);
      continue;
    }
    std::FILE* file = std::fopen(candidate, "wb");
    if (file == nullptr) {
      return false;
    }
    std::fprintf(file, "Drunken Goddess Reflux PS4 crash report\n");
    std::fprintf(file, "schema: dg.ps4-crash-report/1\n");
    std::fprintf(file, "kind: %s\n", kind != nullptr ? kind : "unknown");
    std::fprintf(file, "detail: %s\n", detail != nullptr ? detail : "");
    std::fprintf(file, "timestamp_utc: %s\n", time_buf);
    std::fprintf(file, "timestamp_unix: %llu\n", stamp);
    std::fprintf(file, "version: %s\n", g_state.version);
    std::fprintf(file, "log_file: %s\n", g_state.log_file);
    std::fprintf(file, "telemetry_file: %s\n", g_state.telemetry_file);
    std::fprintf(file, "checkpoint: %s\n", g_state.checkpoint);
    const HeapDiagnostics heap = heapDiagnostics();
    const DirectMmapDiagnostics mmap = directMmapDiagnostics();
    std::fprintf(file, "heap_live_bytes: %llu\n",
                 static_cast<unsigned long long>(heap.live_bytes));
    std::fprintf(file, "heap_peak_bytes: %llu\n",
                 static_cast<unsigned long long>(heap.peak_bytes));
    std::fprintf(file, "heap_alloc_count: %llu\n",
                 static_cast<unsigned long long>(heap.alloc_count));
    std::fprintf(file, "heap_free_count: %llu\n",
                 static_cast<unsigned long long>(heap.free_count));
    std::fprintf(file, "heap_failed_count: %llu\n",
                 static_cast<unsigned long long>(heap.failed_count));
    std::fprintf(file, "heap_failed_bytes: %llu\n",
                 static_cast<unsigned long long>(heap.failed_bytes));
    std::fprintf(file, "direct_mmap_active: %llu\n",
                 static_cast<unsigned long long>(mmap.active));
    std::fprintf(file, "direct_carves: %llu\n",
                 static_cast<unsigned long long>(mmap.carves));
    std::fprintf(file, "direct_held_bytes: %llu\n",
                 static_cast<unsigned long long>(mmap.held_bytes));
    std::fprintf(file, "direct_live_bytes: %llu\n",
                 static_cast<unsigned long long>(mmap.live_bytes));
    std::fprintf(file, "direct_peak_live_bytes: %llu\n",
                 static_cast<unsigned long long>(mmap.peak_live_bytes));
    std::fprintf(file, "direct_map_calls: %llu\n",
                 static_cast<unsigned long long>(mmap.map_calls));
    std::fprintf(file, "direct_unmap_calls: %llu\n",
                 static_cast<unsigned long long>(mmap.unmap_calls));
    std::fprintf(file, "direct_fallback_calls: %llu\n",
                 static_cast<unsigned long long>(mmap.fallback_calls));
    std::fprintf(file, "direct_fallback_bytes: %llu\n",
                 static_cast<unsigned long long>(mmap.fallback_bytes));
    std::fprintf(file, "direct_anomalies: %llu\n",
                 static_cast<unsigned long long>(mmap.anomalies));
    std::fprintf(file, "direct_last_error: %llu\n",
                 static_cast<unsigned long long>(mmap.last_error));
    std::fprintf(file, "direct_last_error_bytes: %llu\n",
                 static_cast<unsigned long long>(mmap.last_error_bytes));
    (void)std::fflush(file);
    std::fclose(file);
    if (report_path_out != nullptr && report_path_cap > 0) {
      copy_cstr(report_path_out, report_path_cap, candidate);
    }
    char index_path[kPathCap];
    std::snprintf(index_path, sizeof(index_path), "%s/crash.log", dir);
    std::FILE* index = std::fopen(index_path, "ab");
    if (index != nullptr) {
      std::fprintf(index, "%s [CRASH] kind=%s detail=%s report=%s\n", time_buf,
                   kind != nullptr ? kind : "unknown",
                   detail != nullptr ? detail : "", candidate);
      (void)std::fflush(index);
      std::fclose(index);
    }
    return true;
  }
  return false;
}

[[noreturn]] void raw_crash_exit(const char* kind, const char* detail,
                                 int exit_code) noexcept {
  g_in_crash = 1;
  char report_path[kPathCap] = {0};
  bool wrote = raw_write_report_in_dir(g_state.report_dir, kind, detail,
                                       report_path, sizeof(report_path));
  if (!wrote) {
    wrote = raw_write_report_in_dir(g_state.fallback_dir, kind, detail,
                                    report_path, sizeof(report_path));
  }
  char message[kPathCap + 256];
  if (wrote) {
    std::snprintf(message, sizeof(message),
                  "crash report=%s kind=%s detail=%s", report_path,
                  kind != nullptr ? kind : "unknown",
                  detail != nullptr ? detail : "");
  } else {
    std::snprintf(message, sizeof(message),
                  "crash (no report file written) kind=%s detail=%s",
                  kind != nullptr ? kind : "unknown",
                  detail != nullptr ? detail : "");
  }
  std::fprintf(stderr, "[FATAL] %s\n", message);
  (void)std::fflush(stderr);
  if (g_state.telemetry != nullptr) {
    (void)g_state.telemetry->handle_fatal_message(message);
  }
  std::_Exit(exit_code);
}

void fill_runtime_diagnostics(CrashReport* report) {
  if (report == nullptr) {
    return;
  }
  const HeapDiagnostics heap = heapDiagnostics();
  report->heap_live_bytes = heap.live_bytes;
  report->heap_peak_bytes = heap.peak_bytes;
  report->heap_alloc_count = heap.alloc_count;
  report->heap_free_count = heap.free_count;
  report->heap_failed_count = heap.failed_count;
  report->heap_failed_bytes = heap.failed_bytes;
  const DirectMmapDiagnostics mmap = directMmapDiagnostics();
  report->direct_mmap_active = mmap.active;
  report->direct_carves = mmap.carves;
  report->direct_held_bytes = mmap.held_bytes;
  report->direct_live_bytes = mmap.live_bytes;
  report->direct_peak_live_bytes = mmap.peak_live_bytes;
  report->direct_map_calls = mmap.map_calls;
  report->direct_unmap_calls = mmap.unmap_calls;
  report->direct_fallback_calls = mmap.fallback_calls;
  report->direct_fallback_bytes = mmap.fallback_bytes;
  report->direct_anomalies = mmap.anomalies;
  report->direct_last_error = mmap.last_error;
  report->direct_last_error_bytes = mmap.last_error_bytes;
}

[[noreturn]] void finish_with_written_report(const std::string& report_dir,
                                             const std::string& fallback_dir,
                                             CrashReport report,
                                             dg::core::Telemetry* telemetry,
                                             int exit_code) {
  if (report.version.empty()) {
    report.version = g_state.version;
  }
  if (report.log_file.empty()) {
    report.log_file = g_state.log_file;
  }
  if (report.telemetry_file.empty()) {
    report.telemetry_file = g_state.telemetry_file;
  }
  if (report.checkpoint.empty()) {
    report.checkpoint = g_state.checkpoint;
  }
  fill_runtime_diagnostics(&report);
  CrashReportPaths paths;
  std::string error;
  bool wrote = write_crash_report_in_dir(report_dir, report, &paths, &error);
  if (!wrote && !fallback_dir.empty() && fallback_dir != report_dir) {
    wrote =
        write_crash_report_in_dir(fallback_dir, report, &paths, &error);
  }
  std::string message;
  if (wrote) {
    message = "crash report=" + paths.report_file +
              " kind=" + sanitize_line(report.kind) +
              " detail=" + sanitize_line(report.detail);
  } else {
    message = "crash (no report file written: " + sanitize_line(error) +
              ") kind=" + sanitize_line(report.kind) +
              " detail=" + sanitize_line(report.detail);
  }
  std::fprintf(stderr, "[FATAL] %s\n", message.c_str());
  (void)std::fflush(stderr);
  dg::core::Telemetry* sink =
      telemetry != nullptr ? telemetry : g_state.telemetry;
  if (sink != nullptr) {
    (void)sink->handle_fatal_message(message.c_str());
  }
  std::_Exit(exit_code);
}

}  // namespace

void setCrashCheckpoint(const char* checkpoint) noexcept {
  char* dest = g_state.checkpoint;
  const std::size_t cap = sizeof(g_state.checkpoint);
  if (dest == nullptr || cap == 0) {
    return;
  }
  if (checkpoint == nullptr) {
    dest[0] = '\0';
    return;
  }
  std::size_t i = 0;
  while (i + 1 < cap && checkpoint[i] != '\0') {
    unsigned char c = static_cast<unsigned char>(checkpoint[i]);
    if (c == '\r' || c == '\n' || c == '\t') {
      c = ' ';
    } else if (c < 0x20 || c == 0x7f) {
      c = '?';
    }
    dest[i] = static_cast<char>(c);
    ++i;
  }
  dest[i] = '\0';
}

HeapDiagnostics heapDiagnostics() noexcept {
  HeapDiagnostics out;
  out.live_bytes = g_heap_live_bytes.load(std::memory_order_relaxed);
  out.peak_bytes = g_heap_peak_bytes.load(std::memory_order_relaxed);
  out.alloc_count = g_heap_alloc_count.load(std::memory_order_relaxed);
  out.free_count = g_heap_free_count.load(std::memory_order_relaxed);
  out.failed_count = g_heap_failed_count.load(std::memory_order_relaxed);
  out.failed_bytes = g_heap_failed_bytes.load(std::memory_order_relaxed);
  return out;
}

const char* crashSignalName(int signal_number) noexcept {
  switch (signal_number) {
#ifdef SIGABRT
    case SIGABRT:
      return "SIGABRT";
#endif
#ifdef SIGFPE
    case SIGFPE:
      return "SIGFPE";
#endif
#ifdef SIGILL
    case SIGILL:
      return "SIGILL";
#endif
#ifdef SIGSEGV
    case SIGSEGV:
      return "SIGSEGV";
#endif
#ifdef SIGBUS
    case SIGBUS:
      return "SIGBUS";
#endif
#ifdef SIGTERM
    case SIGTERM:
      return "SIGTERM";
#endif
#ifdef SIGINT
    case SIGINT:
      return "SIGINT";
#endif
    default:
      break;
  }
  return "SIG?";
}

std::string formatCrashReport(const CrashReport& input) {
  CrashReport report = input;
  fill_time_fields(&report);
  std::string body;
  body += "Drunken Goddess Reflux PS4 crash report\n";
  body += "schema: dg.ps4-crash-report/1\n";
  body += "kind: " + sanitize_line(report.kind) + "\n";
  body += "detail: " + sanitize_line(report.detail) + "\n";
  body += "timestamp_utc: " + sanitize_line(report.timestamp_utc) + "\n";
  body += "timestamp_unix: " + std::to_string(report.timestamp_unix) + "\n";
  body += "version: " + sanitize_line(report.version) + "\n";
  body += "log_file: " + sanitize_line(report.log_file) + "\n";
  body += "telemetry_file: " + sanitize_line(report.telemetry_file) + "\n";
  body += "checkpoint: " + sanitize_line(report.checkpoint) + "\n";
  body += "heap_live_bytes: " + std::to_string(report.heap_live_bytes) + "\n";
  body += "heap_peak_bytes: " + std::to_string(report.heap_peak_bytes) + "\n";
  body += "heap_alloc_count: " + std::to_string(report.heap_alloc_count) + "\n";
  body += "heap_free_count: " + std::to_string(report.heap_free_count) + "\n";
  body += "heap_failed_count: " + std::to_string(report.heap_failed_count) + "\n";
  body += "heap_failed_bytes: " + std::to_string(report.heap_failed_bytes) + "\n";
  body += "direct_mmap_active: " + std::to_string(report.direct_mmap_active) + "\n";
  body += "direct_carves: " + std::to_string(report.direct_carves) + "\n";
  body += "direct_held_bytes: " + std::to_string(report.direct_held_bytes) + "\n";
  body += "direct_live_bytes: " + std::to_string(report.direct_live_bytes) + "\n";
  body += "direct_peak_live_bytes: " + std::to_string(report.direct_peak_live_bytes) + "\n";
  body += "direct_map_calls: " + std::to_string(report.direct_map_calls) + "\n";
  body += "direct_unmap_calls: " + std::to_string(report.direct_unmap_calls) + "\n";
  body += "direct_fallback_calls: " + std::to_string(report.direct_fallback_calls) + "\n";
  body += "direct_fallback_bytes: " + std::to_string(report.direct_fallback_bytes) + "\n";
  body += "direct_anomalies: " + std::to_string(report.direct_anomalies) + "\n";
  body += "direct_last_error: " + std::to_string(report.direct_last_error) + "\n";
  body += "direct_last_error_bytes: " + std::to_string(report.direct_last_error_bytes) + "\n";
  return body;
}

bool writeCrashReport(const std::string& report_dir, const CrashReport& report,
                      CrashReportPaths* out_paths, std::string* error) {
  return write_crash_report_in_dir(report_dir, report, out_paths, error);
}

CrashHandler::CrashHandler() = default;

CrashHandler::~CrashHandler() { restore(); }

bool CrashHandler::install(const CrashHandlerOptions& options,
                           std::string* error) {
  if (installed_) {
    restore();
  }
  if (error != nullptr) {
    error->clear();
  }
  CrashHandlerOptions resolved = options;
  if (resolved.report_dir.empty()) {
    resolved.report_dir = kPs4CrashReportDirDefault;
  }
  if (resolved.fallback_report_dir.empty()) {
    resolved.fallback_report_dir = kPs4CrashReportDirFallback;
  }
  std::string primary_error;
  const bool primary_ok =
      dg::platform::createDirectories(resolved.report_dir, &primary_error);
  std::string fallback_error;
  const bool fallback_ok = dg::platform::createDirectories(
      resolved.fallback_report_dir, &fallback_error);
  if (!primary_ok && !fallback_ok) {
    if (error != nullptr) {
      *error = "cannot create crash report directories: '" +
               resolved.report_dir + "': " + primary_error + "; '" +
               resolved.fallback_report_dir + "': " + fallback_error;
    }
    return false;
  }

  copy_text(g_state.report_dir, sizeof(g_state.report_dir),
            resolved.report_dir);
  copy_text(g_state.fallback_dir, sizeof(g_state.fallback_dir),
            resolved.fallback_report_dir);
  copy_text(g_state.version, sizeof(g_state.version), resolved.version);
  copy_text(g_state.log_file, sizeof(g_state.log_file), resolved.log_file);
  copy_text(g_state.telemetry_file, sizeof(g_state.telemetry_file),
            resolved.telemetry_file);
  copy_text(g_state.checkpoint, sizeof(g_state.checkpoint), std::string());
  g_state.telemetry = resolved.telemetry;
  g_state.slot_count = 0;
  g_in_crash = 0;

  g_state.prev_terminate =
      std::set_terminate(&CrashHandler::handleTerminate);
  const int signals[] = {
      SIGABRT, SIGSEGV, SIGFPE, SIGILL,
#ifdef SIGBUS
      SIGBUS,
#endif
  };
  for (const int sig : signals) {
    const SignalHandler previous =
        std::signal(sig, &CrashHandler::handleSignal);
    if (previous != SIG_ERR && g_state.slot_count < kMaxSignalSlots) {
      g_state.slots[g_state.slot_count].sig = sig;
      g_state.slots[g_state.slot_count].prev = previous;
      ++g_state.slot_count;
    }
  }
  g_state.installed = true;
  options_ = std::move(resolved);
  installed_ = true;
  return true;
}

void CrashHandler::restore() {
  if (!installed_) {
    return;
  }
  for (std::size_t i = g_state.slot_count; i > 0; --i) {
    const SignalSlot& slot = g_state.slots[i - 1];
    (void)std::signal(slot.sig, slot.prev);
  }
  g_state.slot_count = 0;
  if (g_state.prev_terminate != nullptr) {
    (void)std::set_terminate(g_state.prev_terminate);
    g_state.prev_terminate = nullptr;
  }
  g_state.telemetry = nullptr;
  g_state.installed = false;
  installed_ = false;
}

void CrashHandler::setCheckpoint(const std::string& checkpoint) {
  setCrashCheckpoint(checkpoint.c_str());
}

[[noreturn]] void CrashHandler::handleFatal(CrashReport report,
                                            int exit_code) {
  const std::string report_dir =
      !options_.report_dir.empty() ? options_.report_dir
                                   : std::string(kPs4CrashReportDirDefault);
  const std::string fallback_dir =
      !options_.fallback_report_dir.empty()
          ? options_.fallback_report_dir
          : std::string(kPs4CrashReportDirFallback);
  dg::core::Telemetry* telemetry =
      options_.telemetry != nullptr ? options_.telemetry : g_state.telemetry;
  finish_with_written_report(report_dir, fallback_dir, std::move(report),
                             telemetry, exit_code);
}

[[noreturn]] void CrashHandler::handleTerminate() {
  if (g_in_crash) {
    std::_Exit(kCrashExitCode);
  }
  g_in_crash = 1;
  CrashReport report;
  report.kind = "uncaught-exception";
  report.version = g_state.version;
  report.log_file = g_state.log_file;
  report.telemetry_file = g_state.telemetry_file;
  report.checkpoint = g_state.checkpoint;
  fill_time_fields(&report);
  std::exception_ptr current = std::current_exception();
  if (current) {
    try {
      std::rethrow_exception(current);
    } catch (const std::exception& error) {
      report.detail =
          demangle_type_name(typeid(error).name()) + ": " +
          sanitize_line(error.what() != nullptr ? error.what() : "");
    } catch (...) {
      report.detail = "unknown C++ exception";
    }
  } else {
    report.detail = "std::terminate called without an active exception";
  }
  finish_with_written_report(g_state.report_dir, g_state.fallback_dir,
                             std::move(report), g_state.telemetry,
                             kCrashExitCode);
}

[[noreturn]] void CrashHandler::handleSignal(int signal_number) {
  if (g_in_crash) {
    (void)std::signal(signal_number, SIG_DFL);
    (void)std::raise(signal_number);
    std::_Exit(kCrashExitCode);
  }
  char detail[96];
  std::snprintf(detail, sizeof(detail), "%s (%d)",
                crashSignalName(signal_number), signal_number);
  raw_crash_exit("signal", detail, kCrashExitCode);
}

}  // namespace dg::ps4app
