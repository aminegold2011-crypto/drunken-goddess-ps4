// Portable path string helpers and per-user save/cache directory resolution.
//
// All path strings returned by this module are UTF-8 and use '/' as the
// separator on every platform ("C:/Users/..." on Windows, "/home/..." on
// Linux).  Windows APIs called internally accept these forward-slash paths.
#pragma once

#include <string>
#include <string_view>

#include "platform/platform_config.h"

namespace dg::platform {

// ---- Pure lexical path helpers (no filesystem access) ----------------------

// Converts '\' to '/', collapses repeated separators, removes "." components
// and resolves ".." lexically (never above an absolute root).  Preserves a
// leading '/' or "//" (UNC) and a Windows drive prefix ("C:/").  Returns "" for
// empty input and "." for a relative path with no remaining components.
std::string normalizePath(std::string_view path);

// Joins base and child with '/'.  If child is absolute it is returned
// normalized; if either side is empty the other is normalized.
std::string pathJoin(std::string_view base, std::string_view child);

// Parent directory of a normalized path ("." when there is no parent, "/" for
// root children, "C:/" for drive-root children).
std::string pathDirname(std::string_view path);

// Last path component (empty for roots).
std::string pathBasename(std::string_view path);

// Extension including the leading dot (".gz" for "a.tar.gz"), empty when the
// basename has no dot or is a dotfile (".gitignore").
std::string pathExtension(std::string_view path);

// True for "/..." (including UNC "//...") or Windows drive-rooted "C:/...".
bool pathIsAbsolute(std::string_view path);

// ---- Filesystem queries / directory creation -------------------------------

bool fileExists(const std::string& path);
bool directoryExists(const std::string& path);

// Creates path and all missing parents.  On failure returns false, sets *error
// (when non-null) and leaves already-created parents in place.
bool createDirectories(const std::string& path, std::string* error = nullptr);

// ---- Environment / process locations ---------------------------------------

std::string currentWorkingDirectory();
std::string executablePath();
std::string executableDirectory();
std::string homeDirectory();
std::string tempDirectory();

// Returns the value of an environment variable, or "" if it is not set.
std::string environmentVariable(const char* name);

// ---- Application directories ----------------------------------------------

struct AppPathOptions {
  // Used as a directory component in per-user paths.
  std::string appName = "DrunkenGoddessReflux";

  // When true, save/cache directories live next to the executable
  // (<exeDir>/save and <exeDir>/cache) instead of per-user OS locations.
  bool portable = false;

  // Test/packaging injection: when non-empty, used instead of the real
  // executable directory (also the base for portable mode).
  std::string executableDirOverride;

  // Highest-priority explicit directories (beat environment overrides).
  std::string saveOverride;
  std::string cacheOverride;
};

struct AppPaths {
  std::string executablePath;
  std::string executableDir;
  std::string saveDir;   // persistent saves/settings
  std::string cacheDir;  // regenerable cache
  std::string logDir;    // <cacheDir>/logs
  std::string tempDir;   // OS temporary root
  bool portable = false;
};

// Resolves application directories without touching the filesystem.
//
// Precedence for saveDir:
//   options.saveOverride > $DG_SAVE_DIR > portable <exeDir>/save > OS default
// Precedence for cacheDir:
//   options.cacheOverride > $DG_CACHE_DIR > portable <exeDir>/cache > OS default
// Portable mode is also enabled by $DG_PORTABLE=1|true|yes.
//
// OS defaults:
//   Windows: %LOCALAPPDATA%/<app>/save and %LOCALAPPDATA%/<app>/cache
//   Linux:   $XDG_DATA_HOME/<app>/save (or ~/.local/share/<app>/save)
//            $XDG_CACHE_HOME/<app>/cache (or ~/.cache/<app>/cache)
//   PS4:     /data/<app> and /temp0/<app>/cache (the application data root;
//            DGRS layouts add save/... and config/... beneath it)
AppPaths resolveAppPaths(const AppPathOptions& options = {});

// Calls createDirectories for saveDir, cacheDir and logDir.
bool ensureAppDirectories(const AppPaths& paths, std::string* error = nullptr);

}  // namespace dg::platform
