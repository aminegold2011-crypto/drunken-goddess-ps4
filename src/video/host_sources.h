// Host frame sources:
//  1. DirectoryFrameSource: a directory of pre-decoded RGBA8 frames
//     (optional sequence.dgseq manifest, or caller-supplied hints).
//  2. DgfvFileSource: a single-file uncompressed "DGFV" container (see
//     docs/architecture/video.md for the 48-byte little-endian header).
// These sources are for host tests, small UI loops and tools. Original game
// video files must never be committed to git; generated fixtures live in temp
// directories.
#pragma once

#include <cstdint>
#include <memory>
#include <string>
#include <vector>

#include "video_source.h"
#include "video_types.h"

namespace dg::video {

struct DirectoryFrameHints {
  uint32_t width = 0;
  uint32_t height = 0;
  double fps = 0.0;
  uint32_t frameCount = 0;  // 0 = auto-detect contiguous frame_*.rgba files
  std::string pattern;      // empty = "frame_%06u.rgba"
};

constexpr uint32_t kDgfvVersion = 1;
constexpr uint32_t kDgfvHeaderSize = 48;

// Opens a directory of pre-decoded RGBA8 frames. If sequence.dgseq exists it is
// authoritative; otherwise `hints` must provide width, height and fps.
std::unique_ptr<VideoSource> openHostDirectorySource(
    const std::string& directory, const DirectoryFrameHints& hints,
    std::string* error);

// Opens a single-file uncompressed DGFV container.
std::unique_ptr<VideoSource> openDgfvFileSource(const std::string& path,
                                                std::string* error);

// Convenience dispatcher: directory -> openHostDirectorySource,
// file -> openDgfvFileSource.
std::unique_ptr<VideoSource> openHostSource(const std::string& path,
                                            const DirectoryFrameHints& hints,
                                            std::string* error);

// Writes a DGFV v1 file from tightly packed RGBA8 frames. Used by tests and
// tools/video/dgfv.py mirrors the same layout.
bool writeDgfvFile(const std::string& path, uint32_t width, uint32_t height,
                   uint32_t fpsNumerator, uint32_t fpsDenominator,
                   const std::vector<std::vector<uint8_t>>& rgbaFrames,
                   std::string* error);

// Exposed for tools/tests: formats a frame filename pattern containing a single
// printf-style integer conversion (%u/%d, optional 0-padded width).
bool formatFramePattern(const std::string& pattern, uint32_t index,
                        std::string* out, std::string* error);

}  // namespace dg::video
