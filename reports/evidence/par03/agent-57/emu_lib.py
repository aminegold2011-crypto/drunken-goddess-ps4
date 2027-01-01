"""Independent PE loader + Unicorn emulation harness for scoring functions (agent-57 P03-E)."""
import struct, math, sys
from pathlib import Path
from unicorn import *
from unicorn.x86_const import *

EXE = Path(r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe")


class PE:
    def __init__(self, path=EXE):
        self.data = Path(path).read_bytes()
        self.pe_off = struct.unpack_from("<I", self.data, 0x3c)[0]
        assert self.data[self.pe_off:self.pe_off + 4] == b"PE\0\0"
        self.nsec = struct.unpack_from("<H", self.data, self.pe_off + 6)[0]
        optsz = struct.unpack_from("<H", self.data, self.pe_off + 20)[0]
        opt = self.pe_off + 24
        assert struct.unpack_from("<H", self.data, opt)[0] == 0x20b
        self.image_base = struct.unpack_from("<Q", self.data, opt + 24)[0]
        self.size_of_image = struct.unpack_from("<I", self.data, opt + 56)[0]
        self.size_of_headers = struct.unpack_from("<I", self.data, opt + 60)[0]
        self.sections = []
        so = opt + optsz
        for i in range(self.nsec):
            o = so + i * 40
            name = self.data[o:o + 8].rstrip(b"\0").decode("latin1")
            vsz, va, rsz, rptr = struct.unpack_from("<IIII", self.data, o + 8)
            chars = struct.unpack_from("<I", self.data, o + 36)[0]
            self.sections.append(dict(name=name, vsize=vsz, rva=va, raw_size=rsz,
                                      raw_ptr=rptr, chars=chars))
        self.imports = []
        self._parse_imports()

    def _rva_to_off(self, rva, size=1):
        for s in self.sections:
            if s["rva"] <= rva < s["rva"] + max(s["vsize"], s["raw_size"]):
                d = rva - s["rva"]
                if d + size <= s["raw_size"]:
                    return s["raw_ptr"] + d
                return None
        return None

    def read_rva(self, rva, size):
        off = self._rva_to_off(rva, size)
        if off is None:
            return b"\0" * size
        return self.data[off:off + size]

    def read(self, va, size):
        return self.read_rva(va - self.image_base, size)

    def va_to_off(self, va, size=1):
        off = self._rva_to_off(va - self.image_base, size)
        if off is None:
            raise ValueError(f"VA {va:#x} not backed by raw data")
        return off

    def _cstr_rva(self, rva):
        off = self._rva_to_off(rva, 1)
        if off is None:
            return ""
        end = self.data.find(b"\0", off)
        return self.data[off:end].decode("latin1")

    def _parse_imports(self):
        opt = self.pe_off + 24
        dd = opt + 112
        imp_rva, imp_size = struct.unpack_from("<II", self.data, dd + 8)
        if not imp_rva:
            return
        off = self._rva_to_off(imp_rva, 20)
        while True:
            oft, timestamp, fwd, name_rva, ft = struct.unpack_from("<IIIII", self.data, off)
            if not name_rva:
                break
            dll = self._cstr_rva(name_rva)
            thunk_off = self._rva_to_off(oft or ft, 8)
            iat_rva = ft
            while True:
                val = struct.unpack_from("<Q", self.data, thunk_off)[0]
                if val == 0:
                    break
                if val & (1 << 63):
                    name = f"ord{val & 0xffff}"
                else:
                    name = self._cstr_rva(val + 2)
                self.imports.append((self.image_base + iat_rva, dll, name))
                thunk_off += 8
                iat_rva += 8
            off += 20

    def is_executable(self, va):
        rva = va - self.image_base
        for s in self.sections:
            if s["rva"] <= rva < s["rva"] + s["vsize"]:
                return bool(s["chars"] & 0x20000000)
        return False


def f64_bits(x):
    return struct.unpack("<Q", struct.pack("<d", float(x)))[0]


def f32_bits(x):
    return struct.unpack("<I", struct.pack("<f", float(x)))[0]


def s32(x):
    x &= 0xFFFFFFFF
    return x - 0x100000000 if x & 0x80000000 else x


def s64(x):
    x &= 0xFFFFFFFFFFFFFFFF
    return x - (1 << 64) if x & (1 << 63) else x


def bits_f64(b):
    return struct.unpack("<d", struct.pack("<Q", b & 0xFFFFFFFFFFFFFFFF))[0]


class Emu:
    STACK_BASE = 0x70000000
    STACK_SIZE = 0x200000
    STACK_TOP = 0x701FF000
    SCRATCH = 0x20000000
    SCRATCH_SIZE = 0x100000
    STUB_PAGE = 0x30000000
    SENTINEL = 0x30001000

    def __init__(self, pe=None):
        self.pe = pe or PE()
        self.uc = Uc(UC_ARCH_X86, UC_MODE_64)
        p = self.pe
        img_size = (p.size_of_image + 0xFFF) & ~0xFFF
        self.uc.mem_map(p.image_base, img_size, UC_PROT_ALL)
        self.uc.mem_write(p.image_base, p.data[:p.size_of_headers])
        for s in p.sections:
            raw = p.data[s["raw_ptr"]:s["raw_ptr"] + s["raw_size"]]
            if raw:
                self.uc.mem_write(p.image_base + s["rva"], raw)
        self.uc.mem_map(self.STACK_BASE, self.STACK_SIZE, UC_PROT_ALL)
        self.uc.mem_map(self.SCRATCH, self.SCRATCH_SIZE, UC_PROT_ALL)
        self.uc.mem_map(self.STUB_PAGE, 0x10000, UC_PROT_ALL)
        self.uc.mem_write(self.SENTINEL, b"\xcc")
        # Minimal fake TEB + TLS block so functions using gs:[0x58] (TLS guards) run
        teb = self.SCRATCH + 0x80000
        tls_array = self.SCRATCH + 0x81000
        tls_block = self.SCRATCH + 0x82000
        self.uc.mem_write(teb + 0x58, struct.pack("<Q", tls_array))
        self.uc.mem_write(tls_array, struct.pack("<Q", tls_block))
        self.uc.reg_write(UC_X86_REG_GS_BASE, teb)
        self.import_handlers = {}
        self.func_hooks = {}
        self.errors = []
        self._stub_map = {}
        stub_cursor = self.STUB_PAGE + 0x100
        for iat_va, dll, name in p.imports:
            key = (dll, name)
            if key not in self._stub_map:
                self.uc.mem_write(stub_cursor, b"\xc3")
                self._stub_map[key] = stub_cursor
                self.stub_by_addr = getattr(self, "stub_by_addr", {})
                self.stub_by_addr[stub_cursor] = key
                stub_cursor += 0x10
            self.uc.mem_write(iat_va, struct.pack("<Q", self._stub_map[key]))
        self.uc.hook_add(UC_HOOK_CODE, self._import_hook,
                         begin=self.STUB_PAGE, end=self.STUB_PAGE + 0xFFFF)

    def _import_hook(self, uc, address, size, user_data):
        key = self.stub_by_addr.get(address)
        if key is None:
            return
        handler = self.import_handlers.get(key)
        if handler is None:
            self.errors.append(f"unhandled import {key} at {address:#x}")
            uc.emu_stop()
            return
        handler(self, uc)

    def set_import(self, dll_substr, name, fn):
        matched = [k for k in self._stub_map if dll_substr.lower() in k[0].lower() and k[1] == name]
        if not matched:
            raise KeyError(f"import {dll_substr}!{name} not found")
        for k in matched:
            self.import_handlers[k] = fn

    def stub_function(self, va, fn):
        """Patch function entry to RET and call fn(em, uc) before the RET (set RAX etc.)."""
        orig = bytes(self.uc.mem_read(va, 1))
        self.uc.mem_write(va, b"\xc3")
        self.func_hooks[va] = fn
        if not getattr(self, "_func_hook_installed", False):
            self.uc.hook_add(UC_HOOK_CODE, self._func_hook_dispatch,
                             begin=self.pe.image_base, end=self.pe.image_base + self.pe.size_of_image)
            self._func_hook_installed = True
        return orig

    def _func_hook_dispatch(self, uc, address, size, user_data):
        fn = self.func_hooks.get(address)
        if fn is not None:
            fn(self, uc)

    def call(self, va, rcx=0, rdx=0, r8=0, r9=0, xmm0=None, xmm1=None, stack=(),
             count=500000, timeout=3000000):
        uc = self.uc
        rsp = self.STACK_TOP - 8
        uc.mem_write(rsp, struct.pack("<Q", self.SENTINEL))
        # Windows x64: [rsp]=ret, [rsp+8..0x28) shadow, stack args at [rsp+0x28+]
        if stack:
            buf = b"\0" * 0x20 + b"".join(struct.pack("<Q", int(x) & 0xFFFFFFFFFFFFFFFF) for x in stack)
            uc.mem_write(rsp + 8, buf)
        uc.reg_write(UC_X86_REG_RSP, rsp)
        uc.reg_write(UC_X86_REG_RCX, rcx & 0xFFFFFFFFFFFFFFFF)
        uc.reg_write(UC_X86_REG_RDX, rdx & 0xFFFFFFFFFFFFFFFF)
        uc.reg_write(UC_X86_REG_R8, r8 & 0xFFFFFFFFFFFFFFFF)
        uc.reg_write(UC_X86_REG_R9, r9 & 0xFFFFFFFFFFFFFFFF)
        for reg, val in ((UC_X86_REG_XMM0, xmm0), (UC_X86_REG_XMM1, xmm1)):
            if val is not None:
                uc.reg_write(reg, int(val))
        self.errors = []
        self.ended_at = None
        try:
            uc.emu_start(va, self.SENTINEL, timeout=timeout, count=count)
        except UcError as e:
            self.errors.append(f"UcError {e} rip={uc.reg_read(UC_X86_REG_RIP):#x}")
        self.ended_at = uc.reg_read(UC_X86_REG_RIP)
        return uc.reg_read(UC_X86_REG_RAX) & 0xFFFFFFFFFF

    def read_u32(self, va):
        return struct.unpack("<I", bytes(self.uc.mem_read(va, 4)))[0]

    def read_i32(self, va):
        return struct.unpack("<i", bytes(self.uc.mem_read(va, 4)))[0]

    def write_u32(self, va, v):
        self.uc.mem_write(va, struct.pack("<I", v & 0xFFFFFFFF))

    def write_i32(self, va, v):
        self.uc.mem_write(va, struct.pack("<i", v))

    def write_f32(self, va, v):
        self.uc.mem_write(va, struct.pack("<f", v))

    def write_u64(self, va, v):
        self.uc.mem_write(va, struct.pack("<Q", v))

    def read_f32(self, va):
        return struct.unpack("<f", bytes(self.uc.mem_read(va, 4)))[0]
