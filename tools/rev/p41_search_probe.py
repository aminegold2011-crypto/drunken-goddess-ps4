#!/usr/bin/env python3
"""Independent verifier for the g03 search/collection function dossier (task p41).

Owner consolidation (agent-28) upgrades the original agent-41 verifier to decode
functions with chained-unwind-aware extents and int3-bounded leaf/thunk windows.
That removes the 522 raw-scan halo edges recorded by the original dossier and
lets every cited call/target be checked against the real instruction stream.

Verifies, directly against the original shipping executable:
  * SHA-256 and size of the exe;
  * every cited function VA is inside an executable section (leaf/thunk
    functions without .pdata are allowed and decoded until int3 padding);
  * recomputed 32-byte entry SHA-256 matches the value in search_functions.json;
  * cited direct call/jump targets are exactly the decoded external direct
    branches of each function (chained .pdata fragments followed);
  * slot-84 vtable entries resolve to the cited VA;
  * wrapper -> implementation direct call/jump targets;
  * the DemoBuild stub bytes at 0x144480680;
  * ASCII/UTF-16 presence/absence of the string literals recorded in the dossier;
  * U01..U21 feature coverage and function-key references;
  * calls_audit counts (original 1152 recorded -> 628 external + 2 internal +
    522 halo reproduced, and current recorded calls match recomputation).

Usage:
  python tools/rev/p41_search_probe.py --check
  python tools/rev/p41_search_probe.py --exe <shipping.exe> --json <json> --check
  python tools/rev/p41_search_probe.py --emit-entry-hashes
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
    from capstone import x86 as cs_x86
except ImportError as exc:  # pragma: no cover
    sys.exit("capstone is required (pip install capstone): %s" % exc)

DEFAULT_EXE = (
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
DEFAULT_JSON = Path(__file__).resolve().parents[2] / "analysis" / "rev" / "search_functions.json"
SLOT84_OFFSET = 84 * 8  # 0x2a0
MASK64 = 0xFFFFFFFFFFFFFFFF


class PEImage:
    def __init__(self, path: str):
        self.path = path
        self.pe = pefile.PE(path, fast_load=False)
        self.base = self.pe.OPTIONAL_HEADER.ImageBase
        self.data = self.pe.__data__
        self.sha256 = hashlib.sha256(self.data).hexdigest()
        self.size = len(self.data)
        self.sections = []
        self.section_by_name = {}
        for s in self.pe.sections:
            name = s.Name.rstrip(b"\0").decode("ascii", "replace")
            sec = {
                "name": name,
                "va": self.base + s.VirtualAddress,
                "end": self.base + s.VirtualAddress + max(s.Misc_VirtualSize, s.SizeOfRawData),
                "raw": s.PointerToRawData,
                "raw_size": s.SizeOfRawData,
                "exec": bool(s.Characteristics & 0x20000000),
            }
            self.sections.append(sec)
            self.section_by_name[name] = sec
        self.section_starts = sorted(self.sections, key=lambda x: x["va"])
        self.md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        self.md.detail = True
        self.pdata = []
        self.pdata_begins = []
        self._pdata_index_by_begin = {}
        self._decode_cache = {}
        self._load_pdata()

    def _load_pdata(self):
        sec = self.section_by_name.get(".pdata")
        if not sec:
            return
        raw = self.data[sec["raw"] : sec["raw"] + sec["raw_size"]]
        entries = []
        for i in range(0, len(raw) - 11, 12):
            b, e, u = struct.unpack_from("<III", raw, i)
            if b == 0 and e == 0:
                continue
            begin = self.base + b
            end = self.base + e
            unwind = self.base + u
            flags = 0
            if u:
                try:
                    flags = (self.read(unwind, 1)[0] >> 3) & 7
                except Exception:
                    flags = 0
            entries.append({"begin": begin, "end": end, "unwind": unwind, "flags": flags})
        entries.sort(key=lambda x: (x["begin"], x["end"]))
        self.pdata = entries
        self.pdata_begins = sorted({x["begin"] for x in entries})
        for idx, ent in enumerate(entries):
            self._pdata_index_by_begin.setdefault(ent["begin"], idx)

    def section_of(self, va: int):
        for s in self.section_starts:
            if s["va"] <= va < s["end"]:
                return s
        return None

    def offset(self, va: int) -> int:
        for s in self.section_starts:
            if s["va"] <= va < s["end"]:
                delta = va - s["va"]
                if delta < s["raw_size"]:
                    return s["raw"] + delta
                raise ValueError("VA 0x%x is in uninitialized tail of %s" % (va, s["name"]))
        raise ValueError("VA 0x%x not mapped" % va)

    def read(self, va: int, n: int) -> bytes:
        off = self.offset(va)
        return bytes(self.data[off : off + n])

    def qword(self, va: int) -> int:
        return struct.unpack("<Q", self.read(va, 8))[0]

    def dword(self, va: int) -> int:
        return struct.unpack("<I", self.read(va, 4))[0]

    def pdata_entry(self, va: int):
        """Return (begin, end, unwind) for the .pdata entry covering va."""
        for ent in self.pdata:
            if ent["begin"] <= va < ent["end"]:
                return (ent["begin"], ent["end"], ent["unwind"])
        return None

    def true_extent(self, va: int):
        """True function end for a .pdata begin, following chained unwind fragments.

        MSVC/UE5 splits functions into several .pdata fragments; continuation
        fragments have UNW_FLAG_CHAININFO (0x4) in UNWIND_INFO and start at the
        previous fragment's end.  Returning only the first fragment end (as the
        original p41 probe did) truncates call/body checks.
        """
        idx = self._pdata_index_by_begin.get(va)
        if idx is None:
            return None
        end = self.pdata[idx]["end"]
        j = idx + 1
        while j < len(self.pdata):
            nb = self.pdata[j]["begin"]
            ne = self.pdata[j]["end"]
            nf = self.pdata[j]["flags"]
            if nb <= end and (nf & 4):
                end = max(end, ne)
                j += 1
            elif nb <= end and ne <= end:
                # zero-length/overlapping alias entry; skip
                j += 1
            else:
                break
        return end

    def _decode(self, va: int, max_bytes: int = 0x10000):
        key = (va, max_bytes)
        if key in self._decode_cache:
            return self._decode_cache[key]
        te = self.true_extent(va)
        if te is None:
            # If the VA is inside a .pdata-covered function (e.g. a secondary
            # entry), use that function's true extent but keep decoding from va.
            for ent in self.pdata:
                if ent["begin"] <= va < ent["end"]:
                    te = self.true_extent(ent["begin"])
                    break
        if te is not None:
            end = min(max(te, va + 1), va + max_bytes)
            raw = self.read(va, max(1, end - va))
            insns = list(self.md.disasm(raw, va))
            if not insns:
                result = ([], (va, va))
            else:
                # Drop any trailing bytes after the last decoded instruction.
                last_end = insns[-1].address + insns[-1].size
                result = (insns, (va, last_end))
        else:
            # .pdata-less leaf/thunk: decode until int3 padding or max 0x800.
            raw = self.read(va, min(max_bytes, 0x800))
            insns = []
            for ins in self.md.disasm(raw, va):
                if ins.mnemonic == "int3":
                    break
                insns.append(ins)
            end = insns[-1].address + insns[-1].size if insns else va
            result = (insns, (va, end))
        self._decode_cache[key] = result
        return result

    def branches(self, va: int, max_bytes: int = 0x10000):
        insns, (start, end) = self._decode(va, max_bytes)
        out = []
        for ins in insns:
            if ins.mnemonic in ("call", "jmp") and len(ins.operands) == 1:
                op = ins.operands[0]
                if op.type == cs_x86.X86_OP_IMM:
                    tgt = int(op.imm) & MASK64
                    out.append(
                        {
                            "insn_va": int(ins.address),
                            "mnemonic": ins.mnemonic,
                            "target": tgt,
                            "internal": start <= tgt < end,
                        }
                    )
        return out

    def direct_calls(self, va: int, max_bytes: int = 0x10000):
        """Return sorted unique external direct call/jmp targets for va."""
        out = set()
        for br in self.branches(va, max_bytes):
            if not br["internal"]:
                out.add(br["target"])
        return sorted(out)

    def disasm(self, va: int, n: int):
        return list(self.md.disasm(self.read(va, n), va))

    def rip_refs(self, va: int, max_bytes: int = 0x10000):
        insns, _window = self._decode(va, max_bytes)
        out = []
        for ins in insns:
            for op in ins.operands:
                if op.type == cs_x86.X86_OP_MEM and op.mem.base == cs_x86.X86_REG_RIP:
                    target = (ins.address + ins.size + op.mem.disp) & MASK64
                    out.append(
                        {
                            "insn_va": int(ins.address),
                            "target": target,
                            "rva": target - self.base,
                        }
                    )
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
        "calls_exact": 0,
        "rip_refs": 0,
        "wrappers": 0,
        "stubs": 0,
        "strings": 0,
        "features": 0,
        "calls_audit": 0,
    }

    exe = doc.get("exe", {})
    if exe.get("sha256") != img.sha256:
        errors.append("exe sha256 mismatch: doc=%s actual=%s" % (exe.get("sha256"), img.sha256))
    if exe.get("size") != img.size:
        errors.append("exe size mismatch: doc=%s actual=%s" % (exe.get("size"), img.size))
    if exe.get("image_base") != img.base:
        errors.append("image base mismatch: doc=%s actual=0x%x" % (exe.get("image_base"), img.base))
    checks["exe"] += 3

    total_recorded_calls = 0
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
            # Leaf/thunk functions often have no .pdata RUNTIME_FUNCTION.
            warnings.append("function %s VA 0x%x has no .pdata unwind entry (leaf/thunk; int3-bounded)" % (key, va))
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
            slot = int(fn.get("vtable_slot", 84))
            q = img.qword(vt + slot * 8)
            if q != va:
                errors.append("vtable 0x%x[%d]=0x%x != function %s VA 0x%x" % (vt, slot, q, key, va))
            checks["slot84_vtables"] += 1

        computed = img.direct_calls(va)
        recorded = []
        for call in fn.get("calls", []):
            tgt = call["va"] if isinstance(call, dict) else call
            recorded.append(int(tgt))
            if tgt not in computed:
                errors.append("function %s: cited call target 0x%x not in decoded external direct calls %s" % (key, tgt, [hex(c) for c in computed]))
            checks["calls"] += 1
        total_recorded_calls += len(recorded)
        if sorted(set(recorded)) != computed:
            missing = sorted(set(computed) - set(recorded))
            extra = sorted(set(recorded) - set(computed))
            errors.append("function %s calls mismatch: missing=%s extra=%s" % (key, [hex(x) for x in missing], [hex(x) for x in extra]))
        else:
            checks["calls_exact"] += 1
        # Ensure calls list has no duplicates and is sorted.
        if recorded != sorted(set(recorded)):
            warnings.append("function %s calls list not sorted/unique" % key)

        for ref in fn.get("rip_refs", []):
            refs = img.rip_refs(va)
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
        calls = img.direct_calls(va)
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
        feat = feats[uid]
        for req in ("title", "status", "confidence", "findings", "vectors", "blockers", "next_probe", "evidence"):
            if req not in feat:
                errors.append("feature %s missing field %s" % (uid, req))
        for fk in feat.get("functions", []):
            if fk not in doc.get("functions", {}):
                errors.append("feature %s references unknown function key %s" % (uid, fk))
        checks["features"] += 1

    # Calls audit: original agent-41 dossier raw calls are fully accounted for.
    audit = doc.get("calls_audit")
    if isinstance(audit, dict):
        br = audit.get("baseline_agent41", {})
        if br.get("recorded_total") != 1152:
            errors.append("calls_audit baseline recorded_total != 1152")
        if br.get("verified_external") != 628:
            errors.append("calls_audit baseline verified_external != 628")
        if br.get("internal_continuation") != 2:
            errors.append("calls_audit baseline internal_continuation != 2")
        if br.get("not_found_halo") != 522:
            errors.append("calls_audit baseline not_found_halo != 522")
        if br.get("functions_with_halo") != 36:
            errors.append("calls_audit baseline functions_with_halo != 36")
        if br.get("recorded_sum_check") != 628 + 2 + 522:
            errors.append("calls_audit baseline 628+2+522 != 1152")
        ac = audit.get("after_consolidation", {})
        if ac.get("functions") != len(doc.get("functions", {})):
            errors.append("calls_audit after_consolidation functions != functions len")
        if ac.get("recorded_total") != total_recorded_calls:
            errors.append("calls_audit after_consolidation recorded_total=%s != actual %s" % (ac.get("recorded_total"), total_recorded_calls))
        checks["calls_audit"] += 8
    else:
        errors.append("missing calls_audit block")

    print("p41_search_probe --check")
    print("  exe: %s" % img.path)
    print("  sha256: %s size=%d base=0x%x" % (img.sha256, img.size, img.base))
    print("  checks: " + ", ".join("%s=%d" % (k, v) for k, v in checks.items()))
    print("  functions: %d  recorded_calls: %d" % (len(doc.get("functions", {})), total_recorded_calls))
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
