// Host real MP4 video source via the FFmpeg CLI (p74). See host_mp4_source.h.
#include "host_mp4_source.h"

#include <algorithm>
#include <cerrno>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <limits>
#include <sstream>
#include <utility>
#include <vector>

#ifdef _WIN32
#ifndef NOMINMAX
#define NOMINMAX
#endif
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>
#else
#include <fcntl.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>
#endif

namespace dg::video {
namespace {

void setError(std::string* error, const std::string& message) {
  if (error != nullptr) {
    *error = message;
  }
}

const char* pixFmtArg(PixelFormat format) {
  switch (format) {
    case PixelFormat::Rgba8:
      return "rgba";
    case PixelFormat::Yuv420p:
      return "yuv420p";
    case PixelFormat::Nv12:
      return "nv12";
  }
  return "rgba";
}

// --- Minimal JSON field extraction for the fixed ffprobe -show_entries
// output (one video stream plus format). Avoids a general JSON dependency in
// src/video. Handles both quoted string values and bare numeric values.
std::string jsonScalarField(const std::string& json, const std::string& key) {
  const std::string needle = "\"" + key + "\"";
  size_t pos = json.find(needle);
  if (pos == std::string::npos) return {};
  pos = json.find(':', pos + needle.size());
  if (pos == std::string::npos) return {};
  ++pos;
  while (pos < json.size() && (json[pos] == ' ' || json[pos] == '\t' ||
                               json[pos] == '\n' || json[pos] == '\r')) {
    ++pos;
  }
  if (pos >= json.size()) return {};
  if (json[pos] != '"') {
    const size_t start = pos;
    while (pos < json.size() && json[pos] != ',' && json[pos] != '}' &&
           json[pos] != ']' && json[pos] != '\n' && json[pos] != '\r' &&
           json[pos] != ' ' && json[pos] != '\t') {
      ++pos;
    }
    return json.substr(start, pos - start);
  }
  ++pos;
  std::string out;
  while (pos < json.size() && json[pos] != '"') {
    if (json[pos] == '\\' && pos + 1 < json.size()) {
      ++pos;
    }
    out.push_back(json[pos++]);
  }
  return out;
}

bool parseRational(const std::string& text, uint32_t* num, uint32_t* den) {
  if (num == nullptr || den == nullptr) return false;
  const size_t slash = text.find('/');
  if (slash == std::string::npos) {
    char* end = nullptr;
    errno = 0;
    const double value = std::strtod(text.c_str(), &end);
    if (errno != 0 || end == text.c_str() || !(value > 0.0)) return false;
    *num = static_cast<uint32_t>(std::llround(value * 1000.0));
    *den = 1000;
    return *num > 0;
  }
  const std::string a = text.substr(0, slash);
  const std::string b = text.substr(slash + 1);
  char* endA = nullptr;
  char* endB = nullptr;
  errno = 0;
  const long long n = std::strtoll(a.c_str(), &endA, 10);
  const long long d = std::strtoll(b.c_str(), &endB, 10);
  if (errno != 0 || endA == a.c_str() || endB == b.c_str() || n <= 0 ||
      d <= 0) {
    return false;
  }
  if (n > std::numeric_limits<uint32_t>::max() ||
      d > std::numeric_limits<uint32_t>::max()) {
    return false;
  }
  *num = static_cast<uint32_t>(n);
  *den = static_cast<uint32_t>(d);
  return true;
}

bool parseDouble(const std::string& text, double* out) {
  if (out == nullptr || text.empty() || text == "N/A") return false;
  char* end = nullptr;
  errno = 0;
  const double value = std::strtod(text.c_str(), &end);
  if (errno != 0 || end == text.c_str() || !std::isfinite(value)) return false;
  *out = value;
  return true;
}

bool parseUintString(const std::string& text, uint32_t* out) {
  if (out == nullptr || text.empty() || text == "N/A") return false;
  char* end = nullptr;
  errno = 0;
  const unsigned long long value = std::strtoull(text.c_str(), &end, 10);
  if (errno != 0 || end == text.c_str() ||
      value > std::numeric_limits<uint32_t>::max()) {
    return false;
  }
  *out = static_cast<uint32_t>(value);
  return true;
}

// ===========================================================================
// Host subprocess layer (stdout pipe; stderr discarded)
// ===========================================================================
class ReadPipeProcess {
 public:
  ReadPipeProcess() = default;
  ~ReadPipeProcess() { close(); }

  ReadPipeProcess(const ReadPipeProcess&) = delete;
  ReadPipeProcess& operator=(const ReadPipeProcess&) = delete;

  // Spawns `argv[0] argv[1] ...` with stdout connected to a pipe. When
  // captureOutputOnly is true the caller reads all output and wait() returns
  // the exit code. Returns false with *error set on spawn failure.
  bool spawn(const std::vector<std::string>& argv, std::string* error) {
    close();
    if (argv.empty()) {
      setError(error, "empty command");
      return false;
    }
#ifdef _WIN32
    std::string cmdline;
    for (size_t i = 0; i < argv.size(); ++i) {
      if (i > 0) cmdline.push_back(' ');
      cmdline += quoteWindowsArg(argv[i]);
    }
    std::wstring wcmdline = utf8ToWide(cmdline);
    if (wcmdline.empty()) {
      setError(error, "command line conversion failed");
      return false;
    }
    SECURITY_ATTRIBUTES sa{};
    sa.nLength = sizeof(sa);
    sa.bInheritHandle = TRUE;
    HANDLE readPipe = nullptr;
    HANDLE writePipe = nullptr;
    if (!CreatePipe(&readPipe, &writePipe, &sa, 0)) {
      setError(error, "CreatePipe failed");
      return false;
    }
    SetHandleInformation(readPipe, HANDLE_FLAG_INHERIT, 0);
    HANDLE nulIn = CreateFileW(L"NUL", GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE,
                               &sa, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, nullptr);
    HANDLE nulErr = CreateFileW(L"NUL", GENERIC_WRITE, FILE_SHARE_READ | FILE_SHARE_WRITE,
                                &sa, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, nullptr);
    STARTUPINFOW si{};
    si.cb = sizeof(si);
    si.dwFlags = STARTF_USESTDHANDLES | STARTF_USESHOWWINDOW;
    si.wShowWindow = SW_HIDE;
    si.hStdInput = nulIn != INVALID_HANDLE_VALUE ? nulIn : nullptr;
    si.hStdOutput = writePipe;
    si.hStdError = nulErr != INVALID_HANDLE_VALUE ? nulErr : writePipe;
    PROCESS_INFORMATION pi{};
    std::vector<wchar_t> mutableCmd(wcmdline.begin(), wcmdline.end());
    mutableCmd.push_back(L'\0');
    const BOOL ok = CreateProcessW(nullptr, mutableCmd.data(), nullptr, nullptr,
                                   TRUE, CREATE_NO_WINDOW, nullptr, nullptr, &si,
                                   &pi);
    if (nulIn != INVALID_HANDLE_VALUE) CloseHandle(nulIn);
    if (nulErr != INVALID_HANDLE_VALUE) CloseHandle(nulErr);
    CloseHandle(writePipe);
    if (!ok) {
      CloseHandle(readPipe);
      setError(error, "CreateProcess failed for '" + argv[0] + "' (win32 error " +
                          std::to_string(GetLastError()) + ")");
      return false;
    }
    process_ = pi.hProcess;
    thread_ = pi.hThread;
    readPipe_ = readPipe;
    return true;
#else
    int fds[2];
    if (pipe(fds) != 0) {
      setError(error, "pipe() failed");
      return false;
    }
    const pid_t pid = fork();
    if (pid < 0) {
      ::close(fds[0]);
      ::close(fds[1]);
      setError(error, "fork() failed");
      return false;
    }
    if (pid == 0) {
      ::close(fds[0]);
      dup2(fds[1], STDOUT_FILENO);
      ::close(fds[1]);
      int devnull = ::open("/dev/null", O_WRONLY);
      if (devnull >= 0) {
        dup2(devnull, STDERR_FILENO);
        ::close(devnull);
      }
      std::vector<char*> cargv;
      cargv.reserve(argv.size() + 1);
      for (const std::string& a : argv) cargv.push_back(const_cast<char*>(a.c_str()));
      cargv.push_back(nullptr);
      execvp(cargv[0], cargv.data());
      _exit(127);
    }
    ::close(fds[1]);
    pid_ = pid;
    readFd_ = fds[0];
    return true;
#endif
  }

  size_t readSome(uint8_t* dst, size_t capacity, bool* eof) {
    if (eof != nullptr) *eof = false;
    if (capacity == 0) return 0;
#ifdef _WIN32
    if (readPipe_ == nullptr) {
      if (eof != nullptr) *eof = true;
      return 0;
    }
    DWORD got = 0;
    const DWORD want = static_cast<DWORD>(
        std::min<size_t>(capacity, 1u << 20));
    const BOOL ok = ReadFile(readPipe_, dst, want, &got, nullptr);
    if (!ok) {
      const DWORD err = GetLastError();
      if (err == ERROR_BROKEN_PIPE || err == ERROR_HANDLE_EOF) {
        if (eof != nullptr) *eof = true;
      } else {
        // Treat any pipe read error as EOF; callers report truncation.
        if (eof != nullptr) *eof = true;
      }
      return 0;
    }
    return static_cast<size_t>(got);
#else
    if (readFd_ < 0) {
      if (eof != nullptr) *eof = true;
      return 0;
    }
    const ssize_t got = ::read(readFd_, dst, capacity);
    if (got <= 0) {
      if (eof != nullptr) *eof = true;
      return 0;
    }
    return static_cast<size_t>(got);
#endif
  }

  // Reads exactly `n` bytes unless EOF/error occurs; returns bytes read.
  size_t readExact(uint8_t* dst, size_t n) {
    size_t got = 0;
    while (got < n) {
      bool eof = false;
      const size_t part = readSome(dst + got, n - got, &eof);
      if (part == 0) break;
      got += part;
    }
    return got;
  }

  // Closes stdout, terminates the child if still running, and returns the
  // exit code (-1 when unavailable).
  int closeAndWait() {
    int exitCode = -1;
#ifdef _WIN32
    if (readPipe_ != nullptr) {
      // Drain any remaining buffered bytes briefly so the child sees EOF
      // instead of a broken pipe only after it finishes writing.
      CloseHandle(readPipe_);
      readPipe_ = nullptr;
    }
    if (process_ != nullptr) {
      const DWORD wait = WaitForSingleObject(process_, 2000);
      if (wait == WAIT_TIMEOUT) {
        TerminateProcess(process_, 1);
        WaitForSingleObject(process_, 2000);
      }
      DWORD code = 0;
      if (GetExitCodeProcess(process_, &code)) {
        exitCode = static_cast<int>(code);
      }
      CloseHandle(process_);
      process_ = nullptr;
    }
    if (thread_ != nullptr) {
      CloseHandle(thread_);
      thread_ = nullptr;
    }
#else
    if (readFd_ >= 0) {
      ::close(readFd_);
      readFd_ = -1;
    }
    if (pid_ > 0) {
      int status = 0;
      if (waitpid(pid_, &status, 0) == pid_) {
        if (WIFEXITED(status)) exitCode = WEXITSTATUS(status);
        else if (WIFSIGNALED(status)) exitCode = 128 + WTERMSIG(status);
      }
      pid_ = -1;
    }
#endif
    return exitCode;
  }

  void close() { (void)closeAndWait(); }

 private:
#ifdef _WIN32
  static std::wstring utf8ToWide(const std::string& text) {
    if (text.empty()) return {};
    const int needed = MultiByteToWideChar(CP_UTF8, 0, text.data(),
                                           static_cast<int>(text.size()),
                                           nullptr, 0);
    if (needed <= 0) return {};
    std::wstring out(static_cast<size_t>(needed), L'\0');
    MultiByteToWideChar(CP_UTF8, 0, text.data(), static_cast<int>(text.size()),
                        out.data(), needed);
    return out;
  }

  static std::string quoteWindowsArg(const std::string& arg) {
    if (!arg.empty() &&
        arg.find_first_of(" \t\n\v\"") == std::string::npos) {
      return arg;
    }
    std::string out = "\"";
    size_t backslashes = 0;
    for (char c : arg) {
      if (c == '\\') {
        ++backslashes;
      } else if (c == '"') {
        out.append(backslashes * 2 + 1, '\\');
        out.push_back('"');
        backslashes = 0;
      } else {
        out.append(backslashes, '\\');
        backslashes = 0;
        out.push_back(c);
      }
    }
    out.append(backslashes * 2, '\\');
    out.push_back('"');
    return out;
  }

  HANDLE process_ = nullptr;
  HANDLE thread_ = nullptr;
  HANDLE readPipe_ = nullptr;
#else
  pid_t pid_ = -1;
  int readFd_ = -1;
#endif
};

bool runCapture(const std::vector<std::string>& argv, std::string* output,
                int* exitCode, std::string* error) {
  ReadPipeProcess proc;
  if (!proc.spawn(argv, error)) return false;
  std::string captured;
  uint8_t buf[8192];
  for (;;) {
    bool eof = false;
    const size_t n = proc.readSome(buf, sizeof(buf), &eof);
    if (n == 0) break;
    captured.append(reinterpret_cast<const char*>(buf), n);
    if (captured.size() > (4u << 20)) break;
  }
  const int code = proc.closeAndWait();
  if (exitCode != nullptr) *exitCode = code;
  if (output != nullptr) *output = std::move(captured);
  return true;
}

}  // namespace

// ===========================================================================
// probeHostMp4
// ===========================================================================
bool probeHostMp4(const std::string& path, const HostMp4Options& options,
                  HostMp4Probe* out, std::string* error) {
  if (out == nullptr) {
    setError(error, "probeHostMp4: out is null");
    return false;
  }
  std::error_code ec;
  if (!std::filesystem::is_regular_file(path, ec)) {
    setError(error, "MP4 not found: " + path);
    return false;
  }
  std::vector<std::string> argv = {
      options.ffprobePath.empty() ? std::string("ffprobe") : options.ffprobePath,
      "-v", "error",
      "-select_streams", "v:0",
      "-show_entries",
      "stream=codec_name,width,height,r_frame_rate,avg_frame_rate,nb_frames,"
      "duration,pix_fmt:format=duration",
      "-of", "json",
      path,
  };
  std::string json;
  int exitCode = -1;
  if (!runCapture(argv, &json, &exitCode, error)) return false;
  if (exitCode != 0 || json.empty()) {
    setError(error, "ffprobe failed for " + path + " (exit " +
                        std::to_string(exitCode) + ")");
    return false;
  }
  HostMp4Probe probe;
  probe.codecName = jsonScalarField(json, "codec_name");
  probe.pixelFormat = jsonScalarField(json, "pix_fmt");
  const std::string widthStr = jsonScalarField(json, "width");
  const std::string heightStr = jsonScalarField(json, "height");
  uint32_t w = 0, h = 0;
  if (parseUintString(widthStr, &w)) probe.width = w;
  if (parseUintString(heightStr, &h)) probe.height = h;
  if (probe.width == 0 || probe.height == 0) {
    setError(error, "ffprobe: missing video dimensions for " + path);
    return false;
  }
  const std::string rRate = jsonScalarField(json, "r_frame_rate");
  const std::string avgRate = jsonScalarField(json, "avg_frame_rate");
  uint32_t num = 0, den = 0;
  if (!parseRational(rRate, &num, &den) || num == 0) {
    if (!parseRational(avgRate, &num, &den) || num == 0) {
      setError(error, "ffprobe: invalid frame rate '" + rRate + "' / '" +
                          avgRate + "' for " + path);
      return false;
    }
  }
  probe.fpsNumerator = num;
  probe.fpsDenominator = den;
  probe.fps = static_cast<double>(num) / static_cast<double>(den);

  // Stream duration is authoritative; fall back to container duration.
  double streamDuration = 0.0;
  const size_t formatPos = json.find("\"format\"");
  const std::string streamPart =
      formatPos == std::string::npos ? json : json.substr(0, formatPos);
  const std::string formatPart =
      formatPos == std::string::npos ? std::string() : json.substr(formatPos);
  bool haveDuration =
      parseDouble(jsonScalarField(streamPart, "duration"), &streamDuration);
  if (!haveDuration) {
    haveDuration =
        parseDouble(jsonScalarField(formatPart, "duration"), &streamDuration);
  }
  probe.durationSeconds = haveDuration ? streamDuration : 0.0;

  const std::string nbFramesStr = jsonScalarField(json, "nb_frames");
  uint32_t nbFrames = 0;
  if (parseUintString(nbFramesStr, &nbFrames) && nbFrames > 0) {
    probe.frameCount = nbFrames;
  } else if (haveDuration && probe.fps > 0.0) {
    probe.frameCount = static_cast<uint32_t>(
        std::llround(streamDuration * probe.fps));
  }
  if (probe.frameCount == 0) {
    setError(error, "ffprobe: cannot determine frame count for " + path);
    return false;
  }
  if (!haveDuration) {
    probe.durationSeconds =
        static_cast<double>(probe.frameCount) / probe.fps;
  }
  if ((options.outputFormat == PixelFormat::Yuv420p ||
       options.outputFormat == PixelFormat::Nv12) &&
      ((probe.width % 2u) != 0 || (probe.height % 2u) != 0)) {
    setError(error, "planar output requires even dimensions for " + path);
    return false;
  }
  *out = probe;
  return true;
}

// ===========================================================================
// HostMp4VideoSource::Impl
// ===========================================================================
struct HostMp4VideoSource::Impl {
  HostMp4Options options;
  HostMp4Probe probe;
  VideoInfo info;
  std::string path;
  bool open = false;
  bool decoding = false;
  uint32_t nextFrame = 0;
  uint64_t decoderStarts = 0;
  uint64_t framesDecoded = 0;
  std::vector<uint8_t> skipScratch;
  ReadPipeProcess proc;

  bool startDecoder(std::string* error) {
    proc.close();
    decoding = false;
    std::vector<std::string> argv = {
        options.ffmpegPath.empty() ? std::string("ffmpeg") : options.ffmpegPath,
        "-v", "error",
        "-nostdin",
        "-i", path,
        "-map", "0:v:0",
        "-an", "-sn", "-dn",
        "-f", "rawvideo",
        "-pix_fmt", pixFmtArg(info.format),
        "-fps_mode", "passthrough",
        "pipe:1",
    };
    if (!proc.spawn(argv, error)) {
      return false;
    }
    ++decoderStarts;
    nextFrame = 0;
    decoding = true;
    return true;
  }

  void stopDecoder() {
    if (decoding) {
      (void)proc.closeAndWait();
      decoding = false;
    }
  }
};

HostMp4VideoSource::HostMp4VideoSource(HostMp4Options options)
    : impl_(std::make_unique<Impl>()) {
  impl_->options = std::move(options);
}

HostMp4VideoSource::~HostMp4VideoSource() { close(); }

bool HostMp4VideoSource::open(const std::string& uri, std::string* error) {
  close();
  impl_->path = uri;
  HostMp4Probe probe;
  if (!probeHostMp4(uri, impl_->options, &probe, error)) {
    return false;
  }
  impl_->probe = probe;
  VideoInfo info;
  info.width = probe.width;
  info.height = probe.height;
  info.fps = probe.fps;
  info.frameCount = probe.frameCount;
  info.format = impl_->options.outputFormat;
  if (!info.valid() || info.frameBytes() == 0) {
    setError(error, "host MP4 source: invalid VideoInfo for " + uri);
    return false;
  }
  impl_->info = info;
  impl_->open = true;
  impl_->nextFrame = 0;
  impl_->decoderStarts = 0;
  impl_->framesDecoded = 0;
  return true;
}

void HostMp4VideoSource::close() {
  if (impl_) {
    impl_->stopDecoder();
    impl_->open = false;
    impl_->nextFrame = 0;
    impl_->info = VideoInfo{};
  }
}

bool HostMp4VideoSource::isOpen() const { return impl_ && impl_->open; }

const VideoInfo& HostMp4VideoSource::info() const { return impl_->info; }

bool HostMp4VideoSource::readFrame(uint32_t frameIndex,
                                   std::vector<uint8_t>& outData,
                                   std::string* error) {
  if (!impl_->open) {
    setError(error, "host MP4 source is not open");
    return false;
  }
  if (frameIndex >= impl_->info.frameCount) {
    setError(error, "host MP4 source: frame index " +
                        std::to_string(frameIndex) + " out of range (" +
                        std::to_string(impl_->info.frameCount) + " frames)");
    return false;
  }
  const size_t frameBytes = impl_->info.frameBytes();
  outData.resize(frameBytes);

  // Sequential fast path: reuse the live decoder pipe. Any backward jump or
  // decoder gap restarts from frame 0 and skips forward for exact indexing.
  if (!impl_->decoding || frameIndex != impl_->nextFrame) {
    if (!impl_->startDecoder(error)) return false;
  }
  while (impl_->nextFrame < frameIndex) {
    if (impl_->skipScratch.size() < frameBytes) {
      impl_->skipScratch.resize(frameBytes);
    }
    const size_t got =
        impl_->proc.readExact(impl_->skipScratch.data(), frameBytes);
    if (got != frameBytes) {
      setError(error, "host MP4 source: decoder ended before frame " +
                          std::to_string(frameIndex) + " (truncated at " +
                          std::to_string(impl_->nextFrame) + ")");
      impl_->stopDecoder();
      return false;
    }
    ++impl_->nextFrame;
    ++impl_->framesDecoded;
  }
  const size_t got = impl_->proc.readExact(outData.data(), frameBytes);
  if (got != frameBytes) {
    setError(error, "host MP4 source: failed to decode frame " +
                        std::to_string(frameIndex) + " (" +
                        std::to_string(got) + "/" + std::to_string(frameBytes) +
                        " bytes)");
    impl_->stopDecoder();
    return false;
  }
  ++impl_->nextFrame;
  ++impl_->framesDecoded;
  return true;
}

const char* HostMp4VideoSource::backendName() const noexcept {
  return "host-ffmpeg-cli-mp4";
}

const HostMp4Probe& HostMp4VideoSource::probe() const noexcept {
  return impl_->probe;
}

uint64_t HostMp4VideoSource::decoderStarts() const noexcept {
  return impl_->decoderStarts;
}

uint64_t HostMp4VideoSource::framesDecoded() const noexcept {
  return impl_->framesDecoded;
}

std::unique_ptr<VideoSource> openHostMp4Source(const std::string& path,
                                               const HostMp4Options& options,
                                               std::string* error) {
  auto source = std::make_unique<HostMp4VideoSource>(options);
  if (!source->open(path, error)) {
    return nullptr;
  }
  return source;
}

std::function<std::unique_ptr<VideoSource>(const std::string&, std::string*)>
makeHostMp4UrlFactory(HostMp4Options options) {
  return [options = std::move(options)](const std::string& resolvedPath,
                                        std::string* error) {
    return openHostMp4Source(resolvedPath, options, error);
  };
}

bool runHostProcessCapture(const std::vector<std::string>& argv,
                           std::vector<uint8_t>* stdoutBytes, int* exitCode,
                           std::string* error, size_t maxOutputBytes) {
  if (stdoutBytes == nullptr) {
    setError(error, "runHostProcessCapture: stdoutBytes is null");
    return false;
  }
  stdoutBytes->clear();
  if (exitCode != nullptr) *exitCode = -1;
  ReadPipeProcess proc;
  if (!proc.spawn(argv, error)) return false;
  std::vector<uint8_t> collected;
  uint8_t buf[65536];
  for (;;) {
    bool eof = false;
    const size_t n = proc.readSome(buf, sizeof(buf), &eof);
    if (n == 0) break;
    if (collected.size() + n > maxOutputBytes) {
      proc.close();
      setError(error, "external process output exceeds limit");
      return false;
    }
    collected.insert(collected.end(), buf, buf + n);
  }
  const int code = proc.closeAndWait();
  if (exitCode != nullptr) *exitCode = code;
  *stdoutBytes = std::move(collected);
  return true;
}

}  // namespace dg::video
