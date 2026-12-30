#!/usr/bin/env python3
"""Extract UE FNativeFunctionLookup tables from the shipping executable.

The stripped UE 5.8 shipping build still contains the generated native
function lookup tables used by UClass::BindNativeFunctions at startup.  Each
reflected UClass registration thunk (the ``registration_func_va`` recorded in
``analysis/gameplay/classes.json``) passes a ``GetPrivateStaticClass`` init
callback in ``r9`` to the generic registration helper.  The init callback
calls the native-function binder with ``&{name_ptr, count}`` where the table is
an array of 16-byte ``{const char* Name; void* Func;}`` entries.

This tool decodes those tables using only the PE image and the class map, so
every reflected native UFUNCTION of the shipping build gets a stable address:

    analysis/rev/native_function_tables.json

Only derived metadata (names + virtual addresses) is written; no original
game bytes are copied.

Usage (from the repo root)::

    python tools/rev/extract_native_function_tables.py

Optional overrides::

    python tools/rev/extract_native_function_tables.py \
        --exe "C:/dgps4-cache/original/.../PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe" \
        --classes analysis/gameplay/classes.json \
        --out analysis/rev/native_function_tables.json

Deterministic: sorted keys, LF newlines, no timestamps.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import struct
import sys
from pathlib import Path

SCHEMA = "dgps4.rev.native_function_tables/1"
TOOL = "tools/rev/extract_native_function_tables.py"
TOOL_VERSION = "1.0.0"

DEFAULT_EXE = (
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
REPO_ROOT = Path(__file__).resolve().parents[2]

REGISTRATION_HELPER_EXPECTED = 0x1413EC640
NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


class PEImage:
    """Minimal PE32+ image reader (stdlib only)."""

    def __init__(self, data: bytes):
        self.data = data
        if data[:2] != b"MZ":
            raise ValueError("not a PE file")
        e_lfanew = struct.unpack_from("<I", data, 0x3C)[0]
        if data[e_lfanew : e_lfanew + 4] != b"PE\0\0":
            raise ValueError("missing PE signature")
        coff = e_lfanew + 4
        self.num_sections = struct.unpack_from("<H", data, coff + 2)[0]
        opt_size = struct.unpack_from("<H", data, coff + 16)[0]
        opt = coff + 20
        magic = struct.unpack_from("<H", data, opt)[0]
        if magic != 0x20B:
            raise ValueError(f"expected PE32+ optional header, got {magic:#x}")
        self.image_base = struct.unpack_from("<Q", data, opt + 24)[0]
        self.sections = {}
        sec_off = opt + opt_size
        for i in range(self.num_sections):
            base = sec_off + i * 40
            raw_name = data[base : base + 8].split(b"\0", 1)[0].decode("ascii", "replace")
            vsize, vaddr, raw_size, raw_off = struct.unpack_from("<IIII", data, base + 8)
            self.sections[raw_name] = {
                "name": raw_name,
                "va": vaddr,
                "vsize": vsize,
                "raw_offset": raw_off,
                "raw_size": raw_size,
            }
        for req in (".text", ".rdata", ".pdata"):
            if req not in self.sections:
                raise ValueError(f"missing PE section {req}")

    def va_to_offset(self, va: int) -> int | None:
        rva = va - self.image_base
        for sec in self.sections.values():
            # Use raw_size for file-backed lookups (BSS tails are not readable).
            if sec["va"] <= rva < sec["va"] + sec["raw_size"]:
                return sec["raw_offset"] + (rva - sec["va"])
        return None

    def read(self, va: int, size: int) -> bytes:
        off = self.va_to_offset(va)
        if off is None or off + size > len(self.data):
            return b""
        return self.data[off : off + size]

    def read_cstr(self, va: int, max_len: int = 256) -> str | None:
        off = self.va_to_offset(va)
        if off is None:
            return None
        end = self.data.find(b"\0", off, off + max_len)
        if end < 0:
            return None
        raw = self.data[off:end]
        try:
            return raw.decode("ascii")
        except UnicodeDecodeError:
            return None

    def in_range(self, va: int, section: str, raw_only: bool = False) -> bool:
        sec = self.sections[section]
        lo = self.image_base + sec["va"]
        span = sec["raw_size"] if raw_only else sec["vsize"]
        return lo <= va < lo + span

    def function_sizes(self) -> tuple[dict[int, int], int]:
        pdata = self.sections[".pdata"]
        text = self.sections[".text"]
        text_lo = text["va"]
        text_hi = text["va"] + text["vsize"]
        sizes: dict[int, int] = {}
        count = pdata["raw_size"] // 12
        for i in range(count):
            begin, end, _unwind = struct.unpack_from(
                "<III", self.data, pdata["raw_offset"] + i * 12
            )
            if not begin or end <= begin:
                continue
            if text_lo <= begin < text_hi and end <= text_hi:
                sizes[self.image_base + begin] = end - begin
        return sizes, count


def find_u32(data: bytes, needle: bytes, start: int = 0) -> int:
    return data.find(needle, start)


def rel32_target(insn_va: int, insn_len: int, disp: int) -> int:
    return insn_va + insn_len + disp


def extract_init_callback(pe: PEImage, reg_va: int) -> tuple[str, int | None, int | None]:
    """Return (status, init_va, registration_helper_va).

    The registration function has the shape::

        mov r11, rsp ; sub rsp, 0x78 ; test cl, cl ; jne ...
        ...
        lea r9, [rip+disp]      ; 4C 8D 0D <disp32>   (init callback)
        ...
        call <registration helper>

    Classes without reflected native functions zero r9 before the call.
    """
    code = pe.read(reg_va, 512)
    if not code:
        return "unreadable_registration", None, None
    # Locate the lea r9,[rip+disp32] (4C 8D 0D).  There is exactly one in the
    # registration prologue for classes that have an init callback.
    pos = find_u32(code, b"\x4c\x8d\x0d")
    helper = None
    call_pos = code.find(b"\xe8")
    # Find the call to the generic registration helper within the first 0x160
    # bytes and validate that its target stays inside .text.
    limit = min(len(code) - 5, 0x160)
    call_at = None
    for k in range(0, limit):
        if code[k] == 0xE8 and (k == 0 or code[k - 1] not in range(0x48, 0x50) or True):
            target = rel32_target(reg_va + k, 5, struct.unpack_from("<i", code, k + 1)[0])
            if pe.in_range(target, ".text"):
                # The registration helper is the call after the argument setup;
                # heuristically keep the first direct call in the function.
                call_at = k
                helper = target
                break
    if pos < 0 or (call_at is not None and pos > call_at):
        # `xor r9d, r9d` (45 33 C9) or no init callback.
        return "no_init_callback", None, helper
    init_va = rel32_target(reg_va + pos, 7, struct.unpack_from("<i", code, pos + 3)[0])
    if not pe.in_range(init_va, ".text"):
        return "init_callback_outside_text", None, helper
    return "ok", init_va, helper


def extract_table(pe: PEImage, init_va: int) -> tuple[str, int | None, int | None]:
    """Decode mov dword [rsp+0x28], count ; lea rcx, [rip+disp] in init func."""
    code = pe.read(init_va, 768)
    if not code:
        return "unreadable_init", None, None
    pat = b"\xc7\x44\x24\x28"
    pos = find_u32(code, pat)
    if pos < 0:
        return "no_function_binder_call", None, None
    count = struct.unpack_from("<I", code, pos + 4)[0]
    # Search the next 0x40 bytes for lea rcx,[rip+disp32] (48 8D 0D).
    lea_pos = code.find(b"\x48\x8d\x0d", pos + 8, min(len(code), pos + 8 + 0x40))
    if lea_pos < 0:
        return "no_table_lea", None, count
    table_va = rel32_target(init_va + lea_pos, 7, struct.unpack_from("<i", code, lea_pos + 3)[0])
    if not pe.in_range(table_va, ".rdata", raw_only=True):
        return "table_outside_rdata", None, count
    return "ok", table_va, count


def decode_table(pe: PEImage, table_va: int, count: int, sizes: dict[int, int]):
    entries = []
    errors = []
    for k in range(count):
        raw = pe.read(table_va + k * 16, 16)
        if len(raw) != 16:
            errors.append(f"entry {k}: unreadable")
            break
        name_va, func_va = struct.unpack("<QQ", raw)
        name = pe.read_cstr(name_va)
        if name is None or not NAME_RE.fullmatch(name) or len(name) > 127:
            errors.append(f"entry {k}: bad name at {name_va:#x} ({name!r})")
            break
        if not pe.in_range(func_va, ".text"):
            errors.append(f"entry {k}: func {func_va:#x} outside .text")
            break
        entries.append(
            {
                "name": name,
                "va": hex(func_va),
                "rva": hex(func_va - pe.image_base),
                "size": sizes.get(func_va, 0),
                "name_va": hex(name_va),
            }
        )
    return entries, errors


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--exe", default=DEFAULT_EXE)
    ap.add_argument("--classes", default=str(REPO_ROOT / "analysis/gameplay/classes.json"))
    ap.add_argument("--out", default=str(REPO_ROOT / "analysis/rev/native_function_tables.json"))
    args = ap.parse_args()

    exe_path = Path(args.exe)
    data = exe_path.read_bytes()
    pe = PEImage(data)
    sizes, pdata_entries = pe.function_sizes()
    classes = json.loads(Path(args.classes).read_text(encoding="utf-8"))

    all_classes = [
        ("bacchus", e) for e in classes["native_classes"]["classes"]
    ] + [
        ("chobiscript", e) for e in classes["chobiscript_classes"]["classes"]
    ]

    tables: dict[str, dict] = {}
    no_table: list[dict] = []
    problems: list[dict] = []
    helper_targets: dict[str, int] = {}

    for module, entry in all_classes:
        name = entry["name"]
        reg_va = int(entry["reflection"]["registration_func_va"], 16)
        st, init_va, helper = extract_init_callback(pe, reg_va)
        if st != "ok":
            no_table.append({"name": name, "module": module, "reason": st})
            continue
        if helper is not None:
            helper_targets.setdefault(hex(helper), 0)
            helper_targets[hex(helper)] += 1
        st2, table_va, count = extract_table(pe, init_va)
        if st2 != "ok" or not count:
            if st2 == "ok" and not count:
                st2 = "zero_count"
            no_table.append(
                {"name": name, "module": module, "reason": st2, "init_func_va": hex(init_va)}
            )
            continue
        funcs, errs = decode_table(pe, table_va, count, sizes)
        if errs:
            problems.append({"name": name, "table_va": hex(table_va), "errors": errs})
            continue
        tables[name] = {
            "module": entry["module"],
            "kind": entry.get("kind"),
            "parent": entry.get("parent"),
            "record_name": entry.get("record_name"),
            "registration_func_va": hex(reg_va),
            "init_func_va": hex(init_va),
            "table_va": hex(table_va),
            "count": count,
            "functions": funcs,
        }

    # Validation: every table entry must be a unique (class, name) pair and
    # every address inside .text.
    names_by_va: dict[str, list[str]] = {}
    for cls, info in tables.items():
        for fn in info["functions"]:
            names_by_va.setdefault(fn["va"], []).append(f"{cls}::{fn['name']}")
    total_functions = sum(v["count"] for v in tables.values())
    distinct_vas = len(names_by_va)

    out = {
        "schema": SCHEMA,
        "tool": TOOL,
        "tool_version": TOOL_VERSION,
        "inputs": {
            "shipping_exe": {
                "size": len(data),
                "sha256": sha256_file(exe_path),
                "image_base": hex(pe.image_base),
        },
            "classes_json": str(Path(args.classes).relative_to(REPO_ROOT)).replace("\\", "/")
            if Path(args.classes).resolve().is_relative_to(REPO_ROOT)
            else str(args.classes),
        },
        "evidence_method": {
            "registration_helper_targets": helper_targets,
            "pattern": (
                "registration thunk: lea r9,[rip+disp] -> init callback; "
                "init callback: mov dword [rsp+0x28],count; lea rcx,[rip+disp] -> "
                "table; call native-function binder"
            ),
            "entry_layout": "{ const char* name; void* exec_thunk; } (16 bytes)",
            "note": (
                "Addresses are UHT exec thunks registered in FNativeFunctionLookup; "
                "they are the reflection/Blueprint entry points of the UFUNCTIONs."
            ),
        },
        "counts": {
            "classes_total": len(all_classes),
            "classes_with_tables": len(tables),
            "classes_without_tables": len(no_table),
            "functions": total_functions,
            "distinct_function_vas": distinct_vas,
            "shared_function_vas": sum(1 for v in names_by_va.values() if len(v) > 1),
            "pdata_runtime_functions": pdata_entries,
            "pdata_function_sizes_extracted": len(sizes),
            "decode_problems": len(problems),
        },
        "validation": {
            "helper_is_single_target": len(helper_targets) == 1,
            "problems": problems,
            "no_table_reasons": {},
        },
        "tables": {k: tables[k] for k in sorted(tables)},
        "classes_without_tables": sorted(no_table, key=lambda x: (x["reason"], x["name"])),
    }
    from collections import Counter

    out["validation"]["no_table_reasons"] = dict(
        sorted(Counter(x["reason"] for x in no_table).items())
    )
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    print(
        f"[native_function_tables] classes={len(all_classes)} with_tables={len(tables)} "
        f"without={len(no_table)} functions={total_functions} distinct_vas={distinct_vas} "
        f"problems={len(problems)} -> {out_path} "
        f"({out_path.stat().st_size} bytes, sha256={sha256_file(out_path)})"
    )
    print("helper targets:", helper_targets)
    print("no-table reasons:", out["validation"]["no_table_reasons"])
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())
