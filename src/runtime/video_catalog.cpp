// Movie catalog lookup + prepared payload path resolution (task r21).
#include "runtime/video_service.h"

#include <algorithm>
#include <cctype>
#include <filesystem>
#include <utility>

namespace dg::runtime {
namespace {

namespace fs = std::filesystem;

void setError(std::string* error, const std::string& message) {
  if (error != nullptr) {
    *error = message;
  }
}

std::string trimCopy(std::string_view input) {
  size_t begin = 0;
  size_t end = input.size();
  while (begin < end) {
    const unsigned char c = static_cast<unsigned char>(input[begin]);
    if (c != ' ' && c != '\t' && c != '\r' && c != '\n') {
      break;
    }
    ++begin;
  }
  while (end > begin) {
    const unsigned char c = static_cast<unsigned char>(input[end - 1]);
    if (c != ' ' && c != '\t' && c != '\r' && c != '\n') {
      break;
    }
    --end;
  }
  return std::string(input.substr(begin, end - begin));
}

std::string normalizeSlashes(std::string_view input) {
  std::string out(input);
  for (char& c : out) {
    if (c == '\\') {
      c = '/';
    }
  }
  return out;
}

std::string toLowerAscii(std::string_view input) {
  std::string out(input);
  for (char& c : out) {
    if (c >= 'A' && c <= 'Z') {
      c = static_cast<char>(c - 'A' + 'a');
    }
  }
  return out;
}

bool isAllDigits(std::string_view text) {
  if (text.empty()) {
    return false;
  }
  for (const char c : text) {
    if (c < '0' || c > '9') {
      return false;
    }
  }
  return true;
}

// Canonicalizes a UE logical object key:
//   /Game/A/B/Asset.uasset        -> /Game/A/B/Asset
//   /Game/A/B/Asset.Asset         -> /Game/A/B/Asset
//   /Game/A/B/Asset.mp4           -> /Game/A/B/Asset
std::string normalizeLogicalLookup(std::string key) {
  const auto stripSuffix = [&key](std::string_view suffix) {
    if (key.size() > suffix.size() &&
        toLowerAscii(std::string_view(key).substr(key.size() - suffix.size())) ==
            suffix) {
      key.resize(key.size() - suffix.size());
      return true;
    }
    return false;
  };
  if (!stripSuffix(".uasset")) {
    (void)stripSuffix(".mp4");
  }
  const size_t lastSlash = key.rfind('/');
  const size_t lastDot = key.rfind('.');
  if (lastDot != std::string::npos &&
      (lastSlash == std::string::npos || lastDot > lastSlash + 1) &&
      lastDot + 1 < key.size()) {
    const std::string suffix = key.substr(lastDot + 1);
    const size_t nameStart =
        lastSlash == std::string::npos ? 0 : lastSlash + 1;
    if (key.substr(nameStart, lastDot - nameStart) == suffix) {
      key.resize(lastDot);
    }
  }
  return key;
}

}  // namespace

// ---------------------------------------------------------------------------
// MovieCatalog
// ---------------------------------------------------------------------------
bool MovieCatalog::build(PreparedManifest manifest, MovieCatalog* out,
                         std::string* error) {
  if (out == nullptr) {
    setError(error, "MovieCatalog::build: output catalog is null");
    return false;
  }
  if (manifest.videos.empty()) {
    setError(error, "MovieCatalog::build: manifest contains no movies");
    return false;
  }

  MovieCatalog catalog;
  catalog.manifest_ = std::move(manifest);
  const auto& videos = catalog.manifest_.videos;

  for (size_t i = 0; i < videos.size(); ++i) {
    const PreparedMovieInfo& m = videos[i];
    const std::string where = "MovieCatalog::build: videos[" +
                              std::to_string(i) + "]";
    if (m.filename.empty()) {
      setError(error, where + ": empty filename");
      return false;
    }
    if (m.category.empty()) {
      setError(error, where + ": empty category");
      return false;
    }
    if (m.logicalId.empty()) {
      setError(error, where + ": empty logicalId");
      return false;
    }
    if (m.sourceRelpath.empty()) {
      setError(error, where + ": empty sourceRelpath");
      return false;
    }
    if (m.outputRelpath.empty()) {
      setError(error, where + ": empty outputRelpath");
      return false;
    }
    if (m.app0Path.empty()) {
      setError(error, where + ": empty app0Path");
      return false;
    }

    if (!catalog.byIndex_.emplace(m.index, i).second) {
      setError(error, where + ": duplicate index " +
                           std::to_string(m.index));
      return false;
    }
    const std::string filenameLower = toLowerAscii(m.filename);
    if (!catalog.byFilename_.emplace(m.filename, i).second ||
        !catalog.byFilenameLower_.emplace(filenameLower, i).second) {
      setError(error, where + ": duplicate filename '" + m.filename + "'");
      return false;
    }
    const std::string logicalLower = toLowerAscii(m.logicalId);
    if (!catalog.byLogicalId_.emplace(m.logicalId, i).second ||
        !catalog.byLogicalIdLower_.emplace(logicalLower, i).second) {
      setError(error, where + ": duplicate logical ID '" + m.logicalId + "'");
      return false;
    }
    if (!catalog.byApp0Path_.emplace(m.app0Path, i).second) {
      setError(error, where + ": duplicate app0 path '" + m.app0Path + "'");
      return false;
    }
    if (!catalog.byOutputRelpath_.emplace(m.outputRelpath, i).second) {
      setError(error, where + ": duplicate output relpath '" +
                           m.outputRelpath + "'");
      return false;
    }
    const std::string sourceLower = toLowerAscii(m.sourceRelpath);
    if (!catalog.bySourceRelpath_.emplace(m.sourceRelpath, i).second ||
        !catalog.bySourceRelpathLower_.emplace(sourceLower, i).second) {
      setError(error, where + ": duplicate source relpath '" +
                           m.sourceRelpath + "'");
      return false;
    }

    const std::string categoryLower = toLowerAscii(m.category);
    if (catalog.byCategoryLower_.find(categoryLower) ==
        catalog.byCategoryLower_.end()) {
      catalog.categoryOrder_.push_back(m.category);
      catalog.categoryDisplay_[categoryLower] = m.category;
    }
    catalog.byCategoryLower_[categoryLower].push_back(i);
  }

  for (auto& entry : catalog.byCategoryLower_) {
    std::vector<size_t>& indices = entry.second;
    std::stable_sort(indices.begin(), indices.end(),
                     [&videos](size_t a, size_t b) {
                       return videos[a].index < videos[b].index;
                     });
  }

  *out = std::move(catalog);
  return true;
}

const PreparedMovieInfo* MovieCatalog::byIndex(uint32_t index) const noexcept {
  const auto it = byIndex_.find(index);
  if (it == byIndex_.end()) {
    return nullptr;
  }
  return &manifest_.videos[it->second];
}

const PreparedMovieInfo* MovieCatalog::byFilename(
    std::string_view filename) const {
  const std::string key(filename);
  auto it = byFilename_.find(key);
  if (it != byFilename_.end()) {
    return &manifest_.videos[it->second];
  }
  it = byFilenameLower_.find(toLowerAscii(key));
  if (it != byFilenameLower_.end()) {
    return &manifest_.videos[it->second];
  }
  return nullptr;
}

const PreparedMovieInfo* MovieCatalog::byLogicalId(
    std::string_view logicalId) const {
  const std::string key(logicalId);
  auto it = byLogicalId_.find(key);
  if (it != byLogicalId_.end()) {
    return &manifest_.videos[it->second];
  }
  it = byLogicalIdLower_.find(toLowerAscii(key));
  if (it != byLogicalIdLower_.end()) {
    return &manifest_.videos[it->second];
  }
  return nullptr;
}

const PreparedMovieInfo* MovieCatalog::byApp0Path(
    std::string_view app0Path) const {
  const auto it = byApp0Path_.find(std::string(app0Path));
  return it == byApp0Path_.end() ? nullptr : &manifest_.videos[it->second];
}

const PreparedMovieInfo* MovieCatalog::byOutputRelpath(
    std::string_view relpath) const {
  const auto it = byOutputRelpath_.find(std::string(relpath));
  return it == byOutputRelpath_.end() ? nullptr
                                      : &manifest_.videos[it->second];
}

const PreparedMovieInfo* MovieCatalog::bySourceRelpath(
    std::string_view relpath) const {
  const std::string key(relpath);
  auto it = bySourceRelpath_.find(key);
  if (it != bySourceRelpath_.end()) {
    return &manifest_.videos[it->second];
  }
  it = bySourceRelpathLower_.find(toLowerAscii(key));
  if (it != bySourceRelpathLower_.end()) {
    return &manifest_.videos[it->second];
  }
  return nullptr;
}

const PreparedMovieInfo* MovieCatalog::find(std::string_view rawKey) const {
  if (empty()) {
    return nullptr;
  }
  const std::string key = trimCopy(rawKey);
  if (key.empty()) {
    return nullptr;
  }

  // 1. Numeric index "0".."84".
  if (isAllDigits(key)) {
    if (key.size() > 9) {
      return nullptr;
    }
    uint32_t index = 0;
    for (const char c : key) {
      index = index * 10u + static_cast<uint32_t>(c - '0');
    }
    return byIndex(index);
  }

  const std::string slashed = normalizeSlashes(key);
  const std::string lowerSlashed = toLowerAscii(slashed);

  // 2. UE logical object path (/Game/... with optional .uasset / .mp4 /
  //    Name.Name object suffix).
  if (lowerSlashed.rfind("/game/", 0) == 0) {
    const PreparedMovieInfo* hit = byLogicalId(normalizeLogicalLookup(slashed));
    if (hit != nullptr) {
      return hit;
    }
    return byLogicalId(slashed);
  }

  // 3. /app0 package path.
  if (lowerSlashed.rfind("/app0/", 0) == 0) {
    return byApp0Path(slashed);
  }

  // 4. Source pak-relative path (contains /Content/).
  if (slashed.find("/Content/") != std::string::npos) {
    return bySourceRelpath(slashed);
  }

  // 5. Prepared output relpath (e.g. movies/movie_00.mp4).
  if (const PreparedMovieInfo* hit = byOutputRelpath(slashed)) {
    return hit;
  }
  if (const PreparedMovieInfo* hit = byApp0Path(slashed)) {
    return hit;
  }

  // 6. Original filename (optionally embedded in a longer path).
  if (slashed.find('/') != std::string::npos) {
    const std::string base = slashed.substr(slashed.rfind('/') + 1);
    const PreparedMovieInfo* hit = byFilename(base);
    if (hit != nullptr) {
      return hit;
    }
    if (base.find('.') == std::string::npos) {
      return byFilename(base + ".mp4");
    }
    return nullptr;
  }
  if (const PreparedMovieInfo* hit = byFilename(slashed)) {
    return hit;
  }
  // 7. Filename stem without .mp4 extension.
  if (slashed.find('.') == std::string::npos) {
    return byFilename(slashed + ".mp4");
  }
  return byLogicalId(slashed);
}

std::vector<const PreparedMovieInfo*> MovieCatalog::byCategory(
    std::string_view category) const {
  std::vector<const PreparedMovieInfo*> out;
  const auto it = byCategoryLower_.find(toLowerAscii(trimCopy(category)));
  if (it == byCategoryLower_.end()) {
    return out;
  }
  out.reserve(it->second.size());
  for (const size_t index : it->second) {
    out.push_back(&manifest_.videos[index]);
  }
  return out;
}

std::vector<std::string> MovieCatalog::categories() const {
  return categoryOrder_;
}

std::map<std::string, size_t> MovieCatalog::categoryCounts() const {
  std::map<std::string, size_t> out;
  for (const auto& entry : byCategoryLower_) {
    const auto displayIt = categoryDisplay_.find(entry.first);
    const std::string name =
        displayIt != categoryDisplay_.end() ? displayIt->second : entry.first;
    out[name] = entry.second.size();
  }
  return out;
}

// ---------------------------------------------------------------------------
// Prepared payload path resolution
// ---------------------------------------------------------------------------
ResolvedMoviePath resolvePreparedMoviePath(const PreparedMovieInfo& movie,
                                           const VideoPathConfig& config) {
  ResolvedMoviePath out;
  out.app0Path = movie.app0Path;

  std::string mount = trimCopy(config.app0Mount);
  while (mount.size() > 1 && mount.back() == '/') {
    mount.pop_back();
  }
  if (mount.empty()) {
    mount = "/app0";
  }
  if (mount.front() != '/') {
    out.error = "app0Mount must start with '/' (got '" + mount + "')";
    return out;
  }
  if (movie.outputRelpath.empty()) {
    out.error = "movie output_relpath is empty";
    return out;
  }
  if (movie.outputRelpath.find('\0') != std::string::npos) {
    out.error = "movie output_relpath contains a NUL byte";
    return out;
  }
  if (movie.outputRelpath.find('\\') != std::string::npos) {
    out.error = "movie output_relpath must use '/' separators";
    return out;
  }
  const std::string rel = movie.outputRelpath;
  out.relativePath = rel;
  if (rel.front() == '/') {
    out.error = "movie output_relpath must be relative (got '" + rel + "')";
    return out;
  }
  if (rel.size() >= 2 &&
      std::isalpha(static_cast<unsigned char>(rel[0])) != 0 &&
      rel[1] == ':') {
    out.error = "movie output_relpath must not be drive-qualified (got '" +
                rel + "')";
    return out;
  }
  std::vector<std::string> components;
  size_t start = 0;
  while (start <= rel.size()) {
    const size_t slash = rel.find('/', start);
    const std::string component =
        slash == std::string::npos ? rel.substr(start)
                                   : rel.substr(start, slash - start);
    if (component.empty()) {
      out.error = "movie output_relpath contains an empty component (got '" +
                  rel + "')";
      return out;
    }
    if (component == "." || component == "..") {
      out.error = "movie output_relpath contains a traversal component (got '" +
                  rel + "')";
      return out;
    }
    components.push_back(component);
    if (slash == std::string::npos) {
      break;
    }
    start = slash + 1;
  }

  const std::string expectedApp0 = mount + "/" + rel;
  if (movie.app0Path != expectedApp0) {
    out.error = "movie app0_path '" + movie.app0Path +
                "' does not match expected '" + expectedApp0 + "'";
    return out;
  }

  const std::string root = trimCopy(config.app0Root);
  if (root.empty()) {
    out.error =
        "video payload root is not configured (VideoPathConfig.app0Root is "
        "empty; prepared mp4 payloads are not committed to the repository)";
    return out;
  }
  if (root.find('\0') != std::string::npos) {
    out.error = "VideoPathConfig.app0Root contains a NUL byte";
    return out;
  }

  fs::path rootPath(root);
  fs::path joined = rootPath;
  for (const std::string& component : components) {
    joined /= component;
  }
  std::string rootNorm = rootPath.lexically_normal().generic_string();
  while (rootNorm.size() > 1 && rootNorm.back() == '/') {
    rootNorm.pop_back();
  }
  std::string prefix = rootNorm;
  if (prefix.empty() || prefix.back() != '/') {
    prefix.push_back('/');
  }
  const std::string joinedNorm = joined.lexically_normal().generic_string();
  if (joinedNorm.compare(0, prefix.size(), prefix) != 0 ||
      joinedNorm.size() <= prefix.size()) {
    out.error = "resolved prepared movie path escapes the app0 root";
    return out;
  }

  out.filesystemPath = joinedNorm;
  out.ok = true;
  std::error_code ec;
  out.exists = fs::is_regular_file(joined, ec) && !ec;
  return out;
}

}  // namespace dg::runtime
