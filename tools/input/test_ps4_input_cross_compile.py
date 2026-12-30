#!/usr/bin/env python3
"""Unit tests for tools/input/check_ps4_input_cross_compile.py.

These tests exercise the pure output parsers and required-import tables so the
PS4 cross-compile check itself stays covered by the normal stdlib-only test
run even on hosts without an OpenOrbis sysroot.
"""

from __future__ import annotations

import unittest

import check_ps4_input_cross_compile as crosscheck


class Ps4InputCrossCompileTest(unittest.TestCase):
    def test_required_imports_cover_pad_and_user_service(self) -> None:
        self.assertEqual(len(crosscheck.PAD_IMPORTS), 6)
        self.assertEqual(len(crosscheck.USER_SERVICE_IMPORTS), 4)
        self.assertIn("scePadReadState", crosscheck.REQUIRED_IMPORTS)
        self.assertIn("sceUserServiceInitialize", crosscheck.REQUIRED_IMPORTS)
        self.assertIn("sceUserServiceGetInitialUser", crosscheck.REQUIRED_IMPORTS)
        self.assertIn("sceUserServiceGetForegroundUser", crosscheck.REQUIRED_IMPORTS)
        self.assertIn("sceUserServiceTerminate", crosscheck.REQUIRED_IMPORTS)

    def test_parse_needed_libraries_from_both_tools(self) -> None:
        readelf = (
            " 0x0000000000000001 (NEEDED)             Shared library: [libScePad.so]\n"
            " 0x0000000000000001 (NEEDED)             Shared library: [libSceUserService.so]\n"
            " 0x0000000000000001 (NEEDED)             Shared library: [libkernel.so]\n"
        )
        llvm = (
            "  0x0000000000000001 NEEDED       Shared library: [libSceUserService.so]\n"
            "  0x0000000000000001 NEEDED       Shared library: [libScePad.so]\n"
            "  0x0000000000000001 NEEDED       Shared library: [libkernel.so]\n"
        )
        expected = ["libScePad.so", "libSceUserService.so", "libkernel.so"]
        self.assertEqual(crosscheck.parse_needed_libraries(readelf), expected)
        self.assertEqual(crosscheck.parse_needed_libraries(llvm), expected)

    def test_parse_jump_slot_symbols_from_both_tools(self) -> None:
        readelf = (
            "000000000007c018  0000000100000007 R_X86_64_JUMP_SLOT"
            "     0000000000000000 scePadInit + 0\n"
            "000000000007c048  0000000700000007 R_X86_64_JUMP_SLOT"
            "     0000000000000000 sceUserServiceInitialize + 0\n"
            "000000000007c050  0000000800000007 R_X86_64_JUMP_SLOT"
            "     0000000000000000 sceUserServiceGetInitialUser + 0\n"
            "000000000007c060  0000000a00000007 R_X86_64_JUMP_SLOT"
            "     0000000000000000 sceUserServiceTerminate + 0\n"
            "0000000000070000  0000000000000008 R_X86_64_RELATIVE                         5515d\n"
        )
        llvm = (
            "0x7C018 R_X86_64_JUMP_SLOT scePadInit 0x0\n"
            "0x7C048 R_X86_64_JUMP_SLOT sceUserServiceInitialize 0x0\n"
            "0x7C050 R_X86_64_JUMP_SLOT sceUserServiceGetInitialUser 0x0\n"
            "0x7C060 R_X86_64_JUMP_SLOT sceUserServiceTerminate 0x0\n"
        )
        expected = [
            "scePadInit",
            "sceUserServiceGetInitialUser",
            "sceUserServiceInitialize",
            "sceUserServiceTerminate",
        ]
        self.assertEqual(crosscheck.parse_jump_slot_symbols(readelf), expected)
        self.assertEqual(crosscheck.parse_jump_slot_symbols(llvm), expected)

    def test_missing_symbols_and_libraries_are_reported(self) -> None:
        available = ["scePadInit", "sceUserServiceInitialize"]
        missing = crosscheck.missing_symbols(
            available,
            ("scePadInit", "sceUserServiceInitialize", "sceUserServiceTerminate"),
        )
        self.assertEqual(missing, ["sceUserServiceTerminate"])
        self.assertEqual(
            crosscheck.missing_libraries(
                ["libkernel.so", "libScePad.so"],
                ("libScePad.so", "libSceUserService.so", "libkernel.so"),
            ),
            ["libSceUserService.so"],
        )

    def test_parse_undefined_sce_symbols(self) -> None:
        nm_output = (
            "ps4_user_service_sce.o:\n"
            "                 U sceUserServiceInitialize\n"
            "                 U sceUserServiceGetInitialUser\n"
            "                 U memcpy\n"
            "                 U _ZdlPvm\n"
        )
        self.assertEqual(
            crosscheck.parse_undefined_sce_symbols(nm_output),
            ["sceUserServiceGetInitialUser", "sceUserServiceInitialize"],
        )


if __name__ == "__main__":
    unittest.main()
