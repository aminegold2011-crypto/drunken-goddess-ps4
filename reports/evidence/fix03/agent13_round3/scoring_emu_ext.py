"""Extra CRT/VCRUNTIME import hooks for par03_emu43.Emu43 (agent-13 round 3).

Emu43 wires the CRT _finite IAT slot (0x1468f2910) but leaves the other
VCRUNTIME140 / ucrt import slots pointing at raw PE import-by-name RVAs (e.g.
0x862ae74), which Unicorn treats as code addresses. The shipping exe's
calc_drink_deck_bonus builds a TSet of component alcohols; when it grows past
the inline bucket count it calls memmove/memset through those slots. This was
an emulator fixture gap (not a scoring-code mismatch), exposed by the
randomized deck fuzz cases with >3 distinct alcohols.
"""
from __future__ import annotations

import struct

from unicorn.x86_const import (
    UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_RAX,
)


def make_fuzz_emu_class(base_cls, exe_path, stub_base):
    class FuzzEmu(base_cls):
        def __init__(self, path=None):
            super().__init__(path if path is not None else exe_path)
            self._wire_import(0x1468F2448, self._h_memmove)   # VCRUNTIME140!memmove
            self._wire_import(0x1468F24A8, self._h_memcpy)    # VCRUNTIME140!memcpy
            self._wire_import(0x1468F2450, self._h_memset)    # VCRUNTIME140!memset
            self._wire_import(0x1468F2488, self._h_memcmp)    # VCRUNTIME140!memcmp
            self._wire_import(0x1468F2820, self._h_malloc)    # ucrt!malloc
            self._wire_import(0x1468F2858, self._h_calloc)    # ucrt!calloc
            self._wire_import(0x1468F2830, self._h_realloc_crt)  # ucrt!realloc
            self._wire_import(0x1468F2818, self._h_noop)      # ucrt!free

        def _wire_import(self, iat, cb):
            self._map_page(iat)
            stub = stub_base + 0x200 + len(self.hooks) * 8
            stub = (stub + 7) & ~7
            while stub in self.hooks:
                stub += 8
            self.uc.mem_write(stub, b"\xc3")
            self.hooks[stub] = cb
            self.uc.mem_write(iat, struct.pack("<Q", stub))

        def _h_memmove(self, uc):
            dst = uc.reg_read(UC_X86_REG_RCX)
            src = uc.reg_read(UC_X86_REG_RDX)
            n = uc.reg_read(UC_X86_REG_R8)
            if n:
                uc.mem_write(dst, bytes(uc.mem_read(src, n)))
            uc.reg_write(UC_X86_REG_RAX, dst)

        _h_memcpy = _h_memmove

        def _h_memset(self, uc):
            dst = uc.reg_read(UC_X86_REG_RCX)
            val = uc.reg_read(UC_X86_REG_RDX) & 0xFF
            n = uc.reg_read(UC_X86_REG_R8)
            if n:
                uc.mem_write(dst, bytes([val]) * n)
            uc.reg_write(UC_X86_REG_RAX, dst)

        def _h_memcmp(self, uc):
            a = bytes(uc.mem_read(uc.reg_read(UC_X86_REG_RCX), uc.reg_read(UC_X86_REG_R8)))
            b = bytes(uc.mem_read(uc.reg_read(UC_X86_REG_RDX), uc.reg_read(UC_X86_REG_R8)))
            uc.reg_write(UC_X86_REG_RAX, 0 if a == b else (-1 if a < b else 1))

        def _h_malloc(self, uc):
            uc.reg_write(UC_X86_REG_RAX, self.alloc(max(1, uc.reg_read(UC_X86_REG_RCX)), 16))

        def _h_calloc(self, uc):
            n = max(1, uc.reg_read(UC_X86_REG_RCX) * uc.reg_read(UC_X86_REG_RDX))
            p = self.alloc(n, 16)
            self.uc.mem_write(p, b"\x00" * n)
            uc.reg_write(UC_X86_REG_RAX, p)

        def _h_realloc_crt(self, uc):
            old = uc.reg_read(UC_X86_REG_RCX)
            size = uc.reg_read(UC_X86_REG_RDX)
            if size == 0:
                uc.reg_write(UC_X86_REG_RAX, 0)
                return
            p = self.alloc(size, 16)
            if old:
                n = min(self.alloc_sizes.get(old, 0), size)
                if n:
                    self.uc.mem_write(p, bytes(self.uc.mem_read(old, n)))
            uc.reg_write(UC_X86_REG_RAX, p)

    return FuzzEmu
