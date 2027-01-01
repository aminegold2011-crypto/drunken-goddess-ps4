// Host tests for the shared YUV420p/NV12/RGBA8 validation and conversion
// helpers (task s10) consumed by Ps4VideoPresenter and RendererVideoUploader.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <limits>
#include <string>
#include <vector>

#include "ps4_video_test_support.h"
#include "video_convert.h"
#include "video_types.h"

namespace {

using namespace dg::video;
using namespace dg::video::test;

struct Rgba {
  uint8_t r = 0;
  uint8_t g = 0;
  uint8_t b = 0;
  uint8_t a = 0;
};

Rgba pixelAt(const std::vector<uint8_t>& rgba, uint32_t width, uint32_t x,
             uint32_t y) {
  const size_t i = (static_cast<size_t>(y) * width + x) * 4u;
  return Rgba{rgba[i + 0], rgba[i + 1], rgba[i + 2], rgba[i + 3]};
}

bool nearByte(uint8_t actual, int expected, int tolerance = 2) {
  const int diff = static_cast<int>(actual) - expected;
  return diff >= -tolerance && diff <= tolerance;
}

bool nearRgb(const Rgba& actual, int r, int g, int b, int tolerance = 2) {
  return nearByte(actual.r, r, tolerance) &&
         nearByte(actual.g, g, tolerance) &&
         nearByte(actual.b, b, tolerance);
}

VideoFrameView makeRgbaView(const std::vector<uint8_t>& pixels, uint32_t width,
                            uint32_t height, uint32_t stride) {
  VideoFrameView view;
  view.width = width;
  view.height = height;
  view.stride = stride;
  view.format = PixelFormat::Rgba8;
  view.data = pixels.data();
  view.sizeBytes = pixels.size();
  return view;
}

struct Planar {
  std::vector<uint8_t> y;
  std::vector<uint8_t> u;
  std::vector<uint8_t> v;
  VideoFrameView view;

  Planar(uint32_t width, uint32_t height, PixelFormat format,
         uint8_t yValue, uint8_t uValue, uint8_t vValue, uint32_t yStride = 0,
         uint32_t cStride = 0, bool zeroPlanes = false) {
    if (yStride == 0) {
      yStride = width;
    }
    if (cStride == 0) {
      cStride = format == PixelFormat::Nv12 ? width : width / 2u;
    }
    const uint32_t chromaRows = height / 2u;
    y.assign(static_cast<size_t>(yStride) * height, 0xEE);
    for (uint32_t row = 0; row < height; ++row) {
      std::fill_n(y.data() + static_cast<size_t>(row) * yStride, width,
                  yValue);
    }
    if (format == PixelFormat::Nv12) {
      u.assign(static_cast<size_t>(cStride) * chromaRows, 0xEE);
      for (uint32_t row = 0; row < chromaRows; ++row) {
        uint8_t* p = u.data() + static_cast<size_t>(row) * cStride;
        for (uint32_t x = 0; x < width; x += 2) {
          p[x] = uValue;
          p[x + 1] = vValue;
        }
      }
    } else {
      const uint32_t chromaWidth = width / 2u;
      u.assign(static_cast<size_t>(cStride) * chromaRows, 0xEE);
      v.assign(static_cast<size_t>(cStride) * chromaRows, 0xEE);
      for (uint32_t row = 0; row < chromaRows; ++row) {
        std::fill_n(u.data() + static_cast<size_t>(row) * cStride,
                    chromaWidth, uValue);
        std::fill_n(v.data() + static_cast<size_t>(row) * cStride,
                    chromaWidth, vValue);
      }
    }
    view.width = width;
    view.height = height;
    view.format = format;
    view.data = y.data();
    view.stride = yStride;
    view.sizeBytes = zeroPlanes ? 0 : y.size();
    view.data2 = u.data();
    view.stride2 = cStride;
    view.sizeBytes2 = zeroPlanes ? 0 : u.size();
    if (format == PixelFormat::Yuv420p) {
      view.data3 = v.data();
      view.stride3 = cStride;
      view.sizeBytes3 = zeroPlanes ? 0 : v.size();
    }
  }
};

void testVideoInfoPlanarLayout() {
  VideoInfo yuv;
  yuv.width = 4;
  yuv.height = 2;
  yuv.fps = 24.0;
  yuv.frameCount = 24;
  yuv.format = PixelFormat::Yuv420p;
  CHECK(yuv.valid());
  CHECK(yuv.planeCount() == 3u);
  CHECK(yuv.planeStrideBytes(0) == 4u);
  CHECK(yuv.planeStrideBytes(1) == 2u);
  CHECK(yuv.planeStrideBytes(2) == 2u);
  CHECK(yuv.planeStrideBytes(3) == 0u);
  CHECK(yuv.planeBytes(0) == 8u);
  CHECK(yuv.planeBytes(1) == 2u);
  CHECK(yuv.planeBytes(2) == 2u);
  CHECK(yuv.planeBytes(3) == 0u);
  CHECK(yuv.frameBytes() == 12u);
  CHECK(yuv.strideBytes() == 4u);
  CHECK(!yuv.planeStrideBytes(0) == 0u);
  CHECK(yuv.frameBytes() == 4u * 2u * 3u / 2u);

  VideoInfo nv12 = yuv;
  nv12.format = PixelFormat::Nv12;
  CHECK(nv12.valid());
  CHECK(nv12.planeCount() == 2u);
  CHECK(nv12.planeStrideBytes(0) == 4u);
  CHECK(nv12.planeStrideBytes(1) == 4u);
  CHECK(nv12.planeStrideBytes(2) == 0u);
  CHECK(nv12.planeBytes(0) == 8u);
  CHECK(nv12.planeBytes(1) == 4u);
  CHECK(nv12.frameBytes() == 12u);

  VideoInfo rgba;
  rgba.width = 4;
  rgba.height = 2;
  rgba.fps = 24.0;
  rgba.frameCount = 24;
  rgba.format = PixelFormat::Rgba8;
  CHECK(rgba.valid());
  CHECK(rgba.planeCount() == 1u);
  CHECK(rgba.strideBytes() == 16u);
  CHECK(rgba.frameBytes() == 32u);

  // 4:2:0 requires even dimensions; RGBA8 does not.
  VideoInfo odd = yuv;
  odd.width = 5;
  CHECK(!odd.valid());
  odd.format = PixelFormat::Rgba8;
  CHECK(odd.valid());
  odd.height = 3;
  CHECK(odd.valid());
  odd.height = 1;
  odd.format = PixelFormat::Nv12;
  CHECK(!odd.valid());
  odd.format = PixelFormat::Yuv420p;
  odd.width = 4;
  odd.fps = 0.0;
  CHECK(!odd.valid());
  CHECK(!(VideoInfo{4, 2, std::numeric_limits<double>::quiet_NaN(), 24,
                    PixelFormat::Yuv420p})
             .valid());
  CHECK(!(VideoInfo{4, 2, 24.0, 0, PixelFormat::Yuv420p}).valid());
  CHECK(!(VideoInfo{4, 2, 24.0, 24,
                    static_cast<PixelFormat>(99)})
             .valid());

  // Helper predicates.
  CHECK(isSupportedPixelFormat(PixelFormat::Rgba8));
  CHECK(isSupportedPixelFormat(PixelFormat::Yuv420p));
  CHECK(isSupportedPixelFormat(PixelFormat::Nv12));
  CHECK(!isSupportedPixelFormat(static_cast<PixelFormat>(7)));
  CHECK(!isPlanarPixelFormat(PixelFormat::Rgba8));
  CHECK(isPlanarPixelFormat(PixelFormat::Yuv420p));
  CHECK(isPlanarPixelFormat(PixelFormat::Nv12));
  CHECK(pixelFormatPlaneCount(PixelFormat::Rgba8) == 1u);
  CHECK(pixelFormatPlaneCount(PixelFormat::Yuv420p) == 3u);
  CHECK(pixelFormatPlaneCount(PixelFormat::Nv12) == 2u);
  CHECK(pixelFormatPlaneCount(static_cast<PixelFormat>(7)) == 0u);
  CHECK(bytesPerPixel(PixelFormat::Rgba8) == 4u);
  CHECK(bytesPerPixel(PixelFormat::Yuv420p) == 0u);
  CHECK(bytesPerPixel(PixelFormat::Nv12) == 0u);
  CHECK(rgbaFrameBytes(4, 2) == 32u);
  CHECK(rgbaFrameBytes(0, 2) == 0u);
  CHECK(rgbaFrameBytes(4, 0) == 0u);
  CHECK(rgbaFrameBytes(0xFFFFFFFFu, 0xFFFFFFFFu) == 0u);
}

void testValidateVideoFrameView() {
  Planar yuv(4, 4, PixelFormat::Yuv420p, 100, 120, 140);
  std::string error;
  CHECK_MSG(validateVideoFrameView(yuv.view, &error), error);

  // Padded strides are accepted.
  Planar padded(4, 4, PixelFormat::Yuv420p, 100, 120, 140, 8, 4);
  CHECK_MSG(validateVideoFrameView(padded.view, &error), error);
  Planar nv12(4, 4, PixelFormat::Nv12, 100, 120, 140, 6, 8);
  CHECK_MSG(validateVideoFrameView(nv12.view, &error), error);

  {
    VideoFrameView bad = yuv.view;
    bad.format = static_cast<PixelFormat>(9);
    CHECK(!validateVideoFrameView(bad, &error));
    CHECK(error.find("unsupported") != std::string::npos);
  }
  {
    VideoFrameView bad = yuv.view;
    bad.width = 0;
    CHECK(!validateVideoFrameView(bad, &error));
    CHECK(error.find("dimensions") != std::string::npos);
  }
  {
    VideoFrameView bad = yuv.view;
    bad.data = nullptr;
    CHECK(!validateVideoFrameView(bad, &error));
    CHECK(error.find("data is null") != std::string::npos);
  }
  {
    VideoFrameView bad = yuv.view;
    bad.width = 3;
    CHECK(!validateVideoFrameView(bad, &error));
    CHECK(error.find("even") != std::string::npos);
  }
  {
    VideoFrameView bad = yuv.view;
    bad.height = 3;
    CHECK(!validateVideoFrameView(bad, &error));
    CHECK(error.find("even") != std::string::npos);
  }
  {
    VideoFrameView bad = yuv.view;
    bad.stride = 3;
    CHECK(!validateVideoFrameView(bad, &error));
    CHECK(error.find("luma stride") != std::string::npos);
  }
  {
    VideoFrameView bad = yuv.view;
    bad.sizeBytes = yuv.view.sizeBytes - 1;
    CHECK(!validateVideoFrameView(bad, &error));
    CHECK(error.find("luma size") != std::string::npos);
  }
  {
    VideoFrameView bad = yuv.view;
    bad.data2 = nullptr;
    CHECK(!validateVideoFrameView(bad, &error));
    CHECK(error.find("plane 1") != std::string::npos);
  }
  {
    VideoFrameView bad = yuv.view;
    bad.stride2 = 1;
    CHECK(!validateVideoFrameView(bad, &error));
    CHECK(error.find("plane 1 stride") != std::string::npos);
  }
  {
    VideoFrameView bad = yuv.view;
    bad.sizeBytes2 = 1;
    CHECK(!validateVideoFrameView(bad, &error));
    CHECK(error.find("plane 1 size") != std::string::npos);
  }
  {
    VideoFrameView bad = yuv.view;
    bad.data3 = nullptr;
    CHECK(!validateVideoFrameView(bad, &error));
    CHECK(error.find("plane 2") != std::string::npos);
  }
  {
    VideoFrameView bad = yuv.view;
    bad.stride3 = 1;
    CHECK(!validateVideoFrameView(bad, &error));
    CHECK(error.find("plane 2 stride") != std::string::npos);
  }
  {
    VideoFrameView bad = yuv.view;
    bad.sizeBytes3 = 1;
    CHECK(!validateVideoFrameView(bad, &error));
    CHECK(error.find("plane 2 size") != std::string::npos);
  }
  {
    // NV12 ignores plane 3 and requires UV stride >= width.
    VideoFrameView bad = nv12.view;
    bad.data3 = nullptr;
    bad.sizeBytes3 = 0;
    CHECK(validateVideoFrameView(bad, &error));
    bad.stride2 = 3;
    CHECK(!validateVideoFrameView(bad, &error));
    CHECK(error.find("plane 1 stride") != std::string::npos);
    bad = nv12.view;
    bad.sizeBytes2 = nv12.view.sizeBytes2 - 1;
    CHECK(!validateVideoFrameView(bad, &error));
    CHECK(error.find("plane 1 size") != std::string::npos);
  }

  // RGBA8 stride / size validation.
  std::vector<uint8_t> rgba(static_cast<size_t>(4 * 4) * 4, 0x55);
  {
    VideoFrameView ok = makeRgbaView(rgba, 4, 4, 16);
    CHECK(validateVideoFrameView(ok, &error));
    VideoFrameView padded =
        makeRgbaView(std::vector<uint8_t>(24 * 4, 0x11), 4, 4, 24);
    // Temporary vector lifetime above ends; rebuild properly below.
    (void)padded;
  }
  std::vector<uint8_t> rgbaPadded(static_cast<size_t>(24) * 4, 0x22);
  {
    VideoFrameView ok = makeRgbaView(rgbaPadded, 4, 4, 24);
    CHECK_MSG(validateVideoFrameView(ok, &error), error);
    VideoFrameView badStride = makeRgbaView(rgba, 4, 4, 15);
    CHECK(!validateVideoFrameView(badStride, &error));
    CHECK(error.find("width * 4") != std::string::npos);
    VideoFrameView badSize = makeRgbaView(rgba, 4, 4, 20);
    CHECK(!validateVideoFrameView(badSize, &error));
    CHECK(error.find("stride * height") != std::string::npos);
  }
}

void testVideoFrameToRgba8() {
  std::vector<uint8_t> rgba;
  std::string error;

  // BT.709 limited range (default): black, white, mid gray.
  {
    Planar black(4, 2, PixelFormat::Yuv420p, 16, 128, 128);
    CHECK_MSG(videoFrameToRgba8(black.view, &rgba, &error), error);
    CHECK(rgba.size() == 32u);
    Rgba p = pixelAt(rgba, 4, 0, 0);
    CHECK(p.r == 0 && p.g == 0 && p.b == 0 && p.a == 255);
    CHECK(pixelAt(rgba, 4, 3, 1).a == 255);
  }
  {
    Planar white(4, 2, PixelFormat::Yuv420p, 235, 128, 128);
    CHECK_MSG(videoFrameToRgba8(white.view, &rgba, &error), error);
    Rgba p = pixelAt(rgba, 4, 2, 1);
    CHECK(nearRgb(p, 255, 255, 255));
    CHECK(p.a == 255);
  }
  {
    Planar gray(4, 2, PixelFormat::Yuv420p, 126, 128, 128);
    CHECK_MSG(videoFrameToRgba8(gray.view, &rgba, &error), error);
    CHECK(nearRgb(pixelAt(rgba, 4, 0, 0), 128, 128, 128));
  }

  // BT.709 limited red: Y=63, Cb=102, Cr=240.
  {
    Planar red(4, 2, PixelFormat::Yuv420p, 63, 102, 240);
    CHECK_MSG(videoFrameToRgba8(red.view, &rgba, &error), error);
    Rgba p = pixelAt(rgba, 4, 1, 0);
    CHECK(nearRgb(p, 255, 1, 0, 3));
    CHECK(p.r >= 250 && p.g <= 4 && p.b <= 4);
  }

  // BT.601 limited red: Y=81, Cb=90, Cr=240 (differs from BT.709 decode).
  {
    Planar red(4, 2, PixelFormat::Yuv420p, 81, 90, 240);
    YuvConversionOptions bt601;
    bt601.matrix = YuvMatrix::Bt601;
    bt601.range = YuvRange::Limited;
    CHECK_MSG(videoFrameToRgba8(red.view, &rgba, &error, bt601), error);
    Rgba p = pixelAt(rgba, 4, 1, 0);
    CHECK(nearRgb(p, 254, 0, 0, 2));
    YuvConversionOptions defaultOptions;
    CHECK_MSG(videoFrameToRgba8(red.view, &rgba, &error, defaultOptions),
              error);
    Rgba wrongMatrix = pixelAt(rgba, 4, 1, 0);
    CHECK(!nearRgb(wrongMatrix, 254, 0, 0, 2));
  }

  // Full range grayscale and BT.601 full-range red.
  {
    YuvConversionOptions full;
    full.range = YuvRange::Full;
    Planar gray(4, 2, PixelFormat::Yuv420p, 128, 128, 128);
    CHECK_MSG(videoFrameToRgba8(gray.view, &rgba, &error, full), error);
    CHECK(nearRgb(pixelAt(rgba, 4, 0, 0), 128, 128, 128, 1));
    Planar white(4, 2, PixelFormat::Yuv420p, 255, 128, 128);
    CHECK_MSG(videoFrameToRgba8(white.view, &rgba, &error, full), error);
    CHECK(nearRgb(pixelAt(rgba, 4, 0, 0), 255, 255, 255));
    Planar black(4, 2, PixelFormat::Yuv420p, 0, 128, 128);
    CHECK_MSG(videoFrameToRgba8(black.view, &rgba, &error, full), error);
    CHECK(nearRgb(pixelAt(rgba, 4, 0, 0), 0, 0, 0));
    YuvConversionOptions bt601Full;
    bt601Full.matrix = YuvMatrix::Bt601;
    bt601Full.range = YuvRange::Full;
    Planar red(4, 2, PixelFormat::Yuv420p, 76, 85, 255);
    CHECK_MSG(videoFrameToRgba8(red.view, &rgba, &error, bt601Full), error);
    CHECK(nearRgb(pixelAt(rgba, 4, 0, 0), 254, 0, 0, 2));
  }

  // Out-of-range chroma clamps instead of wrapping.
  {
    Planar hot(4, 2, PixelFormat::Yuv420p, 235, 128, 255);
    CHECK_MSG(videoFrameToRgba8(hot.view, &rgba, &error), error);
    Rgba p = pixelAt(rgba, 4, 0, 0);
    CHECK(p.r == 255);
    CHECK(p.g >= 185 && p.g <= 189);
    CHECK(p.b == 255);
  }

  // NV12 and YUV420p with identical Y/UV planes convert to identical RGBA.
  {
    Planar yuv(4, 4, PixelFormat::Yuv420p, 90, 150, 200);
    Planar nv12(4, 4, PixelFormat::Nv12, 90, 150, 200);
    std::vector<uint8_t> rgbaYuv;
    std::vector<uint8_t> rgbaNv12;
    CHECK_MSG(videoFrameToRgba8(yuv.view, &rgbaYuv, &error), error);
    CHECK_MSG(videoFrameToRgba8(nv12.view, &rgbaNv12, &error), error);
    CHECK(rgbaYuv == rgbaNv12);
    CHECK(rgbaNv12.size() == 4u * 4u * 4u);
    CHECK(pixelAt(rgbaNv12, 4, 0, 0).a == 255);
  }

  // Padded strides must produce the same pixels as tightly packed input.
  {
    Planar packed(4, 4, PixelFormat::Yuv420p, 63, 102, 240);
    Planar padded(4, 4, PixelFormat::Yuv420p, 63, 102, 240, 8, 6);
    std::vector<uint8_t> rgbaPacked;
    std::vector<uint8_t> rgbaPadded;
    CHECK_MSG(videoFrameToRgba8(packed.view, &rgbaPacked, &error), error);
    CHECK_MSG(videoFrameToRgba8(padded.view, &rgbaPadded, &error), error);
    CHECK(rgbaPacked == rgbaPadded);

    Planar nv12Packed(4, 4, PixelFormat::Nv12, 63, 102, 240, 4, 4);
    Planar nv12Padded(4, 4, PixelFormat::Nv12, 63, 102, 240, 8, 8);
    std::vector<uint8_t> a;
    std::vector<uint8_t> b;
    CHECK_MSG(videoFrameToRgba8(nv12Packed.view, &a, &error), error);
    CHECK_MSG(videoFrameToRgba8(nv12Padded.view, &b, &error), error);
    CHECK(a == b);
  }

  // RGBA8: copies strided rows and preserves alpha.
  {
    const uint32_t width = 2;
    const uint32_t height = 2;
    const uint32_t stride = 12;  // 8 bytes of pixels + 4 bytes padding
    std::vector<uint8_t> src(static_cast<size_t>(stride) * height, 0x99);
    for (uint32_t y = 0; y < height; ++y) {
      for (uint32_t x = 0; x < width; ++x) {
        const size_t i = static_cast<size_t>(y) * stride + x * 4u;
        src[i + 0] = static_cast<uint8_t>(10 + x);
        src[i + 1] = static_cast<uint8_t>(20 + y);
        src[i + 2] = static_cast<uint8_t>(30 + x + y);
        src[i + 3] = static_cast<uint8_t>(128 + y);
      }
    }
    VideoFrameView view = makeRgbaView(src, width, height, stride);
    CHECK_MSG(videoFrameToRgba8(view, &rgba, &error), error);
    CHECK(rgba.size() == 16u);
    CHECK(rgba[0] == 10 && rgba[1] == 20 && rgba[2] == 30 && rgba[3] == 128);
    CHECK(rgba[4] == 11 && rgba[5] == 20 && rgba[6] == 31 && rgba[7] == 128);
    CHECK(rgba[8] == 10 && rgba[9] == 21 && rgba[10] == 31 && rgba[11] == 129);
    CHECK(rgba[12] == 11 && rgba[13] == 21 && rgba[14] == 32 && rgba[15] == 129);
  }

  // Error paths: null output, invalid frame leaves error set.
  {
    Planar yuv(4, 2, PixelFormat::Yuv420p, 100, 120, 140);
    CHECK(!videoFrameToRgba8(yuv.view, nullptr, &error));
    CHECK(error.find("output buffer is null") != std::string::npos);
    VideoFrameView bad = yuv.view;
    bad.data3 = nullptr;
    CHECK(!videoFrameToRgba8(bad, &rgba, &error));
    CHECK(error.find("plane 2") != std::string::npos);
    VideoFrameView odd = yuv.view;
    odd.width = 5;
    CHECK(!videoFrameToRgba8(odd, &rgba, &error));
    CHECK(error.find("even") != std::string::npos);
  }
}

}  // namespace

void testPs4VideoConvertLayoutAndValidation() {
  testVideoInfoPlanarLayout();
  testValidateVideoFrameView();
}

void testPs4VideoConvertColorAndStride() { testVideoFrameToRgba8(); }
