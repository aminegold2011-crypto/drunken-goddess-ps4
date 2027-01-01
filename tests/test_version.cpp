#include <string>

#include "core/version.h"
#include "test_framework.h"

using namespace dg::core;

TEST_CASE("version.format_and_parse") {
  const Version zero{0, 0, 0};
  const Version sample{12, 34, 56};
  CHECK_EQ(format_version(zero), "0.0.0");
  CHECK_EQ(format_version(sample), "12.34.56");

  const auto parsed = parse_version("1.2.3");
  REQUIRE(parsed.has_value());
  CHECK_EQ(parsed->major, 1);
  CHECK_EQ(parsed->minor, 2);
  CHECK_EQ(parsed->patch, 3);
  CHECK(*parsed == (Version{1, 2, 3}));

  const auto parsed_multi = parse_version("10.20.30");
  REQUIRE(parsed_multi.has_value());
  CHECK(*parsed_multi == (Version{10, 20, 30}));
  CHECK_EQ(format_version(*parsed_multi), "10.20.30");

  CHECK(!parse_version("").has_value());
  CHECK(!parse_version("1").has_value());
  CHECK(!parse_version("1.2").has_value());
  CHECK(!parse_version("1.2.3.4").has_value());
  CHECK(!parse_version(" 1.2.3").has_value());
  CHECK(!parse_version("1.2.3 ").has_value());
  CHECK(!parse_version("1..3").has_value());
  CHECK(!parse_version("-1.2.3").has_value());
  CHECK(!parse_version("1.2.x").has_value());
  CHECK(!parse_version("1.2.3-rc1").has_value());
  CHECK(!parse_version("99999999999999999999.1.1").has_value());
  CHECK(!parse_version("1.2.99999999999999999999").has_value());
}

TEST_CASE("version.build_metadata") {
  CHECK(!version_string().empty());
  CHECK_EQ(version_string(), format_version(version()));

  const std::string platform = platform_name();
  CHECK(platform == "windows" || platform == "linux" || platform == "ps4" ||
        platform == "macos" || platform == "unknown");

  const std::string compiler = compiler_name();
  CHECK(compiler == "msvc" || compiler == "clang" || compiler == "gcc" ||
        compiler == "unknown");
  CHECK(!compiler_version().empty());
  CHECK(compiler_version().find('.') != std::string::npos);

  CHECK(cpp_standard_value() >= 201703L);
  const std::string standard = cpp_standard_name();
  CHECK(standard == "c++17" || standard == "c++20" || standard == "c++23");

  const std::string summary = build_summary();
  CHECK(summary.find("drunken_goddess") != std::string::npos);
  CHECK(summary.find(version_string()) != std::string::npos);
  CHECK(summary.find(platform) != std::string::npos);
  CHECK(summary.find(compiler) != std::string::npos);
  CHECK(summary.find(standard) != std::string::npos);
}
