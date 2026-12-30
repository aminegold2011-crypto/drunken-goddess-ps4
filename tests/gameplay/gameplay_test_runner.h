// Shared runner for the standalone gameplay test executables (r03).
#pragma once

#include <cstdio>

#include "test_harness.h"

inline int run_gameplay_test_suite(const char* suite_name) {
    const auto& tests = dg::test::registry();
    int failed_tests = 0;
    std::printf("Running %llu %s tests\n",
                static_cast<unsigned long long>(tests.size()), suite_name);
    for (const auto& test : tests) {
        const int before = dg::test::failure_count();
        std::printf("[ RUN  ] %s\n", test.name.c_str());
        test.fn();
        const int after = dg::test::failure_count();
        if (after == before) {
            std::printf("[  OK  ] %s\n", test.name.c_str());
        } else {
            std::printf("[ FAIL ] %s (%d failed checks)\n", test.name.c_str(),
                        after - before);
            ++failed_tests;
        }
    }
    const int total = static_cast<int>(tests.size());
    std::printf("Summary: %d/%d tests passed, %d failed checks\n",
                total - failed_tests, total, dg::test::failure_count());
    return failed_tests == 0 ? 0 : 1;
}
