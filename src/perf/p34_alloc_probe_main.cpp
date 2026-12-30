// p34 host heap-allocation probe for the deterministic runtime session (agent-47).
//
// Purpose: measure per-frame / per-tick C++ heap allocation churn on the real
// runtime path (docs/ps4/runtime_constraints.md section 3 design rule: "No
// unbounded per-frame heap allocation in main/render/audio loops; use frame
// arenas reset at frame boundaries and fixed pools for assets/entities").
//
// The probe replaces global operator new/delete inside the probe process with
// counting versions (no repo runtime file is modified or recompiled), runs the
// untouched dg::app::run_runtime_app() CLI in-process and writes a small JSON
// report:
//   * total allocations / allocated bytes / frees / live and peak live bytes
//   * per-call-site table (top N sites by allocation count, address relative to
//     the executable image base plus return-address offset) so the Python
//     orchestrator (tools/ps4/perf/p34_alloc_profile.py) can symbolise them
//     with addr2line/nm and compute marginal per-tick cost between tick counts
//     (allocs(2N) - allocs(N)) / N.
//
// Usage:
//   dg_perf_alloc_probe --alloc-report <out.json> [--alloc-label <name>]
//                       [--alloc-top <n>] [-- <dg_runtime args...>]
// or without "--": runtime arguments are passed through unchanged. The probe
// only consumes its own --alloc-* flags. Exit code is the runtime's exit code.
//
// This is a host-only developer tool (never built for PS4, no game binaries or
// original assets involved). It performs no game logic and never changes
// runtime output; trace/framebuffer hashes are produced by the runtime itself.

#include <atomic>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <iostream>
#include <new>
#include <utility>
#include <string>
#include <vector>

#if defined(_WIN32)
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>
#include <psapi.h>
#include <malloc.h>
#else
#include <malloc.h>
#include <sys/resource.h>
#include <unistd.h>
#endif

#include "runtime/runtime_app.h"

namespace {

// Trivially initialised POD globals: safe before dynamic initialisation runs
// (operator new can be called by static constructors before main).
std::atomic<bool> g_counting{false};
std::atomic<std::uint64_t> g_alloc_count{0};
std::atomic<std::uint64_t> g_alloc_bytes{0};
std::atomic<std::uint64_t> g_free_count{0};
std::atomic<std::uint64_t> g_free_bytes{0};
std::atomic<std::uint64_t> g_live_bytes{0};
std::atomic<std::uint64_t> g_peak_live_bytes{0};

constexpr std::size_t kSiteSlots = 16384;  // power of two
struct SiteEntry {
  std::uintptr_t site;  // 0 = empty
  std::uint64_t count;
  std::uint64_t bytes;
};
SiteEntry g_sites[kSiteSlots];
std::atomic<std::uint64_t> g_site_overflow{0};

inline std::uintptr_t caller_site() {
#if defined(__GNUC__) || defined(__clang__)
  return reinterpret_cast<std::uintptr_t>(__builtin_return_address(0));
#else
  return 0;
#endif
}

inline void record_alloc(std::size_t bytes, std::uintptr_t site) noexcept {
  g_alloc_count.fetch_add(1, std::memory_order_relaxed);
  g_alloc_bytes.fetch_add(bytes, std::memory_order_relaxed);
  const std::uint64_t live =
      g_live_bytes.fetch_add(bytes, std::memory_order_relaxed) + bytes;
  std::uint64_t peak = g_peak_live_bytes.load(std::memory_order_relaxed);
  while (live > peak &&
         !g_peak_live_bytes.compare_exchange_weak(peak, live,
                                                  std::memory_order_relaxed)) {
  }
  if (site == 0) {
    return;
  }
  std::size_t idx = ((site >> 4) * 0x9E3779B97F4A7C15ull) >> 50;
  idx &= (kSiteSlots - 1);
  for (std::size_t probe = 0; probe < 64; ++probe) {
    SiteEntry& e = g_sites[(idx + probe) & (kSiteSlots - 1)];
    const std::uintptr_t cur = e.site;
    if (cur == site) {
      ++e.count;
      e.bytes += bytes;
      return;
    }
    if (cur == 0) {
      // Benign race: profiling runs are single-threaded; a racing writer would
      // at worst double-count one slot, never corrupt memory.
      e.site = site;
      ++e.count;
      e.bytes += bytes;
      return;
    }
  }
  g_site_overflow.fetch_add(1, std::memory_order_relaxed);
}

inline void record_free(void* ptr) noexcept {
  if (ptr == nullptr) {
    return;
  }
  g_free_count.fetch_add(1, std::memory_order_relaxed);
#if defined(_WIN32)
  const std::size_t sz = _msize(ptr);
#else
  const std::size_t sz = malloc_usable_size(ptr);
#endif
  g_free_bytes.fetch_add(sz, std::memory_order_relaxed);
  const std::uint64_t prev = g_live_bytes.load(std::memory_order_relaxed);
  if (prev >= sz) {
    g_live_bytes.fetch_sub(sz, std::memory_order_relaxed);
  } else {
    g_live_bytes.store(0, std::memory_order_relaxed);
  }
}

void* counted_alloc(std::size_t size, std::size_t alignment) noexcept {
  if (!g_counting.load(std::memory_order_relaxed)) {
    if (alignment <= alignof(std::max_align_t)) {
      return std::malloc(size == 0 ? 1 : size);
    }
#if defined(_WIN32)
    return _aligned_malloc(size == 0 ? 1 : size, alignment);
#else
    void* p = nullptr;
    if (posix_memalign(&p, alignment, size == 0 ? 1 : size) != 0) {
      return nullptr;
    }
    return p;
#endif
  }
  void* p = nullptr;
  if (alignment <= alignof(std::max_align_t)) {
    p = std::malloc(size == 0 ? 1 : size);
  } else {
#if defined(_WIN32)
    p = _aligned_malloc(size == 0 ? 1 : size, alignment);
#else
    if (posix_memalign(&p, alignment, size == 0 ? 1 : size) != 0) {
      p = nullptr;
    }
#endif
  }
  if (p != nullptr) {
    record_alloc(size == 0 ? 1 : size, caller_site());
  }
  return p;
}

void counted_free(void* ptr, std::size_t alignment) noexcept {
  if (ptr == nullptr) {
    return;
  }
  if (g_counting.load(std::memory_order_relaxed)) {
    record_free(ptr);
  }
  if (alignment > alignof(std::max_align_t)) {
#if defined(_WIN32)
    _aligned_free(ptr);
#else
    std::free(ptr);
#endif
  } else {
    std::free(ptr);
  }
}

std::uintptr_t image_base() {
#if defined(_WIN32)
  return reinterpret_cast<std::uintptr_t>(GetModuleHandleW(nullptr));
#else
  return 0;
#endif
}

// Host process working set (RSS) for long-run memory-soak evidence.
std::uint64_t process_rss_bytes(bool peak) {
#if defined(_WIN32)
  PROCESS_MEMORY_COUNTERS pmc;
  std::memset(&pmc, 0, sizeof(pmc));
  pmc.cb = sizeof(pmc);
  if (GetProcessMemoryInfo(GetCurrentProcess(), &pmc, sizeof(pmc))) {
    return static_cast<std::uint64_t>(peak ? pmc.PeakWorkingSetSize
                                           : pmc.WorkingSetSize);
  }
  return 0;
#elif defined(__linux__)
  if (peak) {
    struct rusage usage;
    if (getrusage(RUSAGE_SELF, &usage) == 0) {
      return static_cast<std::uint64_t>(usage.ru_maxrss) * 1024ull;
    }
    return 0;
  }
  FILE* f = std::fopen("/proc/self/statm", "rb");
  if (f == nullptr) {
    return 0;
  }
  unsigned long long pages = 0;
  const int got = std::fscanf(f, "%llu", &pages);
  std::fclose(f);
  if (got != 1) {
    return 0;
  }
  return pages * static_cast<std::uint64_t>(sysconf(_SC_PAGESIZE));
#else
  (void)peak;
  return 0;
#endif
}

std::uint64_t parse_flag_u64(int argc, char** argv, const char* flag,
                             std::uint64_t fallback) {
  for (int i = 1; i + 1 < argc; ++i) {
    if (std::strcmp(argv[i], flag) == 0) {
      return std::strtoull(argv[i + 1], nullptr, 10);
    }
  }
  return fallback;
}

const char* parse_flag_str(int argc, char** argv, const char* flag) {
  for (int i = 1; i + 1 < argc; ++i) {
    if (std::strcmp(argv[i], flag) == 0) {
      return argv[i + 1];
    }
  }
  return nullptr;
}

struct SiteRow {
  std::uint64_t rva;
  std::uint64_t count;
  std::uint64_t bytes;
};

}  // namespace

// ---- Global allocation function replacements ------------------------------

void* operator new(std::size_t size) {
  void* p = counted_alloc(size, alignof(std::max_align_t));
  if (p == nullptr && size != 0) {
    throw std::bad_alloc();
  }
  return p;
}
void* operator new[](std::size_t size) {
  void* p = counted_alloc(size, alignof(std::max_align_t));
  if (p == nullptr && size != 0) {
    throw std::bad_alloc();
  }
  return p;
}
void* operator new(std::size_t size, const std::nothrow_t&) noexcept {
  return counted_alloc(size, alignof(std::max_align_t));
}
void* operator new[](std::size_t size, const std::nothrow_t&) noexcept {
  return counted_alloc(size, alignof(std::max_align_t));
}
void* operator new(std::size_t size, std::align_val_t align) {
  void* p = counted_alloc(size, static_cast<std::size_t>(align));
  if (p == nullptr && size != 0) {
    throw std::bad_alloc();
  }
  return p;
}
void* operator new[](std::size_t size, std::align_val_t align) {
  void* p = counted_alloc(size, static_cast<std::size_t>(align));
  if (p == nullptr && size != 0) {
    throw std::bad_alloc();
  }
  return p;
}
void* operator new(std::size_t size, std::align_val_t align,
                   const std::nothrow_t&) noexcept {
  return counted_alloc(size, static_cast<std::size_t>(align));
}
void* operator new[](std::size_t size, std::align_val_t align,
                     const std::nothrow_t&) noexcept {
  return counted_alloc(size, static_cast<std::size_t>(align));
}

void operator delete(void* ptr) noexcept {
  counted_free(ptr, alignof(std::max_align_t));
}
void operator delete[](void* ptr) noexcept {
  counted_free(ptr, alignof(std::max_align_t));
}
void operator delete(void* ptr, std::size_t) noexcept {
  counted_free(ptr, alignof(std::max_align_t));
}
void operator delete[](void* ptr, std::size_t) noexcept {
  counted_free(ptr, alignof(std::max_align_t));
}
void operator delete(void* ptr, const std::nothrow_t&) noexcept {
  counted_free(ptr, alignof(std::max_align_t));
}
void operator delete[](void* ptr, const std::nothrow_t&) noexcept {
  counted_free(ptr, alignof(std::max_align_t));
}
void operator delete(void* ptr, std::align_val_t align) noexcept {
  counted_free(ptr, static_cast<std::size_t>(align));
}
void operator delete[](void* ptr, std::align_val_t align) noexcept {
  counted_free(ptr, static_cast<std::size_t>(align));
}
void operator delete(void* ptr, std::size_t, std::align_val_t align) noexcept {
  counted_free(ptr, static_cast<std::size_t>(align));
}
void operator delete[](void* ptr, std::size_t, std::align_val_t align) noexcept {
  counted_free(ptr, static_cast<std::size_t>(align));
}
void operator delete(void* ptr, std::align_val_t align,
                     const std::nothrow_t&) noexcept {
  counted_free(ptr, static_cast<std::size_t>(align));
}
void operator delete[](void* ptr, std::align_val_t align,
                       const std::nothrow_t&) noexcept {
  counted_free(ptr, static_cast<std::size_t>(align));
}

int main(int argc, char** argv) {
  const char* report_path = parse_flag_str(argc, argv, "--alloc-report");
  const char* label = parse_flag_str(argc, argv, "--alloc-label");
  const std::uint64_t top_n =
      parse_flag_u64(argc, argv, "--alloc-top", 40);
  std::uint64_t ticks = 0;
  for (int i = 1; i + 1 < argc; ++i) {
    if (std::strcmp(argv[i], "--ticks") == 0 ||
        std::strcmp(argv[i], "--frames") == 0) {
      ticks = std::strtoull(argv[i + 1], nullptr, 10);
    }
  }

  // Forward every argument except the probe's own --alloc-* flags (and their
  // values, plus an optional "--" separator) to the runtime app.
  std::vector<const char*> forwarded;
  forwarded.push_back(argc > 0 ? argv[0] : "dg_runtime");
  for (int i = 1; i < argc; ++i) {
    const char* a = argv[i];
    if (std::strcmp(a, "--") == 0) {
      continue;
    }
    if (std::strcmp(a, "--alloc-report") == 0 ||
        std::strcmp(a, "--alloc-label") == 0 ||
        std::strcmp(a, "--alloc-top") == 0) {
      ++i;  // skip value
      continue;
    }
    forwarded.push_back(a);
  }

  // Reset counters after probe startup (arg vector above) so totals cover the
  // complete run_runtime_app() call, including logger/telemetry initialisation.
  std::memset(g_sites, 0, sizeof(g_sites));
  g_alloc_count.store(0, std::memory_order_relaxed);
  g_alloc_bytes.store(0, std::memory_order_relaxed);
  g_free_count.store(0, std::memory_order_relaxed);
  g_free_bytes.store(0, std::memory_order_relaxed);
  g_live_bytes.store(0, std::memory_order_relaxed);
  g_peak_live_bytes.store(0, std::memory_order_relaxed);
  g_site_overflow.store(0, std::memory_order_relaxed);
  g_counting.store(true, std::memory_order_relaxed);

  const auto t0 = std::chrono::steady_clock::now();
  const int rc = dg::app::run_runtime_app(
      static_cast<int>(forwarded.size()), forwarded.data(), std::cout,
      std::cerr);
  const auto t1 = std::chrono::steady_clock::now();

  g_counting.store(false, std::memory_order_relaxed);
  const std::uint64_t elapsed_us =
      static_cast<std::uint64_t>(
          std::chrono::duration_cast<std::chrono::microseconds>(t1 - t0)
              .count());

  const std::uint64_t alloc_count =
      g_alloc_count.load(std::memory_order_relaxed);
  const std::uint64_t alloc_bytes =
      g_alloc_bytes.load(std::memory_order_relaxed);
  const std::uint64_t free_count = g_free_count.load(std::memory_order_relaxed);
  const std::uint64_t free_bytes = g_free_bytes.load(std::memory_order_relaxed);
  const std::uint64_t live_bytes = g_live_bytes.load(std::memory_order_relaxed);
  const std::uint64_t peak_live =
      g_peak_live_bytes.load(std::memory_order_relaxed);
  const std::uint64_t site_overflow =
      g_site_overflow.load(std::memory_order_relaxed);
  const std::uint64_t rss_bytes = process_rss_bytes(false);
  const std::uint64_t rss_peak_bytes = process_rss_bytes(true);

  // Collect the top call sites (small fixed selection sort; probe-side only).
  std::vector<SiteRow> rows;
  const std::uintptr_t base = image_base();
  for (std::size_t i = 0; i < kSiteSlots; ++i) {
    if (g_sites[i].site == 0 || g_sites[i].count == 0) {
      continue;
    }
    SiteRow r;
    const std::uintptr_t site = g_sites[i].site;
    r.rva = static_cast<std::uint64_t>(site >= base ? site - base : site);
    r.count = g_sites[i].count;
    r.bytes = g_sites[i].bytes;
    rows.push_back(r);
  }
  for (std::size_t i = 0; i < rows.size() && i < top_n; ++i) {
    std::size_t best = i;
    for (std::size_t j = i + 1; j < rows.size(); ++j) {
      if (rows[j].count > rows[best].count ||
          (rows[j].count == rows[best].count &&
           rows[j].bytes > rows[best].bytes)) {
        best = j;
      }
    }
    if (best != i) {
      std::swap(rows[i], rows[best]);
    }
  }

  std::string out;
  if (report_path != nullptr) {
    FILE* f = std::fopen(report_path, "wb");
    if (f == nullptr) {
      std::fprintf(stderr, "dg_perf_alloc_probe: cannot write %s\n",
                   report_path);
      return 2;
    }
    // Escape the label for JSON string context (quotes, backslashes, control
    // characters); labels are normally plain ASCII identifiers.
    std::string label_json;
    {
      const std::string label_text = label != nullptr ? label : "run";
      char hex[8];
      for (const unsigned char ch : label_text) {
        if (ch == '"' || ch == '\\') {
          label_json.push_back('\\');
          label_json.push_back(static_cast<char>(ch));
        } else if (ch < 0x20) {
          std::snprintf(hex, sizeof(hex), "\\u%04x", static_cast<unsigned>(ch));
          label_json.append(hex);
        } else {
          label_json.push_back(static_cast<char>(ch));
        }
      }
    }
    std::size_t shown = rows.size() < top_n ? rows.size() : top_n;
    std::fprintf(f,
                 "{\n"
                 "  \"schema\": \"dg.perf.p34_alloc_probe/1\",\n"
                 "  \"label\": \"%s\",\n"
                 "  \"exit_code\": %d,\n"
                 "  \"ticks\": %llu,\n"
                 "  \"elapsed_us\": %llu,\n"
                 "  \"alloc_count\": %llu,\n"
                 "  \"alloc_bytes\": %llu,\n"
                 "  \"free_count\": %llu,\n"
                 "  \"free_bytes\": %llu,\n"
                 "  \"live_bytes_at_exit\": %llu,\n"
                 "  \"peak_live_bytes\": %llu,\n"
                 "  \"rss_bytes\": %llu,\n"
                 "  \"rss_peak_bytes\": %llu,\n"
                 "  \"site_slots_used\": %zu,\n"
                 "  \"site_overflow\": %llu,\n"
                 "  \"image_base\": %llu,\n"
                 "  \"top_sites\": [",
                 label_json.c_str(), rc,
                 static_cast<unsigned long long>(ticks),
                 static_cast<unsigned long long>(elapsed_us),
                 static_cast<unsigned long long>(alloc_count),
                 static_cast<unsigned long long>(alloc_bytes),
                 static_cast<unsigned long long>(free_count),
                 static_cast<unsigned long long>(free_bytes),
                 static_cast<unsigned long long>(live_bytes),
                 static_cast<unsigned long long>(peak_live),
                 static_cast<unsigned long long>(rss_bytes),
                 static_cast<unsigned long long>(rss_peak_bytes),
                 rows.size(),
                 static_cast<unsigned long long>(site_overflow),
                 static_cast<unsigned long long>(base));
    for (std::size_t i = 0; i < shown; ++i) {
      std::fprintf(f, "%s\n    {\"rva\": %llu, \"count\": %llu, \"bytes\": %llu}",
                   i == 0 ? "" : ",",
                   static_cast<unsigned long long>(rows[i].rva),
                   static_cast<unsigned long long>(rows[i].count),
                   static_cast<unsigned long long>(rows[i].bytes));
    }
    std::fprintf(f, "%s]\n}\n", shown > 0 ? "\n  " : "");
    std::fclose(f);
  }
  return rc;
}
