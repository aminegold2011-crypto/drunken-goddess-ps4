#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <string>
#include <system_error>

#if defined(_WIN32)
#include <process.h>
#else
#include <unistd.h>
#endif

#include "platform/paths.h"
#include "test_harness.h"

using namespace dg::platform;

namespace {

std::filesystem::path fsPath(const std::string& utf8) {
#if defined(__cpp_char8_t)
  return std::filesystem::path(
      std::u8string(reinterpret_cast<const char8_t*>(utf8.data()), utf8.size()));
#else
  return std::filesystem::u8path(utf8);
#endif
}

std::string envSnapshot(const char* name) { return environmentVariable(name); }

void setEnv(const char* name, const std::string& value) {
#if defined(_WIN32)
  _putenv_s(name, value.c_str());
#else
  if (value.empty()) {
    unsetenv(name);
  } else {
    setenv(name, value.c_str(), 1);
  }
#endif
}

long processId() {
#if defined(_WIN32)
  return static_cast<long>(_getpid());
#else
  return static_cast<long>(getpid());
#endif
}

bool endsWith(const std::string& text, const std::string& suffix) {
  return text.size() >= suffix.size() &&
         text.compare(text.size() - suffix.size(), suffix.size(), suffix) == 0;
}

void testPathStrings() {
  using namespace dg::platform;

  DG_EXPECT_EQ(normalizePath(""), std::string(""));
  DG_EXPECT_EQ(normalizePath("."), std::string("."));
  DG_EXPECT_EQ(normalizePath("a//b/./c"), std::string("a/b/c"));
  DG_EXPECT_EQ(normalizePath("a/b/../c"), std::string("a/c"));
  DG_EXPECT_EQ(normalizePath("a/../../b"), std::string("../b"));
  DG_EXPECT_EQ(normalizePath("/a/../../b"), std::string("/b"));
  DG_EXPECT_EQ(normalizePath("/"), std::string("/"));
  DG_EXPECT_EQ(normalizePath("///"), std::string("/"));
  DG_EXPECT_EQ(normalizePath("C:\\Users\\Test\\..\\Foo\\"),
               std::string("C:/Users/Foo"));
  DG_EXPECT_EQ(normalizePath("c:/a/./b/../c"), std::string("c:/a/c"));
  DG_EXPECT_EQ(normalizePath("a\\b"), std::string("a/b"));
  DG_EXPECT_EQ(normalizePath("//server/share/../x"),
               std::string("//server/x"));

  DG_EXPECT_EQ(pathJoin("a", "b"), std::string("a/b"));
  DG_EXPECT_EQ(pathJoin("a/", "b/c/"), std::string("a/b/c"));
  DG_EXPECT_EQ(pathJoin("/root/", "x/"), std::string("/root/x"));
  DG_EXPECT_EQ(pathJoin("C:/root", "cache"), std::string("C:/root/cache"));
  DG_EXPECT_EQ(pathJoin("C:/", "x"), std::string("C:/x"));
  DG_EXPECT_EQ(pathJoin("/", "x"), std::string("/x"));
  DG_EXPECT_EQ(pathJoin("a", ""), std::string("a"));
  DG_EXPECT_EQ(pathJoin("", "b"), std::string("b"));
  DG_EXPECT_EQ(pathJoin("a", "/b"), std::string("/b"));
  DG_EXPECT_EQ(pathJoin("a", "."), std::string("a"));
  DG_EXPECT_EQ(pathJoin(".", "b"), std::string("b"));

  DG_EXPECT_EQ(pathDirname("a/b/c"), std::string("a/b"));
  DG_EXPECT_EQ(pathDirname("a"), std::string("."));
  DG_EXPECT_EQ(pathDirname("/a"), std::string("/"));
  DG_EXPECT_EQ(pathDirname("/a/b"), std::string("/a"));
  DG_EXPECT_EQ(pathDirname("C:/a/b"), std::string("C:/a"));
  DG_EXPECT_EQ(pathDirname("C:/a"), std::string("C:/"));
  DG_EXPECT_EQ(pathDirname("/"), std::string("/"));
  DG_EXPECT_EQ(pathDirname("C:/"), std::string("C:/"));

  DG_EXPECT_EQ(pathBasename("a/b/c.txt"), std::string("c.txt"));
  DG_EXPECT_EQ(pathBasename("a"), std::string("a"));
  DG_EXPECT_EQ(pathBasename("/"), std::string(""));
  DG_EXPECT_EQ(pathBasename("C:/"), std::string(""));
  DG_EXPECT_EQ(pathBasename("C:/a"), std::string("a"));

  DG_EXPECT_EQ(pathExtension("a/b/c.tar.gz"), std::string(".gz"));
  DG_EXPECT_EQ(pathExtension("README"), std::string(""));
  DG_EXPECT_EQ(pathExtension(".gitignore"), std::string(""));
  DG_EXPECT_EQ(pathExtension("a."), std::string(""));
  DG_EXPECT_EQ(pathExtension("dir.x/file"), std::string(""));

  DG_EXPECT(pathIsAbsolute("/a"));
  DG_EXPECT(pathIsAbsolute("//server/share"));
  DG_EXPECT(pathIsAbsolute("C:/a"));
  DG_EXPECT(pathIsAbsolute("c:\\a"));
  DG_EXPECT(!pathIsAbsolute("a/b"));
  DG_EXPECT(!pathIsAbsolute(""));
  DG_EXPECT(!pathIsAbsolute("."));
}

void testAppPathResolution() {
  const std::string oldSave = envSnapshot("DG_SAVE_DIR");
  const std::string oldCache = envSnapshot("DG_CACHE_DIR");
  const std::string oldPortable = envSnapshot("DG_PORTABLE");
  setEnv("DG_SAVE_DIR", "");
  setEnv("DG_CACHE_DIR", "");
  setEnv("DG_PORTABLE", "");

  // Portable mode with an injected executable directory.
  AppPathOptions portableOpts;
  portableOpts.appName = "DgPlatformTestApp";
  portableOpts.portable = true;
  portableOpts.executableDirOverride = "C:/dg-test-bin/";
  AppPaths portablePaths = resolveAppPaths(portableOpts);
  DG_EXPECT(portablePaths.portable);
  DG_EXPECT_EQ(portablePaths.executableDir, std::string("C:/dg-test-bin"));
  DG_EXPECT_EQ(portablePaths.saveDir, std::string("C:/dg-test-bin/save"));
  DG_EXPECT_EQ(portablePaths.cacheDir, std::string("C:/dg-test-bin/cache"));
  DG_EXPECT_EQ(portablePaths.logDir,
               std::string("C:/dg-test-bin/cache/logs"));
  DG_EXPECT(!portablePaths.tempDir.empty());

  // Explicit overrides beat portable defaults and are normalized.
  AppPathOptions overrideOpts = portableOpts;
  overrideOpts.saveOverride = "D:\\dg-override\\saves\\";
  overrideOpts.cacheOverride = "D:/dg-override/cache";
  AppPaths overridePaths = resolveAppPaths(overrideOpts);
  DG_EXPECT_EQ(overridePaths.saveDir, std::string("D:/dg-override/saves"));
  DG_EXPECT_EQ(overridePaths.cacheDir, std::string("D:/dg-override/cache"));
  DG_EXPECT_EQ(overridePaths.logDir,
               std::string("D:/dg-override/cache/logs"));

  // Environment overrides beat portable defaults but lose to explicit options.
  setEnv("DG_SAVE_DIR", "C:\\dg-env\\saves\\");
  setEnv("DG_CACHE_DIR", "C:\\dg-env\\cache");
  AppPaths envPaths = resolveAppPaths(portableOpts);
  DG_EXPECT_EQ(envPaths.saveDir, std::string("C:/dg-env/saves"));
  DG_EXPECT_EQ(envPaths.cacheDir, std::string("C:/dg-env/cache"));
  AppPaths explicitWins = resolveAppPaths(overrideOpts);
  DG_EXPECT_EQ(explicitWins.saveDir, std::string("D:/dg-override/saves"));
  setEnv("DG_SAVE_DIR", "");
  setEnv("DG_CACHE_DIR", "");

  // DG_PORTABLE=1 enables portable mode even when options.portable is false.
  setEnv("DG_PORTABLE", "1");
  AppPathOptions nonPortable;
  nonPortable.appName = "DgPlatformTestApp";
  nonPortable.executableDirOverride = "C:/dg-exe";
  AppPaths envPortable = resolveAppPaths(nonPortable);
  DG_EXPECT(envPortable.portable);
  DG_EXPECT_EQ(envPortable.saveDir, std::string("C:/dg-exe/save"));
  DG_EXPECT_EQ(envPortable.cacheDir, std::string("C:/dg-exe/cache"));
  setEnv("DG_PORTABLE", "");

  // Platform default locations end with <app>/save and <app>/cache and are absolute.
  AppPathOptions defaultOpts;
  defaultOpts.appName = "DgPlatformTestApp";
  AppPaths defaultPaths = resolveAppPaths(defaultOpts);
  DG_EXPECT(!defaultPaths.portable);
  DG_EXPECT(endsWith(defaultPaths.saveDir, "/DgPlatformTestApp/save"));
  DG_EXPECT(endsWith(defaultPaths.cacheDir, "/DgPlatformTestApp/cache"));
  DG_EXPECT_EQ(defaultPaths.logDir, defaultPaths.cacheDir + "/logs");
  DG_EXPECT(pathIsAbsolute(defaultPaths.saveDir));
  DG_EXPECT(pathIsAbsolute(defaultPaths.cacheDir));
  DG_EXPECT(!defaultPaths.executableDir.empty());

  // Restore process environment.
  setEnv("DG_SAVE_DIR", oldSave);
  setEnv("DG_CACHE_DIR", oldCache);
  setEnv("DG_PORTABLE", oldPortable);
}

void testFilesystem() {
  const std::string exe = executablePath();
  DG_EXPECT(!exe.empty());
  DG_EXPECT(pathIsAbsolute(exe));
  DG_EXPECT(pathBasename(exe).find("test_paths") != std::string::npos);
  DG_EXPECT(!executableDirectory().empty());
  DG_EXPECT(!currentWorkingDirectory().empty());
  DG_EXPECT(!homeDirectory().empty());
  DG_EXPECT(!tempDirectory().empty());

  const std::string base =
      pathJoin(tempDirectory(),
               "dg_platform_paths_test_" + std::to_string(processId()));
  std::error_code ec;
  std::filesystem::remove_all(fsPath(base), ec);
  DG_EXPECT(!directoryExists(base));
  DG_EXPECT(!fileExists(base));

  std::string error;
  DG_EXPECT(createDirectories(base + "/nested/a/b", &error));
  DG_EXPECT(error.empty());
  DG_EXPECT(directoryExists(base + "/nested/a/b"));
  DG_EXPECT(!fileExists(base + "/nested/a/b"));

  // Creating an existing directory is idempotent.
  DG_EXPECT(createDirectories(base + "/nested/a/b", &error));

  // ensureAppDirectories creates save/cache/logs.
  AppPaths appPaths;
  appPaths.saveDir = base + "/save";
  appPaths.cacheDir = base + "/cache";
  appPaths.logDir = base + "/cache/logs";
  DG_EXPECT(ensureAppDirectories(appPaths, &error));
  DG_EXPECT(directoryExists(appPaths.saveDir));
  DG_EXPECT(directoryExists(appPaths.cacheDir));
  DG_EXPECT(directoryExists(appPaths.logDir));

  // Files are distinguishable from directories.
  const std::string filePath = appPaths.logDir + "/hello.txt";
  {
    std::ofstream out(fsPath(filePath), std::ios::binary);
    out << "dg";
  }
  DG_EXPECT(fileExists(filePath));
  DG_EXPECT(!directoryExists(filePath));

  // Existing files block directory creation with a useful error.
  error.clear();
  DG_EXPECT(!createDirectories(filePath + "/child", &error));
  DG_EXPECT(!error.empty());
  DG_EXPECT(!createDirectories("", &error));
  DG_EXPECT(!error.empty());

  std::filesystem::remove_all(fsPath(base), ec);
}

}  // namespace

int main() {
  testPathStrings();
  testAppPathResolution();
  testFilesystem();
  return dg::test::finish("dg_test_paths");
}
