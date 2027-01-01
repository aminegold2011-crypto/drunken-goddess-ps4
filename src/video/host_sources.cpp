#include "host_sources.h"

#include <cerrno>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <limits>
#include <sstream>

namespace dg::video {
namespace {

namespace fs = std::filesystem;

void setError(std::string* error, const std::string& message) {
  if (error != nullptr) {
    *error = message;
  }
}

bool isValidDimensionProduct(uint32_t width, uint32_t height,
                             size_t* outFrameBytes) {
  if (width == 0 || height == 0) {
    return false;
  }
  const uint64_t pixels = static_cast<uint64_t>(width) * height;
  if (pixels > static_cast<uint64_t>(std::numeric_limits<size_t>::max() / 4)) {
    return false;
  }
  *outFrameBytes = static_cast<size_t>(pixels) * 4;
  return true;
}

std::string trim(const std::string& in) {
  size_t begin = 0;
  while (begin < in.size() &&
         (in[begin] == ' ' || in[begin] == '\t' || in[begin] == '\r' ||
          in[begin] == '\n')) {
    ++begin;
  }
  size_t end = in.size();
  while (end > begin &&
         (in[end - 1] == ' ' || in[end - 1] == '\t' || in[end - 1] == '\r' ||
          in[end - 1] == '\n')) {
    --end;
  }
  return in.substr(begin, end - begin);
}

bool parseUint32(const std::string& text, uint32_t* out) {
  if (text.empty() || text[0] == '-' || text[0] == '+') {
    return false;
  }
  errno = 0;
  char* end = nullptr;
  const unsigned long long value = std::strtoull(text.c_str(), &end, 10);
  if (errno != 0 || end == text.c_str() || *end != '\0') {
    return false;
  }
  if (value > std::numeric_limits<uint32_t>::max()) {
    return false;
  }
  *out = static_cast<uint32_t>(value);
  return true;
}

bool parsePositiveDouble(const std::string& text, double* out) {
  if (text.empty()) {
    return false;
  }
  errno = 0;
  char* end = nullptr;
  const double value = std::strtod(text.c_str(), &end);
  if (errno != 0 || end == text.c_str() || *end != '\0') {
    return false;
  }
  if (!(value > 0.0) || value > 1.0e9) {
    return false;
  }
  *out = value;
  return true;
}

struct SequenceManifest {
  uint32_t width = 0;
  uint32_t height = 0;
  double fps = 0.0;
  uint32_t frameCount = 0;
  std::string pattern;
};

bool parseManifestFile(const fs::path& path, SequenceManifest* out,
                       std::string* error) {
  std::ifstream in(path, std::ios::binary);
  if (!in) {
    setError(error, "cannot open manifest: " + path.string());
    return false;
  }
  std::ostringstream buffer;
  buffer << in.rdbuf();

  std::istringstream lines(buffer.str());
  std::string line;
  bool sawHeader = false;
  bool sawWidth = false;
  bool sawHeight = false;
  bool sawFps = false;
  bool sawFrames = false;
  bool sawFormat = false;
  std::string pattern;
  int lineNumber = 0;
  while (std::getline(lines, line)) {
    ++lineNumber;
    const std::string trimmed = trim(line);
    if (trimmed.empty() || trimmed[0] == '#') {
      continue;
    }
    if (!sawHeader) {
      if (trimmed != "DGFSEQ 1") {
        setError(error, "unsupported sequence manifest header in " +
                            path.string() + " (expected 'DGFSEQ 1')");
        return false;
      }
      sawHeader = true;
      continue;
    }
    const size_t eq = trimmed.find('=');
    if (eq == std::string::npos) {
      setError(error, "malformed manifest line " + std::to_string(lineNumber));
      return false;
    }
    const std::string key = trim(trimmed.substr(0, eq));
    const std::string value = trim(trimmed.substr(eq + 1));
    bool ok = true;
    if (key == "width") {
      ok = parseUint32(value, &out->width);
      sawWidth = true;
    } else if (key == "height") {
      ok = parseUint32(value, &out->height);
      sawHeight = true;
    } else if (key == "fps") {
      ok = parsePositiveDouble(value, &out->fps);
      sawFps = true;
    } else if (key == "frames") {
      ok = parseUint32(value, &out->frameCount);
      sawFrames = true;
    } else if (key == "pattern") {
      if (value.empty()) {
        ok = false;
      } else {
        pattern = value;
      }
    } else if (key == "format") {
      ok = (value == "rgba8");
      sawFormat = true;
    } else {
      setError(error, "unknown manifest key '" + key + "' on line " +
                          std::to_string(lineNumber));
      return false;
    }
    if (!ok) {
      setError(error, "invalid value for manifest key '" + key + "' on line " +
                          std::to_string(lineNumber));
      return false;
    }
  }
  if (!sawHeader) {
    setError(error, "empty sequence manifest: " + path.string());
    return false;
  }
  if (!sawWidth || !sawHeight || !sawFps || !sawFrames) {
    setError(error,
             "manifest missing required keys (width,height,fps,frames): " +
                 path.string());
    return false;
  }
  if (sawFormat == false) {
    // format is optional and defaults to rgba8
  }
  out->pattern = pattern.empty() ? std::string("frame_%06u.rgba") : pattern;
  if (out->width == 0 || out->height == 0) {
    setError(error, "manifest dimensions must be positive");
    return false;
  }
  if (out->frameCount == 0) {
    setError(error, "manifest frames must be positive");
    return false;
  }
  return true;
}

bool parseFramePattern(const std::string& pattern, std::string* prefix,
                       std::string* suffix, bool* zeroPad, uint32_t* padWidth,
                       std::string* error) {
  prefix->clear();
  suffix->clear();
  *zeroPad = false;
  *padWidth = 0;
  bool sawConversion = false;
  for (size_t i = 0; i < pattern.size(); ++i) {
    const char c = pattern[i];
    if (c != '%') {
      (sawConversion ? suffix : prefix)->push_back(c);
      continue;
    }
    if (i + 1 < pattern.size() && pattern[i + 1] == '%') {
      (sawConversion ? suffix : prefix)->push_back('%');
      ++i;
      continue;
    }
    if (sawConversion) {
      setError(error, "frame pattern has more than one integer conversion: " +
                          pattern);
      return false;
    }
    size_t j = i + 1;
    bool zero = false;
    if (j < pattern.size() && pattern[j] == '0') {
      zero = true;
      ++j;
    }
    uint32_t width = 0;
    while (j < pattern.size() && pattern[j] >= '0' && pattern[j] <= '9') {
      if (width > 100) {
        setError(error, "frame pattern padding width too large: " + pattern);
        return false;
      }
      width = width * 10 + static_cast<uint32_t>(pattern[j] - '0');
      ++j;
    }
    if (j >= pattern.size() || (pattern[j] != 'u' && pattern[j] != 'd')) {
      setError(error, "unsupported frame pattern conversion: " + pattern);
      return false;
    }
    if (width > 64) {
      setError(error, "frame pattern padding width too large: " + pattern);
      return false;
    }
    *zeroPad = zero;
    *padWidth = width;
    sawConversion = true;
    i = j;
  }
  if (!sawConversion) {
    setError(error, "frame pattern lacks an integer conversion: " + pattern);
    return false;
  }
  return true;
}

void appendU32(std::vector<uint8_t>& out, uint32_t value) {
  out.push_back(static_cast<uint8_t>(value & 0xFFu));
  out.push_back(static_cast<uint8_t>((value >> 8) & 0xFFu));
  out.push_back(static_cast<uint8_t>((value >> 16) & 0xFFu));
  out.push_back(static_cast<uint8_t>((value >> 24) & 0xFFu));
}

void appendU64(std::vector<uint8_t>& out, uint64_t value) {
  for (int shift = 0; shift < 64; shift += 8) {
    out.push_back(static_cast<uint8_t>((value >> shift) & 0xFFu));
  }
}

uint32_t readU32(const uint8_t* p) {
  return static_cast<uint32_t>(p[0]) |
         (static_cast<uint32_t>(p[1]) << 8) |
         (static_cast<uint32_t>(p[2]) << 16) |
         (static_cast<uint32_t>(p[3]) << 24);
}

uint64_t readU64(const uint8_t* p) {
  uint64_t value = 0;
  for (int i = 7; i >= 0; --i) {
    value = (value << 8) | static_cast<uint64_t>(p[i]);
  }
  return value;
}

class DirectoryFrameSource final : public VideoSource {
 public:
  bool open(const std::string& uri, std::string* error) override {
    close();
    const fs::path directory(uri);
    std::error_code ec;
    if (!fs::exists(directory, ec) || ec) {
      setError(error, "frame directory does not exist: " + uri);
      return false;
    }
    if (!fs::is_directory(directory, ec) || ec) {
      setError(error, "not a directory: " + uri);
      return false;
    }

    SequenceManifest manifest;
    manifest.pattern = hints_.pattern.empty() ? "frame_%06u.rgba"
                                               : hints_.pattern;
    const fs::path manifestPath = directory / "sequence.dgseq";
    if (fs::exists(manifestPath, ec) && !ec) {
      std::string manifestError;
      if (!parseManifestFile(manifestPath, &manifest, &manifestError)) {
        setError(error, manifestError);
        return false;
      }
    } else {
      manifest.width = hints_.width;
      manifest.height = hints_.height;
      manifest.fps = hints_.fps;
      manifest.frameCount = hints_.frameCount;
    }

    if (manifest.width == 0 || manifest.height == 0) {
      setError(error,
               "directory source requires positive width and height "
               "(via sequence.dgseq or hints)");
      return false;
    }
    if (!(manifest.fps > 0.0) || manifest.fps > 1.0e9) {
      setError(error,
               "directory source requires positive fps "
               "(via sequence.dgseq or hints)");
      return false;
    }
    size_t frameBytes = 0;
    if (!isValidDimensionProduct(manifest.width, manifest.height,
                                 &frameBytes)) {
      setError(error, "directory source dimensions are too large");
      return false;
    }

    std::string prefix;
    std::string suffix;
    bool zeroPad = false;
    uint32_t padWidth = 0;
    if (!parseFramePattern(manifest.pattern, &prefix, &suffix, &zeroPad,
                           &padWidth, error)) {
      return false;
    }

    uint32_t frameCount = manifest.frameCount;
    if (frameCount == 0) {
      // Auto-detect contiguous files starting at frame 0.
      uint32_t index = 0;
      while (true) {
        std::string name;
        std::string patternError;
        if (!formatFramePattern(manifest.pattern, index, &name,
                                &patternError)) {
          setError(error, patternError);
          return false;
        }
        const fs::path candidate = directory / name;
        std::error_code existsEc;
        if (!fs::exists(candidate, existsEc) || existsEc) {
          break;
        }
        if (index == std::numeric_limits<uint32_t>::max()) {
          setError(error, "too many frames in directory");
          return false;
        }
        ++index;
      }
      frameCount = index;
      if (frameCount == 0) {
        setError(error,
                 "no pre-decoded frames matching '" + manifest.pattern +
                     "' found in " + uri);
        return false;
      }
    }

    // Validate that every declared frame exists with the exact byte size.
    for (uint32_t i = 0; i < frameCount; ++i) {
      std::string name;
      std::string patternError;
      if (!formatFramePattern(manifest.pattern, i, &name, &patternError)) {
        setError(error, patternError);
        return false;
      }
      const fs::path framePath = directory / name;
      std::error_code sizeEc;
      const uintmax_t size = fs::file_size(framePath, sizeEc);
      if (sizeEc) {
        setError(error, "missing or unreadable frame file: " +
                            framePath.string());
        return false;
      }
      if (size != static_cast<uintmax_t>(frameBytes)) {
        setError(error, "frame file has wrong size (" +
                            std::to_string(size) + " bytes, expected " +
                            std::to_string(frameBytes) + "): " +
                            framePath.string());
        return false;
      }
    }

    info_.width = manifest.width;
    info_.height = manifest.height;
    info_.fps = manifest.fps;
    info_.frameCount = frameCount;
    info_.format = PixelFormat::Rgba8;
    directory_ = directory;
    pattern_ = manifest.pattern;
    frameBytes_ = frameBytes;
    open_ = true;
    return true;
  }

  void close() override {
    open_ = false;
    directory_.clear();
    pattern_.clear();
    frameBytes_ = 0;
    info_ = VideoInfo{};
  }

  bool isOpen() const override { return open_; }
  const VideoInfo& info() const override { return info_; }

  bool readFrame(uint32_t frameIndex, std::vector<uint8_t>& outRgba,
                 std::string* error) override {
    if (!open_) {
      setError(error, "directory source is not open");
      return false;
    }
    if (frameIndex >= info_.frameCount) {
      setError(error, "frame index out of range: " +
                          std::to_string(frameIndex) + " >= " +
                          std::to_string(info_.frameCount));
      return false;
    }
    std::string name;
    std::string patternError;
    if (!formatFramePattern(pattern_, frameIndex, &name, &patternError)) {
      setError(error, patternError);
      return false;
    }
    const fs::path framePath = directory_ / name;
    std::ifstream in(framePath, std::ios::binary);
    if (!in) {
      setError(error, "cannot open frame file: " + framePath.string());
      return false;
    }
    outRgba.resize(frameBytes_);
    in.read(reinterpret_cast<char*>(outRgba.data()),
            static_cast<std::streamsize>(frameBytes_));
    if (in.gcount() != static_cast<std::streamsize>(frameBytes_)) {
      setError(error, "short read in frame file: " + framePath.string());
      outRgba.clear();
      return false;
    }
    return true;
  }

  const char* backendName() const noexcept override {
    return "host-directory";
  }

  void setHints(const DirectoryFrameHints& hints) { hints_ = hints; }

 private:
  bool open_ = false;
  DirectoryFrameHints hints_;
  fs::path directory_;
  std::string pattern_;
  size_t frameBytes_ = 0;
  VideoInfo info_;
};

class DgfvFileSource final : public VideoSource {
 public:
  bool open(const std::string& uri, std::string* error) override {
    close();
    std::error_code ec;
    if (!fs::exists(uri, ec) || ec) {
      setError(error, "DGFV file does not exist: " + uri);
      return false;
    }
    if (!fs::is_regular_file(uri, ec) || ec) {
      setError(error, "DGFV path is not a regular file: " + uri);
      return false;
    }
    const uintmax_t fileSize = fs::file_size(uri, ec);
    if (ec) {
      setError(error, "cannot stat DGFV file: " + uri);
      return false;
    }
    if (fileSize < kDgfvHeaderSize) {
      setError(error, "DGFV file is truncated (smaller than 48-byte header): " +
                          uri);
      return false;
    }
    std::ifstream in(uri, std::ios::binary);
    if (!in) {
      setError(error, "cannot open DGFV file: " + uri);
      return false;
    }
    uint8_t header[kDgfvHeaderSize] = {};
    in.read(reinterpret_cast<char*>(header), kDgfvHeaderSize);
    if (in.gcount() != kDgfvHeaderSize) {
      setError(error, "short read of DGFV header: " + uri);
      return false;
    }
    if (std::memcmp(header, "DGFV", 4) != 0) {
      setError(error, "bad DGFV magic (expected 'DGFV'): " + uri);
      return false;
    }
    const uint32_t version = readU32(header + 4);
    const uint32_t headerSize = readU32(header + 8);
    const uint32_t width = readU32(header + 12);
    const uint32_t height = readU32(header + 16);
    const uint32_t frameCount = readU32(header + 20);
    const uint32_t fpsNumerator = readU32(header + 24);
    const uint32_t fpsDenominator = readU32(header + 28);
    const uint32_t pixelFormat = readU32(header + 32);
    const uint32_t flags = readU32(header + 36);
    const uint64_t payloadOffset = readU64(header + 40);

    if (version != kDgfvVersion) {
      setError(error, "unsupported DGFV version " + std::to_string(version) +
                          " (expected 1)");
      return false;
    }
    if (headerSize != kDgfvHeaderSize) {
      setError(error, "unsupported DGFV header size " +
                          std::to_string(headerSize) + " (expected 48)");
      return false;
    }
    if (pixelFormat != 0) {
      setError(error, "unsupported DGFV pixel format " +
                          std::to_string(pixelFormat) + " (expected 0=RGBA8)");
      return false;
    }
    if (flags != 0) {
      setError(error, "unsupported DGFV flags " +
                          std::to_string(flags) + " (expected 0)");
      return false;
    }
    if (width == 0 || height == 0 || frameCount == 0) {
      setError(error, "DGFV dimensions and frame count must be positive");
      return false;
    }
    if (fpsNumerator == 0 || fpsDenominator == 0) {
      setError(error, "DGFV fps numerator/denominator must be positive");
      return false;
    }
    size_t frameBytes = 0;
    if (!isValidDimensionProduct(width, height, &frameBytes)) {
      setError(error, "DGFV dimensions are too large");
      return false;
    }
    if (payloadOffset < kDgfvHeaderSize ||
        payloadOffset > static_cast<uint64_t>(fileSize)) {
      setError(error, "DGFV payload offset is outside the file");
      return false;
    }
    const uint64_t payloadBytes =
        static_cast<uint64_t>(frameBytes) * frameCount;
    if (payloadBytes / frameBytes != frameCount) {
      setError(error, "DGFV payload size overflows");
      return false;
    }
    const uint64_t expectedSize = payloadOffset + payloadBytes;
    if (expectedSize < payloadOffset ||
        expectedSize != static_cast<uint64_t>(fileSize)) {
      setError(error, "DGFV file size mismatch (file=" +
                          std::to_string(fileSize) + ", expected=" +
                          std::to_string(expectedSize) + ")");
      return false;
    }

    const double fps =
        static_cast<double>(fpsNumerator) / static_cast<double>(fpsDenominator);
    if (!(fps > 0.0) || fps > 1.0e9) {
      setError(error, "DGFV fps out of range");
      return false;
    }

    info_.width = width;
    info_.height = height;
    info_.fps = fps;
    info_.frameCount = frameCount;
    info_.format = PixelFormat::Rgba8;
    path_ = uri;
    payloadOffset_ = payloadOffset;
    frameBytes_ = frameBytes;
    open_ = true;
    return true;
  }

  void close() override {
    open_ = false;
    path_.clear();
    payloadOffset_ = 0;
    frameBytes_ = 0;
    info_ = VideoInfo{};
  }

  bool isOpen() const override { return open_; }
  const VideoInfo& info() const override { return info_; }

  bool readFrame(uint32_t frameIndex, std::vector<uint8_t>& outRgba,
                 std::string* error) override {
    if (!open_) {
      setError(error, "DGFV source is not open");
      return false;
    }
    if (frameIndex >= info_.frameCount) {
      setError(error, "frame index out of range: " +
                          std::to_string(frameIndex) + " >= " +
                          std::to_string(info_.frameCount));
      return false;
    }
    std::ifstream in(path_, std::ios::binary);
    if (!in) {
      setError(error, "cannot open DGFV file: " + path_);
      return false;
    }
    const uint64_t offset =
        payloadOffset_ + static_cast<uint64_t>(frameIndex) * frameBytes_;
    in.seekg(static_cast<std::streamoff>(offset), std::ios::beg);
    if (!in) {
      setError(error, "cannot seek in DGFV file: " + path_);
      return false;
    }
    outRgba.resize(frameBytes_);
    in.read(reinterpret_cast<char*>(outRgba.data()),
            static_cast<std::streamsize>(frameBytes_));
    if (in.gcount() != static_cast<std::streamsize>(frameBytes_)) {
      setError(error, "short read of DGFV frame " +
                          std::to_string(frameIndex) + " in " + path_);
      outRgba.clear();
      return false;
    }
    return true;
  }

  const char* backendName() const noexcept override { return "host-dgfv"; }

 private:
  bool open_ = false;
  std::string path_;
  uint64_t payloadOffset_ = 0;
  size_t frameBytes_ = 0;
  VideoInfo info_;
};

}  // namespace

bool formatFramePattern(const std::string& pattern, uint32_t index,
                        std::string* out, std::string* error) {
  std::string prefix;
  std::string suffix;
  bool zeroPad = false;
  uint32_t padWidth = 0;
  if (!parseFramePattern(pattern, &prefix, &suffix, &zeroPad, &padWidth,
                         error)) {
    return false;
  }
  std::string digits = std::to_string(index);
  if (zeroPad && digits.size() < padWidth) {
    digits.insert(0, padWidth - digits.size(), '0');
  }
  if (out != nullptr) {
    *out = prefix + digits + suffix;
  }
  return true;
}

std::unique_ptr<VideoSource> openHostDirectorySource(
    const std::string& directory, const DirectoryFrameHints& hints,
    std::string* error) {
  auto source = std::make_unique<DirectoryFrameSource>();
  source->setHints(hints);
  if (!source->open(directory, error)) {
    return nullptr;
  }
  return source;
}

std::unique_ptr<VideoSource> openDgfvFileSource(const std::string& path,
                                                std::string* error) {
  auto source = std::make_unique<DgfvFileSource>();
  if (!source->open(path, error)) {
    return nullptr;
  }
  return source;
}

std::unique_ptr<VideoSource> openHostSource(const std::string& path,
                                            const DirectoryFrameHints& hints,
                                            std::string* error) {
  std::error_code ec;
  if (!fs::exists(path, ec) || ec) {
    setError(error, "host video path does not exist: " + path);
    return nullptr;
  }
  if (fs::is_directory(path, ec) && !ec) {
    return openHostDirectorySource(path, hints, error);
  }
  return openDgfvFileSource(path, error);
}

bool writeDgfvFile(const std::string& path, uint32_t width, uint32_t height,
                   uint32_t fpsNumerator, uint32_t fpsDenominator,
                   const std::vector<std::vector<uint8_t>>& rgbaFrames,
                   std::string* error) {
  if (width == 0 || height == 0) {
    setError(error, "DGFV writer: width and height must be positive");
    return false;
  }
  if (fpsNumerator == 0 || fpsDenominator == 0) {
    setError(error, "DGFV writer: fps numerator/denominator must be positive");
    return false;
  }
  if (rgbaFrames.empty()) {
    setError(error, "DGFV writer: at least one frame is required");
    return false;
  }
  if (rgbaFrames.size() > std::numeric_limits<uint32_t>::max()) {
    setError(error, "DGFV writer: too many frames");
    return false;
  }
  size_t frameBytes = 0;
  if (!isValidDimensionProduct(width, height, &frameBytes)) {
    setError(error, "DGFV writer: dimensions are too large");
    return false;
  }
  const uint64_t payloadBytes =
      static_cast<uint64_t>(frameBytes) * rgbaFrames.size();
  if (payloadBytes / frameBytes != rgbaFrames.size() ||
      payloadBytes > static_cast<uint64_t>(std::numeric_limits<uint64_t>::max() -
                                           kDgfvHeaderSize)) {
    setError(error, "DGFV writer: payload is too large");
    return false;
  }
  for (size_t i = 0; i < rgbaFrames.size(); ++i) {
    if (rgbaFrames[i].size() != frameBytes) {
      setError(error, "DGFV writer: frame " + std::to_string(i) +
                          " has " + std::to_string(rgbaFrames[i].size()) +
                          " bytes, expected " + std::to_string(frameBytes));
      return false;
    }
  }

  std::vector<uint8_t> header;
  header.reserve(kDgfvHeaderSize);
  header.insert(header.end(), {'D', 'G', 'F', 'V'});
  appendU32(header, kDgfvVersion);
  appendU32(header, kDgfvHeaderSize);
  appendU32(header, width);
  appendU32(header, height);
  appendU32(header, static_cast<uint32_t>(rgbaFrames.size()));
  appendU32(header, fpsNumerator);
  appendU32(header, fpsDenominator);
  appendU32(header, 0);  // pixel format RGBA8
  appendU32(header, 0);  // flags
  appendU64(header, kDgfvHeaderSize);
  if (header.size() != kDgfvHeaderSize) {
    setError(error, "internal error: DGFV header size mismatch");
    return false;
  }

  std::ofstream out(path, std::ios::binary | std::ios::trunc);
  if (!out) {
    setError(error, "DGFV writer: cannot create " + path);
    return false;
  }
  out.write(reinterpret_cast<const char*>(header.data()),
            static_cast<std::streamsize>(header.size()));
  for (const auto& frame : rgbaFrames) {
    out.write(reinterpret_cast<const char*>(frame.data()),
              static_cast<std::streamsize>(frame.size()));
  }
  out.flush();
  if (!out) {
    setError(error, "DGFV writer: I/O failure while writing " + path);
    return false;
  }
  return true;
}

}  // namespace dg::video
