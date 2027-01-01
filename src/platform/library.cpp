#include "platform/library.h"

#include <utility>

#include "platform/library_detail.h"

namespace dg::platform {

DynamicLibrary::~DynamicLibrary() { close(); }

DynamicLibrary::DynamicLibrary(DynamicLibrary&& other) noexcept
    : handle_(other.handle_), path_(std::move(other.path_)) {
  other.handle_ = nullptr;
  other.path_.clear();
}

DynamicLibrary& DynamicLibrary::operator=(DynamicLibrary&& other) noexcept {
  if (this != &other) {
    close();
    handle_ = other.handle_;
    path_ = std::move(other.path_);
    other.handle_ = nullptr;
    other.path_.clear();
  }
  return *this;
}

bool DynamicLibrary::open(const std::string& path, std::string* error) {
  if (error != nullptr) error->clear();
  close();
  if (path.empty()) {
    if (error != nullptr) *error = "DynamicLibrary::open: empty library path";
    return false;
  }
  void* handle = nullptr;
  std::string err;
  if (!detail::platformOpenLibrary(path, &handle, &err)) {
    if (error != nullptr) *error = err;
    return false;
  }
  handle_ = handle;
  path_ = path;
  return true;
}

void DynamicLibrary::close() noexcept {
  if (handle_ != nullptr) {
    detail::platformCloseLibrary(handle_);
    handle_ = nullptr;
  }
  path_.clear();
}

void* DynamicLibrary::symbol(const char* name, std::string* error) const {
  if (error != nullptr) error->clear();
  if (handle_ == nullptr) {
    if (error != nullptr) *error = "DynamicLibrary::symbol: library is not open";
    return nullptr;
  }
  if (name == nullptr || *name == '\0') {
    if (error != nullptr) *error = "DynamicLibrary::symbol: empty symbol name";
    return nullptr;
  }
  return detail::platformLibrarySymbol(handle_, name, error);
}

const char* DynamicLibrary::defaultSuffix() noexcept {
  return detail::platformLibrarySuffix();
}

std::string DynamicLibrary::decorateName(const std::string& baseName) {
  return detail::platformDecorateLibraryName(baseName);
}

}  // namespace dg::platform
