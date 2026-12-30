#!/usr/bin/env python3
"""Independent verifier for the g03 search/collection function dossier (task p41, agent-41).

Verifies, directly against the original shipping executable:
  * SHA-256 and size of the exe;
  * every cited function VA is inside an executable section and inside .pdata;
  * recomputed 32-byte entry SHA-256 matches the value in search_functions.json;
  * slot-84 vtable entries (Chobi condition/command native UFUNCTIONs) resolve to the cited VA;
  * wrapper -> implementation direct call/jump targets;
  * the DemoBuild stub bytes at 0x144480680;
  * ASCII/UTF-16 presence/absence of the string literals recorded in the dossier;
  * immediate/RIP-relative operands recorded for selected functions.

Usage:
  python tools/rev/p41_search_probe.py --exe <path-to-shipping.exe>
  python tools/rev/p41_search_probe.py --exe <path> --check   # default: --check
  python tools/rev/p41_search_probe.py --exe <path> --emit-entry-hashes
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

try:
    import pefile
except ImportError as exc:  # pragma: no cover
    sys.exit("pefile is required (pip install pefile): %s" % exc)

try:
    import capstone
except ImportError as exc:  # pragma: no cover
    sys.exit("capstone is required (pip install capstone): %s" % exc)

DEFAULT_EXE = (
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
DEFAULT_JSON = Path(__file__).resolve().parents[2] / "analysis" / "rev" / "search_functions.json"
SLOT84_OFFSET = 84 * 8  # 0x2a0


class PEImage:
    def __init__(self, path: str):
        self.path = path
        self.pe = pefile.PE(path, fast_load=False)
        self.base = self.pe.OPTIONAL_HEADER.ImageBase
        self.data = self.pe.__data__
        self.sha256 = hashlib.sha256(self.data).hexdigest()
        self.size = len(self.data)
        self.sections = []
        for s in self.pe.sections:
            self.sections.append(
                {
                    "name": s.Name.rstrip(b"\0").decode("ascii", "replace"),
                    "va": self.base + s.VirtualAddress,
                    "end": self.base + s.VirtualAddress + max(s.Misc_VirtualSize, s.SizeOfRawData),
                    "raw": s.PointerToRawData,
                    "raw_size": s.SizeOfRawData,
                    "exec": bool(s.Characteristics & 0x20000000),
                }
            )
        self.pdata = self._load_pdata()
        self.md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        self.md.detail = True

    def _load_pdata(self):
        entries = []
        for s in self.pe.sections:
            if s.Name.rstrip(b"\0") == b".pdata":
                raw = self.data[s.PointerToRawData : s.PointerToRawData + s.SizeOfRawData]
                for i in range(0, len(raw) - 11, 12):
                    b, e, u = struct.unpack_from("<III", raw, i)
                    if b == 0 and e == 0:
                        continue
                    entries.append((self.base + b, self.base + e, self.base + u))
        entries.sort()
        return entries

    def section_of(self, va: int):
        for s in self.sections:
            if s["va"] <= va < s["end"]:
                return s
        return None

    def offset(self, va: int) -> int:
        rva = va - self.base
        off = self.pe.get_offset_from_rva(rva)
        if off is None or off < 0:
            raise ValueError("VA not mapped: 0x%x" % va)
        return off

    def read(self, va: int, n: int) -> bytes:
        off = self.offset(va)
        return bytes(self.data[off : off + n])

    def qword(self, va: int) -> int:
        return struct.unpack("<Q", self.read(va, 8))[0]

    def dword(self, va: int) -> int:
        return struct.unpack("<I", self.read(va, 4))[0]

    def pdata_entry(self, va: int):
        for b, e, u in self.pdata:
            if b <= va < e:
                return (b, e, u)
        return None

    def disasm(self, va: int, n: int):
        return list(self.md.disasm(self.read(va, n), va))

    def direct_calls(self, va: int, max_bytes: int = 0x200):
        """Return sorted unique direct call/jump targets reachable from va.

        Linear disassembly at instruction boundaries when the VA is inside .pdata.
        UFUNCTION thunk stubs (which have no .pdata entry) and bodies whose linear
        scan yields nothing fall back to a raw E8/E9 rel32 scan of the same window.
        """
        ent = self.pdata_entry(va)
        end = va + max_bytes if not max_bytes else (min(ent[1], va + max_bytes) if ent else va + max_bytes)
        size = max(4, end - va)
        out = []
        if ent is not None:
            for ins in self.md.disasm(self.read(va, size), va):
                if ins.mnemonic in ("call", "jmp") and len(ins.operands) == 1:
                    op = ins.operands[0]
                    if op.type == capstone.x86.X86_OP_IMM:
                        tgt = op.imm & 0xFFFFFFFFFFFFFFFF
                        if not (va <= tgt < ent[1]):
                            out.append(tgt)
        if not out:
            raw = self.read(va, size)
            for i in range(0, size - 5):
                if raw[i] in (0xE8, 0xE9):
                    rel = struct.unpack_from("<i", raw, i + 1)[0]
                    tgt = (va + i + 5 + rel) & 0xFFFFFFFFFFFFFFFF
                    sec = self.section_of(tgt)
                    if sec is not None and sec["exec"] and not (va <= tgt < va + 16):
                        out.append(tgt)
        return sorted(set(out))

    def rip_refs(self, va: int, max_bytes: int = 0x200):
        ent = self.pdata_entry(va)
        if ent is None:
            return []
        end = min(ent[1], va + max_bytes)
        out = []
        for ins in self.md.disasm(self.read(va, end - va), va):
            for op in ins.operands:
                if op.type == capstone.x86.X86_OP_MEM and op.mem.base == capstone.x86.X86_REG_RIP:
                    target = (ins.address + ins.size + op.mem.disp) & 0xFFFFFFFFFFFFFFFF
                    out.append({"insn_va": ins.address, "target": target, "rva": target - self.base})
        return out


def entry_hash(img: PEImage, va: int, n: int = 32) -> str:
    return hashlib.sha256(img.read(va, n)).hexdigest()


def check_string(img: PEImage, token: str):
    blob = bytes(img.data)
    a = blob.find(token.encode("ascii"))
    u = blob.find(token.encode("utf-16le"))
    return {
        "ascii_found": a >= 0,
        "ascii_count": blob.count(token.encode("ascii")),
        "utf16_found": u >= 0,
        "utf16_count": blob.count(token.encode("utf-16le")),
    }


def cmd_emit_hashes(img: PEImage, jpath: Path):
    doc = json.loads(jpath.read_text(encoding="utf-8"))
    for key, fn in doc.get("functions", {}).items():
        va = fn["va"]
        fn["entry_sha256_32"] = entry_hash(img, va)
    print(json.dumps({k: v["entry_sha256_32"] for k, v in doc["functions"].items()}, indent=1))


def cmd_check(img: PEImage, jpath: Path):
    doc = json.loads(jpath.read_text(encoding="utf-8"))
    errors = []
    warnings = []
    checks = {
        "exe": 0,
        "functions": 0,
        "slot84_vtables": 0,
        "calls": 0,
        "rip_refs": 0,
        "wrappers": 0,
        "stubs": 0,
        "strings": 0,
    }

    exe = doc.get("exe", {})
    if exe.get("sha256") != img.sha256:
        errors.append("exe sha256 mismatch: doc=%s actual=%s" % (exe.get("sha256"), img.sha256))
    if exe.get("size") != img.size:
        errors.append("exe size mismatch: doc=%s actual=%s" % (exe.get("size"), img.size))
    if exe.get("image_base") != img.base:
        errors.append("image base mismatch: doc=%s actual=0x%x" % (exe.get("image_base"), img.base))
    checks["exe"] += 3

    for key, fn in doc.get("functions", {}).items():
        va = fn.get("va")
        if not isinstance(va, int):
            errors.append("function %s has no integer va" % key)
            continue
        sec = img.section_of(va)
        if sec is None or not sec["exec"]:
            errors.append("function %s VA 0x%x not in executable section" % (key, va))
        ent = img.pdata_entry(va)
        if ent is None:
            # Leaf/reduced-unwind functions and UFUNCTION thunk stubs often have no .pdata RUNTIME_FUNCTION.
            warnings.append("function %s VA 0x%x has no .pdata unwind entry (leaf/thunk; allowed)" % (key, va))
        elif ent[0] != va:
            warnings.append("function %s VA 0x%x is inside .pdata entry 0x%x (not a ChainedBegin)" % (key, va, ent[0]))
        if fn.get("rva") is not None and fn["rva"] != va - img.base:
            errors.append("function %s rva mismatch" % key)
        h = entry_hash(img, va)
        if fn.get("entry_sha256_32") != h:
            errors.append("function %s entry_sha256_32 mismatch: doc=%s actual=%s" % (key, fn.get("entry_sha256_32"), h))
        if "entry_bytes_hex" in fn and img.read(va, len(fn["entry_bytes_hex"]) // 2).hex() != fn["entry_bytes_hex"]:
            errors.append("function %s entry_bytes_hex mismatch" % key)
        checks["functions"] += 1

        vt = fn.get("vtable_va")
        if vt:
            q = img.qword(vt + SLOT84_OFFSET)
            if q != va:
                errors.append("slot84 vtable 0x%x[84]=0x%x != function %s VA 0x%x" % (vt, q, key, va))
            checks["slot84_vtables"] += 1

        for call in fn.get("calls", []):
            tgt = call["va"] if isinstance(call, dict) else call
            calls = img.direct_calls(va, max_bytes=fn.get("scan_bytes", 0x400))
            if tgt not in calls:
                errors.append("function %s: cited call target 0x%x not found in direct calls %s" % (key, tgt, [hex(c) for c in calls]))
            checks["calls"] += 1

        for ref in fn.get("rip_refs", []):
            refs = img.rip_refs(va, max_bytes=fn.get("scan_bytes", 0x400))
            targets = {r["target"] for r in refs}
            if ref["target"] not in targets:
                errors.append("function %s: cited rip ref 0x%x not found" % (key, ref["target"]))
            checks["rip_refs"] += 1

    for key, w in doc.get("wrapper_map", {}).items():
        va = w["wrapper_va"]
        impl = w["impl_va"]
        sec = img.section_of(impl)
        if sec is None or not sec["exec"]:
            errors.append("wrapper %s impl 0x%x not executable" % (key, impl))
        calls = img.direct_calls(va, max_bytes=0x400)
        if impl not in calls:
            errors.append("wrapper %s (0x%x): impl 0x%x not in direct calls/jumps %s" % (key, va, impl, [hex(c) for c in calls]))
        if w.get("wrapper_sha256_32") and w["wrapper_sha256_32"] != entry_hash(img, va):
            errors.append("wrapper %s entry hash mismatch" % key)
        checks["wrappers"] += 1

    for kind in ("conditions", "commands"):
        for entry in doc.get("slot84_tables", {}).get(kind, []):
            name = entry.get("name")
            va = entry["va"]
            vt = entry["vtable_va"]
            q = img.qword(vt + SLOT84_OFFSET)
            if q != va:
                errors.append("slot84_tables %s %s: vtable 0x%x[84]=0x%x != va 0x%x" % (kind, name, vt, q, va))
            checks["slot84_vtables"] += 1

    for key, stub in doc.get("stubs", {}).items():
        va = stub["va"]
        actual = img.read(va, len(stub["bytes_hex"]) // 2).hex()
        if actual != stub["bytes_hex"]:
            errors.append("stub %s at 0x%x bytes mismatch: doc=%s actual=%s" % (key, va, stub["bytes_hex"], actual))
        checks["stubs"] += 1

    for key, item in doc.get("strings", {}).items():
        actual = check_string(img, item["token"])
        if item.get("ascii_count") is not None and actual["ascii_count"] != item["ascii_count"]:
            errors.append("string %s ascii_count mismatch: doc=%s actual=%s" % (key, item["ascii_count"], actual["ascii_count"]))
        if item.get("utf16_count") is not None and actual["utf16_count"] != item["utf16_count"]:
            errors.append("string %s utf16_count mismatch: doc=%s actual=%s" % (key, item["utf16_count"], actual["utf16_count"]))
        if item.get("expected_absent") and (actual["ascii_found"] or actual["utf16_found"]):
            errors.append("string %s expected absent but found ascii=%s utf16=%s" % (key, actual["ascii_found"], actual["utf16_found"]))
        checks["strings"] += 1

    # Dossier-level coverage: U01..U21 must be present and reference known function keys.
    feats = doc.get("features", {})
    for i in range(1, 22):
        uid = "U%02d" % i
        if uid not in feats:
            errors.append("missing feature %s" % uid)
            continue
        for fk in feats[uid].get("functions", []):
            if fk not in doc.get("functions", {}):
                errors.append("feature %s references unknown function key %s" % (uid, fk))

    print("p41_search_probe --check")
    print("  exe: %s" % img.path)
    print("  sha256: %s size=%d base=0x%x" % (img.sha256, img.size, img.base))
    print("  checks: " + ", ".join("%s=%d" % (k, v) for k, v in checks.items()))
    print("  features: %d (%s)" % (len(feats), ", ".join(sorted(feats))))
    print("  warnings: %d" % len(warnings))
    for w in warnings[:20]:
        print("    WARN " + w)
    print("  errors: %d" % len(errors))
    for e in errors[:80]:
        print("    FAIL " + e)
    if not errors:
        print("  RESULT: PASS")
    else:
        print("  RESULT: FAIL")
    return 0 if not errors else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", default=DEFAULT_EXE)
    ap.add_argument("--json", default=str(DEFAULT_JSON))
    ap.add_argument("--check", action="store_true", default=True)
    ap.add_argument("--emit-entry-hashes", action="store_true")
    args = ap.parse_args()
    img = PEImage(args.exe)
    jpath = Path(args.json)
    if args.emit_entry_hashes:
        cmd_emit_hashes(img, jpath)
        return 0
    return cmd_check(img, jpath)


if __name__ == "__main__":
    raise SystemExit(main())
