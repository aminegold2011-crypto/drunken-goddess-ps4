// Clean-room runtime texture payload encoder for task x01.
//
// Converts one PNG (decoded by stb_image, public domain/MIT) into a tightly
// packed runtime texture payload with a box-filtered mip chain:
//
//   --format bc1  : BC1/DXT1 8 B per 4x4 block (opaque 4-color; 3-color+1-bit
//                   alpha fallback only when a block has pixels with A < 128)
//   --format bc3  : BC3/DXT5 16 B per 4x4 block (stb_dxt alpha=1, high quality)
//   --format bc4  : BC4 8 B per 4x4 block (R channel)
//   --format bc5  : BC5 16 B per 4x4 block (R and G channels; two BC4 blocks)
//   --format bc7  : BC7 16 B per 4x4 block (bc7enc, modes 1/5/6/7)
//   --format rgba8: 4 B per pixel, R,G,B,A, top-down, tight rows
//   --format bgra8: 4 B per pixel, B,G,R,A, top-down, tight rows
//   --format r8   : 1 B per pixel, R channel, top-down, tight rows
//
// Mip layout: level 0 (top) first, then level 1 .. mip_count-1, each level
// tightly packed; compressed levels are ceil(w/4)*ceil(h/4)*block_bytes bytes.
// Mip dimensions are max(1, w >> level) and max(1, h >> level). Blocks that
// straddle an odd edge replicate the last valid row/column pixel.
//
// All block encoders are deterministic. The helper is compiled into the cache
// by tools/assets/convert_textures.py; only source is committed.

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif

#define STB_IMAGE_IMPLEMENTATION
#define STBI_ONLY_PNG
#include "third_party/stb_image.h"

#define STB_DXT_IMPLEMENTATION
#include "third_party/stb_dxt.h"

#include "third_party/bc7enc.h"

#define BCDEC_IMPLEMENTATION
#include "third_party/bcdec.h"

namespace {

struct EncodeStats {
  std::uint64_t bytes = 0;
  std::uint64_t blocks = 0;
  std::uint64_t bc1_punchthrough_blocks = 0;
  int alpha_min = 255;
  int alpha_max = 0;
};

int full_mip_chain(int w, int h) {
  int m = 1;
  int dim = std::max(w, h);
  while (dim > 1) {
    dim >>= 1;
    ++m;
  }
  return m;
}

inline int clamp_int(int v, int lo, int hi) {
  return v < lo ? lo : (v > hi ? hi : v);
}

inline std::uint16_t rgb565_pack(int r, int g, int b) {
  return static_cast<std::uint16_t>(((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3));
}

inline void rgb565_unpack(std::uint16_t c, int &r, int &g, int &b) {
  int r5 = (c >> 11) & 31;
  int g6 = (c >> 5) & 63;
  int b5 = c & 31;
  r = (r5 << 3) | (r5 >> 2);
  g = (g6 << 2) | (g6 >> 4);
  b = (b5 << 3) | (b5 >> 2);
}

inline int color_dist2(int r0, int g0, int b0, int r1, int g1, int b1) {
  int dr = r0 - r1, dg = g0 - g1, db = b0 - b1;
  return dr * dr + dg * dg + db * db;
}

// Gathers a 4x4 RGBA block with edge replication for partial edge blocks.
void gather_rgba_block(const std::uint8_t *rgba, int w, int h, int bx, int by,
                       std::uint8_t out[64]) {
  for (int j = 0; j < 4; ++j) {
    int y = std::min(by * 4 + j, h - 1);
    for (int i = 0; i < 4; ++i) {
      int x = std::min(bx * 4 + i, w - 1);
      std::memcpy(out + (j * 4 + i) * 4, rgba + (static_cast<std::size_t>(y) * w + x) * 4, 4);
    }
  }
}

// BC1 3-color + transparent mode for blocks containing pixels with alpha < 128.
void encode_bc1_punchthrough(const std::uint8_t block[64], std::uint8_t out[8]) {
  int min_r = 255, min_g = 255, min_b = 255;
  int max_r = 0, max_g = 0, max_b = 0;
  bool any_opaque = false;
  for (int i = 0; i < 16; ++i) {
    const std::uint8_t *p = block + i * 4;
    if (p[3] < 128) continue;
    any_opaque = true;
    min_r = std::min(min_r, static_cast<int>(p[0]));
    min_g = std::min(min_g, static_cast<int>(p[1]));
    min_b = std::min(min_b, static_cast<int>(p[2]));
    max_r = std::max(max_r, static_cast<int>(p[0]));
    max_g = std::max(max_g, static_cast<int>(p[1]));
    max_b = std::max(max_b, static_cast<int>(p[2]));
  }
  if (!any_opaque) {
    out[0] = out[1] = out[2] = out[3] = 0;
    out[4] = out[5] = out[6] = out[7] = 0xFF;
    return;
  }
  std::uint16_t c0 = rgb565_pack(min_r, min_g, min_b);
  std::uint16_t c1 = rgb565_pack(max_r, max_g, max_b);
  // 3-color mode requires c0 <= c1.
  if (c0 > c1) std::swap(c0, c1);
  out[0] = static_cast<std::uint8_t>(c0 & 0xFF);
  out[1] = static_cast<std::uint8_t>(c0 >> 8);
  out[2] = static_cast<std::uint8_t>(c1 & 0xFF);
  out[3] = static_cast<std::uint8_t>(c1 >> 8);
  int pr[3], pg[3], pb[3];
  rgb565_unpack(c0, pr[0], pg[0], pb[0]);
  rgb565_unpack(c1, pr[1], pg[1], pb[1]);
  pr[2] = (pr[0] + pr[1] + 1) >> 1;
  pg[2] = (pg[0] + pg[1] + 1) >> 1;
  pb[2] = (pb[0] + pb[1] + 1) >> 1;
  std::uint32_t bits = 0;
  for (int i = 0; i < 16; ++i) {
    const std::uint8_t *p = block + i * 4;
    unsigned idx = 3;
    if (p[3] >= 128) {
      int best = color_dist2(p[0], p[1], p[2], pr[0], pg[0], pb[0]);
      idx = 0;
      for (unsigned k = 1; k < 3; ++k) {
        int d = color_dist2(p[0], p[1], p[2], pr[k], pg[k], pb[k]);
        if (d < best) {
          best = d;
          idx = k;
        }
      }
    }
    bits |= (static_cast<std::uint32_t>(idx) << (2 * i));
  }
  out[4] = static_cast<std::uint8_t>(bits & 0xFF);
  out[5] = static_cast<std::uint8_t>((bits >> 8) & 0xFF);
  out[6] = static_cast<std::uint8_t>((bits >> 16) & 0xFF);
  out[7] = static_cast<std::uint8_t>((bits >> 24) & 0xFF);
}

void encode_bc1_block(const std::uint8_t block[64], std::uint8_t out[8], bool &punchthrough) {
  bool transparent = false;
  for (int i = 0; i < 16; ++i) {
    if (block[i * 4 + 3] < 128) {
      transparent = true;
      break;
    }
  }
  if (transparent) {
    punchthrough = true;
    encode_bc1_punchthrough(block, out);
    return;
  }
  // Opaque 4-color BC1 block (stb_dxt emits exactly 8 bytes for alpha=0).
  stb_compress_dxt_block(out, block, 0, STB_DXT_HIGHQUAL);
}

void encode_bc3_block(const std::uint8_t block[64], std::uint8_t out[16]) {
  stb_compress_dxt_block(out, block, 1, STB_DXT_HIGHQUAL);
}

void encode_bc4_block(const std::uint8_t block[64], std::uint8_t out[8]) {
  std::uint8_t r[16];
  for (int i = 0; i < 16; ++i) r[i] = block[i * 4];
  stb_compress_bc4_block(out, r);
}

void encode_bc5_block(const std::uint8_t block[64], std::uint8_t out[16]) {
  std::uint8_t rg[32];
  for (int i = 0; i < 16; ++i) {
    rg[i * 2 + 0] = block[i * 4 + 0];
    rg[i * 2 + 1] = block[i * 4 + 1];
  }
  stb_compress_bc5_block(out, rg);
}

void encode_bc7_block(const std::uint8_t block[64], std::uint8_t out[16],
                      const bc7enc_compress_block_params &params) {
  bc7enc_compress_block(out, block, &params);
}

// Box-filtered downsample using exact area coverage; works for odd dimensions
// and 1-pixel dimensions (rounding: (sum + count/2) / count).
std::vector<std::uint8_t> downsample_rgba(const std::vector<std::uint8_t> &src, int sw, int sh,
                                          int dw, int dh) {
  std::vector<std::uint8_t> dst(static_cast<std::size_t>(dw) * dh * 4, 0);
  for (int y = 0; y < dh; ++y) {
    int sy0 = static_cast<int>((static_cast<long long>(y) * sh) / dh);
    int sy1 = static_cast<int>((static_cast<long long>(y + 1) * sh) / dh);
    if (sy1 <= sy0) sy1 = sy0 + 1;
    if (sy1 > sh) sy1 = sh;
    for (int x = 0; x < dw; ++x) {
      int sx0 = static_cast<int>((static_cast<long long>(x) * sw) / dw);
      int sx1 = static_cast<int>((static_cast<long long>(x + 1) * sw) / dw);
      if (sx1 <= sx0) sx1 = sx0 + 1;
      if (sx1 > sw) sx1 = sw;
      std::uint64_t r = 0, g = 0, b = 0, a = 0;
      std::uint64_t count = 0;
      for (int yy = sy0; yy < sy1; ++yy) {
        const std::uint8_t *row = src.data() + (static_cast<std::size_t>(yy) * sw) * 4;
        for (int xx = sx0; xx < sx1; ++xx) {
          const std::uint8_t *p = row + static_cast<std::size_t>(xx) * 4;
          r += p[0];
          g += p[1];
          b += p[2];
          a += p[3];
          ++count;
        }
      }
      std::uint8_t *q = dst.data() + (static_cast<std::size_t>(y) * dw + x) * 4;
      q[0] = static_cast<std::uint8_t>((r + count / 2) / count);
      q[1] = static_cast<std::uint8_t>((g + count / 2) / count);
      q[2] = static_cast<std::uint8_t>((b + count / 2) / count);
      q[3] = static_cast<std::uint8_t>((a + count / 2) / count);
    }
  }
  return dst;
}

bool is_block_format(const std::string &fmt) {
  return fmt == "bc1" || fmt == "bc3" || fmt == "bc4" || fmt == "bc5" || fmt == "bc7";
}

int block_bytes_for(const std::string &fmt) {
  if (fmt == "bc1" || fmt == "bc4") return 8;
  if (fmt == "bc3" || fmt == "bc5" || fmt == "bc7") return 16;
  return 0;
}

int bytes_per_pixel_for(const std::string &fmt) {
  if (fmt == "rgba8" || fmt == "bgra8") return 4;
  if (fmt == "r8") return 1;
  return 0;
}

void encode_level(const std::string &fmt, const std::vector<std::uint8_t> &rgba, int w, int h,
                  bool srgb, const bc7enc_compress_block_params &bc7_params,
                  std::vector<std::uint8_t> &out, EncodeStats &stats) {
  if (is_block_format(fmt)) {
    const int bpp = block_bytes_for(fmt);
    const int bw = (w + 3) / 4;
    const int bh = (h + 3) / 4;
    std::size_t base = out.size();
    out.resize(base + static_cast<std::size_t>(bw) * bh * bpp);
    std::uint8_t *dst = out.data() + base;
    std::uint8_t block[64];
    for (int by = 0; by < bh; ++by) {
      for (int bx = 0; bx < bw; ++bx) {
        gather_rgba_block(rgba.data(), w, h, bx, by, block);
        std::uint8_t *o = dst + (static_cast<std::size_t>(by) * bw + bx) * bpp;
        if (fmt == "bc1") {
          bool punch = false;
          encode_bc1_block(block, o, punch);
          if (punch) ++stats.bc1_punchthrough_blocks;
        } else if (fmt == "bc3") {
          encode_bc3_block(block, o);
        } else if (fmt == "bc4") {
          encode_bc4_block(block, o);
        } else if (fmt == "bc5") {
          encode_bc5_block(block, o);
        } else {
          encode_bc7_block(block, o, bc7_params);
        }
        ++stats.blocks;
      }
    }
    return;
  }
  const int bpp = bytes_per_pixel_for(fmt);
  std::size_t base = out.size();
  out.resize(base + static_cast<std::size_t>(w) * h * bpp);
  std::uint8_t *dst = out.data() + base;
  if (fmt == "rgba8") {
    std::memcpy(dst, rgba.data(), static_cast<std::size_t>(w) * h * 4);
  } else if (fmt == "bgra8") {
    for (std::size_t i = 0, n = static_cast<std::size_t>(w) * h; i < n; ++i) {
      const std::uint8_t *p = rgba.data() + i * 4;
      dst[i * 4 + 0] = p[2];
      dst[i * 4 + 1] = p[1];
      dst[i * 4 + 2] = p[0];
      dst[i * 4 + 3] = p[3];
    }
  } else {  // r8
    for (std::size_t i = 0, n = static_cast<std::size_t>(w) * h; i < n; ++i) {
      dst[i] = rgba[i * 4];
    }
  }
}

// ---------------------------------------------------------------------------
// Selftest: independent decode via bcdec.h and PSNR checks
// ---------------------------------------------------------------------------

double psnr_channels(const std::uint8_t *a, const std::uint8_t *b, int pixels, int channels,
                     int a_stride, int b_stride) {
  double sse = 0.0;
  for (int i = 0; i < pixels; ++i) {
    for (int c = 0; c < channels; ++c) {
      double d = static_cast<double>(a[i * a_stride + c]) - static_cast<double>(b[i * b_stride + c]);
      sse += d * d;
    }
  }
  double mse = sse / (pixels * channels);
  if (mse == 0.0) return 99.0;
  return 10.0 * std::log10((255.0 * 255.0) / mse);
}

void fill_pattern(std::uint8_t block[64], int mode) {
  for (int y = 0; y < 4; ++y) {
    for (int x = 0; x < 4; ++x) {
      std::uint8_t *p = block + (y * 4 + x) * 4;
      switch (mode) {
        case 0:  // opaque horizontal ramp
          p[0] = static_cast<std::uint8_t>(20 + x * 60);
          p[1] = static_cast<std::uint8_t>(30 + x * 50);
          p[2] = static_cast<std::uint8_t>(40 + x * 40);
          p[3] = 255;
          break;
        case 1:  // horizontal ramp with horizontal alpha ramp
          p[0] = static_cast<std::uint8_t>(20 + x * 60);
          p[1] = static_cast<std::uint8_t>(30 + x * 50);
          p[2] = static_cast<std::uint8_t>(40 + x * 40);
          p[3] = static_cast<std::uint8_t>(30 + x * 70);
          break;
        case 2:  // punch-through test: left half transparent
          p[0] = 200;
          p[1] = 40;
          p[2] = 80;
          p[3] = (x < 2) ? 0 : 255;
          break;
        default:  // opaque vertical ramp
          p[0] = static_cast<std::uint8_t>(20 + y * 60);
          p[1] = static_cast<std::uint8_t>(30 + y * 50);
          p[2] = static_cast<std::uint8_t>(40 + y * 40);
          p[3] = 255;
          break;
      }
    }
  }
}

int run_selftest() {
  bc7enc_compress_block_init();
  bc7enc_compress_block_params params;
  bc7enc_compress_block_params_init(&params);

  std::uint8_t block[64], enc[16], dec[64];
  double bc1_psnr, bc1_solid_psnr, bc3_psnr, bc4_psnr, bc5_psnr, bc7_psnr, bc7_alpha_psnr;
  bool ok = true;

  // BC1 opaque horizontal ramp.
  fill_pattern(block, 0);
  bool punch = false;
  encode_bc1_block(block, enc, punch);
  std::memset(dec, 0, sizeof(dec));
  bcdec_bc1(enc, dec, 16);
  bc1_psnr = psnr_channels(block, dec, 16, 3, 4, 4);
  if (bc1_psnr < 30.0 || punch) ok = false;

  // BC1 opaque vertical ramp (checks row ordering).
  fill_pattern(block, 3);
  encode_bc1_block(block, enc, punch);
  std::memset(dec, 0, sizeof(dec));
  bcdec_bc1(enc, dec, 16);
  double bc1_vertical = psnr_channels(block, dec, 16, 3, 4, 4);
  if (bc1_vertical < 30.0 || punch) ok = false;

  // BC1 solid color.
  for (int i = 0; i < 16; ++i) {
    block[i * 4 + 0] = 100;
    block[i * 4 + 1] = 150;
    block[i * 4 + 2] = 200;
    block[i * 4 + 3] = 255;
  }
  encode_bc1_block(block, enc, punch);
  std::memset(dec, 0, sizeof(dec));
  bcdec_bc1(enc, dec, 16);
  bc1_solid_psnr = psnr_channels(block, dec, 16, 3, 4, 4);
  if (bc1_solid_psnr < 35.0) ok = false;

  // BC1 punch-through fallback (alpha=0 on left half).
  fill_pattern(block, 2);
  punch = false;
  encode_bc1_block(block, enc, punch);
  std::memset(dec, 0, sizeof(dec));
  bcdec_bc1(enc, dec, 16);
  if (!punch) ok = false;
  for (int y = 0; y < 4; ++y) {
    for (int x = 0; x < 4; ++x) {
      const std::uint8_t *p = dec + (y * 4 + x) * 4;
      if (x < 2) {
        if (p[3] != 0) ok = false;
      } else {
        if (p[3] != 255) ok = false;
      }
    }
  }
  {
    std::uint8_t opaque_src[64], opaque_dec[64];
    for (int i = 0; i < 16; ++i) {
      std::memcpy(opaque_src + i * 4, block + i * 4, 4);
      opaque_src[i * 4 + 3] = 255;
      std::memcpy(opaque_dec + i * 4, dec + i * 4, 4);
      opaque_dec[i * 4 + 3] = 255;
    }
    // Only opaque half matters; require colour error < 40 on those pixels.
    double sse = 0.0;
    int n = 0;
    for (int y = 0; y < 4; ++y) {
      for (int x = 2; x < 4; ++x) {
        int idx = (y * 4 + x) * 4;
        for (int c = 0; c < 3; ++c) {
          double d = static_cast<double>(opaque_src[idx + c]) - opaque_dec[idx + c];
          sse += d * d;
          ++n;
        }
      }
    }
    double mse = sse / n;
    if (mse > 40.0 * 40.0) ok = false;
  }

  // BC3 with alpha gradient.
  fill_pattern(block, 1);
  encode_bc3_block(block, enc);
  std::memset(dec, 0, sizeof(dec));
  bcdec_bc3(enc, dec, 16);
  bc3_psnr = psnr_channels(block, dec, 16, 4, 4, 4);
  if (bc3_psnr < 25.0) ok = false;

  // BC4 (R channel) from an RGBA block.
  fill_pattern(block, 0);
  for (int y = 0; y < 4; ++y) {
    for (int x = 0; x < 4; ++x) {
      block[(y * 4 + x) * 4] = static_cast<std::uint8_t>(x * 70 + y * 9);
    }
  }
  encode_bc4_block(block, enc);
  {
    std::uint8_t rdec[16];
    std::memset(rdec, 0, sizeof(rdec));
    bcdec_bc4(enc, rdec, 4);
    std::uint8_t rsrc[16];
    for (int i = 0; i < 16; ++i) rsrc[i] = block[i * 4];
    bc4_psnr = psnr_channels(rsrc, rdec, 16, 1, 1, 1);
    if (bc4_psnr < 25.0) ok = false;
  }

  // BC5 (R,G channels).
  fill_pattern(block, 0);
  for (int y = 0; y < 4; ++y) {
    for (int x = 0; x < 4; ++x) {
      std::uint8_t *p = block + (y * 4 + x) * 4;
      p[0] = static_cast<std::uint8_t>(x * 70 + 5);
      p[1] = static_cast<std::uint8_t>(y * 70 + 5);
    }
  }
  encode_bc5_block(block, enc);
  {
    std::uint8_t rgdec[32], rgsrc[32];
    std::memset(rgdec, 0, sizeof(rgdec));
    bcdec_bc5(enc, rgdec, 8);
    for (int i = 0; i < 16; ++i) {
      rgsrc[i * 2 + 0] = block[i * 4 + 0];
      rgsrc[i * 2 + 1] = block[i * 4 + 1];
    }
    bc5_psnr = psnr_channels(rgsrc, rgdec, 16, 2, 2, 2);
    if (bc5_psnr < 25.0) ok = false;
  }

  // BC7 opaque horizontal ramp and alpha ramp.
  fill_pattern(block, 0);
  encode_bc7_block(block, enc, params);
  std::memset(dec, 0, sizeof(dec));
  bcdec_bc7(enc, dec, 16);
  bc7_psnr = psnr_channels(block, dec, 16, 3, 4, 4);
  if (bc7_psnr < 30.0) ok = false;

  fill_pattern(block, 1);
  encode_bc7_block(block, enc, params);
  std::memset(dec, 0, sizeof(dec));
  bcdec_bc7(enc, dec, 16);
  bc7_alpha_psnr = psnr_channels(block, dec, 16, 4, 4, 4);
  if (bc7_alpha_psnr < 30.0) ok = false;

  std::printf(
      "{\"ok\":%s,\"bc1_psnr\":%.2f,\"bc1_vertical_psnr\":%.2f,\"bc1_solid_psnr\":%.2f,"
      "\"bc3_psnr\":%.2f,\"bc4_psnr\":%.2f,\"bc5_psnr\":%.2f,\"bc7_psnr\":%.2f,"
      "\"bc7_alpha_psnr\":%.2f}\n",
      ok ? "true" : "false", bc1_psnr, bc1_vertical, bc1_solid_psnr, bc3_psnr, bc4_psnr,
      bc5_psnr, bc7_psnr, bc7_alpha_psnr);
  return ok ? 0 : 1;
}

int fail(const std::string &msg) {
  std::fprintf(stderr, "texture_codec: %s\n", msg.c_str());
  return 2;
}

int run_convert(int argc, char **argv) {
  std::string input, output, fmt;
  int mips = 1;
  int srgb = 1;
  bool have_mips = false;
  for (int i = 2; i < argc; ++i) {
    std::string arg = argv[i];
    auto next = [&](const char *name) -> std::string {
      if (i + 1 >= argc) {
        std::fprintf(stderr, "texture_codec: missing value for %s\n", name);
        std::exit(2);
      }
      return argv[++i];
    };
    if (arg == "--input") input = next("--input");
    else if (arg == "--output") output = next("--output");
    else if (arg == "--format") fmt = next("--format");
    else if (arg == "--mips") { mips = std::atoi(next("--mips").c_str()); have_mips = true; }
    else if (arg == "--srgb") srgb = std::atoi(next("--srgb").c_str());
    else return fail("unknown argument: " + arg);
  }
  if (input.empty() || output.empty() || fmt.empty() || !have_mips)
    return fail("usage: texture_codec convert --input PNG|- --output RAW --format FMT --mips N [--srgb 0|1]");
  if (fmt != "bc1" && fmt != "bc3" && fmt != "bc4" && fmt != "bc5" && fmt != "bc7" &&
      fmt != "rgba8" && fmt != "bgra8" && fmt != "r8")
    return fail("unsupported format: " + fmt);
  if (srgb != 0 && srgb != 1) return fail("--srgb must be 0 or 1");

  int w = 0, h = 0, comp = 0;
  unsigned char *pixels = nullptr;
  std::string decode_label = input;
  if (input == "-") {
    // Binary PNG on stdin avoids Windows argv codepage loss for non-ASCII
    // asset filenames (for example the Hiragana UI texture) and lets the
    // orchestrator hash/decode the exact same bytes.
#ifdef _WIN32
    _setmode(_fileno(stdin), _O_BINARY);
#endif
    std::vector<unsigned char> buf;
    unsigned char chunk[65536];
    for (;;) {
      size_t n = std::fread(chunk, 1, sizeof(chunk), stdin);
      if (n == 0) break;
      buf.insert(buf.end(), chunk, chunk + n);
    }
    decode_label = "stdin";
    if (buf.empty()) return fail("PNG decode failed: stdin was empty");
    if (buf.size() > 0x7fffffffULL) return fail("PNG decode failed: stdin too large");
    pixels = stbi_load_from_memory(buf.data(), static_cast<int>(buf.size()), &w, &h, &comp, 4);
  } else {
    pixels = stbi_load(input.c_str(), &w, &h, &comp, 4);
  }
  if (!pixels) {
    std::string why = stbi_failure_reason() ? stbi_failure_reason() : "unknown";
    return fail("PNG decode failed for " + decode_label + ": " + why);
  }
  if (w < 1 || h < 1 || w > 16384 || h > 16384) {
    stbi_image_free(pixels);
    return fail("invalid PNG dimensions");
  }
  const int full = full_mip_chain(w, h);
  if (mips < 1 || mips > 16 || mips > full) {
    stbi_image_free(pixels);
    return fail("invalid mip count " + std::to_string(mips) + " for " + std::to_string(w) + "x" +
                std::to_string(h));
  }

  EncodeStats stats;
  std::vector<std::uint8_t> out;
  std::vector<std::uint8_t> cur(pixels, pixels + static_cast<std::size_t>(w) * h * 4);
  stbi_image_free(pixels);

  for (std::size_t i = 3; i < cur.size(); i += 4) {
    stats.alpha_min = std::min(stats.alpha_min, static_cast<int>(cur[i]));
    stats.alpha_max = std::max(stats.alpha_max, static_cast<int>(cur[i]));
  }

  bc7enc_compress_block_params bc7_params;
  bc7enc_compress_block_params_init(&bc7_params);
  if (!srgb) bc7enc_compress_block_params_init_linear_weights(&bc7_params);

  int cw = w, ch = h;
  for (int level = 0; level < mips; ++level) {
    if (level > 0) {
      int nw = std::max(1, cw >> 1);
      int nh = std::max(1, ch >> 1);
      cur = downsample_rgba(cur, cw, ch, nw, nh);
      cw = nw;
      ch = nh;
    }
    encode_level(fmt, cur, cw, ch, srgb != 0, bc7_params, out, stats);
  }
  stats.bytes = out.size();

  std::FILE *f = std::fopen(output.c_str(), "wb");
  if (!f) return fail("cannot open output: " + output);
  size_t wrote = out.empty() ? 0 : std::fwrite(out.data(), 1, out.size(), f);
  int close_rc = std::fclose(f);
  if (wrote != out.size() || close_rc != 0) return fail("write failed: " + output);

  std::printf(
      "{\"ok\":true,\"format\":\"%s\",\"width\":%d,\"height\":%d,\"mip_count\":%d,"
      "\"bytes\":%llu,\"blocks\":%llu,\"bc1_punchthrough_blocks\":%llu,"
      "\"alpha_min\":%d,\"alpha_max\":%d}\n",
      fmt.c_str(), w, h, mips, static_cast<unsigned long long>(stats.bytes),
      static_cast<unsigned long long>(stats.blocks),
      static_cast<unsigned long long>(stats.bc1_punchthrough_blocks), stats.alpha_min,
      stats.alpha_max);
  return 0;
}

}  // namespace

int main(int argc, char **argv) {
  if (argc >= 2 && std::strcmp(argv[1], "selftest") == 0) {
    return run_selftest();
  }
  if (argc >= 2 && std::strcmp(argv[1], "convert") == 0) {
    bc7enc_compress_block_init();
    return run_convert(argc, argv);
  }
  std::fprintf(stderr,
               "usage: texture_codec selftest\n"
               "       texture_codec convert --input PNG|- --output RAW --format FMT --mips N [--srgb 0|1]\n");
  return 2;
}
