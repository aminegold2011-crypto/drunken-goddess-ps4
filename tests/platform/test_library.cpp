#include <string>
#include <utility>

#include "platform/library.h"
#include "platform/platform.h"
#include "test_harness.h"

#ifndef DG_TEST_PLUGIN_PATH
#define DG_TEST_PLUGIN_PATH ""
#endif

using namespace dg::platform;

namespace {

void testSuffixAndNames() {
#if DG_PLATFORM_WINDOWS
  DG_EXPECT_EQ(std::string(DynamicLibrary::defaultSuffix()), std::string(".dll"));
  DG_EXPECT_EQ(DynamicLibrary::decorateName("foo"), std::string("foo.dll"));
  DG_EXPECT_EQ(DynamicLibrary::decorateName("foo.dll"), std::string("foo.dll"));
#elif DG_PLATFORM_LINUX
  DG_EXPECT_EQ(std::string(DynamicLibrary::defaultSuffix()), std::string(".so"));
  DG_EXPECT_EQ(DynamicLibrary::decorateName("foo"), std::string("libfoo.so"));
  DG_EXPECT_EQ(DynamicLibrary::decorateName("libfoo.so"), std::string("libfoo.so"));
#elif DG_PLATFORM_PS4
  DG_EXPECT_EQ(std::string(DynamicLibrary::defaultSuffix()), std::string(".prx"));
  DG_EXPECT_EQ(DynamicLibrary::decorateName("foo"), std::string("libfoo.prx"));
#endif
}

void testLoadPlugin() {
  DynamicLibrary library;
  DG_EXPECT(!library.isOpen());
  DG_EXPECT(library.path().empty());

  std::string error;
  DG_EXPECT(!library.open("dg_definitely_missing_library_xyz", &error));
  DG_EXPECT(!error.empty());
  DG_EXPECT(!library.isOpen());

  error.clear();
  DG_EXPECT(library.open(DG_TEST_PLUGIN_PATH, &error));
  if (!library.isOpen()) {
    std::fprintf(stderr, "plugin open error: %s\n", error.c_str());
  }
  DG_EXPECT(library.isOpen());
  DG_EXPECT_EQ(library.path(), std::string(DG_TEST_PLUGIN_PATH));

  error.clear();
  auto add = library.loadFunction<int (*)(int, int)>("dg_test_plugin_add", &error);
  DG_EXPECT(add != nullptr);
  if (add != nullptr) DG_EXPECT_EQ(add(20, 22), 42);

  auto magic = library.loadFunction<int (*)()>("dg_test_plugin_magic", &error);
  DG_EXPECT(magic != nullptr);
  if (magic != nullptr) DG_EXPECT_EQ(magic(), 0x5A17);

  auto name =
      library.loadFunction<const char* (*)()>("dg_test_plugin_name", &error);
  DG_EXPECT(name != nullptr);
  if (name != nullptr) {
    DG_EXPECT_EQ(std::string(name()), std::string("dg_platform_testplugin"));
  }

  error.clear();
  auto missing =
      library.loadFunction<void (*)()>("dg_definitely_missing_symbol", &error);
  DG_EXPECT(missing == nullptr);
  DG_EXPECT(!error.empty());

  error.clear();
  DG_EXPECT(library.symbol("dg_test_plugin_add", &error) != nullptr);
  error.clear();
  DG_EXPECT(library.symbol(nullptr, &error) == nullptr);
  DG_EXPECT(!error.empty());

  // Re-opening replaces the current handle cleanly.
  error.clear();
  DG_EXPECT(library.open(DG_TEST_PLUGIN_PATH, &error));
  auto addAgain =
      library.loadFunction<int (*)(int, int)>("dg_test_plugin_add", &error);
  DG_EXPECT(addAgain != nullptr);
  if (addAgain != nullptr) DG_EXPECT_EQ(addAgain(-5, 8), 3);

  library.close();
  DG_EXPECT(!library.isOpen());
  DG_EXPECT(library.path().empty());
  error.clear();
  DG_EXPECT(library.symbol("dg_test_plugin_add", &error) == nullptr);
  DG_EXPECT(!error.empty());
}

void testMoveSemantics() {
  DynamicLibrary first;
  std::string error;
  DG_EXPECT(first.open(DG_TEST_PLUGIN_PATH, &error));

  DynamicLibrary second(std::move(first));
  DG_EXPECT(!first.isOpen());
  DG_EXPECT(second.isOpen());
  auto add = second.loadFunction<int (*)(int, int)>("dg_test_plugin_add");
  DG_EXPECT(add != nullptr);
  if (add != nullptr) DG_EXPECT_EQ(add(1, 2), 3);

  DynamicLibrary third;
  third = std::move(second);
  DG_EXPECT(!second.isOpen());
  DG_EXPECT(third.isOpen());

  // Self move-assignment keeps the library usable.
  DynamicLibrary& thirdRef = third;
  third = std::move(thirdRef);
  DG_EXPECT(third.isOpen());
  auto add2 = third.loadFunction<int (*)(int, int)>("dg_test_plugin_add");
  DG_EXPECT(add2 != nullptr);
  if (add2 != nullptr) DG_EXPECT_EQ(add2(10, 5), 15);
}

}  // namespace

int main() {
  testSuffixAndNames();
  testLoadPlugin();
  testMoveSemantics();
  return dg::test::finish("dg_test_library");
}
