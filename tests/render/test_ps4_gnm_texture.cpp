// Host tests for the PS4 GNM texture planner, tiling/swizzle and descriptor
// encoding (task p24). Golden rows in fixtures/ps4_gnm_texture_golden.tsv were
// produced by tools/ps4/opengnm_texture_probe (patched OpenGNM 4b295ca).
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

#include "render/ps4/ps4_gnm_texture.h"

using namespace dg::render::ps4;

namespace {

int g_checks = 0;
int g_failures = 0;

#define CHECK(cond)                                                              \
  do {                                                                           \
    ++g_checks;                                                                  \
    if (!(cond)) {                                                               \
      ++g_failures;                                                              \
      std::cerr << "FAIL " << __FILE__ << ":" << __LINE__ << ": " #cond << "\n"; \
    }                                                                            \
  } while (0)

#define CHECK_EQ(a, b)                                                                       \
  do {                                                                                       \
    ++g_checks;                                                                              \
    const auto va = (a);                                                                     \
    const auto vb = (b);                                                                     \
    if (!(va == vb)) {                                                                       \
      ++g_failures;                                                                          \
      std::cerr << "FAIL " << __FILE__ << ":" << __LINE__ << ": " #a " == " #b " (" << va   \
                << " vs " << vb << ")\n";                                                    \
    }                                                                                        \
  } while (0)

std::uint8_t pattern_byte(std::uint64_t k) {
  std::uint32_t x = static_cast<std::uint32_t>(k) * 2654435761u + 0x9e3779b9u;
  x ^= x >> 15;
  x *= 2246822519u;
  x ^= x >> 13;
  return static_cast<std::uint8_t>(x & 0xffu);
}

// The golden probe fills each mip's tight buffer independently with the same
// deterministic byte pattern starting at k=0, then concatenates the mips.
std::vector<std::uint8_t> make_tight(const GnmTexturePlan& plan) {
  std::vector<std::uint8_t> tight;
  tight.reserve(static_cast<std::size_t>(plan.tight_size));
  for (const GnmTextureMipPlan& mip : plan.mips) {
    for (std::uint64_t k = 0; k < mip.tight_size; ++k) {
      tight.push_back(pattern_byte(k));
    }
  }
  return tight;
}

std::vector<std::string> split_tab(const std::string& line) {
  std::vector<std::string> out;
  std::size_t start = 0;
  while (true) {
    const std::size_t pos = line.find('\t', start);
    if (pos == std::string::npos) {
      out.push_back(line.substr(start));
      break;
    }
    out.push_back(line.substr(start, pos - start));
    start = pos + 1;
  }
  return out;
}

std::vector<std::uint32_t> parse_u32_list(const std::string& s) {
  std::vector<std::uint32_t> out;
  std::stringstream ss(s);
  std::string item;
  while (std::getline(ss, item, ',')) {
    out.push_back(static_cast<std::uint32_t>(std::stoul(item)));
  }
  return out;
}

std::vector<std::uint64_t> parse_u64_list(const std::string& s) {
  std::vector<std::uint64_t> out;
  std::stringstream ss(s);
  std::string item;
  while (std::getline(ss, item, ',')) {
    out.push_back(static_cast<std::uint64_t>(std::stoull(item)));
  }
  return out;
}

void test_format_table() {
  std::cout << "[test] GNM texture format table\n";
  CHECK_EQ(kGnmTextureFormatCount, 8u);
  CHECK_EQ(static_cast<unsigned>(GnmTextureFormat::Count), 8u);

  CHECK_EQ(gnm_texture_dataformat(GnmTextureFormat::Rgba8, false), 0x00fac00au);
  CHECK_EQ(gnm_texture_dataformat(GnmTextureFormat::Rgba8, true), 0x00fac90au);
  CHECK_EQ(gnm_texture_dataformat(GnmTextureFormat::Bgra8, false), 0x00f2e00au);
  CHECK_EQ(gnm_texture_dataformat(GnmTextureFormat::Bgra8, true), 0x00f2e90au);
  CHECK_EQ(gnm_texture_dataformat(GnmTextureFormat::R8, false), 0x00204001u);
  CHECK_EQ(gnm_texture_dataformat(GnmTextureFormat::Bc1, false), 0x00fac023u);
  CHECK_EQ(gnm_texture_dataformat(GnmTextureFormat::Bc1, true), 0x00fac923u);
  CHECK_EQ(gnm_texture_dataformat(GnmTextureFormat::Bc3, false), 0x00fac025u);
  CHECK_EQ(gnm_texture_dataformat(GnmTextureFormat::Bc3, true), 0x00fac925u);
  CHECK_EQ(gnm_texture_dataformat(GnmTextureFormat::Bc4, false), 0x00204026u);
  CHECK_EQ(gnm_texture_dataformat(GnmTextureFormat::Bc5, false), 0x0022c027u);
  CHECK_EQ(gnm_texture_dataformat(GnmTextureFormat::Bc7, false), 0x00fac029u);
  CHECK_EQ(gnm_texture_dataformat(GnmTextureFormat::Bc7, true), 0x00fac929u);
  CHECK_EQ(gnm_texture_dataformat(GnmTextureFormat::R8, true), 0u);
  CHECK_EQ(gnm_texture_dataformat(GnmTextureFormat::Bc4, true), 0u);
  CHECK_EQ(gnm_texture_dataformat(GnmTextureFormat::Bc5, true), 0u);

  const char* names[] = {"rgba8", "bgra8", "r8", "bc1", "bc3", "bc4", "bc5", "bc7"};
  for (int i = 0; i < 8; ++i) {
    const GnmTextureFormat f = static_cast<GnmTextureFormat>(i);
    const GnmTextureFormatInfo& info = gnm_texture_format_info(f);
    CHECK(std::strcmp(info.name, names[i]) == 0);
    CHECK(std::strcmp(gnm_texture_format_name(f), names[i]) == 0);
    GnmTextureFormat parsed = GnmTextureFormat::Rgba8;
    CHECK(parse_gnm_texture_format(names[i], &parsed));
    CHECK(parsed == f);
    CHECK(find_gnm_texture_format(names[i]) != nullptr);
  }
  GnmTextureFormat dummy = GnmTextureFormat::Rgba8;
  CHECK(!parse_gnm_texture_format("dxt5", &dummy));
  CHECK(!parse_gnm_texture_format(nullptr, &dummy));
  CHECK(find_gnm_texture_format("BC7") == nullptr);
  CHECK(std::strcmp(gnm_texture_format_name(static_cast<GnmTextureFormat>(99)), "invalid") == 0);

  const GnmTextureFormatInfo& bc7 = gnm_texture_format_info(GnmTextureFormat::Bc7);
  CHECK(bc7.block_compressed);
  CHECK_EQ(bc7.block_width, 4);
  CHECK_EQ(bc7.block_height, 4);
  CHECK_EQ(bc7.element_bytes, 16);
  CHECK_EQ(bc7.element_bits, 128);
  CHECK(bc7.supports_srgb);
  CHECK_EQ(bc7.gnm_surface_format, 0x29);
  CHECK_EQ(bc7.channel_x, kGnmChanX);
  CHECK_EQ(bc7.channel_w, kGnmChanW);

  const GnmTextureFormatInfo& r8 = gnm_texture_format_info(GnmTextureFormat::R8);
  CHECK(!r8.block_compressed);
  CHECK_EQ(r8.element_bytes, 1);
  CHECK_EQ(r8.element_bits, 8);
  CHECK(!r8.supports_srgb);
  CHECK_EQ(r8.channel_y, kGnmChanConstant0);
  CHECK_EQ(r8.channel_z, kGnmChanConstant0);
  CHECK_EQ(r8.channel_w, kGnmChanConstant1);

  const GnmTextureFormatInfo& bc5 = gnm_texture_format_info(GnmTextureFormat::Bc5);
  CHECK_EQ(bc5.element_bytes, 16);
  CHECK_EQ(bc5.element_bits, 128);
  CHECK_EQ(bc5.channel_z, kGnmChanConstant0);
  CHECK_EQ(bc5.channel_w, kGnmChanConstant1);

  CHECK_EQ(gnm_texture_full_mip_count(1, 1), 1u);
  CHECK_EQ(gnm_texture_full_mip_count(7, 5), 3u);
  CHECK_EQ(gnm_texture_full_mip_count(500, 500), 9u);
  CHECK_EQ(gnm_texture_full_mip_count(2220, 4312), 13u);
  CHECK_EQ(gnm_texture_full_mip_count(16384, 16384), 15u);
  CHECK_EQ(gnm_texture_full_mip_count(0, 10), 4u);
}

void test_invalid_plans() {
  std::cout << "[test] invalid plan inputs\n";
  GnmTexturePlan plan;
  std::string err;
  CHECK(!plan_gnm_texture("dxt5", false, 16, 16, 1, &plan, &err));
  CHECK(err.find("unsupported texture format") != std::string::npos);
  CHECK(!plan_gnm_texture(GnmTextureFormat::Rgba8, false, 0, 16, 1, &plan, &err));
  CHECK(err.find("dimensions") != std::string::npos);
  CHECK(!plan_gnm_texture(GnmTextureFormat::Rgba8, false, 16, 16385, 1, &plan, &err));
  CHECK(!plan_gnm_texture(GnmTextureFormat::Rgba8, false, 16, 16, 0, &plan, &err));
  CHECK(err.find("mip_count") != std::string::npos);
  CHECK(!plan_gnm_texture(GnmTextureFormat::Rgba8, false, 16, 16, 6, &plan, &err));
  CHECK(!plan_gnm_texture(GnmTextureFormat::R8, true, 16, 16, 1, &plan, &err));
  CHECK(err.find("does not support sRGB") != std::string::npos);
  CHECK(!plan_gnm_texture(GnmTextureFormat::Bc4, true, 16, 16, 1, &plan, &err));
  CHECK(!plan_gnm_texture(GnmTextureFormat::Bc5, true, 16, 16, 1, &plan, &err));
  CHECK(!plan_gnm_texture(static_cast<GnmTextureFormat>(42), false, 16, 16, 1, &plan,
                          &err));
  CHECK(!plan_gnm_texture(GnmTextureFormat::Rgba8, false, 16, 16, 1, nullptr, &err));
  CHECK_EQ(gnm_texture_tight_size(GnmTextureFormat::Rgba8, 0, 1, 1), 0u);
  CHECK_EQ(gnm_texture_tight_size(GnmTextureFormat::Bc1, 7, 5, 1), 32u);
  // 16384x16384 rgba8 single mip is representable: pitch/width-1 = 16383.
  CHECK(plan_gnm_texture(GnmTextureFormat::Rgba8, false, 16384, 16384, 1, &plan, &err));
  CHECK_EQ(plan.tiled_size, 1073741824ull);
  CHECK_EQ(plan.pitch_pixels, 16384u);
  CHECK_EQ(plan.mips[0].pitch_elements, 16384u);
  CHECK(plan_gnm_texture(GnmTextureFormat::Rgba8, false, 16384, 16384, 15, &plan, &err));
  CHECK_EQ(plan.mip_count, 15u);
}

void test_descriptor_base_and_swizzle_errors() {
  std::cout << "[test] descriptor base address and swizzle errors\n";
  GnmTexturePlan plan;
  std::string err;
  CHECK(plan_gnm_texture(GnmTextureFormat::Rgba8, true, 64, 64, 1, &plan, &err));
  std::uint32_t words[8] = {};
  const std::uintptr_t base = static_cast<std::uintptr_t>(0x121234567800ull);
  gnm_texture_descriptor_with_base(plan, base, true, words);
  const std::uint64_t addr8 = static_cast<std::uint64_t>(base) >> 8;
  CHECK_EQ(words[0], static_cast<std::uint32_t>(addr8 & 0xffffffffu));
  CHECK_EQ(words[0], 0x12345678u);
  CHECK_EQ(words[1] & 0x3fu, static_cast<std::uint32_t>((addr8 >> 32) & 0x3fu));
  CHECK_EQ(words[1] & 0x3fu, 0x12u);
  CHECK_EQ((words[1] >> 6) & 0x3u, 0u);          // mtype_l2
  CHECK_EQ(words[1] & (1u << 30), (1u << 30));   // mtype0 = 1
  CHECK_EQ(words[3] & (1u << 26), (1u << 26));   // mtype2 = 1
  CHECK_EQ(words[1] & 0x3fffffc0u, plan.desc_words[1] & 0x3fffffc0u);
  CHECK_EQ(words[3] & ~(1u << 26), plan.desc_words[3] & ~(1u << 26));
  for (int i = 2; i < 8; ++i) {
    if (i != 3) {
      CHECK_EQ(words[i], plan.desc_words[i]);
    }
  }
  std::uint32_t writable[8] = {};
  gnm_texture_descriptor_with_base(plan, 0, false, writable);
  CHECK_EQ(writable[0], 0u);
  CHECK_EQ(writable[1], plan.desc_words[1]);
  CHECK_EQ(writable[3], plan.desc_words[3] & ~(1u << 26));

  // Swizzle error handling.
  std::vector<std::uint8_t> tight(static_cast<std::size_t>(plan.tight_size), 0x5a);
  std::vector<std::uint8_t> tiled(static_cast<std::size_t>(plan.tiled_size), 0xaa);
  std::vector<std::uint8_t> back(static_cast<std::size_t>(plan.tight_size), 0);
  CHECK(!swizzle_gnm_texture(plan, nullptr, tight.size(), tiled.data(), tiled.size(), &err));
  CHECK(err.find("null") != std::string::npos);
  CHECK(!swizzle_gnm_texture(plan, tight.data(), tight.size() - 1, tiled.data(),
                             tiled.size(), &err));
  CHECK(err.find("tight buffer") != std::string::npos);
  CHECK(!swizzle_gnm_texture(plan, tight.data(), tight.size(), tiled.data(),
                             tiled.size() - 1, &err));
  CHECK(err.find("tiled buffer") != std::string::npos);
  CHECK(!unswizzle_gnm_texture(plan, tiled.data(), tiled.size() - 1, back.data(),
                               back.size(), &err));
  CHECK(!swizzle_gnm_texture_mip(plan, 1, tight.data(), tight.size(), tiled.data(),
                                 tiled.size(), &err));
  CHECK(err.find("mip level") != std::string::npos);
  CHECK(!swizzle_gnm_texture_mip(plan, 0, nullptr, tight.size(), tiled.data(),
                                 tiled.size(), &err));
  CHECK(!unswizzle_gnm_texture_mip(plan, 0, tiled.data(), tiled.size() - 1, back.data(),
                                   back.size(), &err));
  // Whole texture swizzle with oversized buffers succeeds and is deterministic.
  std::vector<std::uint8_t> big_tiled(static_cast<std::size_t>(plan.tiled_size) + 64, 0);
  CHECK(swizzle_gnm_texture(plan, tight.data(), tight.size() + 16, big_tiled.data(),
                            big_tiled.size(), &err));
  CHECK(unswizzle_gnm_texture(plan, big_tiled.data(), big_tiled.size(), back.data(),
                              back.size() + 16, &err));
  CHECK(std::memcmp(tight.data(), back.data(), tight.size()) == 0);
}

void test_golden_rows() {
  std::cout << "[test] OpenGNM golden vectors\n";
  std::ifstream in(DG_TEXTURE_GOLDEN_FILE);
  if (!in) {
    std::cerr << "FAIL cannot open golden fixture " << DG_TEXTURE_GOLDEN_FILE << "\n";
    ++g_failures;
    return;
  }
  std::string header;
  std::getline(in, header);
  std::vector<std::string> cols = split_tab(header);
  CHECK_EQ(cols.size(), 24u);
  std::string line;
  int rows = 0;
  GnmTextureMemoryAccount account;
  while (std::getline(in, line)) {
    if (line.empty()) {
      continue;
    }
    ++rows;
    const std::vector<std::string> f = split_tab(line);
    CHECK_EQ(f.size(), 24u);
    if (f.size() != 24u) {
      continue;
    }
    const GnmTextureFormat fmt = find_gnm_texture_format(f[0].c_str())->format;
    const bool srgb = std::stoul(f[1]) != 0;
    const std::uint32_t width = static_cast<std::uint32_t>(std::stoul(f[2]));
    const std::uint32_t height = static_cast<std::uint32_t>(std::stoul(f[3]));
    const std::uint32_t mips = static_cast<std::uint32_t>(std::stoul(f[4]));
    GnmTexturePlan plan;
    std::string err;
    CHECK(plan_gnm_texture(fmt, srgb, width, height, mips, &plan, &err));
    if (!err.empty()) {
      std::cerr << "plan " << f[0] << " " << width << "x" << height << " mips " << mips
                << ": " << err << "\n";
      continue;
    }
    CHECK_EQ(plan.base_align, static_cast<std::uint32_t>(std::stoul(f[5])));
    CHECK_EQ(plan.pitch_pixels, static_cast<std::uint32_t>(std::stoul(f[6])));
    CHECK_EQ(plan.tiled_size, std::stoull(f[7]));
    CHECK_EQ(plan.dataformat, static_cast<std::uint32_t>(std::stoul(f[8], nullptr, 16)));
    for (int w = 0; w < 8; ++w) {
      const std::uint32_t expected =
          static_cast<std::uint32_t>(std::stoul(f[9 + w], nullptr, 16));
      CHECK_EQ(plan.desc_words[w], expected);
    }
    const std::vector<std::uint64_t> offs = parse_u64_list(f[17]);
    const std::vector<std::uint64_t> sizes = parse_u64_list(f[18]);
    const std::vector<std::uint32_t> pitches = parse_u32_list(f[19]);
    const std::vector<std::uint32_t> heights = parse_u32_list(f[20]);
    CHECK_EQ(offs.size(), mips);
    CHECK_EQ(sizes.size(), mips);
    CHECK_EQ(pitches.size(), mips);
    CHECK_EQ(heights.size(), mips);
    if (offs.size() != mips || sizes.size() != mips || pitches.size() != mips ||
        heights.size() != mips) {
      continue;
    }
    std::uint64_t tight_total = 0;
    for (std::uint32_t m = 0; m < mips; ++m) {
      CHECK_EQ(plan.mips[m].offset, offs[m]);
      CHECK_EQ(plan.mips[m].tiled_size, sizes[m]);
      CHECK_EQ(plan.mips[m].pitch_pixels, pitches[m]);
      CHECK_EQ(plan.mips[m].height_pixels, heights[m]);
      tight_total += plan.mips[m].tight_size;
    }
    CHECK_EQ(plan.tight_size, tight_total);

    const std::vector<std::uint8_t> tight = make_tight(plan);
    CHECK_EQ(gnm_fnv1a64(tight.data(), tight.size()), std::stoull(f[21], nullptr, 16));
    std::vector<std::uint8_t> tiled(static_cast<std::size_t>(plan.tiled_size), 0);
    CHECK(swizzle_gnm_texture(plan, tight.data(), tight.size(), tiled.data(), tiled.size(),
                              &err));
    CHECK_EQ(gnm_fnv1a64(tiled.data(), tiled.size()), std::stoull(f[22], nullptr, 16));
    std::vector<std::uint8_t> back(static_cast<std::size_t>(plan.tight_size), 0);
    CHECK(unswizzle_gnm_texture(plan, tiled.data(), tiled.size(), back.data(), back.size(),
                                &err));
    CHECK(back == tight);
    account.add(plan);
  }
  CHECK_EQ(rows, 49);
  std::cout << "  golden rows=" << rows << " tight=" << account.tight_bytes
            << " tiled=" << account.tiled_bytes << " mips=" << account.mip_count << "\n";
  CHECK(account.tight_bytes > 0);
  CHECK(account.tiled_bytes >= account.tight_bytes);
  CHECK_EQ(account.padding_bytes, account.tiled_bytes - account.tight_bytes);
}

void test_known_sizes_and_padding() {
  std::cout << "[test] known tiled sizes and padding floors\n";
  struct Case {
    const char* fmt;
    bool srgb;
    std::uint32_t w, h, mips;
    std::uint64_t tight;
    std::uint64_t tiled;
    std::uint32_t pitch;
  };
  const Case cases[] = {
      {"bc7", true, 940, 164, 1, 154160, 184320, 960},
      {"bc3", true, 500, 500, 1, 250000, 262144, 512},
      {"bc3", true, 3840, 2160, 1, 8294400, 8355840, 3840},
      {"bc7", true, 1024, 1024, 11, 1398128, 1402880, 1024},
      {"bc7", true, 128, 128, 8, 21872, 26624, 128},
      {"bc1", true, 2048, 2048, 12, 2796216, 2798592, 2048},
      {"r8", false, 1, 1, 1, 1, 64, 8},
      {"rgba8", false, 1, 1, 1, 4, 256, 8},
      {"bc1", false, 1, 1, 1, 8, 512, 32},
      {"bc3", false, 1, 1, 1, 16, 1024, 32},
      {"bc7", true, 1, 1, 1, 16, 1024, 32},
      {"bc4", false, 1, 1, 1, 8, 512, 32},
      {"bc5", false, 1, 1, 1, 16, 1024, 32},
      {"r8", false, 13, 13, 1, 169, 256, 16},
      {"rgba8", false, 300, 200, 1, 240000, 243200, 304},
      {"bc7", true, 2220, 4312, 1, 9572640, 9676800, 2240},
  };
  for (const Case& c : cases) {
    GnmTexturePlan plan;
    std::string err;
    CHECK(plan_gnm_texture(c.fmt, c.srgb, c.w, c.h, c.mips, &plan, &err));
    if (!err.empty()) {
      std::cerr << "case " << c.fmt << ": " << err << "\n";
      continue;
    }
    CHECK_EQ(plan.tight_size, c.tight);
    CHECK_EQ(plan.tiled_size, c.tiled);
    CHECK_EQ(plan.pitch_pixels, c.pitch);
    CHECK_EQ(plan.padding_bytes, plan.tiled_size - plan.tight_size);
  }
}

void test_budget_and_accounting() {
  std::cout << "[test] budget evaluation and memory accounting\n";
  CHECK(evaluate_gnm_texture_budget(128ull * 1024 * 1024, kGnmTextureUiBudgetTargetBytes,
                                    kGnmTextureUiBudgetCapBytes) ==
        GnmTextureBudgetVerdict::WithinTarget);
  CHECK(evaluate_gnm_texture_budget(128ull * 1024 * 1024 + 1,
                                    kGnmTextureUiBudgetTargetBytes,
                                    kGnmTextureUiBudgetCapBytes) ==
        GnmTextureBudgetVerdict::WithinCap);
  CHECK(evaluate_gnm_texture_budget(kGnmTextureUiBudgetCapBytes,
                                    kGnmTextureUiBudgetTargetBytes,
                                    kGnmTextureUiBudgetCapBytes) ==
        GnmTextureBudgetVerdict::WithinCap);
  CHECK(evaluate_gnm_texture_budget(kGnmTextureUiBudgetCapBytes + 1,
                                    kGnmTextureUiBudgetTargetBytes,
                                    kGnmTextureUiBudgetCapBytes) ==
        GnmTextureBudgetVerdict::OverCap);
  CHECK(evaluate_gnm_texture_budget(768ull * 1024 * 1024,
                                    kGnmTextureRuntimeBudgetTargetBytes,
                                    kGnmTextureRuntimeBudgetCapBytes) ==
        GnmTextureBudgetVerdict::WithinTarget);
  CHECK(evaluate_gnm_texture_budget(1024ull * 1024 * 1024,
                                    kGnmTextureRuntimeBudgetTargetBytes,
                                    kGnmTextureRuntimeBudgetCapBytes) ==
        GnmTextureBudgetVerdict::WithinCap);
  CHECK(evaluate_gnm_texture_budget(1024ull * 1024 * 1024 + 1,
                                    kGnmTextureRuntimeBudgetTargetBytes,
                                    kGnmTextureRuntimeBudgetCapBytes) ==
        GnmTextureBudgetVerdict::OverCap);

  GnmTextureMemoryAccount account;
  GnmTexturePlan a;
  GnmTexturePlan b;
  std::string err;
  CHECK(plan_gnm_texture("bc7", true, 940, 164, 1, &a, &err));
  CHECK(plan_gnm_texture("bc3", true, 500, 500, 1, &b, &err));
  account.add(a);
  account.add(b);
  account.add(a);
  CHECK_EQ(account.texture_count, 3u);
  CHECK_EQ(account.mip_count, 3u);
  CHECK_EQ(account.tight_bytes, 154160ull * 2 + 250000ull);
  CHECK_EQ(account.tiled_bytes, 184320ull * 2 + 262144ull);
  CHECK_EQ(account.padding_bytes, account.tiled_bytes - account.tight_bytes);
  CHECK_EQ(account.max_texture_tiled_bytes, 262144ull);
  GnmTextureMemoryAccount empty;
  CHECK_EQ(empty.tiled_bytes, 0u);
}

}  // namespace

int main() {
  test_format_table();
  test_invalid_plans();
  test_descriptor_base_and_swizzle_errors();
  test_golden_rows();
  test_known_sizes_and_padding();
  test_budget_and_accounting();
  std::cout << (g_failures == 0 ? "OK" : "FAILED") << ": " << g_checks << " checks, "
            << g_failures << " failures\n";
  return g_failures == 0 ? 0 : 1;
}
