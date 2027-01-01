// Test shared library loaded by dg_test_library.
#if defined(_WIN32)
#define DG_TEST_EXPORT __declspec(dllexport)
#else
#define DG_TEST_EXPORT __attribute__((visibility("default")))
#endif

extern "C" {

DG_TEST_EXPORT int dg_test_plugin_add(int a, int b) { return a + b; }

DG_TEST_EXPORT int dg_test_plugin_magic() { return 0x5A17; }

DG_TEST_EXPORT const char* dg_test_plugin_name() {
  return "dg_platform_testplugin";
}

}  // extern "C"
