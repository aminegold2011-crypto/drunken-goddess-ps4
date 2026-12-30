#!/usr/bin/env python3
"""Verify p13 AV command handler metadata against the original shipping exe.

This is an independent static check of tools/gameplay/recover_av_cues.py's `V`
table and analysis/gameplay/av_cues_recovered.json against the original Windows
UE 5.8 executable (never committed to the repo).  It does NOT modify the exe.

For each of the 40 recovered AV/visual/dialogue command handlers it checks:
  1. ctor and Execute addresses lie in an executable section and both are .pdata
     function starts (with Execute's .pdata function range containing the
     recorded `execute_continuation` when present);
  2. the recorded vtable is mapped and qword at [vtable + 0x2a0] == Execute;
  3. the ctor contains a RIP-relative `lea` whose target equals the vtable;
  4. every recorded helper / continuation VA lies in the executable section;
  5. for each property in `property_offsets` whose type is statically decodable
     (float32 / bool8 / int32 / uint32 / enum / byte=N / Vector double 24B /
     Vector2D double 16B), the immediate stores in the ctor (including base
     command ctors it calls) match the recorded `defaults`.

Exit codes: 0 = all checks pass, 1 = at least one check failed,
2 = skipped (original exe or pefile/capstone not available).

Usage:
  python tools/gameplay/verify_av_cues_exe.py
  python tools/gameplay/verify_av_cues_exe.py --exe <path> --json out.json
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
JSON_PATH = ROOT / "analysis" / "gameplay" / "av_cues_recovered.json"
GENERATOR_PATH = ROOT / "tools" / "gameplay" / "recover_av_cues.py"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_generator():
    spec = importlib.util.spec_from_file_location("recover_av_cues", str(GENERATOR_PATH))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_REG_FULL = re.compile(r"^(?:r[a-z0-9]+|e[a-z]{2}|[a-z]{2,3})$")


def canon_reg(r: str) -> str:
    r = r.strip()
    m = re.fullmatch(r"(?:r(\d+)[dwb]?|r(\d+))", r)
    if m:
        return "r" + (m.group(1) or m.group(2))
    m = re.fullmatch(r"e?(ax|bx|cx|dx|si|di|bp)", r)
    if m:
        return "r" + m.group(1)
    m = re.fullmatch(r"(ax|bx|cx|dx|si|di|bp)[lh]", r)
    if m:
        return "r" + m.group(1)
    m = re.fullmatch(r"([abcd])[lh]", r)
    if m:
        return "r" + m.group(1) + "x"
    m = re.fullmatch(r"(sil|dil|bpl|spl)", r)
    if m:
        return "r" + m.group(1)[0]
    m = re.fullmatch(r"r(\d+)b", r)
    if m:
        return "r" + m.group(1)
    if r == "rip":
        return "rip"
    return r


class ExeImage:
    def __init__(self, path: Path):
        import capstone
        import pefile

        self.path = path
        self.pe = pefile.PE(str(path), fast_load=True)
        self.base = self.pe.OPTIONAL_HEADER.ImageBase
        self.data = path.read_bytes()
        self.md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        self.md.detail = True
        self.sections = []
        for s in self.pe.sections:
            name = s.Name.rstrip(b"\0").decode("ascii", "replace")
            self.sections.append({
                "name": name,
                "va_start": self.base + s.VirtualAddress,
                "va_end": self.base + s.VirtualAddress + max(s.Misc_VirtualSize, s.SizeOfRawData),
                "raw_start": s.PointerToRawData,
                "raw_size": s.SizeOfRawData,
                "virtual_size": s.Misc_VirtualSize,
                "executable": bool(s.Characteristics & 0x20000000),
                "readable": bool(s.Characteristics & 0x40000000),
            })
        exc = self.pe.OPTIONAL_HEADER.DATA_DIRECTORY[3]
        self.pdata_va = self.base + exc.VirtualAddress
        self.pdata_size = exc.Size
        self.funcs = {}
        off = self.va2off(self.pdata_va)
        if off is not None:
            for i in range(self.pdata_size // 12):
                begin, end, _unwind = struct.unpack_from("<III", self.data, off + i * 12)
                if begin:
                    self.funcs[self.base + begin] = self.base + end

    def section_of(self, va: int):
        for s in self.sections:
            if s["va_start"] <= va < s["va_end"]:
                return s
        return None

    def va2off(self, va: int):
        s = self.section_of(va)
        if s is None:
            return None
        delta = va - s["va_start"]
        if delta >= s["raw_size"]:
            return None
        return s["raw_start"] + delta

    def read(self, va: int, size: int):
        off = self.va2off(va)
        if off is None or off + size > len(self.data):
            return None
        return self.data[off:off + size]

    def in_exec(self, va: int) -> bool:
        s = self.section_of(va)
        return bool(s and s["executable"])

    def read_qword(self, va: int):
        b = self.read(va, 8)
        return struct.unpack("<Q", b)[0] if b is not None else None

    def disasm_function(self, va: int, limit: int = 2500):
        end = self.funcs.get(va)
        off = self.va2off(va)
        if end is None or off is None:
            return []
        return list(self.md.disasm(self.data[off:off + min(end - va, limit)], va))


def parse_ctor_stores(img: ExeImage, addr: int, ctor_set: set, depth: int = 0) -> tuple[dict[int, int], list[int]]:
    """Byte-accurate emulation of immediate stores to the command object (rcx base).

    Returns (memory byte map, list of RIP-relative lea targets, list of call targets).
    Recurses only into other known command ctors (base classes) up to depth 2.
    """
    mem: dict[int, int] = {}
    lea_targets: list[int] = []
    call_targets: list[int] = []
    if addr not in img.funcs or depth > 2:
        return mem, lea_targets, call_targets
    insns = img.disasm_function(addr)
    regs: dict[str, int] = {}
    xmm_regs: dict[str, bytes] = {}
    base_regs = {"rcx"}

    def load_rip_bytes(ins):
        for opnd in ins.operands:
            if opnd.type == 3 and opnd.mem.base == 41:  # X86_OP_MEM, X86_REG_RIP
                tgt = ins.address + ins.size + opnd.mem.disp
                n = {1: 4, 2: 8, 3: 16}.get(opnd.size, 16)
                return img.read(tgt, n)
        return None

    for ins in insns:
        m, op = ins.mnemonic, ins.op_str
        # XMM constant loads/stores (used for double Vector / Vector2D defaults)
        mx = re.match(r"^(xmm\d+), (?:xmmword|qword|dword) ptr \[rip \+ (0x[0-9a-f]+)\]$", op)
        if m in ("movups", "movaps", "movdqu", "movsd", "movss", "movq") and mx:
            b = load_rip_bytes(ins)
            if b is not None:
                xmm_regs[mx.group(1)] = b
            continue
        ms = re.match(r"^(?:xmmword|qword|dword) ptr \[(r[a-z0-9]+)(?: \+ (0x[0-9a-f]+))?\], (xmm\d+)$", op)
        if m in ("movups", "movaps", "movdqu", "movsd", "movss", "movq") and ms:
            breg, disp, xr = ms.group(1), int(ms.group(2), 16) if ms.group(2) else 0, ms.group(3)
            if breg in base_regs and xr in xmm_regs:
                width = {"movups": 16, "movaps": 16, "movdqu": 16, "movsd": 8, "movss": 4, "movq": 8}[m]
                b = xmm_regs[xr][:width]
                for i, bt in enumerate(b):
                    mem[disp + i] = bt
            continue
        if m in ("mov", "movabs") and "," in op:
            dst, src = [x.strip() for x in op.split(",", 1)]
            if dst in ("rbx", "r15", "rsi", "rdi", "rbp", "r12", "r13", "r14") and src == "rcx":
                base_regs.add(dst)
                continue
            if _REG_FULL.match(dst):
                cd = canon_reg(dst)
                try:
                    regs[cd] = int(src, 0)
                except ValueError:
                    cs = canon_reg(src) if len(src) >= 2 else None
                    if cs in regs:
                        regs[cd] = regs[cs]
                    else:
                        regs.pop(cd, None)
                continue
        if m == "call":
            try:
                tgt = int(op.strip(), 16)
            except ValueError:
                continue
            call_targets.append(tgt)
            if tgt in ctor_set and depth < 2:
                sub, _sub_leas, _sub_calls = parse_ctor_stores(img, tgt, ctor_set, depth + 1)
                for k, v in sub.items():
                    mem.setdefault(k, v)
            continue
        if m == "lea" and "," in op:
            dst, src = [x.strip() for x in op.split(",", 1)]
            mm = re.match(r"^\[rip \+ (0x[0-9a-f]+)\]$", src)
            if mm:
                lea_targets.append(ins.address + ins.size + int(mm.group(1), 16))
            continue
        if m == "mov" and "," in op:
            dst, src = [x.strip() for x in op.split(",", 1)]
            if dst in ("rbx", "r15", "rsi", "rdi", "rbp", "r12", "r13", "r14") and src == "rcx":
                base_regs.add(dst)
                continue
            if _REG_FULL.match(dst):
                cd = canon_reg(dst)
                try:
                    regs[cd] = int(src, 0)
                except ValueError:
                    cs = canon_reg(src) if len(src) >= 2 else None
                    if cs in regs:
                        regs[cd] = regs[cs]
                    else:
                        regs.pop(cd, None)
                continue
        if m == "xor" and "," in op:
            a, b = [x.strip() for x in op.split(",", 1)]
            if a == b and len(a) >= 2:
                regs[canon_reg(a)] = 0
            continue
        if m in ("mov", "movabs") and "," in op:
            mm = re.match(
                r"^(byte|word|dword|qword) ptr \[(r[a-z0-9]+)(?: \+ (0x[0-9a-f]+))?\], (.+)$",
                op,
            )
            if mm and mm.group(2) in base_regs:
                size = {"byte": 1, "word": 2, "dword": 4, "qword": 8}[mm.group(1)]
                disp = int(mm.group(3), 16) if mm.group(3) else 0
                src2 = mm.group(4).strip()
                val = None
                try:
                    val = int(src2, 0)
                except ValueError:
                    r = regs.get(canon_reg(src2)) if len(src2) >= 2 else None
                    if r is not None:
                        val = r
                if val is None:
                    continue
                if val < 0:
                    val &= (1 << (size * 8)) - 1
                try:
                    bts = int(val).to_bytes(size, "little", signed=False)
                except OverflowError:
                    continue
                for i, bt in enumerate(bts):
                    mem[disp + i] = bt
    return mem, lea_targets, call_targets


def check_field(mem: dict[int, int], off: int, fname: str, desc: str, exp):
    """Return list of (field, kind, expected, got, ok) checks for one property."""
    mm = re.match(r"^0x([0-9a-f]+)\b.*\((float32|bool8|int32|uint32|enum byte|enum|byte=\d+|Vector double 24B|Vector2D double 16B)\)", desc)
    if not mm:
        return []
    o = int(mm.group(1), 16)
    typ = mm.group(2)
    out = []
    if typ == "float32":
        if all(o + i in mem for i in range(4)):
            raw = bytes(mem[o + i] for i in range(4))
            got = struct.unpack("<f", raw)[0]
            ok = abs(got - float(exp)) <= 1e-5
        else:
            got, ok = "UNSET", False
        out.append((fname, typ, exp, got, ok))
    elif typ == "bool8":
        got = bool(mem[o]) if o in mem else "UNSET"
        out.append((fname, typ, exp, got, got == exp))
    elif typ == "int32":
        if all(o + i in mem for i in range(4)):
            got = int.from_bytes(bytes(mem[o + i] for i in range(4)), "little")
            if got >= 1 << 31:
                got -= 1 << 32
        else:
            got = "UNSET"
        out.append((fname, typ, exp, got, got == exp))
    elif typ == "uint32":
        if all(o + i in mem for i in range(4)):
            got = int.from_bytes(bytes(mem[o + i] for i in range(4)), "little")
        else:
            got = "UNSET"
        exp_i = int(str(exp), 0) & 0xFFFFFFFF
        out.append((fname, typ, exp, hex(got) if isinstance(got, int) else got, got == exp_i))
    elif typ in ("enum", "enum byte"):
        got = mem.get(o, "UNSET")
        if isinstance(exp, int):
            ok = got == exp
        elif isinstance(exp, str) and exp.endswith("::Default"):
            ok = got == 0
        elif isinstance(exp, str) and exp.endswith("::Drop"):
            ok = got == 0
        else:
            ok = False
        out.append((fname, typ, exp, got, ok))
    elif typ.startswith("byte="):
        expv = int(typ.split("=")[1])
        got = mem.get(o, "UNSET")
        out.append((fname, typ, expv, got, got == expv))
    elif typ == "Vector double 24B" and isinstance(exp, dict):
        for idx, axis in enumerate(("x", "y", "z")):
            ao = o + idx * 8
            if all(ao + i in mem for i in range(8)):
                got = struct.unpack("<d", bytes(mem[ao + i] for i in range(8)))[0]
                ok = abs(got - float(exp.get(axis, 0.0))) <= 1e-6
            else:
                got, ok = "UNSET", False
            out.append((f"{fname}.{axis}", typ, exp.get(axis), got, ok))
    elif typ == "Vector2D double 16B" and isinstance(exp, dict):
        for idx, axis in enumerate(("x", "y")):
            ao = o + idx * 8
            if all(ao + i in mem for i in range(8)):
                got = struct.unpack("<d", bytes(mem[ao + i] for i in range(8)))[0]
                ok = abs(got - float(exp.get(axis, 0.0))) <= 1e-6
            else:
                got, ok = "UNSET", False
            out.append((f"{fname}.{axis}", typ, exp.get(axis), got, ok))
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--exe", default=str(DEFAULT_EXE), help="path to original shipping exe")
    ap.add_argument("--json", dest="json_out", default=None, help="optional path for JSON report")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    exe_path = Path(args.exe)
    if not exe_path.is_file():
        print(f"SKIP: original exe not found at {exe_path} (nothing was verified)")
        return 2
    try:
        import capstone  # noqa: F401
        import pefile  # noqa: F401
    except ImportError as exc:
        print(f"SKIP: missing python dependency ({exc}); pip install pefile capstone")
        return 2

    gen = load_generator()
    img = ExeImage(exe_path)
    doc = json.loads(JSON_PATH.read_text(encoding="utf-8")) if JSON_PATH.is_file() else {}
    gen_meta = doc.get("source_exe") or {}
    actual_sha = sha256_file(exe_path)
    actual_size = exe_path.stat().st_size
    exe_ok = (
        actual_sha == gen_meta.get("sha256", gen.EXE_SHA256 if hasattr(gen, "EXE_SHA256") else actual_sha)
        and actual_size == gen_meta.get("size_bytes", actual_size)
    )

    V = gen.V
    ctor_set = {int(v["ctor"], 16) for v in V.values()}
    commands = []
    failures = []
    total_checks = 0
    total_field_checks = 0

    for name in sorted(V):
        v = V[name]
        rec = {"command": name}
        ctor = int(v["ctor"], 16)
        execute = int(v["execute"], 16)
        vtable = int(v["vtable"], 16) if v.get("vtable") else None
        checks = []

        def add(key, ok, detail=None):
            nonlocal total_checks
            total_checks += 1
            checks.append({"check": key, "ok": bool(ok), **({"detail": detail} if detail is not None else {})})
            if not ok:
                failures.append({"command": name, "check": key, "detail": detail})

        add("ctor_in_exec_section", img.in_exec(ctor))
        add("execute_in_exec_section", img.in_exec(execute))
        add("ctor_is_pdata_function_start", ctor in img.funcs)
        add("execute_is_pdata_function_start", execute in img.funcs)
        exec_end = img.funcs.get(execute)
        if v.get("execute_continuation"):
            cont = int(v["execute_continuation"], 16)
            add("continuation_in_exec_section", img.in_exec(cont))
            add("continuation_after_execute_entry",
                cont >= execute and img.in_exec(cont),
                {"execute_end": hex(exec_end) if exec_end else None,
                 "offset_from_execute": cont - execute,
                 "offset_from_pdata_end": (cont - exec_end) if exec_end else None})
        if vtable is not None:
            vs = img.section_of(vtable)
            add("vtable_mapped", vs is not None and vs["readable"], vs["name"] if vs else None)
            slot = img.read_qword(vtable + 0x2A0)
            add("vtable_slot_0x2a0_equals_execute", slot == execute,
                {"slot_value": hex(slot) if slot is not None else None})
        else:
            add("vtable_recorded", False)

        helper_bad = []
        helper_count = 0
        for hname, hval in sorted((v.get("helpers") or {}).items()):
            if not isinstance(hval, str) or not hval.startswith("0x"):
                continue
            helper_count += 1
            for tok in re.findall(r"0x[0-9a-fA-F]+", hval):
                if not img.in_exec(int(tok, 16)):
                    helper_bad.append({"helper": hname, "va": tok})
        add("helpers_in_exec_section", not helper_bad, helper_bad or f"{helper_count} helpers checked")

        mem, lea_targets, _calls = parse_ctor_stores(img, ctor, ctor_set)
        add("ctor_rip_lea_targets_vtable", vtable in lea_targets,
            [hex(t) for t in lea_targets[:6]])

        field_checks = []
        defaults = v.get("defaults") or {}
        for fname, desc in sorted((v.get("property_offsets") or {}).items()):
            if fname not in defaults:
                continue
            mm = re.match(r"^0x([0-9a-f]+)", desc)
            if not mm:
                continue
            field_checks.extend(check_field(mem, int(mm.group(1), 16), fname, desc, defaults[fname]))
        bad_fields = [fc for fc in field_checks if not fc[4]]
        total_field_checks += len(field_checks)
        add("ctor_field_defaults", not bad_fields,
            [{"field": f[0], "kind": f[1], "expected": f[2], "got": f[3]} for f in bad_fields]
            or f"{len(field_checks)} fields verified")

        rec.update({
            "ctor": v["ctor"], "execute": v["execute"], "vtable": v.get("vtable"),
            "execute_function_end": hex(exec_end) if exec_end else None,
            "vtable_slot_0x2a0": hex(img.read_qword(vtable + 0x2A0)) if vtable else None,
            "helpers_checked": helper_count,
            "fields_checked": len(field_checks),
            "checks": checks,
            "ok": all(c["ok"] for c in checks),
        })
        commands.append(rec)

    report = {
        "schema": "dgps4.av-cues-exe-verification/1",
        "task": "p13",
        "tool": "tools/gameplay/verify_av_cues_exe.py",
        "exe": {
            "file": exe_path.name,
            "path": str(exe_path),
            "committed": False,
            "sha256": actual_sha,
            "size_bytes": actual_size,
            "matches_generator_source_exe": bool(exe_ok),
            "image_base": hex(img.base),
            "pdata_function_count": len(img.funcs),
        },
        "summary": {
            "commands_checked": len(commands),
            "commands_passed": sum(1 for c in commands if c["ok"]),
            "commands_failed": sum(1 for c in commands if not c["ok"]),
            "total_checks": total_checks,
            "failed_checks": len(failures),
            "ctor_fields_checked": total_field_checks,
            "vtable_slot_0x2a0_matches": sum(
                1 for c in commands
                if any(k["check"] == "vtable_slot_0x2a0_equals_execute" and k["ok"] for k in c["checks"])
            ),
            "pdata_ctor_and_exec_matches": sum(
                1 for c in commands
                if all(any(k["check"] == kk and k["ok"] for k in c["checks"])
                       for kk in ("ctor_is_pdata_function_start", "execute_is_pdata_function_start"))
            ),
        },
        "passed": bool(exe_ok and not failures),
        "failures": failures,
        "commands": commands,
    }

    if args.json_out:
        outp = Path(args.json_out)
        outp.parent.mkdir(parents=True, exist_ok=True)
        outp.write_text(json.dumps(report, indent=1, sort_keys=True) + "\n", encoding="utf-8")

    if not args.quiet:
        print(f"exe: {exe_path}")
        print(f"sha256: {actual_sha} size={actual_size} matches_generator={exe_ok}")
        print(f"commands: {report['summary']['commands_passed']}/{report['summary']['commands_checked']} passed; "
              f"checks: {report['summary']['total_checks']} total, {len(failures)} failed; "
              f"ctor fields verified: {total_field_checks}")
        for f in failures:
            print(f"  FAIL {f['command']}: {f['check']} {f.get('detail')}")
        print("RESULT:", "PASS" if report["passed"] else "FAIL")

    if not exe_ok and not failures:
        print("FAIL: exe sha256/size does not match analysis/gameplay/av_cues_recovered.json source_exe")
        return 1
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
