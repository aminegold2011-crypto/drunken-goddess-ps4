from pathlib import Path
p = Path(r'C:\dgps4-a43\work\a17_fixed\emu_lib.py')
s = p.read_text(encoding='utf-8')
old = '''        # patch indirect SSE-level call site to mov eax,2; nop (x64 SSE2 always present)
        self._map_page(V_SSE_CALL)
        self.uc.mem_write(V_SSE_CALL, bytes.fromhex("b80200000090"))
'''
new = '''        # a43 verification: do NOT patch call site 0x144e07f57; implement real CRT _finite
        # through the IAT slot 0x1468f2910 (api-ms-win-crt-math-l1-1-0.dll!_finite).
        self._map_page(0x1468F2910)
        self.finite_stub = FAKE_BASE + 0xF800
        self.uc.mem_write(self.finite_stub, b"\\xc3")
        self.hooked[self.finite_stub] = self._h_finite
        self.uc.mem_write(0x1468F2910, struct.pack("<Q", self.finite_stub))
'''
assert old in s
s = s.replace(old, new)
old2 = '''    def _h_shipping_demo(self, uc):
        uc.reg_write(UC_X86_REG_RAX, 0)
'''
new2 = '''    def _h_shipping_demo(self, uc):
        uc.reg_write(UC_X86_REG_RAX, 0)

    def _h_finite(self, uc):
        import math as _m
        bits = uc.reg_read(UC_X86_REG_XMM0)
        d = struct.unpack("<d", struct.pack("<Q", bits & 0xFFFFFFFFFFFFFFFF))[0]
        uc.reg_write(UC_X86_REG_RAX, 1 if _m.isfinite(d) else 0)
'''
assert old2 in s
s = s.replace(old2, new2)
s = s.replace('UC_X86_REG_EFLAGS,\n', 'UC_X86_REG_EFLAGS, UC_X86_REG_XMM0,\n')
p.write_text(s, encoding='utf-8')
print('patched copy OK')
