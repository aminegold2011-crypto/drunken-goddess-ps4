#!/usr/bin/env python3
"""Live UObject / reflection / UMG introspection for the original shipping exe.

Reads the running PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe (UE 5.8 shipping
build) through ReadProcessMemory using statically derived RVAs (offsets.json).
No code is injected into the game process.

Verified building blocks:
  * FNamePool at RVA 0x884db10 (23 blocks, 91k names parsed)
  * GUObjectArray at RVA 0x891bb00 / NumElements at 0x891bb08
  * UObject layout (+0x00 vtable, +0x08 flags, +0x0c index, +0x10 class,
    +0x18 FName, +0x20 outer)
  * UStruct property chain at cls+0x50 (FField list; type via FFieldClass+0x08,
    element size +0x34, offset +0x44, struct/object target +0x70)
  * UUserWidget.WidgetTree at +0x2c0, UWidgetTree.RootWidget at +0x30,
    UPanelWidget.Slots at +0x178 (discovered via reflection), PanelSlot.Content +0x30
  * FText (16 bytes): string-table entry resolver

CLI examples:
  python ueintrospect.py info
  python ueintrospect.py classes --filter BCS_
  python ueintrospect.py reflection UserWidget
  python ueintrospect.py objects --class UserWidget --limit 30
  python ueintrospect.py widgets --all
  python ueintrospect.py state --json
  python ueintrospect.py snapshot --screen boot --out snap.jsonl
  python ueintrospect.py watch --screen title --out snap.jsonl --interval 2 --duration 30
"""
from __future__ import annotations

import argparse
import ctypes
import ctypes.wintypes as wt
import datetime as _dt
import hashlib
import json
import os
import re
import struct
import subprocess
import sys
import time

DEFAULT_EXE = "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
HERE = os.path.dirname(os.path.abspath(__file__))
OFFSETS_PATH = os.path.join(HERE, "offsets.json")

SCHEMA_VERSION = 1
VISIBILITY = {0: "Visible", 1: "Collapsed", 2: "Hidden", 3: "HitTestInvisible", 4: "SelfHitTestInvisible"}

# ---------------------------------------------------------------------------
# Win32 helpers
# ---------------------------------------------------------------------------
_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_psapi = ctypes.WinDLL("psapi", use_last_error=True)
_kernel32.OpenProcess.restype = wt.HANDLE
_kernel32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
_kernel32.ReadProcessMemory.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
_kernel32.CloseHandle.argtypes = [wt.HANDLE]
_kernel32.QueryFullProcessImageNameW.argtypes = [wt.HANDLE, wt.DWORD, wt.LPWSTR, ctypes.POINTER(wt.DWORD)]
_psapi.EnumProcessModules.argtypes = [wt.HANDLE, ctypes.POINTER(wt.HMODULE), wt.DWORD, ctypes.POINTER(wt.DWORD)]
_psapi.GetModuleInformation.argtypes = [wt.HANDLE, wt.HMODULE, ctypes.c_void_p, wt.DWORD]
_psapi.GetModuleFileNameExW.argtypes = [wt.HANDLE, wt.HMODULE, wt.LPWSTR, wt.DWORD]

ANTI_CHEAT_RE = re.compile(
    r"(easyanticheat|easy_anti_cheat|eac_|eac\.dll|battleye|beclient|beservice|"
    r"xigncode|vmprotect|themida|denuvo|nprotect|gameguard|punkbuster|fairfight|anticheat)",
    re.IGNORECASE,
)


class _MODULEINFO(ctypes.Structure):
    _fields_ = [("lpBaseOfDll", ctypes.c_void_p), ("SizeOfImage", wt.DWORD), ("EntryPoint", ctypes.c_void_p)]


def find_pid(exe_name: str = DEFAULT_EXE):
    """Return the PID of the running exe, or None."""
    try:
        out = subprocess.check_output(
            ["tasklist", "/FI", f"IMAGENAME eq {exe_name}", "/FO", "CSV", "/NH"],
            stderr=subprocess.DEVNULL,
        ).decode("mbcs", "replace")
    except Exception:
        return None
    for line in out.splitlines():
        if exe_name.lower() in line.lower():
            parts = [p.strip('"') for p in line.split(",")]
            if len(parts) > 1 and parts[1].isdigit():
                return int(parts[1])
    return None


class ProcessMemory:
    """Read-only view of another process' address space (PROCESS_VM_READ|QUERY_INFORMATION)."""

    def __init__(self, pid: int):
        self.pid = pid
        self.h = _kernel32.OpenProcess(0x0410, False, pid)
        if not self.h:
            raise OSError(f"OpenProcess({pid}) failed: {ctypes.get_last_error()}")
        arr = (wt.HMODULE * 4096)()
        need = wt.DWORD()
        if not _psapi.EnumProcessModules(self.h, arr, ctypes.sizeof(arr), ctypes.byref(need)):
            raise OSError("EnumProcessModules failed")
        mi = _MODULEINFO()
        if not _psapi.GetModuleInformation(self.h, arr[0], ctypes.byref(mi), ctypes.sizeof(mi)):
            raise OSError("GetModuleInformation failed")
        self.base = mi.lpBaseOfDll
        self.size = mi.SizeOfImage
        path_buf = ctypes.create_unicode_buffer(1024)
        n = wt.DWORD(1024)
        self.exe_path = path_buf.value if _kernel32.QueryFullProcessImageNameW(self.h, 0, path_buf, ctypes.byref(n)) else ""
        self.reads = 0
        self.bytes_read = 0

    def close(self):
        if self.h:
            _kernel32.CloseHandle(self.h)
            self.h = None

    def read(self, addr: int, n: int):
        if not addr or n <= 0:
            return None
        buf = ctypes.create_string_buffer(n)
        got = ctypes.c_size_t()
        ok = _kernel32.ReadProcessMemory(ctypes.c_void_p(self.h), ctypes.c_void_p(addr), buf, n, ctypes.byref(got))
        if not ok or got.value != n:
            return None
        self.reads += 1
        self.bytes_read += n
        return buf.raw

    def read_up_to(self, addr: int, n: int):
        """Read as many bytes as available (may return shorter buffer at page boundaries)."""
        buf = ctypes.create_string_buffer(n)
        got = ctypes.c_size_t()
        ok = _kernel32.ReadProcessMemory(ctypes.c_void_p(self.h), ctypes.c_void_p(addr), buf, n, ctypes.byref(got))
        if not ok or got.value == 0:
            return None
        self.reads += 1
        self.bytes_read += got.value
        return buf.raw[: got.value]

    def u8(self, addr: int):
        b = self.read(addr, 1)
        return b[0] if b else None

    def u32(self, addr: int):
        b = self.read(addr, 4)
        return struct.unpack("<I", b)[0] if b else None

    def i32(self, addr: int):
        b = self.read(addr, 4)
        return struct.unpack("<i", b)[0] if b else None

    def f32(self, addr: int):
        b = self.read(addr, 4)
        return struct.unpack("<f", b)[0] if b else None

    def u64(self, addr: int):
        b = self.read(addr, 8)
        return struct.unpack("<Q", b)[0] if b else 0

    def modules(self):
        """List modules loaded in the target process (for anti-cheat / protection audit)."""
        arr = (wt.HMODULE * 4096)()
        need = wt.DWORD()
        if not _psapi.EnumProcessModules(self.h, arr, ctypes.sizeof(arr), ctypes.byref(need)):
            return []
        count = min(need.value // ctypes.sizeof(wt.HMODULE), 4096)
        out = []
        buf = ctypes.create_unicode_buffer(1024)
        for i in range(count):
            hmod = arr[i]
            mi = _MODULEINFO()
            if not _psapi.GetModuleInformation(self.h, hmod, ctypes.byref(mi), ctypes.sizeof(mi)):
                continue
            ln = _psapi.GetModuleFileNameExW(self.h, hmod, buf, 1024)
            path = buf.value if ln else ""
            out.append({
                "name": os.path.basename(path) or f"module_{i}",
                "path": path,
                "base": _hexptr(mi.lpBaseOfDll or 0),
                "size": mi.SizeOfImage,
            })
        return out


def audit_modules(modules):
    """Return a compact anti-cheat / third-party module audit record."""
    hits = [m for m in modules if ANTI_CHEAT_RE.search(m["name"]) or ANTI_CHEAT_RE.search(m["path"])]
    notable = []
    for m in modules:
        low = m["name"].lower()
        if any(k in low for k in ("steam", "warp", "d3d11", "d3d12", "dbghelp", "easy", "battleye", "xign", "vmprotect", "themida", "denuvo")):
            notable.append(m["name"])
    return {
        "module_count": len(modules),
        "anti_cheat_hits": [m["name"] for m in hits],
        "notable_modules": sorted(set(notable)),
        "assessment": (
            "No kernel/user anti-cheat or packer module found in the process module list; "
            "only Steamworks (steam_api64.dll) and runtime/renderer/media DLLs are present. "
            "Observations are from the loaded module list at snapshot time."
            if not hits else
            "Anti-cheat/protective modules detected: " + ", ".join(m["name"] for m in hits)
        ),
    }


def _fmt_time():
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _canon(ptr: int) -> bool:
    return 0x000000010000 <= ptr < 0x00007FFFFFFFFFFF


def _hexptr(ptr: int) -> str:
    return f"0x{ptr:x}"


# ---------------------------------------------------------------------------
# UE introspection
# ---------------------------------------------------------------------------
class UE:
    def __init__(self, mem: ProcessMemory, offsets_path: str = OFFSETS_PATH):
        self.m = mem
        self.base = mem.base
        self.size = mem.size
        with open(offsets_path, "r", encoding="utf-8") as f:
            self.offsets = json.load(f)
        g = self.offsets["globals"]
        self.rva_guobject_objects = int(g["guobject_array_objects"]["rva"], 16)
        self.rva_guobject_num = int(g["guobject_array_num_elements"]["rva"], 16)
        self.rva_fname_blocks = int(g["fname_pool_blocks"]["rva"], 16)
        self._load_fname_blocks()
        self._fname_cache = {0: "None"}
        self.objects = {}          # ptr -> dict(ptr, vt, flags, idx, cls, name=(ci,num), outer)
        self.obj_by_index = {}
        self.num_elements = 0
        self.parsed_objects = 0
        self._class_info_cache = {}
        self._class_props_cache = {}
        self._is_a_cache = {}
        self.refresh_objects()

    # -- FNamePool ---------------------------------------------------------
    def _load_fname_blocks(self):
        self.fname_blocks = []
        for i in range(1024):
            p = self.m.u64(self.base + self.rva_fname_blocks + i * 8)
            if not p:
                break
            self.fname_blocks.append(p)

    def fname(self, ci: int, number: int = 0):
        s = self._fname_cache.get(ci)
        if s is None:
            blk_idx = ci >> 16
            if blk_idx >= len(self.fname_blocks):
                s = f"<badname:{ci:x}>"
            else:
                a = self.fname_blocks[blk_idx] + (ci & 0xFFFF) * 2
                hb = self.m.read(a, 2)
                if not hb:
                    s = f"<badname:{ci:x}>"
                else:
                    hdr = struct.unpack("<H", hb)[0]
                    ln = hdr >> 6
                    wide = hdr & 1
                    if ln == 0 or ln > 1024:
                        s = f"<badlen:{ci:x}:{hdr:x}>"
                    else:
                        raw = self.m.read(a + 2, ln * (2 if wide else 1))
                        if raw is None:
                            s = f"<unreadable:{ci:x}>"
                        else:
                            try:
                                s = raw.decode("utf-16le" if wide else "latin1")
                            except Exception:
                                s = f"<decode:{ci:x}>"
            self._fname_cache[ci] = s
        if number:
            return f"{s}_{number - 1}"
        return s

    # -- GUObjectArray -----------------------------------------------------
    def refresh_objects(self):
        self.obj_by_index = {}
        arr = self.m.u64(self.base + self.rva_guobject_objects)
        num = self.m.u32(self.base + self.rva_guobject_num)
        if not arr or num is None:
            raise RuntimeError("GUObjectArray not readable (game still booting?)")
        self.num_elements = num
        existing = len(self.objects)
        remaining_chunks = (num + 65535) // 65536
        parsed = 0
        for chunk_idx in range(remaining_chunks):
            chunk_ptr = self.m.u64(arr + chunk_idx * 8)
            if not chunk_ptr:
                continue
            count = min(65536, num - chunk_idx * 65536)
            raw = self.m.read(chunk_ptr, count * 24)
            if raw is None:
                # fall back to item-by-item if bulk read fails (e.g. page split)
                for i in range(count):
                    self._ingest_slot(chunk_idx * 65536 + i, self.m.u64(chunk_ptr + i * 24 + 8))
            else:
                for i in range(count):
                    _, obj, _serial = struct.unpack_from("<QQQ", raw, i * 24)
                    if obj:
                        self._ingest_slot(chunk_idx * 65536 + i, obj)
        self.parsed_objects = len(self.objects)
        return len(self.objects) - existing

    def _ingest_slot(self, index: int, obj_ptr: int):
        if not obj_ptr or obj_ptr in self.objects:
            return
        b = self.m.read(obj_ptr, 0x28)
        if not b or len(b) < 0x28:
            return
        vt, flags, idx, cls, name_ci, name_no, outer = struct.unpack("<QIIQIIQ", b)
        if not (self.base <= vt < self.base + self.size):
            return
        if idx != index:
            # internal index mismatch: not a live UObject slot (stale/GC)
            return
        rec = {
            "ptr": obj_ptr,
            "vt": vt,
            "flags": flags,
            "idx": idx,
            "cls": cls,
            "name": (name_ci, name_no),
            "outer": outer,
        }
        self.objects[obj_ptr] = rec
        self.obj_by_index[idx] = obj_ptr

    # -- object naming -----------------------------------------------------
    def obj_name(self, ptr: int) -> str:
        d = self.objects.get(ptr)
        if not d:
            return None
        return self.fname(d["name"][0], d["name"][1])

    def object_info(self, ptr: int):
        if not ptr:
            return None
        d = self.objects.get(ptr)
        if d:
            return {
                "ptr": ptr,
                "name": self.fname(*d["name"]),
                "class": self.class_name(d["cls"]),
                "outer": d["outer"],
                "path": self.full_path(ptr),
            }
        # maybe a class CDO/other object not indexed? try raw UObject read
        b = self.m.read(ptr, 0x28)
        if not b or len(b) < 0x28:
            return None
        vt, flags, idx, cls, ci, no, outer = struct.unpack("<QIIQIIQ", b)
        if not (self.base <= vt < self.base + self.size):
            return None
        return {
            "ptr": ptr,
            "name": self.fname(ci, no),
            "class": self.class_name(cls),
            "outer": outer,
            "path": None,
        }

    def full_path(self, ptr: int, max_depth: int = 24) -> str:
        parts = []
        seen = set()
        cur = ptr
        while cur and cur not in seen and len(parts) < max_depth:
            seen.add(cur)
            d = self.objects.get(cur)
            if d:
                parts.append(self.fname(*d["name"]))
                outer = d["outer"]
            else:
                b = self.m.read(cur, 0x28)
                if not b:
                    break
                _, _, _, _, ci, no, outer = struct.unpack("<QIIQIIQ", b)
                parts.append(self.fname(ci, no))
            if not outer:
                break
            cur = outer
        parts.reverse()
        return ".".join(parts)

    # -- class hierarchy ---------------------------------------------------
    def class_info(self, cls_ptr: int):
        """Return (class_name, super_ptr) for a UClass/UStruct pointer."""
        if not cls_ptr:
            return None
        if cls_ptr in self._class_info_cache:
            return self._class_info_cache[cls_ptr]
        b = self.m.read(cls_ptr, 0x48)
        if not b or len(b) < 0x48:
            return None
        ci, no = struct.unpack_from("<II", b, 0x18)
        cls_name_obj = struct.unpack_from("<Q", b, 0x10)[0]
        super_ptr = struct.unpack_from("<Q", b, 0x40)[0]
        res = (self.fname(ci, no), super_ptr, cls_name_obj)
        self._class_info_cache[cls_ptr] = res
        return res

    def class_name(self, cls_ptr: int) -> str:
        ci = self.class_info(cls_ptr)
        return ci[0] if ci else "<unknown>"

    def class_super_name(self, cls_ptr: int):
        ci = self.class_info(cls_ptr)
        if not ci or not ci[1]:
            return None
        sup = self.class_info(ci[1])
        return sup[0] if sup else None

    def is_a(self, cls_ptr: int, base_name: str) -> bool:
        key = (cls_ptr, base_name)
        if key in self._is_a_cache:
            return self._is_a_cache[key]
        seen = set()
        cur = cls_ptr
        res = False
        while cur and cur not in seen:
            seen.add(cur)
            ci = self.class_info(cur)
            if not ci:
                break
            if ci[0] == base_name:
                res = True
                break
            cur = ci[1]
        self._is_a_cache[key] = res
        return res

    def is_class_object(self, ptr: int) -> bool:
        d = self.objects.get(ptr)
        if not d:
            return False
        return self.is_a(d["cls"], "Class")

    def find_classes(self, name: str = None, prefix: str = None):
        out = []
        for ptr, d in self.objects.items():
            if not self.is_a(d["cls"], "Class"):
                continue
            nm = self.fname(*d["name"])
            if name is not None and nm != name:
                continue
            if prefix is not None and not nm.startswith(prefix):
                continue
            out.append((ptr, nm))
        return out

    def class_object(self, name: str):
        xs = self.find_classes(name=name)
        return xs[0][0] if xs else None

    # -- reflection --------------------------------------------------------
    def class_properties(self, cls_ptr: int):
        """Return dict name -> property descriptor for a UClass/UStruct (inherited included).

        Descriptor: {name, type, offset, size, target (struct/class name or None), ptr}
        """
        if cls_ptr in self._class_props_cache:
            return self._class_props_cache[cls_ptr]
        chain = []
        seen = set()
        cur = cls_ptr
        while cur and cur not in seen:
            seen.add(cur)
            chain.append(cur)
            ci = self.class_info(cur)
            cur = ci[1] if ci else 0
        res = {}
        order = []
        for c in reversed(chain):  # base first, derived later (derived fields overwrite)
            p = self.m.u64(c + 0x50)
            seenp = set()
            while p and p not in seenp and len(seenp) < 512:
                seenp.add(p)
                b = self.m.read(p, 0x90)
                if not b or len(b) < 0x78:
                    break
                ffc, owner, nxt = struct.unpack_from("<QQQ", b, 0x08)
                ci, no = struct.unpack_from("<II", b, 0x20)
                pname = self.fname(ci, no) if ci < 0x400000 else f"<bad:{ci:x}>"
                tname = "?"
                if self.base <= ffc < self.base + self.size:
                    tb = self.m.read(ffc + 8, 8)
                    if tb and len(tb) == 8:
                        tci, tno = struct.unpack("<II", tb)
                        tname = self.fname(tci, tno)
                elem = struct.unpack_from("<I", b, 0x34)[0]
                off = struct.unpack_from("<I", b, 0x44)[0]
                target = None
                if len(b) >= 0x78 and tname in (
                    "StructProperty", "ObjectProperty", "ClassProperty", "WeakObjectProperty",
                    "SoftObjectProperty", "SoftClassProperty", "InterfaceProperty",
                ):
                    tptr = struct.unpack_from("<Q", b, 0x70)[0]
                    if tptr:
                        ob = self.m.read(tptr, 0x28)
                        if ob and len(ob) == 0x28:
                            tci, tno = struct.unpack_from("<II", ob, 0x18)
                            target = self.fname(tci, tno)
                desc = {"name": pname, "type": tname, "offset": off, "size": elem, "target": target, "ptr": p}
                if pname not in res:
                    order.append(pname)
                res[pname] = desc
                p = nxt
        self._class_props_cache[cls_ptr] = res
        return res

    def property_by_name(self, cls_ptr: int, name: str):
        return self.class_properties(cls_ptr).get(name)

    # -- FText / FString ---------------------------------------------------
    def read_fstring(self, addr: int):
        b = self.m.read(addr, 16)
        if not b:
            return None
        ptr, num, mx = struct.unpack("<QII", b)
        if not ptr or num == 0:
            return ""
        if num > 4096:
            return None
        if num & 0x80000000:  # negative Num = ANSI
            cnt = (num ^ 0xFFFFFFFF) + 1
            raw = self.m.read(ptr, min(cnt, 4096))
            return raw.decode("latin1", "replace").rstrip("\x00") if raw else None
        raw = self.m.read(ptr, num * 2)
        if not raw:
            return None
        try:
            return raw.decode("utf-16le", "replace").rstrip("\x00")
        except Exception:
            return None

    @staticmethod
    def _printable_text(s: str) -> bool:
        if not s:
            return False
        try:
            for ch in s:
                o = ord(ch)
                if o < 32 or o == 0xFFFD or o > 0x10FFFF:
                    return False
            return True
        except Exception:
            return False

    def resolve_ftext(self, addr: int):
        """Resolve a 16-byte FText at `addr` to its display string when possible."""
        b = self.m.read(addr, 16)
        if not b:
            return None
        q0, q1 = struct.unpack("<QQ", b)
        if q0 == 0:
            return ""
        # StringTableEntry path: q0 -> FTextData; q0+0x18 -> history node A.
        # A+0x28 (display entry) holds {u64 tag, FString display} at +8; on the
        # shipping build this is the locale-resolved string actually rendered by
        # Slate (verified: "Change general settings.", "General Settings", ...).
        # A+0x38 is a second entry copy for some histories; A+0x18 points to an
        # FText history node holding a raw/source FString at +0x10 (do not
        # prefer it: it can hold a different locale than the rendered one).
        hb = self.m.read(q0, 0x40)
        if not hb or len(hb) < 0x28:
            return None
        A = struct.unpack_from("<Q", hb, 0x18)[0]
        if not _canon(A):
            return None
        ab = self.m.read(A, 0x48)
        if not ab or len(ab) < 0x40:
            return None
        cands = []
        for off, delta in ((0x28, 8), (0x38, 8), (0x18, 0x10)):
            p = struct.unpack_from("<Q", ab, off)[0]
            if _canon(p):
                s = self.read_fstring(p + delta)
                if s is not None:
                    cands.append(s)
        for s in cands:
            s = s.strip("\x00")
            if self._printable_text(s) and len(s) <= 512:
                return s
        if any(s == "" for s in cands):
            return ""
        # Fallback: empty string table key may legitimately resolve to ''
        return None

    # -- property value reading -------------------------------------------
    def read_prop_value(self, obj_ptr: int, prop: dict, _depth: int = 0):
        t = prop["type"]
        off = prop["offset"]
        size = prop["size"]
        a = obj_ptr + off
        try:
            if t == "BoolProperty":
                b = self.m.read(a, 1)
                return bool(b[0]) if b else None
            if t in ("ByteProperty", "EnumProperty"):
                if size == 1:
                    return self.m.u8(a)
                if size == 2:
                    b = self.m.read(a, 2)
                    return struct.unpack("<H", b)[0] if b else None
                if size == 4:
                    return self.m.i32(a)
                if size == 8:
                    b = self.m.read(a, 8)
                    return struct.unpack("<q", b)[0] if b else None
                return None
            if t == "IntProperty" or t == "Int32Property":
                return self.m.i32(a)
            if t == "Int64Property":
                b = self.m.read(a, 8)
                return struct.unpack("<q", b)[0] if b else None
            if t == "UInt32Property":
                return self.m.u32(a)
            if t == "FloatProperty":
                v = self.m.f32(a)
                return round(v, 6) if v is not None else None
            if t == "DoubleProperty":
                b = self.m.read(a, 8)
                return round(struct.unpack("<d", b)[0], 9) if b else None
            if t == "StrProperty":
                return self.read_fstring(a)
            if t == "NameProperty":
                b = self.m.read(a, 8)
                if not b:
                    return None
                ci, no = struct.unpack("<II", b)
                if ci > 0x400000:
                    return None
                return self.fname(ci, no)
            if t == "TextProperty":
                return self.resolve_ftext(a)
            if t in ("ObjectProperty", "ClassProperty", "InterfaceProperty"):
                p = self.m.u64(a)
                if not p:
                    return None
                info = self.object_info(p)
                if info:
                    return {"name": info["name"], "class": info["class"], "ptr": _hexptr(p)}
                return {"ptr": _hexptr(p)}
            if t in ("WeakObjectProperty",):
                b = self.m.read(a, 8)
                if not b:
                    return None
                p = struct.unpack("<Q", b)[0]
                if not p:
                    return None
                info = self.object_info(p)
                return {"name": info["name"], "class": info["class"]} if info else {"ptr": _hexptr(p)}
            if t == "StructProperty":
                return self._read_struct(a, prop)
            if t == "ArrayProperty":
                ptr, num, mx = struct.unpack("<QII", self.m.read(a, 16))
                return {"count": num, "ptr": _hexptr(ptr)}
            if t == "MapProperty" or t == "SetProperty":
                return {"raw": "map/set"}
            return None
        except Exception:
            return None

    def _read_struct(self, a: int, prop: dict):
        st = prop.get("target")
        size = prop["size"]
        if st in ("Vector", "Rotator"):
            b = self.m.read(a, 12)
            return [round(x, 5) for x in struct.unpack("<3f", b)] if b else None
        if st in ("Vector2D", "IntPoint"):
            b = self.m.read(a, 8)
            if not b:
                return None
            return [round(x, 5) for x in struct.unpack("<2f", b)] if st == "Vector2D" else list(struct.unpack("<2i", b))
        if st == "LinearColor":
            b = self.m.read(a, 16)
            return [round(x, 5) for x in struct.unpack("<4f", b)] if b else None
        if st == "Color":
            b = self.m.read(a, 4)
            return list(b) if b else None
        if st == "Margin":
            b = self.m.read(a, 16)
            return [round(x, 4) for x in struct.unpack("<4f", b)] if b else None
        if st == "SlateColor":
            b = self.m.read(a, 20)
            if not b:
                return None
            return {"color": [round(x, 5) for x in struct.unpack_from("<4f", b, 0)], "type": struct.unpack_from("<i", b, 16)[0]}
        return {"hex": self.m.read(a, min(size, 32)).hex() if self.m.read(a, min(size, 32)) else None}

    def object_props(self, obj_ptr: int, max_props: int = 80, max_str: int = 160, skip_types=("ArrayProperty", "MapProperty", "SetProperty")):
        d = self.objects.get(obj_ptr)
        if not d:
            info = self.object_info(obj_ptr)
            return {}
        props = self.class_properties(d["cls"])
        out = {}
        n = 0
        for name, prop in sorted(props.items(), key=lambda kv: kv[1]["offset"]):
            if prop["type"] in skip_types:
                continue
            v = self.read_prop_value(obj_ptr, prop)
            if v is None and prop["type"] not in ("ObjectProperty", "TextProperty", "StrProperty"):
                continue
            if isinstance(v, str) and len(v) > max_str:
                v = v[:max_str] + "..."
            if isinstance(v, dict) and "hex" in v and v["hex"] and len(v["hex"]) > 64:
                v = {"hex": v["hex"][:64] + "..."}
            out[name] = v
            n += 1
            if n >= max_props:
                break
        return out

    # -- widget state / tree ----------------------------------------------
    def _widget_state(self, ptr: int, props: dict):
        b = self.m.read(ptr, 0xE4)
        if not b:
            return None
        st = {"n": self.obj_name(ptr), "c": self.class_name(self.objects[ptr]["cls"]) if ptr in self.objects else "?", "ptr": _hexptr(ptr)}
        if len(b) > 0xDD:
            st["vis"] = VISIBILITY.get(b[0xDD], b[0xDD])
        if len(b) > 0xE0:
            st["op"] = round(struct.unpack_from("<f", b, 0xE0)[0], 4)
        if len(b) > 0xD9:
            st["en"] = b[0xD9]
        txt = None
        if props and "Text" in props and props["Text"]["type"] == "TextProperty":
            txt = self.resolve_ftext(ptr + props["Text"]["offset"])
        elif props:
            for tn, pdesc in props.items():
                if pdesc["type"] == "TextProperty" and tn in ("Text", "Label", "Title"):
                    txt = self.resolve_ftext(ptr + pdesc["offset"])
                    if txt is not None:
                        break
        if txt is not None:
            st["txt"] = txt[:200]
        # a few useful scalar fields for specific widgets
        for fname_, keys in (("Value", "val"), ("Percent", "pct"), ("IsChecked", "checked"), ("bIsChecked", "checked")):
            if props and fname_ in props:
                v = self.read_prop_value(ptr, props[fname_])
                if v is not None:
                    st[keys] = v
        return st

    def _slot_info(self, slot_ptr: int):
        d = self.objects.get(slot_ptr)
        if not d:
            return None
        scls = self.class_name(d["cls"])
        info = {"c": scls, "ptr": _hexptr(slot_ptr)}
        try:
            if self.is_a(d["cls"], "CanvasPanelSlot"):
                # FAnchorData (0x40): FMargin Offsets (4 x float32), FAnchors
                # Minimum/Maximum (4 x float64, LWC), FVector2D Alignment (2 x float64).
                b = self.m.read(slot_ptr + 0x38, 0x48)
                if b and len(b) >= 0x48:
                    offs = struct.unpack_from("<4f", b, 0)
                    anchors = struct.unpack_from("<4d", b, 0x10)
                    align = struct.unpack_from("<2d", b, 0x30)
                    info.update({
                        "offsets": [round(x, 3) for x in offs],
                        "anchors": [round(x, 4) for x in anchors],
                        "align": [round(x, 4) for x in align],
                        "autosize": bool(b[0x40]),
                        "z": struct.unpack_from("<i", b, 0x44)[0],
                    })
                return info
            sb = self.m.read(slot_ptr, 0x80)
            if not sb:
                return info
            sprops = self.class_properties(d["cls"])
            for pn, pdesc in sprops.items():
                if pdesc["type"] == "StructProperty" and pdesc["target"] == "Margin":
                    mg = struct.unpack_from("<4f", sb, pdesc["offset"]) if pdesc["offset"] + 16 <= len(sb) else None
                    if mg:
                        info["pad"] = [round(x, 3) for x in mg]
                elif pn in ("HorizontalAlignment", "VerticalAlignment") and pdesc["size"] == 1 and pdesc["offset"] < len(sb):
                    info[pn[0].lower() + "a"] = sb[pdesc["offset"]]
                elif pn in ("Row", "Column") and pdesc["type"] == "IntProperty":
                    info[pn.lower()] = self.m.i32(slot_ptr + pdesc["offset"])
        except Exception:
            pass
        return info

    def widget_tree(self, root_ptr: int, max_nodes: int = 4000, max_depth: int = 64):
        """Walk a UWidget hierarchy from root_ptr using reflection-derived Slots and nested WidgetTrees."""
        budget = [max_nodes]

        def visit(w: int, depth: int, seen: set):
            if not w or w in seen or depth > max_depth or budget[0] <= 0:
                return None
            budget[0] -= 1
            seen.add(w)
            d = self.objects.get(w)
            if not d:
                return {"n": "?", "c": "?", "ptr": _hexptr(w)}
            cls = d["cls"]
            props = self.class_properties(cls)
            st = self._widget_state(w, props)
            if st is None:
                return {"n": self.obj_name(w), "c": self.class_name(cls), "ptr": _hexptr(w)}
            children = []
            # nested UserWidget content via WidgetTree
            if self.is_a(cls, "UserWidget") and "WidgetTree" in props:
                tree = self.m.u64(w + props["WidgetTree"]["offset"])
                if tree:
                    troot = self.m.u64(tree + 0x30)
                    if troot:
                        ch = visit(troot, depth + 1, seen)
                        if ch:
                            children.append(ch)
            # panel slots
            slots_prop = props.get("Slots")
            if slots_prop and slots_prop["type"] == "ArrayProperty":
                raw = self.m.read(w + slots_prop["offset"], 16)
                if raw:
                    sptr, snum, _smax = struct.unpack("<QII", raw)
                    if sptr and 0 < snum <= 1024:
                        sraw = self.m.read(sptr, snum * 8)
                        if sraw:
                            for i in range(snum):
                                slot = struct.unpack_from("<Q", sraw, i * 8)[0]
                                if not slot:
                                    continue
                                sb = self.m.read(slot + 0x30, 8)
                                if not sb:
                                    continue
                                content = struct.unpack("<Q", sb)[0]
                                if not content or content in seen:
                                    continue
                                ch = visit(content, depth + 1, seen)
                                if ch:
                                    si = self._slot_info(slot)
                                    if si:
                                        ch["slot"] = si
                                    children.append(ch)
            if children:
                st["children"] = children
            return st

        return visit(root_ptr, 0, set())

    def is_template_object(self, ptr: int) -> bool:
        """True for CDO/archetype subobjects: an outer in the outer chain is a UClass/CDO."""
        cur = ptr
        seen = set()
        n = 0
        while cur and cur not in seen and n < 24:
            seen.add(cur)
            n += 1
            d = self.objects.get(cur)
            if not d:
                break
            if self.is_a(d["cls"], "Class"):
                return True
            cur = d["outer"]
        return False

    def user_widget_instances(self):
        out = []
        for ptr, d in self.objects.items():
            if not d["cls"]:
                continue
            if not self.is_a(d["cls"], "UserWidget"):
                continue
            nm = self.fname(*d["name"])
            if nm.startswith("Default__"):
                continue
            if self.is_template_object(ptr):
                continue
            out.append(ptr)
        return out

    def user_widget_is_nested(self, w: int) -> bool:
        d = self.objects.get(w)
        if not d:
            return False
        outer = d["outer"]
        od = self.objects.get(outer)
        if not od:
            return False
        if self.class_name(od["cls"]) != "WidgetTree":
            return False
        oo = od["outer"]
        ood = self.objects.get(oo)
        return bool(ood and ood["cls"] and self.is_a(ood["cls"], "UserWidget"))

    def collect_umg(self, include_all_roots: bool = False, max_nodes: int = 4000):
        cands = self.user_widget_instances()
        roots = []
        for w in cands:
            if self.user_widget_is_nested(w):
                continue
            d = self.objects[w]
            props = self.class_properties(d["cls"])
            wt = self.m.u64(w + 0x2c0) if "WidgetTree" in props else 0
            troot = self.m.u64(wt + 0x30) if wt else 0
            st = self._widget_state(w, props) or {}
            active = st.get("vis") != "Collapsed" and (st.get("op") is None or st.get("op", 1.0) > 0.001)
            if not include_all_roots and not active:
                continue
            entry = {
                "name": st.get("n", self.obj_name(w)),
                "class": st.get("c", self.class_name(d["cls"])),
                "ptr": _hexptr(w),
                "outer": self.class_name(self.objects[d["outer"]]["cls"]) if d["outer"] in self.objects else None,
                "active": active,
                "vis": st.get("vis"),
                "op": st.get("op"),
            }
            if troot:
                entry["tree"] = self.widget_tree(troot, max_nodes=max_nodes)
            roots.append(entry)
        roots.sort(key=lambda r: r["name"] or "")
        return roots

    # -- game state --------------------------------------------------------
    # Engine boilerplate properties on AActor/AController/AGameModeBase/AGameStateBase/
    # AHUD/UWorld that carry no game state parity value. Filtered out of state
    # snapshots; full reflection (with every property) is emitted separately.
    ENGINE_PROP_SKIP = re.compile(
        r"^(?:PrimaryActorTick|UpdateOverlapsMethodDuringLevelStreaming|"
        r"DefaultUpdateOverlapsMethodDuringLevelStreaming|bNet.*|bReplicate.*|bCallPre.*|"
        r"bForceNet.*|bExchanged.*|bRelevant.*|bReplay.*|bAllowTick.*|bAutoDestroy.*|"
        r"bCanBe.*|bBlockInput|bCollide.*|bFindCamera.*|bGenerateOverlap.*|bIgnoresOrigin.*|"
        r"bEnableAutoLOD.*|bIsEditorOnlyActor|bCanBeInCluster|bActorEnableCollision|"
        r"bActorIsBeingDestroyed|bAsyncPhysics.*|bHidden|bTearOff|bOnlyRelevantToOwner|"
        r"bAlwaysRelevant|bReplicateMovement|bStartPlayersAsSpectators|bPauseable|"
        r"bUseSeamlessTravel|bIsLocalPlayerController|bShouldPerformFullTickWhenPaused|"
        r"bStreamingSource.*|Role|RemoteRole|Owner|NetDormancy|SpawnCollisionHandlingMethod|"
        r"AutoReceiveInput|InputPriority|InputComponent|NetTag|NetCullDistanceSquared|"
        r"NetUpdateFrequency|MinNetUpdateFrequency|NetPriority|PhysicsReplicationMode|"
        r"Instigator|Children|HLODLayer|Layers|ParentComponent|Tags|OnTake.*|OnActor.*|"
        r"OnBegin.*|OnEnd.*|OnClicked|OnReleased|OnInputTouch.*|OnDestroyed|OnEndPlay|"
        r"InstanceComponents|BlueprintCreatedComponents|CustomTimeDilation|InitialLifeSpan|"
        r"AttachmentReplication|ReplicatedMovement|DefaultUpdateOverlaps|RayTracingGroupId|"
        r"PlayerArray|bReplicatedHasBegunPlay|ReplicatedWorldTimeSecondsDouble|"
        r"ServerWorldTimeSecondsDelta|ServerWorldTimeSecondsUpdateFrequency|GameSession|"
        r"GameSessionClass|GameStateClass|PlayerControllerClass|PlayerStateClass|HUDClass|"
        r"DefaultPawnClass|SpectatorClass|ReplaySpectatorPlayerControllerClass|"
        r"ServerStatReplicatorClass|ServerStatReplicator|GameNetDriverReplicationSystem|"
        r"OptionsString|DefaultPlayerName|ClientCap|CheatManager|CheatClass|PlayerInput|"
        r"ActiveForceFeedbackEffects|bPlayerIsWaiting|NetPlayerIndex|PendingSwapConnection|"
        r"NetConnection|InputYawScale|InputPitchScale|InputRollScale|bShowMouseCursor|"
        r"bEnableClickEvents|bEnableTouchEvents|bEnableMouseOverEvents|"
        r"bEnableTouchOverEvents|bForceFeedbackEnabled|bEnableMotionControls|"
        r"StreamingSourcePriority|StreamingSourceDebugColor|StreamingSourceShapes|"
        r"ForceFeedbackScale|ClickEventKeys|DefaultMouseCursor|CurrentMouseCursor|"
        r"DefaultClickTraceChannel|CurrentClickTraceChannel|HitResultTraceDistance|"
        r"SeamlessTravelCount|LastCompletedSeamlessTravelCount|InactiveStateInputComponent|"
        r"CurrentTouchInterface|OverridePlayerInputClass|SpectatorPawn|SpawnLocation|"
        r"CachedConnectionPlayerId|ClientHandshakeId|UberGraphFrame|PerModuleDataObjects|"
        r"ExtraReferencedObjects|StreamingLevelsToConsider|MakingVisibleLevels|"
        r"MakingInvisibleLevels|DemoNetDriver|MyParticleEventManager|DefaultPhysicsVolume|"
        r"bAreConstraintsDirty|LineBatcher|PersistentLineBatcher|ForegroundLineBatcher|"
        r"LineBatchers|NetDriver|NetworkManager|PhysicsCollisionHandler|PhysicsQueryHandler|"
        r"ServerStreamingLevelsVisibility|StreamingLevels|StreamingLevelsPrefix|"
        r"LevelCollections|ParameterCollectionInstances|ComponentsThatNeed.*|WorldComposition|"
        r"ContentBundleManager|PSCPool|AuthorityGameMode|GameState|PersistentLevel|"
        r"OwningGameInstance)$"
    )

    _CORE_STATE_BASES = (
        ("GameInstance", "GameInstance"),
        ("GameUserSettings", "GameUserSettings"),
        ("LocalPlayer", "LocalPlayer"),
        ("GameViewportClient", "ViewportClient"),
        ("PlayerController", "PlayerController"),
        ("GameModeBase", "GameMode"),
        ("GameStateBase", "GameState"),
        ("HUD", "HUD"),
    )
    _STATE_SKIP_TYPES = ("ArrayProperty", "MapProperty", "SetProperty", "DelegateProperty",
                         "MulticastDelegateProperty", "MulticastInlineDelegateProperty",
                         "MulticastSparseDelegateProperty")

    def _state_object_entry(self, ptr, cat, max_props):
        d = self.objects[ptr]
        props = self.class_properties(d["cls"])
        only = None
        if cat == "World":
            only = ("PersistentLevel", "AuthorityGameMode", "GameState", "OwningGameInstance")
        out_props = {}
        for pname, prop in sorted(props.items(), key=lambda kv: kv[1]["offset"]):
            if only is not None and pname not in only:
                continue
            if prop["type"] in self._STATE_SKIP_TYPES:
                continue
            if cat not in ("GameUserSettings", "GameInstance", "World") and self.ENGINE_PROP_SKIP.match(pname):
                continue
            v = self.read_prop_value(ptr, prop)
            if v is None:
                continue
            if isinstance(v, str) and len(v) > 160:
                v = v[:160] + "..."
            if isinstance(v, dict) and "hex" in v and v["hex"] and len(v["hex"]) > 48:
                v = {"hex": v["hex"][:48] + "..."}
            out_props[pname] = v
            if max_props and len(out_props) >= max_props:
                break
        return {
            "cat": cat,
            "class": self.class_name(d["cls"]),
            "name": self.fname(*d["name"]),
            "ptr": _hexptr(ptr),
            "outer": self.obj_name(d["outer"]) if d["outer"] in self.objects else None,
            "path": self.full_path(ptr),
            "props": out_props,
        }

    def collect_state(self, max_props: int = 40, include_worlds: bool = True, max_custom: int = 48):
        core, custom = [], []
        seen = set()
        for ptr, d in self.objects.items():
            if not d["cls"] or ptr in seen:
                continue
            nm = self.fname(*d["name"])
            if nm.startswith("Default__") or self.is_template_object(ptr):
                continue
            cls_name = self.class_name(d["cls"])
            outer_obj = self.objects.get(d["outer"])
            outer_cls = self.class_name(outer_obj["cls"]) if outer_obj and outer_obj["cls"] else None
            cat = None
            if cls_name == "World" and self.is_a(d["cls"], "World"):
                if outer_cls == "Package" and include_worlds:
                    cat = "World"
            else:
                for base, label in self._CORE_STATE_BASES:
                    if self.is_a(d["cls"], base):
                        cat = label
                        break
                if cat is None and outer_cls in ("GameInstance", "World", "PersistentLevel"):
                    if (cls_name.startswith(("BCS_", "CBS_", "BP_"))
                            and not self.is_a(d["cls"], "UserWidget")
                            and "ChobiCommand" not in cls_name):
                        cat = "custom"
            if cat is None:
                continue
            entry = self._state_object_entry(ptr, cat, max(max_props, 80) if cat == "GameUserSettings" else max_props)
            if cat == "custom" and not entry["props"]:
                continue
            seen.add(ptr)
            (custom if cat == "custom" else core).append(entry)
        custom.sort(key=lambda e: (e["class"], e["name"]))
        if len(custom) > max_custom:
            custom = custom[:max_custom]
        order = {"World": 0, "GameInstance": 1, "GameUserSettings": 2, "LocalPlayer": 3,
                 "ViewportClient": 4, "GameMode": 5, "GameState": 6, "PlayerController": 7, "HUD": 8}
        core.sort(key=lambda e: (order.get(e["cat"], 99), e["name"]))
        return core + custom

    def class_instance_counts(self):
        counts = {}
        for ptr, d in self.objects.items():
            if not d["cls"]:
                continue
            nm = self.fname(*d["name"])
            if nm.startswith("Default__"):
                continue
            cn = self.class_name(d["cls"])
            counts[cn] = counts.get(cn, 0) + 1
        return counts

    def collect_classes_record(self, top_n: int = 40):
        counts = self.class_instance_counts()
        top = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:top_n]
        custom = {k: v for k, v in sorted(counts.items()) if re.match(r"^(BCS_|BP_|WB_|LV_|DA_|CS_|UI_)", k)}
        if len(custom) > 120:
            custom = dict(sorted(custom.items(), key=lambda kv: (-kv[1], kv[0]))[:120])
        class_objs = len([1 for p, d in self.objects.items() if d["cls"] and self.is_a(d["cls"], "Class")])
        return {
            "kind": "classes",
            "objects_total": self.num_elements,
            "objects_parsed": self.parsed_objects,
            "classes_total": class_objs,
            "top_instance_classes": [{"class": k, "instances": v} for k, v in top],
            "game_classes": custom,
        }

    def collect_reflection_record(self, class_names=None):
        if class_names is None:
            class_names = [
                "Object", "UObject", "Widget", "UserWidget", "WidgetTree", "PanelWidget", "ContentWidget",
                "PanelSlot", "CanvasPanelSlot", "TextBlock", "RichTextBlock", "Button", "Image", "CheckBox",
                "ComboBoxString", "Slider", "ProgressBar", "EditableText", "ScrollBox", "VerticalBox", "HorizontalBox",
                "Overlay", "SizeBox", "Border", "CanvasPanel", "UniformGridPanel", "NamedSlot",
                "BCS_GameUserSettings", "BCS_SaveGame",
            ]
        classes = []
        for cn in class_names:
            cp = self.class_object(cn)
            if not cp:
                continue
            props = self.class_properties(cp)
            ci = self.class_info(cp)
            classes.append({
                "name": cn,
                "ptr": _hexptr(cp),
                "super": self.class_name(ci[1]) if ci and ci[1] else None,
                "property_count": len(props),
                "properties": [
                    {"n": p["name"], "t": p["type"], "o": f"0x{p['offset']:x}", "s": p["size"], **({"u": p["target"]} if p["target"] else {})}
                    for p in sorted(props.values(), key=lambda x: x["offset"])
                ],
            })
        return {"kind": "reflection", "classes": classes}


def get_ue(pid=None, exe=DEFAULT_EXE):
    if pid is None:
        pid = find_pid(exe)
        if pid is None:
            raise RuntimeError(f"process not found: {exe}")
    mem = ProcessMemory(pid)
    ue = UE(mem)
    return ue, mem


# ---------------------------------------------------------------------------
# Snapshot assembly
# ---------------------------------------------------------------------------
def infer_screen(active_roots):
    """Heuristic screen label from live root widgets (evidence only, cross-checks --screen).

    Priority is topmost overlay first: boot/language-select > modal settings >
    search > result > coin-flip/bar > title (title stays active under modals).
    """
    names = [r["class"] for r in active_roots if r.get("class")]
    hints = (
        ("WB_LanguageSelect", "boot"),
        ("WB_Boot", "boot"),
        ("WB_DifficultySelect", "difficulty"),
        ("WB_Setting", "settings"),
        ("WB_SearchLevelRoundBanner", "search"),
        ("WB_SearchMode", "search"),
        ("WB_CoinFlipResult", "result"),
        ("WB_Reward", "result"),
        ("WB_GameOver", "result"),
        ("WB_CoinFlip", "bar"),
        ("WB_MainGame", "bar"),
        ("WB_Title", "title"),
    )
    for cls, label in hints:
        for n in names:
            if n.startswith(cls):
                return label
    return None


def build_snapshot(ue: UE, screen: str, include_all_roots=False, max_nodes=4000, prev=None, note=None):
    """Collect one snapshot payload (list of JSONL record dicts)."""
    ts = _fmt_time()
    recs = []
    exe_info = {"path": ue.m.exe_path, "pid": ue.m.pid, "base": _hexptr(ue.base), "size": ue.size}
    # active root widgets (root = live UserWidget whose outer is not a live UserWidget's WidgetTree)
    umg_roots = ue.collect_umg(include_all_roots=include_all_roots, max_nodes=max_nodes)
    active_roots = [{"name": r["name"], "class": r["class"]} for r in umg_roots if r.get("active")]
    inferred = infer_screen(active_roots)
    if screen == "auto":
        screen = inferred or "unknown"
    meta = {
        "kind": "meta",
        "schema": SCHEMA_VERSION,
        "screen": screen,
        "inferred_screen": inferred,
        "timestamp_utc": ts,
        "exe": exe_info,
        "objects_total": ue.num_elements,
        "objects_parsed": ue.parsed_objects,
        "fname_blocks": len(ue.fname_blocks),
        "fnames_resolved": len(ue._fname_cache),
        "active_root_widgets": active_roots[:24],
        "protection_audit": audit_modules(ue.m.modules()),
        "log_file": None,
        "note": note or "Shipping build has no Saved/Logs output; state changes are observed by reflection polling (watch) and snapshot deltas.",
    }
    recs.append(meta)
    recs.append(ue.collect_reflection_record())
    recs.append(ue.collect_classes_record())
    recs.append({"kind": "umg", "screen": screen, "root_count": len(umg_roots), "roots": umg_roots})
    recs.append({"kind": "state", "screen": screen, "objects": ue.collect_state()})
    if prev is not None:
        prev_active = {r["name"] for r in prev.get("umg", {}).get("roots", []) if r.get("active")}
        cur_active = {r["name"] for r in umg_roots if r.get("active")}
        recs.append({
            "kind": "delta",
            "screen": screen,
            "from_screen": prev.get("screen"),
            "active_roots_added": sorted(cur_active - prev_active),
            "active_roots_removed": sorted(prev_active - cur_active),
            "active_roots_now": sorted(cur_active),
        })
    return recs


def write_jsonl(path: str, records, append: bool = False, pretty: bool = False):
    mode = "a" if append else "w"
    parent = os.path.dirname(os.path.abspath(path))
    if parent and not os.path.isdir(parent):
        os.makedirs(parent, exist_ok=True)
    with open(path, mode, encoding="utf-8", newline="\n") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False, separators=(",", ":") if not pretty else None, sort_keys=False) + "\n")
    return hashlib.sha256(open(path, "rb").read()).hexdigest() if not append else hashlib.sha256(open(path, "rb").read()).hexdigest()


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def _print_json(obj, compact=False):
    if compact:
        print(json.dumps(obj, ensure_ascii=False, separators=(",", ":")))
    else:
        print(json.dumps(obj, ensure_ascii=False, indent=2))


def main(argv=None):
    ap = argparse.ArgumentParser(description="Live UE 5.8 UObject/UMG introspection (ReadProcessMemory, no injection).")
    ap.add_argument("--pid", type=int, default=None, help="target PID (default: find shipping exe)")
    ap.add_argument("--exe", default=DEFAULT_EXE)
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("info")
    sub.add_parser("modules")

    p = sub.add_parser("classes")
    p.add_argument("--filter", default=None)
    p.add_argument("--prefix", default=None)
    p.add_argument("--props", action="store_true")
    p.add_argument("--limit", type=int, default=60)
    p.add_argument("--json", action="store_true")

    p = sub.add_parser("reflection")
    p.add_argument("class_name")
    p.add_argument("--json", action="store_true")

    p = sub.add_parser("objects")
    p.add_argument("--class", dest="cls", default=None)
    p.add_argument("--name", default=None)
    p.add_argument("--limit", type=int, default=40)
    p.add_argument("--json", action="store_true")

    p = sub.add_parser("widgets")
    p.add_argument("--all", action="store_true")
    p.add_argument("--max-nodes", type=int, default=4000)
    p.add_argument("--json", action="store_true")

    p = sub.add_parser("state")
    p.add_argument("--max-props", type=int, default=40)
    p.add_argument("--json", action="store_true")

    p = sub.add_parser("snapshot")
    p.add_argument("--screen", required=True, help="screen label (boot/title/bar/search/result/settings/...) or 'auto'")
    p.add_argument("--out", required=True)
    p.add_argument("--all-roots", action="store_true")
    p.add_argument("--max-nodes", type=int, default=4000)
    p.add_argument("--note", default=None)
    p.add_argument("--pretty", action="store_true")

    p = sub.add_parser("watch")
    p.add_argument("--screen", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--interval", type=float, default=2.0)
    p.add_argument("--duration", type=float, default=30.0)
    p.add_argument("--all-roots", action="store_true")
    p.add_argument("--emit-every", action="store_true", help="emit on every poll, not only on state change")

    args = ap.parse_args(argv)
    try:
        ue, mem = get_ue(pid=args.pid, exe=args.exe)
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2

    try:
        if args.cmd == "info":
            counts = ue.class_instance_counts()
            mods = mem.modules()
            _print_json({
                "pid": mem.pid,
                "exe_path": mem.exe_path,
                "module_base": _hexptr(ue.base),
                "module_size": ue.size,
                "objects_total": ue.num_elements,
                "objects_parsed": ue.parsed_objects,
                "fname_blocks": len(ue.fname_blocks),
                "fname_block0": _hexptr(ue.fname_blocks[0]) if ue.fname_blocks else None,
                "fname_blocks_preview": [_hexptr(x) for x in ue.fname_blocks[:6]],
                "unique_classes_with_instances": len(counts),
                "user_widget_instances": len(ue.user_widget_instances()),
                "protection_audit": audit_modules(mods),
                "offsets_file": OFFSETS_PATH,
                "offsets_schema": ue.offsets.get("schema"),
                "bytes_read": mem.bytes_read,
                "read_calls": mem.reads,
            })
        elif args.cmd == "modules":
            mods = mem.modules()
            _print_json({"pid": mem.pid, "audit": audit_modules(mods), "modules": mods})
        elif args.cmd == "classes":
            xs = []
            for ptr, d in ue.objects.items():
                if not ue.is_a(d["cls"], "Class"):
                    continue
                nm = ue.fname(*d["name"])
                if args.filter and args.filter.lower() not in nm.lower():
                    continue
                if args.prefix and not nm.startswith(args.prefix):
                    continue
                ci = ue.class_info(ptr)
                sup = ue.class_name(ci[1]) if ci and ci[1] else None
                xs.append({"name": nm, "ptr": _hexptr(ptr), "super": sup})
            xs.sort(key=lambda x: x["name"])
            if args.props:
                for x in xs:
                    cp = int(x["ptr"], 16)
                    ps = ue.class_properties(cp)
                    x["property_count"] = len(ps)
                    x["properties"] = [f"{p['type']} {p['name']} @0x{p['offset']:x} (size {p['size']})" for p in sorted(ps.values(), key=lambda y: y["offset"])]
            xs = xs[: args.limit]
            if args.json:
                _print_json(xs)
            else:
                for x in xs:
                    print(f"{x['name']}  {x['ptr']}  super={x['super']}" + (f"  props={x.get('property_count')}" if args.props else ""))
                    if args.props:
                        for line in x.get("properties", []):
                            print("    " + line)
                print(f"-- {len(xs)} classes shown")
        elif args.cmd == "reflection":
            cp = ue.class_object(args.class_name)
            if not cp:
                print(f"class not found: {args.class_name}", file=sys.stderr)
                return 3
            ci = ue.class_info(cp)
            props = ue.class_properties(cp)
            out = {
                "class": args.class_name,
                "ptr": _hexptr(cp),
                "super": ue.class_name(ci[1]) if ci and ci[1] else None,
                "property_count": len(props),
                "properties": [
                    {"name": p["name"], "type": p["type"], "offset": f"0x{p['offset']:x}", "size": p["size"], "target": p["target"]}
                    for p in sorted(props.values(), key=lambda y: y["offset"])
                ],
            }
            if args.json:
                _print_json(out)
            else:
                print(f"class {args.class_name} ptr={out['ptr']} super={out['super']} properties={out['property_count']}")
                for p in out["properties"]:
                    tgt = f" [{p['target']}]" if p["target"] else ""
                    print(f"  +{p['offset']:>6s}  {p['type']:<30s} {p['name']}{tgt}  ({p['size']} bytes)")
        elif args.cmd == "objects":
            rows = []
            for ptr, d in ue.objects.items():
                nm = ue.fname(*d["name"])
                cn = ue.class_name(d["cls"])
                if args.cls and args.cls.lower() not in cn.lower():
                    continue
                if args.name and args.name.lower() not in nm.lower():
                    continue
                rows.append({"ptr": _hexptr(ptr), "name": nm, "class": cn, "outer": _hexptr(d["outer"]), "outer_name": ue.obj_name(d["outer"]) if d["outer"] in ue.objects else None, "flags": f"0x{d['flags']:x}", "index": d["idx"]})
            rows.sort(key=lambda r: (r["class"], r["name"]))
            rows = rows[: args.limit]
            if args.json:
                _print_json(rows)
            else:
                for r in rows:
                    print(f"{r['ptr']}  idx={r['index']:<6d}  {r['class']:<34s} {r['name']}  outer={r['outer_name']}")
                print(f"-- {len(rows)} objects shown")
        elif args.cmd == "widgets":
            roots = ue.collect_umg(include_all_roots=args.all, max_nodes=args.max_nodes)
            if args.json:
                _print_json({"roots": roots})
            else:
                def show(node, indent=0):
                    mark = " *" if node.get("vis") not in ("Collapsed",) else ""
                    txt = f" text={node['txt']!r}" if node.get("txt") not in (None, "") else ""
                    sl = node.get("slot")
                    sinfo = ""
                    if sl:
                        if "offsets" in sl:
                            sinfo = f" slot=Canvas(offsets={sl['offsets']}, anchors={sl['anchors']}, z={sl.get('z')})"
                        else:
                            sinfo = f" slot={sl.get('c')}" + (f" pad={sl.get('pad')}" if "pad" in sl else "")
                    print("  " * indent + f"- [{node.get('c')}] {node.get('n')} vis={node.get('vis')} op={node.get('op')} ptr={node.get('ptr')}{txt}{sinfo}")
                    for ch in node.get("children", []):
                        show(ch, indent + 1)
                for r in roots:
                    print(f"ROOT {r['name']} ({r['class']}) outer={r.get('outer')} active={r['active']} vis={r.get('vis')} op={r.get('op')} ptr={r['ptr']}")
                    if r.get("tree"):
                        show(r["tree"], 1)
                print(f"-- {len(roots)} root UserWidgets")
        elif args.cmd == "state":
            objs = ue.collect_state(max_props=args.max_props)
            if args.json:
                _print_json({"objects": objs})
            else:
                for o in objs:
                    print(f"{o['class']} {o['name']} ({o['ptr']}) path={o['path']}")
                    for k, v in o["props"].items():
                        print(f"    {k} = {v!r}")
        elif args.cmd == "snapshot":
            recs = build_snapshot(ue, args.screen, include_all_roots=args.all_roots, max_nodes=args.max_nodes, note=args.note)
            sha = write_jsonl(args.out, recs, append=False, pretty=args.pretty)
            summary = {
                "out": os.path.abspath(args.out),
                "screen": recs[0]["screen"],
                "inferred_screen": recs[0].get("inferred_screen"),
                "records": len(recs),
                "bytes": os.path.getsize(args.out),
                "sha256": sha,
                "timestamp_utc": recs[0]["timestamp_utc"],
                "active_root_widgets": recs[0]["active_root_widgets"],
            }
            _print_json(summary)
        elif args.cmd == "watch":
            # Non-invasive polling event stream: compares active root widgets and
            # state object properties between polls and appends one compact JSONL
            # record per change (screen transitions / state deltas).
            def _snap_state():
                st = {}
                for o in ue.collect_state(max_props=12):
                    key = f"{o['class']}:{o['name']}"
                    st[key] = o["props"]
                return st

            t0 = time.time()
            last_sig = None
            prev_active = []
            prev_state = {}
            emitted = 0
            root_prev = {}
            while time.time() - t0 < args.duration:
                try:
                    ue.refresh_objects()
                    umg_roots = ue.collect_umg(include_all_roots=False, max_nodes=600)
                    active = [r for r in umg_roots if r.get("active")]
                    active_names = sorted(r["name"] for r in active)
                    state = _snap_state()
                    sig = hashlib.sha256(json.dumps([active_names, state], sort_keys=True, default=str).encode()).hexdigest()
                    if args.emit_every or sig != last_sig:
                        added = sorted(set(active_names) - set(prev_active))
                        removed = sorted(set(prev_active) - set(active_names))
                        changes = []
                        for obj, kv in state.items():
                            old = prev_state.get(obj)
                            if old is None:
                                continue
                            for k, v in kv.items():
                                if old.get(k) != v:
                                    changes.append({"obj": obj, "p": k, "from": old.get(k), "to": v})
                        if last_sig is None:
                            event_kind = "watch_start"
                        elif added or removed:
                            event_kind = "screen_change"
                        else:
                            event_kind = "state_change"
                        inferred = infer_screen([{"name": r["name"], "class": r["class"]} for r in active])
                        rec = {
                            "kind": "event",
                            "event": event_kind,
                            "seq": emitted,
                            "timestamp_utc": _fmt_time(),
                            "screen_arg": args.screen,
                            "inferred_screen": inferred,
                            "active_roots": active_names,
                            "roots_added": added,
                            "roots_removed": removed,
                            "state_changes": changes[:40],
                            "state_change_count": len(changes),
                            "signature": sig[:16],
                        }
                        write_jsonl(args.out, [rec], append=True)
                        prev_active = active_names
                        prev_state = state
                        last_sig = sig
                        emitted += 1
                        print(f"[{_fmt_time()}] {event_kind} seq={emitted} active={len(active_names)} changes={len(changes)} sig={sig[:12]}", flush=True)
                except Exception as e:
                    print(f"[{_fmt_time()}] watch error: {e}", flush=True)
                time.sleep(max(0.2, args.interval))
            print(f"watch done: emitted {emitted} events")
        return 0
    finally:
        mem.close()


if __name__ == "__main__":
    sys.exit(main())
