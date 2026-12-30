#include <cstdint>
#include <filesystem>
#include <fstream>
#include <string>
#include <system_error>
#include <vector>

#if defined(_WIN32)
#include <process.h>
#else
#include <unistd.h>
#endif

#include "platform/platform.h"
#include "test_harness.h"

using namespace dg::platform;

namespace {

long processId() {
#if defined(_WIN32)
  return static_cast<long>(_getpid());
#else
  return static_cast<long>(getpid());
#endif
}

void writeBytes(const std::string& path, const std::string& bytes) {
  std::ofstream out(std::filesystem::path(path),
                    std::ios::binary | std::ios::trunc);
  if (!bytes.empty()) out.write(bytes.data(), bytes.size());
  out.close();
  DG_EXPECT(out.good());
}

void testReadFile() {
  const std::string base =
      pathJoin(tempDirectory(),
               "dg_platform_file_test_" + std::to_string(processId()));
  std::error_code ec;
  std::filesystem::remove_all(std::filesystem::path(base), ec);
  DG_EXPECT(createDirectories(base + "/sub/dir"));

  // Plain text read using the default limit.
  const std::string textPath = base + "/hello.txt";
  const std::string text = "hello dg\n";
  writeBytes(textPath, text);
  FileReadResult textResult = readFile(textPath);
  DG_EXPECT(textResult.ok());
  DG_EXPECT_EQ(textResult.status, FileReadStatus::Ok);
  DG_EXPECT_EQ(textResult.bytes, text);
  DG_EXPECT(textResult.error.empty());

  // Binary data including NUL and every byte value.
  std::string binary;
  binary.reserve(256 + 3);
  for (int value = 0; value < 256; ++value) {
    binary.push_back(static_cast<char>(value));
  }
  binary.append("\0tail", 5);
  writeBytes(base + "/sub/dir/data.bin", binary);
  FileReadResult binaryResult = readFile(base + "/sub/dir/data.bin",
                                         binary.size());
  DG_EXPECT(binaryResult.ok());
  DG_EXPECT_EQ(binaryResult.bytes, binary);
  DG_EXPECT(binaryResult.error.empty());

  // Paths are normalized before the OS call: backslashes, '.', '..' and
  // repeated separators all resolve to the same file.
  const std::string normalizedEquivalent =
      base + "\\sub//./x/../dir/data.bin";
  FileReadResult normalizedResult = readFile(normalizedEquivalent);
  DG_EXPECT(normalizedResult.ok());
  DG_EXPECT_EQ(normalizedResult.bytes, binary);

  // maxBytes is inclusive for the file size and fails above it.
  FileReadResult exactLimit = readFile(textPath, text.size());
  DG_EXPECT(exactLimit.ok());
  DG_EXPECT_EQ(exactLimit.bytes, text);

  FileReadResult tooSmall = readFile(textPath, text.size() - 1);
  DG_EXPECT_EQ(tooSmall.status, FileReadStatus::TooLarge);
  DG_EXPECT(tooSmall.bytes.empty());
  DG_EXPECT(!tooSmall.error.empty());

  FileReadResult zeroLimit = readFile(textPath, 0);
  DG_EXPECT_EQ(zeroLimit.status, FileReadStatus::TooLarge);
  DG_EXPECT(zeroLimit.bytes.empty());
  DG_EXPECT(!zeroLimit.error.empty());

  // Empty file succeeds with an empty buffer, including maxBytes == 0.
  const std::string emptyPath = base + "/empty.bin";
  writeBytes(emptyPath, std::string());
  FileReadResult emptyDefault = readFile(emptyPath);
  DG_EXPECT(emptyDefault.ok());
  DG_EXPECT(emptyDefault.bytes.empty());
  FileReadResult emptyZero = readFile(emptyPath, 0);
  DG_EXPECT(emptyZero.ok());
  DG_EXPECT(emptyZero.bytes.empty());

  // Missing file and missing parent directory are reported as NotFound.
  FileReadResult missing = readFile(base + "/does_not_exist.bin");
  DG_EXPECT_EQ(missing.status, FileReadStatus::NotFound);
  DG_EXPECT(missing.bytes.empty());
  DG_EXPECT(!missing.error.empty());

  FileReadResult missingParent = readFile(base + "/no_such_dir/file.bin");
  DG_EXPECT_EQ(missingParent.status, FileReadStatus::NotFound);
  DG_EXPECT(missingParent.bytes.empty());
  DG_EXPECT(!missingParent.error.empty());

  // Directories are not regular files.
  FileReadResult directory = readFile(base + "/sub/dir");
  DG_EXPECT_EQ(directory.status, FileReadStatus::NotRegularFile);
  DG_EXPECT(directory.bytes.empty());
  DG_EXPECT(!directory.error.empty());

  // Empty path is rejected before touching the filesystem.
  FileReadResult emptyPathResult = readFile("");
  DG_EXPECT_EQ(emptyPathResult.status, FileReadStatus::IoError);
  DG_EXPECT(emptyPathResult.bytes.empty());
  DG_EXPECT(!emptyPathResult.error.empty());

  std::filesystem::remove_all(std::filesystem::path(base), ec);
}

}  // namespace

int main() {
  testReadFile();
  return dg::test::finish("dg_test_file");
}
