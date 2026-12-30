#!/usr/bin/env python3
"""Validate the p38 EventScript VM / command dispatch dossier data.

Checks (pure stdlib plus optional original exe):
  1. analysis/rev/eventscript_vm_functions.json schema, counts and invariants.
  2. Cross-reference consistency against the committed gameplay JSON inputs
     (schema, handlers, 126 decoded scripts).
  3. When the original shipping exe is available, byte-verify every class
     vtable+0x2a0 dispatch slot, the 8/9-slot vtable layouts, handler/ctor/
     registration addresses in .text and PDATA size agreement.
  4. When work/p38 decompile output is present, verify each handler has a
     Ghidra decompile file and that the recorded pseudocode excerpt appears
     verbatim in it.

Usage:
  python tools/rev/validate_eventscript_vm_functions.py --repo .
  python tools/rev/validate_eventscript_vm_functions.py --repo . \
      --exe "C:/dgps4-cache/original/PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe" \
      --work "C:/dgps4-a7/work/p38"

Exit code 0 = all checks passed, 1 = failures. No original binary content is
copied into the repository; only hashes/addresses/counters are printed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import struct
import sys
from collections import Counter, defaultdict
from pathlib import Path

EXPECTED_EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXPECTED_EXE_SIZE = 151393064
EXPECTED_IMAGE_BASE = 0x140000000
SCHEMA_ID = "dgps4.eventscript_vm_functions/1"
DEFAULT_EXE = (
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)

EXPECTED_INPUT_HASHES = {
    "analysis/gameplay/event_command_schema.json": "d53eb1efd5288e851e36fd23f90c570bae8dbea51630879dee8689a80b257ed2",
    "analysis/gameplay/event_command_handlers.json": "f34dd55818347adc96f115f1d55eded721f9df3bedc1a5704ffb802368851691",
    "analysis/gameplay/event_scripts_decoded.json": "4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c",
}

# Function sizes in the dossier follow the builder rule: exact PDATA chunk,
# contiguous PDATA fragment-group end, two explicit overrides for merged groups
# that include a neighbouring function, or explicit no-PDATA leaf sizes.
SIZE_OVERRIDES = {0x144486700: 16, 0x144D69000: 304}
LEAF_SIZES = {
    0x144480680: 3, 0x14448F650: 5, 0x144D90F80: 6,
    0x144D914A0: 6, 0x144479830: 3,
}
CBS_COMMAND_MAGIC = b"C\x00B\x00S\x00_\x00"
BCS_MAGIC = b"B\x00C\x00S\x00_\x00"

REQUIRED_TOP = [
    "schema", "generated", "source", "vm_core", "vtable_contract", "commands",
    "conditions", "bp_unknown", "semantics", "cross_reference", "unknowns",
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class RawPE:
    """Minimal PE64 reader: sections, .pdata bounds and VA reads (no deps)."""

    def __init__(self, path: Path):
        self.data = path.read_bytes()
        if self.data[:2] != b"MZ":
            raise ValueError("not an MZ executable")
        e_lfanew = struct.unpack_from("<I", self.data, 0x3C)[0]
        if self.data[e_lfanew:e_lfanew + 4] != b"PE\0\0":
            raise ValueError("bad PE signature")
        coff = e_lfanew + 4
        machine, nsec, _ts, _sym, _nsym, opt_size, _chars = struct.unpack_from(
            "<HHIIIHH", self.data, coff
        )
        if machine != 0x8664:
            raise ValueError(f"unexpected machine {machine:#x}")
        opt = coff + 20
        magic = struct.unpack_from("<H", self.data, opt)[0]
        if magic != 0x20B:
            raise ValueError(f"unexpected optional-header magic {magic:#x}")
        self.image_base = struct.unpack_from("<Q", self.data, opt + 24)[0]
        self.size_of_image = struct.unpack_from("<I", self.data, opt + 56)[0]
        self.size_of_headers = struct.unpack_from("<I", self.data, opt + 60)[0]
        self.import_dir_rva, self.import_dir_size = struct.unpack_from("<II", self.data, opt + 120)
        self.sections = []
        sec_off = opt + opt_size
        for i in range(nsec):
            off = sec_off + 40 * i
            name = self.data[off:off + 8].rstrip(b"\0").decode("ascii", "replace")
            vsize, vaddr, rsize, roff = struct.unpack_from("<IIII", self.data, off + 8)
            chars = struct.unpack_from("<I", self.data, off + 36)[0]
            self.sections.append({
                "name": name, "va": self.image_base + vaddr, "vsize": vsize,
                "raw": roff, "rsize": rsize, "chars": chars,
            })
        self.pdata = []
        for s in self.sections:
            if s["name"] == ".pdata":
                for off in range(s["raw"], s["raw"] + s["vsize"], 12):
                    begin, end, _unwind = struct.unpack_from("<III", self.data, off)
                    if begin or end:
                        self.pdata.append((self.image_base + begin, self.image_base + end))
        self.pdata.sort()
        self._pdata_starts = {b: e for b, e in self.pdata}
        self._pdata_index = {b: i for i, (b, _e) in enumerate(self.pdata)}

    def section_for(self, va: int):
        for s in self.sections:
            span = max(s["vsize"], s["rsize"])
            if s["va"] <= va < s["va"] + span:
                return s
        return None

    def read(self, va: int, size: int) -> bytes:
        s = self.section_for(va)
        if s is None:
            return b""
        off = va - s["va"]
        if off < 0 or off >= s["rsize"]:
            return b"\0" * size if off < s["vsize"] else b""
        chunk = self.data[s["raw"] + off:s["raw"] + off + size]
        if len(chunk) < size:
            chunk += b"\0" * (size - len(chunk))
        return chunk

    def u64(self, va: int) -> int:
        return struct.unpack("<Q", self.read(va, 8))[0]

    def u32(self, va: int) -> int:
        return struct.unpack("<I", self.read(va, 4))[0]

    def in_text(self, va: int) -> bool:
        s = self.section_for(va)
        return bool(s and s["name"] == ".text")

    def pdata_bounds(self, va: int):
        end = self._pdata_starts.get(va)
        if end is not None:
            return va, end
        return None

    def pdata_merged_bounds(self, va: int):
        """Mirror of work/p38/pe.py func_bounds_merged: extend across
        contiguous PDATA chunks (previous chunk ends where next begins)."""
        b = self.pdata_bounds(va)
        if not b:
            return None
        start, end = b
        idx = self._pdata_index[start]
        while idx > 0 and self.pdata[idx - 1][1] == self.pdata[idx][0]:
            idx -= 1
            start = self.pdata[idx][0]
        idx2 = idx
        while (idx2 + 1 < len(self.pdata)
               and self.pdata[idx2 + 1][0] == self.pdata[idx2][1]):
            idx2 += 1
            end = self.pdata[idx2][1]
        return start, end


class Checker:
    def __init__(self):
        self.failures: list[str] = []
        self.lines: list[str] = []
        self.stats: dict[str, int] = {}

    def check(self, cond: bool, msg: str, detail: str = ""):
        if cond:
            return True
        text = msg + (f" ({detail})" if detail else "")
        self.failures.append(text)
        return False

    def note(self, msg: str):
        self.lines.append(msg)

    def stat(self, key: str, value: int):
        self.stats[key] = value

    def finish(self) -> int:
        for line in self.lines:
            print(line)
        if self.failures:
            print(f"\nFAIL: {len(self.failures)} check(s) failed")
            for f in self.failures:
                print("  - " + f)
            return 1
        print("\nPASS: all p38 EventScript VM checks passed")
        print("stats: " + json.dumps(self.stats, sort_keys=True))
        return 0


def validate_structure(chk: Checker, d: dict):
    keys = list(d.keys())
    chk.check(set(keys) == set(REQUIRED_TOP), "top-level keys mismatch",
              f"got={keys}")
    chk.check(d.get("schema") == SCHEMA_ID, "unexpected schema id", str(d.get("schema")))

    vm_core = d["vm_core"]
    commands = d["commands"]
    conditions = d["conditions"]
    bp_unknown = d["bp_unknown"]
    unknowns = d["unknowns"]

    chk.check(len(vm_core) == 39, "vm_core count != 39", str(len(vm_core)))
    chk.check(len(commands) == 202, "commands count != 202", str(len(commands)))
    chk.check(len(conditions) == 53, "conditions count != 53", str(len(conditions)))
    chk.check(len(bp_unknown) == 4, "bp_unknown count != 4", str(len(bp_unknown)))
    chk.check(len(unknowns) == 9, "unknowns count != 9", str(len(unknowns)))

    fam_cmd = Counter(c["family"] for c in commands)
    fam_cond = Counter(c["family"] for c in conditions)
    chk.check(fam_cmd == {"BCS": 189, "CBS": 13}, "command family counts", str(fam_cmd))
    chk.check(fam_cond == {"BCS": 46, "CBS": 7}, "condition family counts", str(fam_cond))

    names = [x["name"] for x in commands] + [x["name"] for x in conditions]
    chk.check(len(names) == len(set(names)), "duplicate command/condition class names",
              str(len(names) - len(set(names))))

    for entry in vm_core:
        for field in ("id", "name", "va", "size", "role", "summary", "evidence"):
            chk.check(entry.get(field) not in (None, "", 0), f"vm_core {entry.get('name')} missing {field}")
        chk.check(int(entry["va"], 16) >= EXPECTED_IMAGE_BASE, "vm_core va below image base", str(entry))
        chk.check(entry["size"] > 0, "vm_core size <= 0", str(entry))

    for entry in commands + conditions:
        name = entry.get("name", "?")
        is_cmd = "execute_va" in entry
        va_key = "execute_va" if is_cmd else "evaluate_va"
        size_key = "execute_size" if is_cmd else "evaluate_size"
        for field in ("name", "family", "kind", "parent", "vtable", "slot84_va",
                      va_key, size_key, "size_basis", "ctor_va",
                      "registration_func_va", "register_native_va", "evidence"):
            chk.check(entry.get(field) not in (None, "", 0), f"{name} missing {field}")
        vt = int(entry["vtable"], 16)
        slot = int(entry["slot84_va"], 16)
        chk.check(slot == vt + 0x2A0, f"{name} slot84_va != vtable+0x2a0",
                  f"{entry['slot84_va']} vs {vt + 0x2A0:#x}")
        chk.check(entry["kind"] == ("command" if is_cmd else "condition"),
                  f"{name} kind mismatch", entry.get("kind"))
        ev = entry["evidence"]
        chk.check(isinstance(ev, dict) and bool(ev.get("pseudocode_excerpt")),
                  f"{name} missing pseudocode_excerpt")
        if isinstance(ev, dict):
            chk.check(bool(ev.get("file")), f"{name} evidence missing file")
        if is_cmd:
            slot_count = 9 if entry["family"] == "BCS" else 8
            chk.check(isinstance(entry.get("slots"), list) and len(entry["slots"]) == slot_count,
                      f"{name} slots length != {slot_count}",
                      str(len(entry.get("slots", []))))
            if isinstance(entry.get("slots"), list) and entry["slots"]:
                chk.check(entry["slots"][0] == entry[va_key], f"{name} slots[0] != {va_key}",
                          f"{entry['slots'][0]} vs {entry[va_key]}")
        else:
            chk.check("slots" not in entry,
                      f"{name} condition unexpectedly has slots[]", str(entry.get("slots"))[:80])
            chk.check(entry.get("vtable_name_slot") in (86, 87),
                      f"{name} condition vtable_name_slot invalid", str(entry.get("vtable_name_slot")))

    cmd_vas = {int(c["execute_va"], 16) for c in commands}
    cond_vas = {int(c["evaluate_va"], 16) for c in conditions}
    unique_vas = cmd_vas | cond_vas
    chk.check(len(unique_vas) == 242, "unique handler VAs != 242", str(len(unique_vas)))
    # shared handler groups = handler VAs used by >1 class (commands + conditions)
    handler_users = defaultdict(list)
    for entry in commands:
        handler_users[int(entry["execute_va"], 16)].append(entry["name"])
    for entry in conditions:
        handler_users[int(entry["evaluate_va"], 16)].append(entry["name"])
    shared_groups = {va: users for va, users in handler_users.items() if len(users) > 1}
    chk.check(len(shared_groups) == 10, "shared handler groups != 10", str(len(shared_groups)))
    chk.check(not any(len(handler_users[va]) > 1 and va in cond_vas for va in cond_vas),
              "a condition shares a handler VA with another class")
    # Every class sharing a group must be listed in cross_reference.totals.shared_handler_groups
    ref_groups = d["cross_reference"]["totals"]["shared_handler_groups"]
    ref_map = {int(g["va"], 16): sorted(g["classes"]) for g in ref_groups}
    chk.check(len(ref_groups) == 10, "cross_reference shared groups != 10", str(len(ref_groups)))
    for va, users in shared_groups.items():
        chk.check(ref_map.get(va) == sorted(users),
                  f"shared group mismatch for {va:#x}", f"ref={ref_map.get(va)} actual={sorted(users)}")

    for entry in bp_unknown:
        chk.check(bool(entry.get("name")) and bool(entry.get("decoded_context")),
                  "bp_unknown entry incomplete", str(entry)[:120])
    for entry in unknowns:
        for field in ("id", "summary", "evidence", "next_probe"):
            chk.check(bool(entry.get(field)), f"unknown missing {field}", str(entry)[:120])

    chk.stat("vm_core", len(vm_core))
    chk.stat("commands", len(commands))
    chk.stat("conditions", len(conditions))
    chk.stat("unique_handler_vas", len(unique_vas))
    chk.stat("shared_handler_groups", len(shared_groups))
    chk.stat("bp_unknown", len(bp_unknown))
    chk.stat("unknowns", len(unknowns))
    return shared_groups, sorted(cmd_vas), sorted(cond_vas)


def validate_inputs(chk: Checker, repo: Path, d: dict):
    src = d["source"]
    for rel, expected in EXPECTED_INPUT_HASHES.items():
        path = repo / rel
        if not chk.check(path.exists(), f"missing input {rel}"):
            continue
        actual = sha256_file(path)
        chk.check(actual == expected, f"input hash mismatch {rel}", actual)
        src_entry = src["input_files"]
        key = {"analysis/gameplay/event_command_schema.json": "schema",
               "analysis/gameplay/event_command_handlers.json": "handlers",
               "analysis/gameplay/event_scripts_decoded.json": "decoded_scripts"}[rel]
        chk.check(src_entry[key]["sha256"] == actual, f"source hash record mismatch {key}")

    schema = json.loads((repo / "analysis/gameplay/event_command_schema.json").read_text(encoding="utf-8"))
    handlers = json.loads((repo / "analysis/gameplay/event_command_handlers.json").read_text(encoding="utf-8"))
    decoded = json.loads((repo / "analysis/gameplay/event_scripts_decoded.json").read_text(encoding="utf-8"))

    schema_classes = schema["classes"]
    commands = d["commands"]
    conditions = d["conditions"]
    native = {e["name"]: e for e in commands + conditions}

    # schema presence + counts
    mapped_cmds = [e for e in commands if schema_classes.get(e["name"], {}).get("mapped")]
    mapped_conds = [e for e in conditions if schema_classes.get(e["name"], {}).get("mapped")]
    missing_cmds = sorted(e["name"] for e in commands if not schema_classes.get(e["name"], {}).get("mapped"))
    missing_conds = sorted(e["name"] for e in conditions if not schema_classes.get(e["name"], {}).get("mapped"))
    for e in commands + conditions:
        in_schema = bool(schema_classes.get(e["name"], {}).get("mapped"))
        chk.check(e["in_schema"] == in_schema, f"in_schema mismatch for {e['name']}",
                  f"json={e['in_schema']} actual={in_schema}")

    xref = d["cross_reference"]
    xs = xref["schema"]
    chk.check(xs["classes_total"] == len(schema_classes), "schema classes_total mismatch",
              f"{xs['classes_total']} vs {len(schema_classes)}")
    chk.check(xs["native_event_classes_mapped"] == len(mapped_cmds) + len(mapped_conds),
              "mapped native classes total mismatch")
    chk.check(xs["command_classes_mapped"] == len(mapped_cmds), "mapped commands mismatch")
    chk.check(xs["bcs_commands_mapped"] == sum(e["family"] == "BCS" for e in mapped_cmds), "mapped BCS commands mismatch")
    chk.check(xs["cbs_commands_mapped"] == sum(e["family"] == "CBS" for e in mapped_cmds), "mapped CBS commands mismatch")
    chk.check(xs["conditions_mapped"] == len(mapped_conds), "mapped conditions mismatch")
    chk.check(xs["bcs_conditions_mapped"] == sum(e["family"] == "BCS" for e in mapped_conds), "mapped BCS conditions mismatch")
    chk.check(xs["cbs_conditions_mapped"] == sum(e["family"] == "CBS" for e in mapped_conds), "mapped CBS conditions mismatch")
    chk.check(xs["native_classes_missing_from_schema"] == len(missing_cmds) + len(missing_conds),
              "missing-from-schema total mismatch")
    chk.check(sorted(xs["commands_missing_from_schema"]) == missing_cmds, "missing commands list mismatch")
    chk.check(sorted(xs["conditions_missing_from_schema"]) == missing_conds, "missing conditions list mismatch")

    # schema classes not accounted for by native classes + bp unknowns + CBS_ScriptAsset
    non_native = sorted(set(schema_classes) - set(native))
    expected_non_native = sorted([b["name"] for b in d["bp_unknown"]] + ["CBS_ScriptAsset"])
    chk.check(non_native == expected_non_native, "schema non-native classes mismatch",
              f"actual={non_native}")
    chk.check(xs["schema_only_classes"] == [], "schema_only_classes not empty")

    # decoded scripts: counts via exports
    assets = decoded["assets"]
    export_counts = Counter()
    exports_total = 0
    runscript_total = 0
    runscript_targets = []
    asset_paths = {a["asset_path"] for a in assets}
    missing_targets = []
    for asset in assets:
        for ex in asset["exports"]:
            exports_total += 1
            export_counts[ex["class_name"]] += 1
            if ex["class_name"] == "CBS_Command_RunScript":
                runscript_total += 1
                target = None
                for prop in ex.get("properties", []):
                    if prop.get("name") == "Script":
                        val = prop.get("value") or {}
                        inst = val.get("instanced_struct") if isinstance(val, dict) else None
                        props = (inst or {}).get("properties") if isinstance(inst, dict) else None
                        if isinstance(props, dict):
                            target = props.get("Path")
                if target:
                    runscript_targets.append((asset["asset_path"], ex["export_index"], ex["name"], target))
                    base = target.split(".")[0]
                    if base not in asset_paths:
                        missing_targets.append((asset["asset_path"], ex["export_index"], ex["name"], target))

    chk.check(len(assets) == 126, "decoded assets != 126", str(len(assets)))
    chk.check(exports_total == 6547, "decoded exports != 6547", str(exports_total))
    xd = xref["decoded_scripts"]
    chk.check(xd["assets"] == len(assets), "xref decoded assets mismatch")
    chk.check(xd["exports_total"] == exports_total, "xref decoded exports mismatch")
    chk.check(xd["distinct_classes_in_exports"] == len(export_counts), "xref distinct classes mismatch",
              f"{xd['distinct_classes_in_exports']} vs {len(export_counts)}")
    for e in commands + conditions:
        chk.check(e["decoded_exports"] == export_counts.get(e["name"], 0),
                  f"decoded_exports mismatch for {e['name']}",
                  f"json={e['decoded_exports']} actual={export_counts.get(e['name'], 0)}")
    for b in d["bp_unknown"]:
        chk.check(b.get("decoded_exports", 0) == export_counts.get(b["name"], 0),
                  f"bp_unknown decoded_exports mismatch {b['name']}")
    missing_export_sum = sum(export_counts.get(n, 0) for n in missing_cmds + missing_conds)
    chk.check(missing_export_sum == 0, "missing-from-schema classes have decoded exports", str(missing_export_sum))
    chk.check(xs["missing_classes_decoded_exports_total"] == missing_export_sum,
              "missing_classes_decoded_exports_total mismatch")

    cmd_names = {e["name"] for e in commands}
    cond_names = {e["name"] for e in conditions}
    mapped_cmd_exports = sum(v for k, v in export_counts.items() if k in cmd_names and schema_classes.get(k, {}).get("mapped"))
    # mapped command exports per xref definition likely includes all classes mapped as commands; compute from mapped schema classes
    mapped_cmd_set = {e["name"] for e in commands if e["in_schema"]}
    mapped_cond_set = {e["name"] for e in conditions if e["in_schema"]}
    mapped_cmd_exports = sum(v for k, v in export_counts.items() if k in mapped_cmd_set)
    mapped_cond_exports = sum(v for k, v in export_counts.items() if k in mapped_cond_set)
    bp_exports = sum(v for k, v in export_counts.items() if k in {b["name"] for b in d["bp_unknown"]})
    chk.check(xd["mapped_command_exports"] == mapped_cmd_exports, "mapped_command_exports mismatch",
              f"{xd['mapped_command_exports']} vs {mapped_cmd_exports}")
    chk.check(xd["mapped_condition_exports"] == mapped_cond_exports, "mapped_condition_exports mismatch",
              f"{xd['mapped_condition_exports']} vs {mapped_cond_exports}")
    chk.check(xd["bp_unknown_exports"] == bp_exports, "bp_unknown_exports mismatch",
              f"{xd['bp_unknown_exports']} vs {bp_exports}")
    unused = sorted(n for n in native if export_counts.get(n, 0) == 0)
    chk.check(sorted(xd["native_classes_unused_in_decoded"]) == unused, "unused native list mismatch")
    chk.check(xd["native_classes_unused_count"] == len(unused), "unused native count mismatch")
    chk.check(xd["root_asset_class"] == "CBS_ScriptAsset", "root asset class mismatch")

    # RunScript cross-check
    chk.check(runscript_total == 153, "RunScript export count != 153", str(runscript_total))
    chk.check(xd["runscript"]["total_runscript_exports"] == runscript_total, "xref runscript total mismatch")
    unresolved_ref = xd["runscript"]["unresolved_target_references"]
    chk.check(len(unresolved_ref) == 1 and len(missing_targets) == 1,
              "RunScript unresolved target count != 1",
              f"xref={len(unresolved_ref)} actual={len(missing_targets)}")
    if unresolved_ref and missing_targets:
        r = unresolved_ref[0]
        a, idx, nm, tgt = missing_targets[0]
        chk.check((r["source_asset"], r["export_index"], r["export_name"], r["target_path"]) == (a, idx, nm, tgt),
                  "RunScript unresolved target mismatch", f"xref={r} actual={(a, idx, nm, tgt)}")

    # handler_meta coverage for schema-mapped commands
    handler_classes = handlers.get("classes", {})
    chk.check(xref["handler_meta_source"]["classes"] == len(handler_classes),
              "handler meta class count mismatch", f"{xref['handler_meta_source']['classes']} vs {len(handler_classes)}")

    chk.stat("schema_classes", len(schema_classes))
    chk.stat("schema_mapped_native", len(mapped_cmds) + len(mapped_conds))
    chk.stat("decoded_exports", exports_total)
    chk.stat("runscript_exports", runscript_total)
    chk.stat("unresolved_runscript_targets", len(missing_targets))
    return export_counts, schema_classes, handler_classes


def validate_exe(chk: Checker, exe_path: Path, d: dict):
    if not chk.check(exe_path.exists(), "exe not found", str(exe_path)):
        return
    actual_size = exe_path.stat().st_size
    chk.check(actual_size == EXPECTED_EXE_SIZE, "exe size mismatch", str(actual_size))
    actual_sha = sha256_file(exe_path)
    chk.check(actual_sha == EXPECTED_EXE_SHA256, "exe sha256 mismatch", actual_sha)
    chk.check(d["source"]["exe_sha256"] == actual_sha, "JSON source exe sha256 mismatch")
    chk.check(d["source"]["exe_size"] == actual_size, "JSON source exe size mismatch")

    pe = RawPE(exe_path)
    chk.check(pe.image_base == EXPECTED_IMAGE_BASE, "image base mismatch", hex(pe.image_base))

    slot_ok = 0
    slot_bad = []
    layout_ok = 0
    layout_bad = []
    code_addr_checks = 0
    code_addr_bad = []
    pdata_exact = 0
    pdata_merged = 0
    pdata_overrides = 0
    pdata_leaves = 0
    size_bad = []
    no_pdata = []
    cbs_cmd_tail_ok = 0
    cbs_cmd_tail_bad = []
    cond_tail_standard_ok = 0
    cond_tail_extended_ok = 0
    cond_tail_bad = []
    cond_name_slot_bad = []
    cond_slot85_bad = []

    for group, va_key, size_key in (("commands", "execute_va", "execute_size"),
                                     ("conditions", "evaluate_va", "evaluate_size")):
        for e in d[group]:
            name = e["name"]
            vt = int(e["vtable"], 16)
            slot = int(e["slot84_va"], 16)
            ev = int(e[va_key], 16)
            size = e[size_key]
            got = pe.u64(slot)
            if got == ev:
                slot_ok += 1
            else:
                slot_bad.append((name, hex(got), hex(ev)))
            if group == "commands":
                n_slots = 9 if e["family"] == "BCS" else 8
                want = [pe.u64(vt + 0x2A0 + 8 * i) for i in range(n_slots)]
                have = [int(x, 16) for x in e["slots"]]
                if want == have:
                    layout_ok += 1
                else:
                    layout_bad.append((name, [hex(x) for x in want], [hex(x) for x in have]))
            if group == "commands" and e["family"] == "CBS":
                # CBS commands: 8 methods (slots 84..91) then inline UTF-16 "CBS_" at +0x2e0.
                tail = pe.read(vt + 0x2E0, 8)
                if tail == CBS_COMMAND_MAGIC:
                    cbs_cmd_tail_ok += 1
                else:
                    cbs_cmd_tail_bad.append((name, tail.hex()))
            if group == "conditions":
                # Condition vtables: slot84 evaluate, slot85 helper; inline class
                # name at slot86 (+0x2b0) normally, or (18 BCS classes) a zero
                # qword at slot86 then BCS_ name at slot87 (+0x2b8).
                magic = BCS_MAGIC if e["family"] == "BCS" else CBS_COMMAND_MAGIC
                q86 = pe.read(vt + 0x2B0, 8)
                q87 = pe.read(vt + 0x2B8, 8)
                if q86 == magic:
                    cond_tail_standard_ok += 1
                    actual_name_slot = 86
                elif e["family"] == "BCS" and q86 == b"\0" * 8 and q87 == magic:
                    cond_tail_extended_ok += 1
                    actual_name_slot = 87
                else:
                    actual_name_slot = None
                    cond_tail_bad.append((name, q86.hex(), q87.hex()))
                if e.get("vtable_name_slot") != actual_name_slot:
                    cond_name_slot_bad.append((name, e.get("vtable_name_slot"), actual_name_slot))
                slot85 = pe.u64(vt + 0x2A8)
                if not pe.in_text(slot85):
                    cond_slot85_bad.append((name, hex(slot85)))
            for fld in (va_key, "ctor_va", "registration_func_va", "register_native_va"):
                va = int(e[fld], 16)
                code_addr_checks += 1
                if not pe.in_text(va):
                    code_addr_bad.append((name, fld, hex(va)))
            # Size verification reproducing builder size_info rule.
            if ev in SIZE_OVERRIDES:
                expected, kind = SIZE_OVERRIDES[ev], "override"
                pdata_overrides += 1
            elif pe.pdata_bounds(ev):
                b = pe.pdata_bounds(ev)
                m = pe.pdata_merged_bounds(ev)
                if m[1] > b[1]:
                    expected, kind = m[1] - ev, "merged"
                    pdata_merged += 1
                else:
                    expected, kind = b[1] - b[0], "exact"
                    pdata_exact += 1
            elif ev in LEAF_SIZES:
                expected, kind = LEAF_SIZES[ev], "leaf"
                pdata_leaves += 1
                no_pdata.append((name, hex(ev), size))
            else:
                expected, kind = None, "unknown-no-pdata"
            if expected != size:
                size_bad.append((name, hex(ev), size, expected, kind, e.get("size_basis", "")))

    chk.check(len(slot_bad) == 0, "vtable+0x2a0 slot mismatches vs exe", str(slot_bad[:5]))
    chk.check(len(layout_bad) == 0, "slot layout mismatches vs exe", str(layout_bad[:5]))
    chk.check(len(cbs_cmd_tail_bad) == 0, "CBS command inline 'CBS_' tail mismatches", str(cbs_cmd_tail_bad[:5]))
    chk.check(len(cond_tail_bad) == 0, "condition inline class-name tail mismatches", str(cond_tail_bad[:5]))
    chk.check(len(cond_name_slot_bad) == 0, "condition vtable_name_slot mismatches",
              str(cond_name_slot_bad[:5]))
    chk.check(len(cond_slot85_bad) == 0, "condition slot85 values outside .text", str(cond_slot85_bad[:5]))
    chk.check(len(code_addr_bad) == 0, "code addresses outside .text", str(code_addr_bad[:5]))
    chk.check(len(size_bad) == 0, "handler size mismatches vs PDATA/override/leaf rules", str(size_bad[:5]))

    for e in d["vm_core"]:
        va = int(e["va"], 16)
        code_addr_checks += 1
        if not pe.in_text(va):
            code_addr_bad.append((e["name"], "vm_core.va", hex(va)))
    chk.check(len(code_addr_bad) == 0, "code addresses outside .text (incl vm_core)", str(code_addr_bad[:5]))

    # Vtable base constants in vtable_contract
    vc = d["vtable_contract"]
    for key, fld in (("bcs_base_vtable", "bcs"), ("cbs_base_vtable", "cbs")):
        if key in vc:
            vadr = int(vc[key], 16)
            chk.check(pe.section_for(vadr) is not None, f"{key} not mapped", hex(vadr))

    chk.note(f"exe: size={actual_size} sha256={actual_sha}")
    chk.note(f"exe: pdata entries={len(pe.pdata)} sections={[(s['name'], hex(s['va'])) for s in pe.sections[:4]]}...")
    chk.note(f"exe: vtable+0x2a0 slot checks {slot_ok}/255 ok, slot layout {layout_ok}/255 ok, "
             f"CBS-command tail 'CBS_' {cbs_cmd_tail_ok}/13 ok, condition class-name tail "
             f"{cond_tail_standard_ok + cond_tail_extended_ok}/53 ok "
             f"(slot86={cond_tail_standard_ok}, slot87-with-zero-slot86={cond_tail_extended_ok})")
    chk.note(f"exe: code-address .text checks {code_addr_checks} total, bad={len(code_addr_bad)}")
    total = len(d['commands']) + len(d['conditions'])
    chk.note(f"exe: handler sizes match builder rules {total - len(size_bad)}/{total} "
             f"(pdata-exact={pdata_exact}, merged-group={pdata_merged}, overrides={pdata_overrides}, "
             f"no-pdata leaves={pdata_leaves}); bad={len(size_bad)}")
    for item in size_bad:
        chk.note(f"  size mismatch: {item}")
    chk.stat("slot_checks_ok", slot_ok)
    chk.stat("layout_ok", layout_ok)
    chk.stat("cbs_command_tail_ok", cbs_cmd_tail_ok)
    chk.stat("condition_tail_standard_ok", cond_tail_standard_ok)
    chk.stat("condition_tail_extended_ok", cond_tail_extended_ok)
    chk.stat("pdata_exact_sizes", pdata_exact)
    chk.stat("pdata_merged_sizes", pdata_merged)
    chk.stat("pdata_overrides", pdata_overrides)
    chk.stat("no_pdata_leaf_handlers", pdata_leaves)


def validate_decompiles(chk: Checker, work: Path, d: dict):
    if not work.exists():
        chk.note(f"work dir not present, skipping decompile cross-check: {work}")
        return
    entries = d["commands"] + d["conditions"]
    missing_file = []
    excerpt_mismatch = []
    for e in entries:
        ev = e.get("evidence", {})
        rel = ev.get("file")
        excerpt = ev.get("pseudocode_excerpt", "")
        if not rel:
            missing_file.append((e["name"], "no file field"))
            continue
        p = work / rel
        if not p.exists():
            missing_file.append((e["name"], rel))
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        # Excerpts longer than the stored cap end with
        # "/* ... truncated (...) ... */"; compare the retained prefix.
        prefix = excerpt.split("/* ... truncated", 1)[0]
        if prefix not in text:
            excerpt_mismatch.append((e["name"], rel, len(prefix)))
    chk.check(len(missing_file) == 0, "missing decompile files", str(missing_file[:5]))
    chk.check(len(excerpt_mismatch) == 0, "pseudocode excerpts not found verbatim in decompile files",
              str(excerpt_mismatch[:5]))
    # VM core / helpers evidence file presence as plain files in work dir
    vm_missing = []
    for e in d["vm_core"]:
        ev = e.get("evidence")
        rel = ev.get("file") if isinstance(ev, dict) else (ev if isinstance(ev, str) else None)
        if not rel:
            continue
        if rel.startswith("decomp_"):
            if not (work / rel).exists():
                vm_missing.append((e["name"], rel))
    chk.check(len(vm_missing) == 0, "missing vm_core evidence files", str(vm_missing[:5]))
    chk.note(f"decompiles: handler evidence files {len(entries) - len(missing_file)}/{len(entries)} present; "
             f"excerpt matches {len(entries) - len(excerpt_mismatch)}/{len(entries)}")
    chk.stat("handler_decompiles_checked", len(entries))


def validate_p09_crosscheck(chk: Checker, d: dict, work: Path):
    xr = d["cross_reference"]
    xc = xr.get("p09_exact_cross_check", {})
    chk.check(xc.get("checked") is True, "p09 exact cross-check not recorded in JSON")
    defaults = xr.get("cbs_ctor_defaults_verified", [])
    chk.check(len(defaults) == 6, "cbs_ctor_defaults_verified != 6 entries", str(len(defaults)))
    entries = {e["name"]: e for e in d["commands"] + d["conditions"]}
    for item in defaults:
        ent = entries.get(item.get("class"))
        chk.check(ent is not None and ent.get("ctor_va") == item.get("ctor_va"),
                  f"cbs_ctor_defaults_verified class/ctor mismatch: {item.get('class')}")
    if not xc.get("checked"):
        return
    peer_path = work / "p09_event_vtables_exact.json"
    if not chk.check(peer_path.exists(), "p09 local exact map missing for cross-check", str(peer_path)):
        return
    peer_sha = sha256_file(peer_path)
    chk.check(peer_sha == xc.get("sha256"), "p09 exact map sha256 mismatch",
              f"recorded={xc.get('sha256')} actual={peer_sha}")
    peer = json.loads(peer_path.read_text(encoding="utf-8"))
    checked = vt_ok = exec_ok = s84_ok = 0
    mismatches = []
    for e in d["commands"] + d["conditions"]:
        x = peer.get(e["name"])
        key = "execute_va" if "execute_va" in e else "evaluate_va"
        if not x or not x.get("vtable") or not x.get("execute"):
            mismatches.append(e["name"])
            continue
        checked += 1
        if int(x["vtable"], 16) == int(e["vtable"], 16):
            vt_ok += 1
        if int(x["execute"], 16) == int(e[key], 16):
            exec_ok += 1
        if int(x.get("other_virtuals", {}).get("84", "0x0"), 16) == int(e[key], 16):
            s84_ok += 1
        if not (int(x["vtable"], 16) == int(e["vtable"], 16)
                and int(x["execute"], 16) == int(e[key], 16)):
            mismatches.append(e["name"])
    chk.check(checked == 255, "p09 cross-check class count != 255", str(checked))
    chk.check(vt_ok == 255 and exec_ok == 255 and s84_ok == 255,
              "p09 exact map cross-check mismatches",
              f"vt={vt_ok} exec={exec_ok} slot84={s84_ok}")
    chk.check(len(mismatches) == 0, "p09 cross-check mismatched classes", str(mismatches[:5]))
    for fld, actual in (("classes_in_peer_map", len(peer)),
                        ("p38_native_classes_checked", checked),
                        ("vtable_matches", vt_ok),
                        ("execute_matches", exec_ok),
                        ("slot84_matches", s84_ok),
                        ("mismatches", len(mismatches))):
        chk.check(xc.get(fld) == actual, f"p09 cross-check field {fld} stale",
                  f"recorded={xc.get(fld)} actual={actual}")
    chk.note(f"p09: exact map {xc.get('peer_file', 'peer')} sha256={peer_sha}; "
             f"checked={checked} vtable={vt_ok} execute={exec_ok} slot84={s84_ok} mismatches={len(mismatches)}")
    chk.stat("p09_crosscheck_ok", min(vt_ok, exec_ok, s84_ok))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", default=str(Path(__file__).resolve().parents[2]),
                    help="repository root (default: inferred)")
    ap.add_argument("--exe", default=DEFAULT_EXE, help="original shipping exe path")
    ap.add_argument("--work", default="", help="p38 work directory (decompiled .c sets)")
    ap.add_argument("--no-exe", action="store_true", help="skip original exe byte verification")
    args = ap.parse_args(argv)

    repo = Path(args.repo).resolve()
    jpath = repo / "analysis/rev/eventscript_vm_functions.json"
    dpath = repo / "docs/rev/eventscript_vm_dossier.md"
    chk = Checker()
    if not chk.check(jpath.exists(), "missing JSON deliverable", str(jpath)):
        return chk.finish()
    if not chk.check(dpath.exists(), "missing dossier deliverable", str(dpath)):
        return chk.finish()
    raw = jpath.read_bytes()
    d = json.loads(raw.decode("utf-8"))
    json_sha = hashlib.sha256(raw).hexdigest()
    chk.note(f"json: {len(raw)} bytes sha256={json_sha}")
    chk.note(f"dossier: {dpath.stat().st_size} bytes sha256={sha256_file(dpath)}")
    chk.check(len(raw) == 1031711, "JSON byte size changed from dossier-recorded 1031711", str(len(raw)))
    chk.check(json_sha == "133ef358bcb201cd04e447fd3ce2d0f476ec4ceaedfdcc2ef7f55b2eac1a2d99",
              "JSON sha256 differs from dossier-recorded hash")

    # Dossier must link/reference the JSON deliverable.
    dossier_text = dpath.read_text(encoding="utf-8", errors="replace")
    for needle in ("analysis/rev/eventscript_vm_functions.json", "dgps4.eventscript_vm_functions/1",
                   "U1_bp_unknown_commands", "Summary"):
        chk.check(needle in dossier_text, f"dossier missing reference marker {needle!r}")
    m = re.search(r"eventscript_vm_functions\.json` \(schema `([^`]+)`, sha256 `([0-9a-f]{64})`\)",
                  dossier_text[:1500])
    chk.check(bool(m) and m.group(1) == SCHEMA_ID and m.group(2) == json_sha,
              "dossier header JSON hash/schema does not match actual JSON",
              m.groups() if m else "header regex not found")

    validate_structure(chk, d)
    validate_inputs(chk, repo, d)
    work = Path(args.work) if args.work else Path(r"C:\dgps4-a7\work\p38")
    validate_p09_crosscheck(chk, d, work)
    validate_decompiles(chk, work, d)
    if not args.no_exe:
        exe = Path(args.exe)
        if exe.exists():
            validate_exe(chk, exe, d)
        else:
            chk.note(f"exe not present, skipping byte verification: {exe}")
    return chk.finish()


if __name__ == "__main__":
    sys.exit(main())
