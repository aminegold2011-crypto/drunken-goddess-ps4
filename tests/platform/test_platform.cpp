#include <cstdio>
#include <cstdlib>
#include <filesystem>
#include <string>
#include <system_error>
#include <vector>

#if defined(_WIN32)
#include <process.h>
#else
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>
#endif

#include "platform/platform.h"
#include "test_harness.h"

using namespace dg::platform;

namespace {

const char* g_argv0 = nullptr;

std::filesystem::path fsPath(const std::string& utf8) {
#if defined(__cpp_char8_t)
  return std::filesystem::path(
      std::u8string(reinterpret_cast<const char8_t*>(utf8.data()), utf8.size()));
#else
  return std::filesystem::u8path(utf8);
#endif
}

void testPlatformIdentityAndInit() {
#if DG_PLATFORM_WINDOWS
  DG_EXPECT_EQ(std::string(platformName()), std::string("windows"));
#elif DG_PLATFORM_LINUX
  DG_EXPECT_EQ(std::string(platformName()), std::string("linux"));
#elif DG_PLATFORM_PS4
  DG_EXPECT_EQ(std::string(platformName()), std::string("ps4"));
#endif

  DG_EXPECT(!isInitialized());
  shutdown();  // Safe no-op before initialize.
  DG_EXPECT(!isInitialized());

  std::string error = "stale";
  DG_EXPECT(initialize(&error));
  DG_EXPECT(error.empty());
  DG_EXPECT(isInitialized());
  DG_EXPECT(initialize(&error));  // Idempotent.
  DG_EXPECT(isInitialized());

  shutdown();
  DG_EXPECT(!isInitialized());
  shutdown();
  DG_EXPECT(!isInitialized());

  DG_EXPECT(initialize());
  DG_EXPECT(isInitialized());
  shutdown();
}

void fatalChildHandler(const char* message, void* userData) {
  const auto* path = static_cast<const std::string*>(userData);
  if (path == nullptr || message == nullptr) return;
  std::FILE* file = std::fopen(path->c_str(), "wb");
  if (file == nullptr) return;
  std::fputs(message, file);
  std::fclose(file);
}

int runFatalChild(const char* outputPath, const char* mode) {
#if defined(_MSC_VER)
  // Suppress the Windows Error Reporting dialog / abort message for this
  // deliberately crashing child process.
  _set_abort_behavior(0, _WRITE_ABORT_MSG | _CALL_REPORTFAULT);
#endif
  std::string path(outputPath);
  setFatalHandler(&fatalChildHandler, &path);
  if (std::string(mode) == "format") {
    fatalErrorf("value=%d name=%s", 42, "abc");
  } else {
    fatalError("boom 123");
  }
  return 0;  // Unreachable.
}

std::string readFile(const std::string& path) {
  std::FILE* file = std::fopen(path.c_str(), "rb");
  if (file == nullptr) return std::string();
  std::string content;
  char buffer[256];
  std::size_t got = 0;
  while ((got = std::fread(buffer, 1, sizeof(buffer), file)) > 0) {
    content.append(buffer, got);
  }
  std::fclose(file);
  return content;
}

// Runs the test executable as a child process without going through a shell,
// so paths with spaces or forward slashes work on every host.
int runChildProcess(const std::string& executable,
                    const std::vector<std::string>& arguments) {
  std::vector<std::string> storage;
  storage.reserve(arguments.size() + 1);
  storage.push_back(executable);
  for (const std::string& argument : arguments) storage.push_back(argument);
  std::vector<const char*> argv;
  argv.reserve(storage.size() + 1);
  for (const std::string& argument : storage) argv.push_back(argument.c_str());
  argv.push_back(nullptr);

#if defined(_WIN32)
  std::string exe = executable;
  for (char& ch : exe) {
    if (ch == '/') ch = '\\';
  }
  // _spawnv returns the child's exit code, or -1 on spawn failure.
  return static_cast<int>(_spawnv(_P_WAIT, exe.c_str(), argv.data()));
#else
  const pid_t pid = fork();
  if (pid < 0) return -1;
  if (pid == 0) {
    execv(executable.c_str(), const_cast<char* const*>(argv.data()));
    _exit(127);
  }
  int status = 0;
  if (waitpid(pid, &status, 0) < 0) return -1;
  if (WIFEXITED(status)) return WEXITSTATUS(status);
  if (WIFSIGNALED(status)) return 128 + WTERMSIG(status);
  return -1;
#endif
}

void testFatalChild() {
  const std::string dir =
      pathJoin(tempDirectory(),
               "dg_platform_fatal_test_" + std::to_string(
#if defined(_WIN32)
                   static_cast<long>(_getpid())
#else
                   static_cast<long>(getpid())
#endif
                   ));
  std::error_code ec;
  std::filesystem::remove_all(fsPath(dir), ec);
  DG_EXPECT(createDirectories(dir));
  const std::string out1 = pathJoin(dir, "out1.txt");
  const std::string out2 = pathJoin(dir, "out2.txt");

  if (g_argv0 != nullptr) {
    const std::string exe(g_argv0);
    const int status1 =
        runChildProcess(exe, {"--fatal-child", out1, "fatal"});
    DG_EXPECT(status1 != 0);
    DG_EXPECT_EQ(readFile(out1), std::string("boom 123"));

    const int status2 =
        runChildProcess(exe, {"--fatal-child", out2, "format"});
    DG_EXPECT(status2 != 0);
    DG_EXPECT_EQ(readFile(out2), std::string("value=42 name=abc"));
  } else {
    DG_EXPECT(false);
  }
  std::filesystem::remove_all(fsPath(dir), ec);

  // clearFatalHandler resets to default; basic API safety checks.
  setFatalHandler(&fatalChildHandler, nullptr);
  clearFatalHandler();
  DG_EXPECT(true);
}

}  // namespace

int main(int argc, char** argv) {
  if (argc >= 4 && std::string(argv[1]) == "--fatal-child") {
    return runFatalChild(argv[2], argv[3]);
  }
  g_argv0 = argv[0];
  testPlatformIdentityAndInit();
  testFatalChild();
  return dg::test::finish("dg_test_platform");
}
