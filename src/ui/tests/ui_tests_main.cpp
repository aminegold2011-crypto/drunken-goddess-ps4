#include <chrono>
#include <cstdio>
#include <cstring>
#include <exception>
#include <filesystem>
#include <string>

#include "test_framework.h"

int main(int argc, char** argv)
{
    std::string filter;
    bool list_only = false;
    for (int i = 1; i < argc; ++i) {
        if (std::strcmp(argv[i], "--out-dir") == 0 && i + 1 < argc) {
            testfw::out_dir() = argv[++i];
            std::error_code ec;
            std::filesystem::create_directories(testfw::out_dir(), ec);
        } else if (std::strcmp(argv[i], "--filter") == 0 && i + 1 < argc) {
            filter = argv[++i];
        } else if (std::strcmp(argv[i], "--list") == 0) {
            list_only = true;
        } else {
            std::fprintf(stderr, "unknown argument: %s\n", argv[i]);
            return 2;
        }
    }

    int passed = 0;
    int failed = 0;
    int skipped = 0;
    for (const testfw::TestCase& tc : testfw::registry()) {
        if (!filter.empty() && std::string(tc.name).find(filter) == std::string::npos) {
            continue;
        }
        if (list_only) {
            std::printf("%s\n", tc.name);
            continue;
        }
        const auto start = std::chrono::steady_clock::now();
        try {
            tc.fn();
            const auto ms = std::chrono::duration_cast<std::chrono::milliseconds>(
                                std::chrono::steady_clock::now() - start)
                                .count();
            std::printf("[ PASS ] %s (%lld ms)\n", tc.name, static_cast<long long>(ms));
            ++passed;
        } catch (const testfw::Failure& f) {
            std::printf("[ FAIL ] %s\n         %s\n", tc.name, f.what());
            ++failed;
        } catch (const std::exception& e) {
            std::printf("[ FAIL ] %s\n         unexpected exception: %s\n", tc.name, e.what());
            ++failed;
        } catch (...) {
            std::printf("[ FAIL ] %s\n         unknown exception\n", tc.name);
            ++failed;
        }
    }
    if (list_only) {
        return 0;
    }
    std::printf("dg_ui_tests: passed=%d failed=%d skipped=%d total=%d\n", passed, failed,
                skipped, passed + failed + skipped);
    return failed == 0 ? 0 : 1;
}
