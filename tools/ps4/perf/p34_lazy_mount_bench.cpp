// p34_lazy_mount_bench.cpp - host benchmark for AssetRegistry pack mounting.
//
// Measures mount time + process working set / private bytes + deterministic
// load and stream workloads against a real-scale synthetic bundle.
//
// Built twice by p34_bench_lazy_mount.py:
//   * against the pre-p34 baseline tree (eager whole-pack mount); and
//   * against the optimized tree with -DDG_HAS_LAZY_PACKS=1 (index-only lazy
//     pack opens, on-demand payload/stream reads, streaming pack SHA-256).
//
// Only uses API available in both trees; `lazy_packs` is set only when
// DG_HAS_LAZY_PACKS is defined.
#include "assets/asset_registry.h"

#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <iostream>
#include <string>
#include <vector>

#ifdef _WIN32
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#include <psapi.h>
#endif

namespace {

using dg::assets::AssetBytes;
using dg::assets::AssetEntry;
using dg::assets::AssetRegistry;
using dg::assets::AssetResidency;
using dg::assets::AssetStorage;
using dg::assets::ErrorCode;
using dg::assets::Status;

struct Mem {
  double working_set_mib = 0.0;
  double peak_working_set_mib = 0.0;
  double private_mib = 0.0;
};

Mem ReadMem() {
  Mem m;
#ifdef _WIN32
  PROCESS_MEMORY_COUNTERS_EX pmc{};
  if (GetProcessMemoryInfo(GetCurrentProcess(),
                           reinterpret_cast<PROCESS_MEMORY_COUNTERS*>(&pmc),
                           sizeof(pmc))) {
    constexpr double kMiB = 1024.0 * 1024.0;
    m.working_set_mib = static_cast<double>(pmc.WorkingSetSize) / kMiB;
    m.peak_working_set_mib = static_cast<double>(pmc.PeakWorkingSetSize) / kMiB;
    m.private_mib = static_cast<double>(pmc.PrivateUsage) / kMiB;
  }
#endif
  return m;
}

uint64_t Fnv1a(uint64_t hash, const uint8_t* data, size_t size) {
  for (size_t i = 0; i < size; ++i) {
    hash ^= data[i];
    hash *= 1099511628211ull;
  }
  return hash;
}

double MsSince(std::chrono::steady_clock::time_point start) {
  return std::chrono::duration<double, std::milli>(
             std::chrono::steady_clock::now() - start)
      .count();
}

std::string Hex64(uint64_t v) {
  char buf[17];
  std::snprintf(buf, sizeof(buf), "%016llx",
                static_cast<unsigned long long>(v));
  return std::string(buf);
}

int Usage(const char* argv0) {
  std::cerr << "usage: " << argv0
            << " --assets DIR --verify 0|1 [--lazy 0|1] [--label NAME]\n";
  return 2;
}

}  // namespace

int main(int argc, char** argv) {
  std::string assets;
  int verify = 1;
  int lazy = 1;
  std::string label = "bench";
  for (int i = 1; i < argc; ++i) {
    const std::string arg = argv[i];
    if (arg == "--assets" && i + 1 < argc) {
      assets = argv[++i];
    } else if (arg == "--verify" && i + 1 < argc) {
      verify = std::atoi(argv[++i]);
    } else if (arg == "--lazy" && i + 1 < argc) {
      lazy = std::atoi(argv[++i]);
    } else if (arg == "--label" && i + 1 < argc) {
      label = argv[++i];
    } else {
      return Usage(argv[0]);
    }
  }
  if (assets.empty()) return Usage(argv[0]);

  const Mem before = ReadMem();

  AssetRegistry::MountOptions options;
  options.asset_root = assets;
  options.verify_pack_sha256 = (verify != 0);
  options.validate_loose_on_mount = false;  // loose videos are not synthesized
  options.verify_loose_sha256 = false;
  options.verify_entry_sha256 = false;
#ifdef DG_HAS_LAZY_PACKS
  options.lazy_packs = (lazy != 0);
#else
  if (lazy != 0) {
    std::cerr << "this baseline binary has no lazy_packs option\n";
    return 3;
  }
#endif

  AssetRegistry reg;
  const auto mount_start = std::chrono::steady_clock::now();
  const Status mount_status = AssetRegistry::mount(options, reg);
  const double mount_ms = MsSince(mount_start);
  const Mem after_mount = ReadMem();

  const bool ok = mount_status.ok();
  int mount_code = ok ? 0 : static_cast<int>(mount_status.code);
  std::string mount_message = mount_status.message;

  size_t load_entries = 0;
  uint64_t load_raw_bytes = 0;
  double load_ms = 0.0;
  uint64_t load_hash = 1469598103934665603ull;
  int load_failures = 0;

  size_t stream_entries = 0;
  uint64_t stream_chunks = 0;
  uint64_t stream_bytes = 0;
  double stream_ms = 0.0;
  uint64_t stream_hash = 1469598103934665603ull;
  int stream_failures = 0;

  dg::assets::CacheStats stats{};
  Mem after_load = after_mount;
  Mem final_mem = after_mount;

  if (ok) {
    // Deterministic on-demand workload: first 32 MiB of packed on-demand
    // entries sized 256 KiB..4 MiB (mix of stored and zlib codec entries).
    constexpr uint64_t kLoadBudget = 32ull * 1024 * 1024;
    std::vector<const AssetEntry*> work;
    uint64_t planned = 0;
    for (const AssetEntry& e : reg.entries()) {
      if (e.residency != AssetResidency::OnDemand) continue;
      if (e.storage != AssetStorage::Pack) continue;
      if (e.raw_size < 262144 || e.raw_size > 4ull * 1024 * 1024) continue;
      if (planned + e.raw_size > kLoadBudget) continue;
      work.push_back(&e);
      planned += e.raw_size;
      if (work.size() >= 16) break;
    }
    const auto load_start = std::chrono::steady_clock::now();
    for (const AssetEntry* e : work) {
      AssetBytes bytes;
      const Status st = reg.load(e->path, bytes);
      if (!st.ok() || !bytes || bytes->size() != e->raw_size) {
        ++load_failures;
        continue;
      }
      ++load_entries;
      load_raw_bytes += bytes->size();
      load_hash = Fnv1a(load_hash, bytes->data(), bytes->size());
    }
    load_ms = MsSince(load_start);
    after_load = ReadMem();

    // Deterministic stream workload: first 4 packed stream entries x 3 chunks.
    std::vector<const AssetEntry*> stream_work;
    for (const AssetEntry& e : reg.entries()) {
      if (e.residency != AssetResidency::Stream) continue;
      if (e.storage != AssetStorage::Pack) continue;
      stream_work.push_back(&e);
      if (stream_work.size() >= 4) break;
    }
    std::vector<uint8_t> chunk_buf;
    const auto stream_start = std::chrono::steady_clock::now();
    for (const AssetEntry* e : stream_work) {
      ++stream_entries;
      const uint32_t count = reg.stream_chunk_count(e->path);
      const uint32_t chunks = count < 3 ? count : 3;
      if (chunk_buf.size() < e->chunk_size) chunk_buf.resize(e->chunk_size);
      for (uint32_t i = 0; i < chunks; ++i) {
        size_t got = 0;
        const Status st = reg.stream_chunk_into(e->path, i, chunk_buf.data(),
                                                chunk_buf.size(), &got);
        if (!st.ok() || got == 0 || got > chunk_buf.size()) {
          ++stream_failures;
          continue;
        }
        ++stream_chunks;
        stream_bytes += got;
        stream_hash = Fnv1a(stream_hash, chunk_buf.data(), got);
      }
    }
    stream_ms = MsSince(stream_start);
    stats = reg.stats();
    final_mem = ReadMem();
  }

  std::printf(
      "{\"label\":\"%s\",\"mode\":\"%s\",\"lazy\":%d,\"verify\":%d,"
      "\"status_ok\":%s,\"mount_code\":%d,"
      "\"mount_ms\":%.3f,"
      "\"ws_before_mib\":%.2f,\"ws_after_mount_mib\":%.2f,"
      "\"peak_after_mount_mib\":%.2f,\"private_after_mount_mib\":%.2f,"
      "\"load_entries\":%zu,\"load_raw_bytes\":%llu,\"load_ms\":%.3f,"
      "\"load_failures\":%d,\"load_hash\":\"%s\","
      "\"stream_entries\":%zu,\"stream_chunks\":%llu,"
      "\"stream_bytes\":%llu,\"stream_ms\":%.3f,\"stream_failures\":%d,"
      "\"stream_hash\":\"%s\","
      "\"ws_after_load_mib\":%.2f,\"ws_final_mib\":%.2f,"
      "\"peak_ws_mib\":%.2f,\"private_final_mib\":%.2f,"
      "\"stat_loads\":%llu,\"stat_bytes_read\":%llu,"
      "\"stat_stream_reads\":%llu,\"stat_stream_bytes\":%llu,"
      "\"stat_cache_bytes\":%llu,\"stat_failed_loads\":%llu}\n",
      label.c_str(),
#ifdef DG_HAS_LAZY_PACKS
      (lazy != 0 ? "optimized-lazy" : "optimized-eager"),
#else
      "baseline-eager",
#endif
      lazy, verify, ok ? "true" : "false", mount_code, mount_ms,
      before.working_set_mib, after_mount.working_set_mib,
      after_mount.peak_working_set_mib, after_mount.private_mib, load_entries,
      static_cast<unsigned long long>(load_raw_bytes), load_ms, load_failures,
      Hex64(load_hash).c_str(), stream_entries,
      static_cast<unsigned long long>(stream_chunks),
      static_cast<unsigned long long>(stream_bytes), stream_ms,
      stream_failures, Hex64(stream_hash).c_str(), after_load.working_set_mib,
      final_mem.working_set_mib, final_mem.peak_working_set_mib,
      final_mem.private_mib, static_cast<unsigned long long>(stats.loads),
      static_cast<unsigned long long>(stats.bytes_read),
      static_cast<unsigned long long>(stats.stream_reads),
      static_cast<unsigned long long>(stats.stream_bytes),
      static_cast<unsigned long long>(stats.cache_bytes),
      static_cast<unsigned long long>(stats.failed_loads));
  if (!ok) {
    std::fprintf(stderr, "mount failed: %s (code %d)\n", mount_message.c_str(),
                 static_cast<int>(mount_status.code));
    return 1;
  }
  if (load_failures != 0 || stream_failures != 0) return 4;
  return 0;
}
