#!/usr/bin/env python3
"""p41 agent-40 probe: stool branch, RunScript graph, loc keys, native RunScript semantics.

Deterministic, stdlib-only evidence generator for the p41 helper slice:
  * verifies the shipping exe identity and the decoded EventScript input hashes;
  * rebuilds the exact CS_Serach_ConfirmFinishSearch IF / Switch tree;
  * computes the complete CBS_Command_RunScript reference graph across all
    126 decoded CBS_ScriptAsset packages and lists unresolved targets;
  * maps EVENT_060 / EVENT_070 inbound and outbound edges and localization keys;
  * pins native RunScript failure/continuation semantics and the DemoBuild stub
    with raw instructions, vtable pointers, format strings and direct targets;
  * streams the shipping exe + Content/Paks for ASCII / UTF-16LE token counts.

Usage (from the repo root):
  python tools/rev/p41_agent40_stool_probe.py                 # write analysis/rev/p41_agent40_stool_branch.json
  python tools/rev/p41_agent40_stool_probe.py --check         # verify invariants + exact artifact match
  python tools/rev/p41_agent40_stool_probe.py --original-root C:/dgps4-cache/original
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import json
import mmap
import struct
import sys
from pathlib import Path

SCHEMA = "dgps4.p41_agent40_stool_branch/1"

EXE_REL = Path("PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe")
PAKS_REL = Path("PUKEY_GODDESS_SHOT_TRICK/Content/Paks")
EXE_SIZE = 151393064
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"

STOOL = "/Game/Bacchus/EventScript/Search/CS_Serach_ConfirmFinishSearch"
EVENT_060_01 = "/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_01"
EVENT_070_00 = "/Game/Bacchus/EventScript/Event/EVENT_070/CS_EVENT_070_00"
EVENT_070_01 = "/Game/Bacchus/EventScript/Event/EVENT_070/CS_EVENT_070_01"
MISSING_060_00 = "/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00"

CONTROL_KEYS = ("Conditions", "ThenCommands", "ElseCommands", "Commands", "Cases", "SubCommands")
LOC_PREFIXES = ("EVE_060", "EVE_070", "SYS_BAR_FAMROOM_STOOL")
SCAN_TOKENS = (
    "CS_EVENT_060_00",
    "CS_EVENT_060_01",
    "CS_Serach_ConfirmFinishSearch",
    "CS_EVENT_070_00",
    "CS_EVENT_070_01",
    "SYS_BAR_FAMROOM_STOOL",
)

# Raw instructions / data pinned in the shipping exe (VA, length, expected hex).
CODE_ANCHORS = (
    ("runscript_method_entry", 0x14448EB60, 16, "405553415441554156488bec4881ec80",
     "CBS_Command_RunScript::Execute (vtable slot 84) prologue"),
    ("runscript_resolve_asset_call", 0x14448EB94, 5, "e8f757ffff",
     "call 0x144484390(&this->Script@+0x80, this, CBS_ScriptAsset)"),
    ("runscript_resolve_asset_test", 0x14448EB9C, 3, "4885c0",
     "test rax, rax after Script asset resolution"),
    ("runscript_resolve_null_je", 0x14448EB9F, 6, "0f84f6030000",
     "je 0x14448ef9b (missing/unresolvable asset failure path)"),
    ("runscript_compile_validate_call", 0x14448EBF1, 5, "e83a91ffff",
     "call 0x144487d30(asset, &diag): compiled cache validation"),
    ("runscript_compile_validate_test", 0x14448EBF6, 2, "84c0",
     "test al, al after compiled cache validation"),
    ("runscript_compile_validate_jne", 0x14448EBF8, 2, "7535",
     "jne 0x14448ec2f (continue when compiled)"),
    ("runscript_not_compiled_xor_bl", 0x14448EC28, 7, "32dbe93b030000",
     "xor bl, bl; jmp 0x14448ef6a (returns false)"),
    ("runscript_reentrant_msg_ref", 0x14448ED21, 7, "488d1588d60d03",
     "lea rdx, [rip+...] -> 'already running further up the call chain'"),
    ("runscript_started_run_msg_ref", 0x14448ED4F, 7, "488d15dad60d03",
     "lea rdx, [rip+...] -> 'the one that started this run'"),
    ("runscript_depth_msg_ref", 0x14448ED96, 7, "488d1503d70d03",
     "lea rdx, [rip+...] -> nested script depth limit message"),
    ("runscript_guard_xor_bl", 0x14448EDB4, 7, "32dbe9a1010000",
     "xor bl, bl; jmp 0x14448ef5c (failure returns false, skips setup)"),
    ("runscript_subcommands_lookup", 0x14448EF2C, 7, "41b9010000004c",
     "success-only SubCommands property lookup argument setup"),
    ("runscript_subcommands_callback_call", 0x14448EF4D, 5, "e80e7fffff",
     "call 0x144486e60(this, SubCommands); reached only on success path"),
    ("runscript_unresolved_msg_ref", 0x14448EF9B, 7, "488d156ed30d03",
     "lea rdx, [rip+...] -> 'the script asset could not be resolved'"),
    ("runscript_unresolved_return_false", 0x14448EFB9, 2, "32c0",
     "xor al, al; return false after unresolvable asset"),
    ("engine_fetch_next_cmd", 0x14448B800, 16, "418d45018947e0488b024a8b3ce84885",
     "increment frame command index and fetch next command pointer"),
    ("engine_vtable_slot84_call", 0x14448B9C5, 12, "488b07488bcfff90a0020000",
     "mov rax,[rdi]; mov rcx,rdi; call qword ptr [rax+0x2a0] (Execute)"),
    ("engine_slot84_false_test", 0x14448BA25, 10, "84d2751b458bce458bc7",
     "test dl,dl; jne success-state path; else prepare 0x14448a1d0"),
    ("engine_slot84_false_call_finalize", 0x14448BA35, 10, "e896e7ffff84c00f8487",
     "call 0x14448a1d0(ctx, cmd, epoch, version) after Execute returns false"),
    ("engine_finalize_result_test", 0x14448BA3A, 10, "84c00f8487feffffeb12",
     "test al,al; je 0x14448b8c9 (abort); jmp 0x14448ba56"),
    ("engine_finalize_success_state", 0x14448BA44, 16, "80be33010000000f94c0fec088861001",
     "set engine state (2 if +0x133==0 else 1) on Execute==true"),
    ("engine_require_running_state", 0x14448BA56, 12, "80be10010000010f8566feff",
     "cmp byte [rsi+0x110],1; jne abort"),
    ("engine_return_true", 0x14448BA70, 9, "40b701e954feffffcc",
     "mov dil,1; jmp return (returns true to outer driver)"),
    ("finalize_mark_cmd_completed", 0x14448A260, 9, "c6464c01e8a7c0ffff",
     "mov byte [rsi+0x4c],1; call 0x144486310(cmd)"),
    ("finalize_clear_current_cmd", 0x14448A269, 10, "48c787c8000000000000",
     "mov qword [rdi+0xc8],0 (current command cleared)"),
    ("finalize_set_state_running", 0x14448A27B, 7, "c6871001000001",
     "mov byte [rdi+0x110],1 (engine state=running)"),
    ("finalize_return_true", 0x14448A2D0, 2, "b001",
     "mov al,1; return true to engine"),
    ("outer_driver_loop_cond", 0x144488BF7, 12, "80bf1001000001750c488bcf",
     "cmp byte [rdi+0x110],1; jne exit; mov rcx,rdi"),
    ("outer_driver_loop_call", 0x144488C03, 5, "e8c8260000",
     "call 0x14448b2d0 (step engine)"),
    ("outer_driver_loop_jne", 0x144488C0A, 2, "75eb",
     "jne 0x144488bf7 (loop while engine step returns true)"),
    ("compile_check_entry", 0x144487D30, 16, "4883ec28488bc28b514085d27f1b4885",
     "compiled cache validation entry: reads dword [asset+0x40]"),
    ("compile_never_msg_ref", 0x144487D43, 7, "488d1536440e03",
     "lea rdx, [rip+...] -> 'The script has never been compiled'"),
    ("compile_stale_msg_ref", 0x144487D63, 7, "488d1566440e03",
     "lea rdx, [rip+...] -> 'The compiled command cache is stale'"),
    ("demobuild_wrapper_jmp", 0x144D90F80, 5, "e9fbf66eff",
     "BCS_ChobiCondition_DemoBuild slot84 wrapper: jmp 0x144480680"),
    ("demobuild_stub", 0x144480680, 4, "32c0c3cc",
     "DemoBuild predicate body: xor al,al; ret; int3 padding (always false)"),
)

# Direct call/jmp target checks: name, VA, kind, expected target.
DIRECT_TARGETS = (
    ("runscript_resolve_asset_call", "rel32_call", 0x144484390),
    ("runscript_resolve_null_je", "rel32_jcc", 0x14448EF9B),
    ("runscript_compile_validate_call", "rel32_call", 0x144487D30),
    ("runscript_compile_validate_jne", "rel8_jcc", 0x14448EC2F),
    ("runscript_not_compiled_xor_bl", None, None),
    ("runscript_guard_xor_bl", None, None),
    ("runscript_subcommands_callback_call", "rel32_call", 0x144486E60),
    ("runscript_unresolved_return_false", None, None),
    ("engine_vtable_slot84_call", None, None),
    ("engine_slot84_false_call_finalize", "rel32_call", 0x14448A1D0),
    ("engine_finalize_result_test", None, None),
    ("engine_require_running_state", None, None),
    ("outer_driver_loop_call", "rel32_call", 0x14448B2D0),
    ("outer_driver_loop_jne", "rel8_jcc", 0x144488BF7),
    ("finalize_mark_cmd_completed", None, None),
    ("finalize_set_state_running", None, None),
    ("demobuild_wrapper_jmp", "rel32_jmp", 0x144480680),
)

# RIP-relative LEA string references: name, site VA, target VA, encoding, exact text.
STRING_REFS = (
    ("runscript_unresolved_message", 0x14448EF9B, 0x14756C310, "utf-16le",
     "the script asset could not be resolved"),
    ("runscript_not_compiled_format", 0x14448EC05, 0x14756C360, "utf-16le",
     "the target script is not compiled: %s"),
    ("runscript_reentrant_message", 0x14448ED21, 0x14756C3B0, "utf-16le",
     "the target script is already running further up the call chain"),
    ("runscript_started_run_message", 0x14448ED4F, 0x14756C430, "utf-16le",
     "the target script is the one that started this run"),
    ("runscript_depth_format", 0x14448ED96, 0x14756C4A0, "utf-16le",
     "the nested script depth limit of %d was reached"),
    ("compile_never_message", 0x144487D43, 0x14756C180, "utf-16le",
     "The script has never been compiled"),
    ("compile_stale_message", 0x144487D63, 0x14756C1D0, "utf-16le",
     "The compiled command cache is stale"),
    ("runscript_debug_label_format", 0x14448EB2E, 0x14756C2F0, "utf-16le",
     "RunScript %s"),
    ("subcommands_property_name", 0x14448EF32, 0x147560120, "ascii",
     "SubCommands"),
)

# Fixed data pointers verified in .rdata.
DATA_POINTERS = (
    ("runscript_vtable_slot90_debug_label", 0x147564408 + 90 * 8, 0x14448EAE0,
     "vtable slot 90 -> RunScript %s debug label"),
    ("runscript_vtable_slot84_execute", 0x147564408 + 84 * 8, 0x14448EB60,
     "vtable slot 84 -> Execute / unresolved-target guard"),
    ("demobuild_vtable_slot84_predicate", 0x1478963F0 + 84 * 8, 0x144D90F80,
     "DemoBuild condition vtable slot 84 -> jmp 0x144480680"),
)

VSTRING_CHECKS = (
    ("runscript_vtable_class_name", 0x1475646E8, "utf-16le", "CBS_Command_RunScript"),
    ("demobuild_vtable_class_name", 0x1478966A0, "utf-16le", "BCS_ChobiCondition_DemoBuild"),
)


class ProbeError(RuntimeError):
    pass


def require(cond: bool, msg: str) -> None:
    if not cond:
        raise ProbeError(msg)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class PEImage:
    """Minimal PE64 section reader for VA -> file offset and raw slices."""

    def __init__(self, path: Path):
        self.path = path
        self.size = path.stat().st_size
        self._f = path.open("rb")
        self._mm = mmap.mmap(self._f.fileno(), 0, access=mmap.ACCESS_READ)
        mm = self._mm
        require(mm[:2] == b"MZ", "exe is not MZ")
        pe_off = struct.unpack_from("<I", mm, 0x3C)[0]
        require(mm[pe_off:pe_off + 4] == b"PE\0\0", "exe has no PE signature")
        coff = pe_off + 4
        machine, nsec, _ts, _sym, _nsym, opt_size, chars = struct.unpack_from("<HHIIIHH", mm, coff)
        require(machine == 0x8664, f"unexpected PE machine {machine:#x}")
        opt = coff + 20
        magic = struct.unpack_from("<H", mm, opt)[0]
        require(magic == 0x20B, f"unexpected PE optional magic {magic:#x}")
        self.image_base = struct.unpack_from("<Q", mm, opt + 24)[0]
        self.sections = []
        sec_off = opt + opt_size
        for i in range(nsec):
            off = sec_off + i * 40
            raw_name = mm[off:off + 8].split(b"\0", 1)[0]
            name = raw_name.decode("ascii", "replace")
            vsize, va, rsize, rptr = struct.unpack_from("<IIII", mm, off + 8)
            self.sections.append({
                "name": name,
                "virtual_size": vsize,
                "va": self.image_base + va,
                "raw_size": rsize,
                "raw_ptr": rptr,
            })

    def close(self) -> None:
        try:
            self._mm.close()
        finally:
            self._f.close()

    def _section_for(self, va: int) -> dict:
        for sec in self.sections:
            start = sec["va"]
            span = max(sec["virtual_size"], sec["raw_size"])
            if start <= va < start + span:
                return sec
        raise ProbeError(f"VA {va:#x} is outside all PE sections")

    def read(self, va: int, length: int) -> bytes:
        sec = self._section_for(va)
        delta = va - sec["va"]
        if delta + length > sec["raw_size"]:
            raise ProbeError(f"VA range {va:#x}+{length:#x} has no backing file bytes")
        off = sec["raw_ptr"] + delta
        return bytes(self._mm[off:off + length])

    def qword(self, va: int) -> int:
        return struct.unpack("<Q", self.read(va, 8))[0]


def prop_map(export: dict) -> dict:
    return {p["name"]: p.get("value") for p in export.get("properties", [])}


def package_ref_to_index(ref: dict) -> int:
    require(isinstance(ref, dict) and "package_index" in ref, f"bad export reference {ref!r}")
    return int(ref["package_index"]) - 1  # package_index is 1-based; export_index is 0-based


def build_tree(asset: dict, export_index: int, seen: set | None = None) -> dict:
    """Expand an export and its control-property reference arrays into a full tree."""
    if seen is None:
        seen = set()
    require(export_index not in seen, f"cycle at export {export_index} in {asset['asset_path']}")
    seen = set(seen)
    seen.add(export_index)
    by_index = {e["export_index"]: e for e in asset["exports"]}
    export = by_index[export_index]
    node = {
        "export_index": export["export_index"],
        "package_index": export["export_index"] + 1,
        "name": export["name"],
        "class_name": export["class_name"],
        "outer_export_index": export.get("outer_export_index"),
        "properties": {},
    }
    for prop in export.get("properties", []):
        name = prop["name"]
        value = prop.get("value")
        if name in CONTROL_KEYS and isinstance(value, list):
            node["properties"][name] = [
                build_tree(asset, package_ref_to_index(ref), seen) for ref in value
            ]
        else:
            node["properties"][name] = value
    return node


def tree_only_properties(node: dict) -> dict:
    """Drop nested control arrays to produce a compact summary copy."""
    props = {}
    for k, v in node.get("properties", {}).items():
        if k in CONTROL_KEYS and isinstance(v, list):
            continue
        props[k] = v
    out = {
        "export_index": node["export_index"],
        "package_index": node["package_index"],
        "name": node["name"],
        "class_name": node["class_name"],
        "properties": props,
    }
    return out


def walk_tree_summary(node: dict, path: str = "", depth: int = 0) -> list[dict]:
    """Flatten a tree into pre-order entries with branch paths; comments are skipped."""
    rows = []
    entry = tree_only_properties(node)
    entry["path"] = path or "root"
    entry["depth"] = depth
    if node["class_name"] != "CBS_Command_Comment":
        rows.append(entry)
    for key in CONTROL_KEYS:
        children = node.get("properties", {}).get(key)
        if isinstance(children, list):
            for idx, child in enumerate(children):
                child_path = f"{path}.{key}[{idx}]" if path else f"{key}[{idx}]"
                rows.extend(walk_tree_summary(child, child_path, depth + 1))
    return rows


def census_asset(asset: dict) -> dict:
    c = collections.Counter(e["class_name"] for e in asset["exports"])
    return dict(sorted(c.items()))


def iter_loc_key_hits(obj, target_key: str, trail: str = ""):
    """Yield (property path, value) for decoded FText dicts / string choices matching key."""
    if isinstance(obj, dict):
        if obj.get("key") == target_key:
            yield trail, obj.get("key")
            return
        for k, v in obj.items():
            yield from iter_loc_key_hits(v, target_key, f"{trail}/{k}" if trail else k)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from iter_loc_key_hits(v, target_key, f"{trail}[{i}]")
    elif isinstance(obj, str) and obj == target_key:
        yield trail, obj


def dump_json(data: dict) -> bytes:
    return (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def parse_loc_ref_text(image: PEImage, va: int, encoding: str) -> str:
    raw = image.read(va, 512)
    if encoding == "utf-16le":
        text = raw.decode("utf-16le", "replace").split("\0", 1)[0]
    else:
        text = raw.split(b"\0", 1)[0].decode("ascii", "replace")
    return text


def scan_file_tokens(path: Path, tokens: tuple[str, ...]) -> dict:
    patterns = []
    for token in tokens:
        patterns.append((token, "ascii", token.encode("ascii")))
        patterns.append((token, "utf16le", token.encode("utf-16le")))
    counts = {token: {"ascii": 0, "utf16le": 0} for token in tokens}
    max_pat = max(len(p) for _, _, p in patterns)
    tail = b""
    with path.open("rb") as f:
        while True:
            chunk = f.read(8 * 1024 * 1024)
            if not chunk:
                break
            buf = tail + chunk
            for token, enc, pat in patterns:
                counts[token][enc] += buf.count(pat)
            tail = buf[-(max_pat - 1):]
    return counts


def build_report(repo_root: Path, original_root: Path) -> tuple[dict, list[str]]:
    """Compute the full evidence document and invariant summaries."""
    errors: list[str] = []

    def check(cond: bool, msg: str) -> None:
        if not cond:
            errors.append(msg)

    game_dir = original_root / "PUKEY_GODDESS_SHOT_TRICK"
    exe_path = original_root / EXE_REL
    paks_dir = original_root / PAKS_REL
    require(exe_path.is_file(), f"missing original exe: {exe_path}")
    require(paks_dir.is_dir(), f"missing Paks directory: {paks_dir}")

    dec_path = repo_root / "analysis/gameplay/event_scripts_decoded.json"
    inv_path = repo_root / "analysis/gameplay/event_scripts.json"
    classes_path = repo_root / "analysis/gameplay/classes.json"
    engine_path = repo_root / "analysis/metadata/engine.json"
    search_mode_path = repo_root / "analysis/gameplay/search_mode.json"
    loc_long_path = repo_root / "analysis/text/extracted/localization_long.json"
    loc_map_path = repo_root / "analysis/text/localization_map.json"
    for p in (dec_path, inv_path, classes_path, engine_path, search_mode_path, loc_long_path, loc_map_path):
        require(p.is_file(), f"missing repo input: {p}")

    decoded = json.loads(dec_path.read_text(encoding="utf-8"))
    inventory = json.loads(inv_path.read_text(encoding="utf-8"))
    classes = json.loads(classes_path.read_text(encoding="utf-8"))
    engine = json.loads(engine_path.read_text(encoding="utf-8"))
    search_mode = json.loads(search_mode_path.read_text(encoding="utf-8"))
    loc_long = json.loads(loc_long_path.read_text(encoding="utf-8"))
    loc_map = json.loads(loc_map_path.read_text(encoding="utf-8"))

    exe_size = exe_path.stat().st_size
    exe_sha = sha256_file(exe_path)
    check(exe_size == EXE_SIZE, f"exe size {exe_size} != {EXE_SIZE}")
    check(exe_sha == EXE_SHA256, f"exe sha256 {exe_sha} != {EXE_SHA256}")

    assets_list = decoded["assets"]
    assets = {a["asset_path"]: a for a in assets_list}
    check(len(assets_list) == 126, f"decoded assets {len(assets_list)} != 126")
    check(len(assets) == 126, "decoded asset paths are not unique")
    check(decoded["counts"]["exports_total"] == 6547, "decoded exports_total != 6547")
    check(decoded["counts"]["exports_failed"] == 0, "decoded exports_failed != 0")
    require(STOOL in assets, "stool asset missing from decoded data")

    # ------------------------------------------------------------------
    # 1. Exact stool branch switch tree.
    # ------------------------------------------------------------------
    stool_asset = assets[STOOL]
    stool_by_index = {e["export_index"]: e for e in stool_asset["exports"]}
    stool_root = stool_by_index[stool_asset["root_export_index"]]
    root_props = prop_map(stool_root)
    root_cmd_refs = root_props.get("Commands", [])
    root_cmd_indices = [int(r["package_index"]) - 1 for r in root_cmd_refs]
    stool_tree = [build_tree(stool_asset, idx) for idx in root_cmd_indices]
    if_node = next(n for n in stool_tree if n["class_name"] == "CBS_Command_If")
    if_props = if_node["properties"]
    else_list = if_props["ElseCommands"]
    switch_node = next(n for n in else_list if n["class_name"] == "CBS_Command_Switch")
    cases = []
    for idx, case in enumerate(switch_node["properties"]["Cases"]):
        conds = case["properties"].get("Conditions", [])
        cmds = case["properties"].get("Commands", [])
        run_cmds = [c for c in cmds if c["class_name"] == "CBS_Command_RunScript"]
        require(len(run_cmds) <= 1, f"case {idx} has multiple RunScript commands")
        target = None
        if run_cmds:
            script_val = run_cmds[0]["properties"].get("Script", {})
            target = script_val.get("instanced_struct", {}).get("properties", {}).get("Path")
        cases.append({
            "case_index": idx,
            "export_index": case["export_index"],
            "name": case["name"],
            "conditions": conds,
            "commands": cmds,
            "runscript_export_index": run_cmds[0]["export_index"] if run_cmds else None,
            "runscript_target": target,
            "runscript_target_package": target.split(".", 1)[0] if target else None,
            "runscript_target_present": (target.split(".", 1)[0] in assets) if target else None,
        })

    stool_asset_json = {
        "asset_path": STOOL,
        "typo_note": "Original cooked package/name is 'CS_Serach_ConfirmFinishSearch' (Serach), not 'CS_Search_...'.",
        "root_export_index": stool_asset["root_export_index"],
        "export_count": len(stool_asset["exports"]),
        "execution_order_export_indices": stool_asset["execution_order_export_indices"],
        "execution_order_names": stool_asset["execution_order_names"],
        "class_census": census_asset(stool_asset),
        "root_command_refs": root_cmd_refs,
        "root_command_export_indices": root_cmd_indices,
        "root_commands": stool_tree,
        "if_node": if_node,
        "switch_cases": cases,
    }

    # ------------------------------------------------------------------
    # 2. Complete RunScript graph across all decoded assets.
    # ------------------------------------------------------------------
    edges = []
    for asset in assets_list:
        for export in asset["exports"]:
            if export["class_name"] != "CBS_Command_RunScript":
                continue
            props = prop_map(export)
            script_val = props.get("Script")
            require(isinstance(script_val, dict), f"RunScript export {export['export_index']} in {asset['asset_path']} lacks Script")
            raw_path = script_val.get("instanced_struct", {}).get("properties", {}).get("Path")
            require(isinstance(raw_path, str) and raw_path, f"RunScript export lacks Script.Path: {asset['asset_path']}#{export['export_index']}")
            package = raw_path.split(".", 1)[0]
            edges.append({
                "from_asset": asset["asset_path"],
                "export_index": export["export_index"],
                "export_name": export["name"],
                "target_path": raw_path,
                "target_package": package,
                "target_present": package in assets,
            })
    edges.sort(key=lambda e: (e["from_asset"], e["export_index"]))
    target_packages = sorted({e["target_package"] for e in edges})
    missing_targets = sorted({e["target_package"] for e in edges if not e["target_present"]})
    owning_assets = sorted({e["from_asset"] for e in edges})

    inbound = collections.defaultdict(list)
    outbound = collections.defaultdict(list)
    for edge in edges:
        outbound[edge["from_asset"]].append({
            "export_index": edge["export_index"],
            "export_name": edge["export_name"],
            "target_package": edge["target_package"],
            "target_path": edge["target_path"],
            "target_present": edge["target_present"],
        })
        inbound[edge["target_package"]].append({
            "from_asset": edge["from_asset"],
            "export_index": edge["export_index"],
            "export_name": edge["export_name"],
        })

    def asset_node_edges(path: str) -> dict:
        a = assets.get(path)
        return {
            "asset_path": path,
            "present": a is not None,
            "root_export_index": a["root_export_index"] if a else None,
            "export_count": len(a["exports"]) if a else None,
            "execution_order_export_indices": a["execution_order_export_indices"] if a else None,
            "inbound": inbound.get(path, []),
            "outbound": outbound.get(path, []),
        }

    missing_edge_details = [e for e in edges if not e["target_present"]]
    event_assets_json = {
        "CS_EVENT_060_00": asset_node_edges(MISSING_060_00),
        "CS_EVENT_060_01": asset_node_edges(EVENT_060_01),
        "CS_EVENT_070_00": asset_node_edges(EVENT_070_00),
        "CS_EVENT_070_01": asset_node_edges(EVENT_070_01),
        "CS_Serach_ConfirmFinishSearch": asset_node_edges(STOOL),
    }
    # Full structured runs for present EVENT assets and compact walk for docs.
    event_flows = {}
    for path in (EVENT_060_01, EVENT_070_00, EVENT_070_01):
        a = assets[path]
        by_idx = {e["export_index"]: e for e in a["exports"]}
        root = by_idx[a["root_export_index"]]
        refs = prop_map(root).get("Commands", [])
        tree = [build_tree(a, package_ref_to_index(r)) for r in refs]
        event_flows[path] = {
            "asset_path": path,
            "root_export_index": a["root_export_index"],
            "export_count": len(a["exports"]),
            "execution_order_export_indices": a["execution_order_export_indices"],
            "execution_order_names": a["execution_order_names"],
            "class_census": census_asset(a),
            "inbound": inbound.get(path, []),
            "outbound": outbound.get(path, []),
            "non_comment_nodes": [row for n in tree for row in walk_tree_summary(n)],
        }

    runscript_graph_json = {
        "command_count": len(edges),
        "owning_script_count": len(owning_assets),
        "unique_target_count": len(target_packages),
        "missing_target_count": len(missing_targets),
        "missing_targets": missing_targets,
        "missing_edges": missing_edge_details,
        "owning_assets": owning_assets,
        "target_packages": target_packages,
        "edges": edges,
    }

    # ------------------------------------------------------------------
    # 3. Localization keys for EVENT_060 / EVENT_070 / stool prompt.
    # ------------------------------------------------------------------
    rows = [r for r in loc_long["records"] if any(r["key"].startswith(p) for p in LOC_PREFIXES)]
    loc_keys = sorted({r["key"] for r in rows})
    loc_languages = sorted({r["lang"] for r in rows})
    loc_key_index = loc_map.get("key_index", {})
    loc_keys_json = {}
    for key in loc_keys:
        texts = {r["lang"]: r["text"] for r in sorted(rows, key=lambda r: r["lang"]) if r["key"] == key}
        ref_entry = loc_key_index.get(key, {})
        # Exact decoded-asset occurrences independent of localization_map.
        decoded_hits = []
        for asset in assets_list:
            for export in asset["exports"]:
                for path, _val in iter_loc_key_hits(export.get("properties", []), key):
                    decoded_hits.append({
                        "asset_path": asset["asset_path"],
                        "export_index": export["export_index"],
                        "export_name": export["name"],
                        "class_name": export["class_name"],
                        "property_path": path,
                    })
        loc_keys_json[key] = {
            "table": ref_entry.get("table"),
            "namespace": ref_entry.get("namespace"),
            "ref_count": ref_entry.get("ref_count"),
            "ref_categories": ref_entry.get("ref_categories"),
            "refs": ref_entry.get("refs"),
            "decoded_script_hits": decoded_hits,
            "language_count": len(texts),
            "texts": texts,
        }

    # ------------------------------------------------------------------
    # 4. Native runscript / DemoBuild anchors.
    # ------------------------------------------------------------------
    image = PEImage(exe_path)
    try:
        check(image.image_base == 0x140000000, f"image base {image.image_base:#x} != 0x140000000")
        anchors_json = []
        anchor_by_name = {}
        for name, va, length, expected_hex, desc in CODE_ANCHORS:
            raw = image.read(va, length)
            actual = raw.hex()
            ok = actual == expected_hex
            check(ok, f"anchor {name} @ {va:#x}: {actual} != {expected_hex}")
            entry = {
                "name": name,
                "va": hex(va),
                "length": length,
                "bytes": actual,
                "expected_bytes": expected_hex,
                "match": ok,
                "description": desc,
            }
            anchors_json.append(entry)
            anchor_by_name[name] = (va, raw)

        direct_json = []
        kind_offsets = {
            "rel32_call": (0, 1, 5),
            "rel32_jmp": (0, 1, 5),
            "rel32_jcc": (0, 2, 6),
            "rel8_jcc": (0, 1, 2),
        }
        for name, kind, expected_target in DIRECT_TARGETS:
            va, raw = anchor_by_name[name]
            actual_target = None
            if kind is not None:
                _op, disp_off, instr_len = kind_offsets[kind]
                if kind.startswith("rel32"):
                    disp = struct.unpack_from("<i", raw, disp_off)[0]
                else:
                    disp = struct.unpack_from("<b", raw, disp_off)[0]
                actual_target = va + instr_len + disp
                ok = actual_target == expected_target
                check(ok, f"direct target {name}: {actual_target:#x} != {expected_target:#x}")
            direct_json.append({
                "anchor": name,
                "kind": kind,
                "source_va": hex(va),
                "target_va": hex(actual_target) if actual_target is not None else None,
                "expected_target_va": hex(expected_target) if expected_target is not None else None,
                "match": True if expected_target is None else (actual_target == expected_target),
            })

        strings_json = []
        for name, site_va, target_va, encoding, expected_text in STRING_REFS:
            raw_site = image.read(site_va, 7)
            # All LEA sites here are 7-byte RIP-relative loads: REX 8D /r disp32.
            check(raw_site[1] == 0x8D, f"{name} site {site_va:#x} is not a LEA")
            disp = struct.unpack_from("<i", raw_site, 3)[0]
            resolved = site_va + 7 + disp
            ok_target = resolved == target_va
            check(ok_target, f"{name}: LEA resolves to {resolved:#x} != {target_va:#x}")
            actual_text = parse_loc_ref_text(image, target_va, encoding)
            ok_text = actual_text == expected_text
            check(ok_text, f"{name}: text {actual_text!r} != {expected_text!r}")
            strings_json.append({
                "name": name,
                "referenced_at_va": hex(site_va),
                "site_bytes": raw_site.hex(),
                "resolved_va": hex(resolved),
                "expected_va": hex(target_va),
                "va_match": ok_target,
                "encoding": encoding,
                "text": actual_text,
                "expected_text": expected_text,
                "text_match": ok_text,
            })

        data_pointers_json = []
        for name, ptr_va, expected_value, desc in DATA_POINTERS:
            raw = image.read(ptr_va, 8)
            actual = struct.unpack("<Q", raw)[0]
            ok = actual == expected_value
            check(ok, f"data pointer {name} @ {ptr_va:#x}: {actual:#x} != {expected_value:#x}")
            data_pointers_json.append({
                "name": name,
                "va": hex(ptr_va),
                "raw": raw.hex(),
                "value": hex(actual),
                "expected_value": hex(expected_value),
                "match": ok,
                "description": desc,
            })

        vstrings_json = []
        for name, va, encoding, expected_text in VSTRING_CHECKS:
            raw = image.read(va, max(64, len(expected_text) * 2 + 4))
            if encoding == "utf-16le":
                text = raw.decode("utf-16le", "replace").split("\0", 1)[0]
            else:
                text = raw.split(b"\0", 1)[0].decode("ascii", "replace")
            ok = text == expected_text
            check(ok, f"vtable class string {name} @ {va:#x}: {text!r} != {expected_text!r}")
            vstrings_json.append({
                "name": name,
                "va": hex(va),
                "encoding": encoding,
                "text": text,
                "expected_text": expected_text,
                "match": ok,
            })

        # Pull reflection facts from classes.json and registry values.
        cls_entry = next(
            (c for c in classes["chobiscript_classes"]["classes"] if c["name"] == "CBS_Command_RunScript"),
            None,
        )
        require(cls_entry is not None, "CBS_Command_RunScript missing from classes.json")
        refl = cls_entry["reflection"]
        check(refl["registration_func_va"] == "0x14447c820", "RunScript registration VA mismatch")
        check(refl["record_file_offset"] == "0x755f330", "RunScript record offset mismatch")
        check(refl["class_slot_va"] == "0x148ad2100", "RunScript class slot mismatch")
        reg_va = int(refl["registration_func_va"], 16)
        reg_raw = image.read(reg_va, 16)
        reg_expected = "4c8bdc4883ec7884c90f85a300000048"
        check(reg_raw.hex() == reg_expected, "RunScript registration prologue bytes mismatch")

        demo_entry = next(
            (c for c in classes["native_classes"]["classes"] if c["name"] == "BCS_ChobiCondition_DemoBuild"),
            None,
        )
        require(demo_entry is not None, "DemoBuild condition missing from classes.json")
        demo_refl = demo_entry["reflection"]
        check(demo_refl["registration_func_va"] == "0x144cde7f0", "DemoBuild registration VA mismatch")

        max_depth_raw = engine["configs"]["default_game_ini"]["chobi_script_settings"]["MaxNestedScriptDepth"]
        check(str(max_depth_raw) == "8", f"MaxNestedScriptDepth {max_depth_raw!r} != '8'")

        native_json = {
            "runscript_class": {
                "name": "CBS_Command_RunScript",
                "module": "/Script/ChobiScript",
                "registration_func_va": refl["registration_func_va"],
                "registration_prologue_bytes": reg_raw.hex(),
                "record_file_offset": refl["record_file_offset"],
                "class_slot_va": refl["class_slot_va"],
                "vtable_va": "0x147564408",
                "vtable_class_name_va": "0x1475646e8",
                "vtable_slot84_va": "0x1475646a8",
                "execute_va": "0x14448eb60",
                "vtable_slot90_va": "0x1475646d8",
                "debug_label_va": "0x14448eae0",
            },
            "demobuild_condition": {
                "name": "BCS_ChobiCondition_DemoBuild",
                "registration_func_va": demo_refl["registration_func_va"],
                "vtable_va": "0x1478963f0",
                "vtable_class_name_va": "0x1478966a0",
                "slot84_va": "0x147896690",
                "wrapper_va": "0x144d90f80",
                "stub_va": "0x144480680",
                "stub_bytes": "32c0c3cc",
                "always_returns": False,
            },
            "settings": {
                "section": "configs/default_game_ini/chobi_script_settings",
                "MaxNestedScriptDepth": 8,
            },
            "code_anchors": anchors_json,
            "direct_targets": direct_json,
            "string_references": strings_json,
            "data_pointers": data_pointers_json,
            "vtable_class_strings": vstrings_json,
            "unresolved_target_semantics": {
                "confidence": "high (static instruction-level control-flow trace; independent peer Unicorn vectors confirm DemoBuild false)",
                "trigger_for_CS_EVENT_060_00": [
                    "Command object's Script InstancedStruct (+0x80) contains Path /Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00.CS_EVENT_060_00.",
                    "0x14448eb94 calls 0x144484390(&this+0x80, this, CBS_ScriptAsset) to resolve the target package.",
                    "The package is absent from the 126 decoded CBS_ScriptAsset packages (and raw token scan below), so resolution returns null.",
                    "0x14448eb9c test rax,rax; 0x14448eb9f je 0x14448ef9b constructs the diagnostic 'the script asset could not be resolved' and 0x14448efb9 returns al=0.",
                ],
                "other_false_paths_before_setup": [
                    "Class-cast of resolved asset to CBS_ScriptAsset fails -> same 0x14448ef9b unresolved path -> false.",
                    "0x144487d30 compiled-cache check fails (dword [asset+0x40] <= 0 or != 4) -> false; diagnostics 'The script has never been compiled' / 'The compiled command cache is stale' or 'the target script is not compiled: %s'.",
                    "ActiveInstance chain contains a CBS_Command_RunScript whose target list matches -> false ('already running further up the call chain').",
                    "Outer context started-run target matches -> false ('the one that started this run').",
                    "Nested RunScript ancestor depth >= MaxNestedScriptDepth (default 8; negative clamped to 0) -> false ('the nested script depth limit of %d was reached').",
                ],
                "false_return_dispatch": [
                    "0x14448b9c5..0x14448b9cb calls vtable slot 84 (+0x2a0) -> 0x14448eb60 and receives al=0.",
                    "0x14448ba25 tests dl; on 0 it calls 0x14448a1d0(ctx, cmd, epoch, version) at 0x14448ba35.",
                    "0x14448a260 sets cmd byte [+0x4c]=1 and calls 0x144486310; 0x14448a269 clears ctx current command [+0xc8]=0; 0x14448a27b sets ctx state byte [+0x110]=1; 0x144489b50 is invoked; 0x14448a2d0 returns al=1 when epoch/state remain valid.",
                    "Engine checks returned al at 0x14448ba3a; if true it jumps to 0x14448ba56, sees state==1, sets dil=1 at 0x14448ba70 and returns true.",
                    "Outer driver 0x144488bf7..0x144488c0a loops while state==1 and 0x14448b2d0 returns true; the next iteration fetches the next command at 0x14448b800.",
                    "Failure jumps to 0x14448ef5c/0x14448ef6a never reach the success-only setup at 0x14448edbb or SubCommands registration at 0x14448ef2c/0x14448ef47, so no nested subcommands are scheduled by the failed RunScript.",
                ],
                "outcome": "Missing RunScript target is a non-fatal failed command: Execute returns false, the dispatcher marks the command completed and keeps the script running, and the next sibling command executes. No crash, no redirect, no substitute script.",
                "diagnostic_note": "Failure strings are constructed into temporary FStrings / Printf buffers and freed; no log-sink call is present in 0x14448eb60 in this Shipping binary. The observable contract is return false; whether a stripped log macro was intended is not claimed.",
            },
        }
    finally:
        image.close()

    # ------------------------------------------------------------------
    # 5. Raw token scan over shipping exe and Content/Paks.
    # ------------------------------------------------------------------
    scan_files = [exe_path] + [p for p in sorted(paks_dir.iterdir(), key=lambda x: x.name) if p.is_file()]
    raw_files_json = []
    for path in scan_files:
        counts = scan_file_tokens(path, SCAN_TOKENS)
        raw_files_json.append({
            "path": str(path.relative_to(original_root)).replace("\\", "/"),
            "size": path.stat().st_size,
            "sha256": sha256_file(path),
            "token_counts": counts,
        })
    raw_scan_json = {
        "root": "original PUKEY_GODDESS_SHOT_TRICK (exe + Content/Paks/*)",
        "tokens": list(SCAN_TOKENS),
        "files": raw_files_json,
    }

    # ------------------------------------------------------------------
    # 6. Invariants (also used by --check).
    # ------------------------------------------------------------------
    check(if_node["class_name"] == "CBS_Command_If", "stool root IF not found")
    check(if_node["export_index"] == 43, "stool IF export_index != 43")
    if_conds = if_props["Conditions"]
    check(len(if_conds) == 1 and if_conds[0]["class_name"] == "BCS_ChobiCondition_FamInRoom", "IF condition != FamInRoom")
    then_cmds = if_props["ThenCommands"]
    check(len(then_cmds) == 1 and then_cmds[0]["class_name"] == "BCS_ChobiCommand_ShowBlackBelt", "IF ThenCommands != single ShowBlackBelt")
    prompt_text = then_cmds[0]["properties"].get("Text", {})
    check(prompt_text.get("table_id") == "DA_LocalizeTextData_UI" and prompt_text.get("key") == "SYS_BAR_FAMROOM_STOOL",
          "ShowBlackBelt prompt key mismatch")
    else_non_comments = [n for n in else_list if n["class_name"] != "CBS_Command_Comment"]
    else_classes = [n["class_name"] for n in else_non_comments]
    expected_else_classes = [
        "BCS_ChobiCommand_PlaySE",
        "BCS_ChobiCommand_FadeOut",
        "BCS_ChobiCommand_PreloadClass",
        "BCS_ChobiCommand_SetDepthOfField",
        "BCS_ChobiCommand_PlaySearchFamAnim",
        "BCS_ChobiCommand_ShowSearchFam",
        "BCS_ChobiCommand_SetPlayerLocation",
        "BCS_ChobiCommand_SetPlayerRotation",
        "BCS_ChobiCommand_SetCameraOffset",
        "CBS_Command_Switch",
    ]
    check(else_classes == expected_else_classes, f"IF ElseCommands order mismatch: {else_classes}")
    check(len(else_list) == 18 and len(else_non_comments) == 10, "IF ElseCommands comment/non-comment count mismatch")
    check(stool_asset["execution_order_export_indices"] == [25, 26, 27, 28, 43],
          "stool execution order mismatch")
    check(root_cmd_indices == [25, 26, 27, 28, 43], "stool root command export indices mismatch")
    check(len(cases) == 5, f"switch cases {len(cases)} != 5")
    expected_case_targets = [
        MISSING_060_00,
        "/Game/Bacchus/EventScript/Event/EVENT_040/CS_EVENT_040_00",
        EVENT_070_00,
        "/Game/Bacchus/EventScript/Event/EVENT_120/CS_EVENT_120_00",
        "/Game/Bacchus/EventScript/Search/CS_Search_FamTalk_Normal",
    ]
    for idx, expected_target in enumerate(expected_case_targets):
        check(cases[idx]["runscript_target_package"] == expected_target,
              f"case {idx} target {cases[idx]['runscript_target_package']} != {expected_target}")
    check(cases[0]["runscript_target"] == MISSING_060_00 + ".CS_EVENT_060_00", "case 0 target path mismatch")
    check(cases[0]["runscript_target_present"] is False, "case 0 target should be absent")
    check(cases[1]["runscript_target_present"] is True and
          cases[2]["runscript_target_present"] is True and
          cases[3]["runscript_target_present"] is True and
          cases[4]["runscript_target_present"] is True, "live case target presence mismatch")
    case0_cond_classes = [c["class_name"] for c in cases[0]["conditions"]]
    check(case0_cond_classes == ["BCS_ChobiCondition_DemoBuild", "BCS_ChobiCondition_HasKey"],
          f"case 0 condition order {case0_cond_classes}")
    check(cases[0]["conditions"][1]["properties"].get("KeyItemID") == "KEY_GOLD", "case 0 key != KEY_GOLD")
    check(len(cases[4]["conditions"]) == 0, "case 4 default should have no conditions")

    check(len(edges) == 153, f"RunScript edges {len(edges)} != 153")
    check(len(owning_assets) == 42, f"RunScript owning scripts {len(owning_assets)} != 42")
    check(len(target_packages) == 49, f"RunScript unique targets {len(target_packages)} != 49")
    check(missing_targets == [MISSING_060_00], f"missing RunScript targets {missing_targets}")
    check(len(missing_edge_details) == 1 and
          missing_edge_details[0]["from_asset"] == STOOL and
          missing_edge_details[0]["export_index"] == 44, "missing RunScript edge mismatch")
    check(event_assets_json["CS_EVENT_060_01"]["inbound"] == [{
        "from_asset": EVENT_070_00, "export_index": 43, "export_name": "CBS_Command_RunScript_0"
    }], "CS_EVENT_060_01 inbound mismatch")
    check(event_assets_json["CS_EVENT_060_01"]["outbound"] == [], "CS_EVENT_060_01 outbound should be empty")
    check([(e["from_asset"], e["export_index"]) for e in event_assets_json["CS_EVENT_070_00"]["inbound"]] ==
          [(STOOL, 46)], "CS_EVENT_070_00 inbound mismatch")
    check([(e["export_index"], e["target_package"]) for e in outbound[EVENT_070_00]] ==
          [(43, EVENT_060_01), (44, "/Game/Bacchus/EventScript/Search/CS_Search_BarDrink")],
          "CS_EVENT_070_00 outbound mismatch")
    check(event_assets_json["CS_EVENT_070_01"]["inbound"] == [{
        "from_asset": "/Game/Bacchus/EventScript/Battle/CS_Battle_Start",
        "export_index": 36,
        "export_name": "CBS_Command_RunScript_0",
    }], "CS_EVENT_070_01 inbound mismatch")
    check(event_assets_json["CS_EVENT_070_01"]["outbound"] == [], "CS_EVENT_070_01 outbound should be empty")

    check(loc_keys == [
        "EVE_060_000", "EVE_060_005", "EVE_060_010", "EVE_060_020", "EVE_060_025",
        "EVE_060_030", "EVE_060_040", "EVE_060_050", "EVE_070_000", "EVE_070_010",
        "SYS_BAR_FAMROOM_STOOL",
    ], f"loc keys {loc_keys}")
    check(len(rows) == 165, f"loc rows {len(rows)} != 165")
    check(loc_languages == ["de", "en", "es", "es-419", "fr", "it", "ja", "ko", "pl", "pt-BR", "ru", "th", "tr", "zh-Hans", "zh-Hant"],
          f"loc languages {loc_languages}")
    check(all(v["language_count"] == 15 for v in loc_keys_json.values()), "not every loc key has 15 languages")
    check(loc_keys_json["SYS_BAR_FAMROOM_STOOL"]["refs"] == [STOOL], "stool loc refs mismatch")
    check(len(loc_keys_json["SYS_BAR_FAMROOM_STOOL"]["decoded_script_hits"]) == 1, "stool key decoded hits != 1")
    check(loc_keys_json["EVE_060_000"]["decoded_script_hits"] and
          any(h["asset_path"] == EVENT_070_00 for h in loc_keys_json["EVE_060_000"]["decoded_script_hits"]),
          "EVE_060_000 not referenced by CS_EVENT_070_00")
    for key in ("EVE_060_005", "EVE_060_025"):
        check(loc_keys_json[key]["ref_count"] == 0 and loc_keys_json[key]["decoded_script_hits"] == [],
              f"{key} expected unreferenced")
    for key in ("EVE_060_030", "EVE_060_040"):
        check(loc_keys_json[key]["ref_categories"] == ["Audio/Voice"] and
              loc_keys_json[key]["decoded_script_hits"] == [],
              f"{key} expected Audio/Voice-only")

    # Inventory cross-check: referenced-only package, not an asset entry.
    inv_assets = [a for a in inventory["assets"] if a.get("asset_path") == MISSING_060_00]
    check(inv_assets == [], "CS_EVENT_060_00 unexpectedly present as inventory asset")
    inventory_script_assets = [a for a in inventory["assets"] if a.get("kind") == "event_script"]
    check(len(inventory_script_assets) == 126, f"inventory event_script count {len(inventory_script_assets)}")
    check(inventory["summary"]["cbs_scriptasset_count"] == 126, "inventory cbs_scriptasset_count != 126")
    arc_missing = search_mode["asset_reference_check"]["missing_packages"]
    check(any(m["package"] == MISSING_060_00 and
              m["referenced_by"] == ["script:CS_Serach_ConfirmFinishSearch"] for m in arc_missing),
          "search_mode missing package entry mismatch")

    # Raw token scan invariants.
    file_by_name = {f["path"].rsplit("/", 1)[-1]: f for f in raw_files_json}
    for fname, f in file_by_name.items():
        c = f["token_counts"]["CS_EVENT_060_00"]
        check(c["ascii"] == 0 and c["utf16le"] == 0, f"CS_EVENT_060_00 found in {fname}: {c}")
    check(file_by_name["PUKEY_GODDESS_SHOT_TRICK-Windows.utoc"]["token_counts"]["CS_EVENT_060_01"]["ascii"] == 1,
          "CS_EVENT_060_01 utoc count != 1")
    check(file_by_name["PUKEY_GODDESS_SHOT_TRICK-Windows.utoc"]["token_counts"]["CS_Serach_ConfirmFinishSearch"]["ascii"] == 1,
          "CS_Serach_ConfirmFinishSearch utoc count != 1")
    check(file_by_name["PUKEY_GODDESS_SHOT_TRICK-Windows.ucas"]["token_counts"]["CS_Serach_ConfirmFinishSearch"]["ascii"] == 2,
          "CS_Serach_ConfirmFinishSearch ucas count != 2")
    check(file_by_name["PUKEY_GODDESS_SHOT_TRICK-Windows.utoc"]["token_counts"]["CS_EVENT_070_00"]["ascii"] == 1,
          "CS_EVENT_070_00 utoc count != 1")
    check(file_by_name["PUKEY_GODDESS_SHOT_TRICK-Windows.utoc"]["token_counts"]["CS_EVENT_070_01"]["ascii"] == 1,
          "CS_EVENT_070_01 utoc count != 1")
    for fname in ("PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe",
                  "PUKEY_GODDESS_SHOT_TRICK-Windows.pak",
                  "PUKEY_GODDESS_SHOT_TRICK-Windows.ucas",
                  "PUKEY_GODDESS_SHOT_TRICK-Windows.utoc",
                  "global.ucas", "global.utoc"):
        check(fname in file_by_name, f"scan missing {fname}")

    # ------------------------------------------------------------------
    # 7. Derived port rule.
    # ------------------------------------------------------------------
    port_rule = {
        "confidence": "high for decoded tree, graph, loc keys, DemoBuild stub and RunScript failure dispatch; hypothesis only where explicitly marked",
        "preserve_asset_name_typo": "CS_Serach_ConfirmFinishSearch",
        "stool_branch": {
            "if": {
                "condition": "BCS_ChobiCondition_FamInRoom",
                "then": "ShowBlackBelt(DA_LocalizeTextData_UI:SYS_BAR_FAMROOM_STOOL); no seated sequence and no switch",
                "else": "ordered seated sequence (PlaySE SitDown, FadeOut 0.2, PreloadClass, SetDepthOfField, PlaySearchFamAnim idle, ShowSearchFam, SetPlayerLocation, SetPlayerRotation, SetCameraOffset), then Switch",
            },
            "seated_ordered_prefix": [
                {"export_index": 1, "class": "BCS_ChobiCommand_PlaySE", "detail": "Sound=/Game/Bacchus/Audio/SE/SitDown.SitDown"},
                {"export_index": 0, "class": "BCS_ChobiCommand_FadeOut", "detail": "Duration=0.2"},
                {"export_index": 3, "class": "BCS_ChobiCommand_PreloadClass", "detail": "Class=/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_Start.GA_MainGameState_Start_C"},
                {"export_index": 5, "class": "BCS_ChobiCommand_SetDepthOfField", "detail": "Target=MainGameFam Fstop=0.8 Duration=0.15"},
                {"export_index": 2, "class": "BCS_ChobiCommand_PlaySearchFamAnim", "detail": "Anim=/Game/Bacchus/Gameplay/Character/Fam/Anim/Idle/DA_FamAnim_Idle_A_02.DA_FamAnim_Idle_A_02 Wait=false"},
                {"export_index": 9, "class": "BCS_ChobiCommand_ShowSearchFam", "detail": ""},
                {"export_index": 6, "class": "BCS_ChobiCommand_SetPlayerLocation", "detail": "Location=(0,0,95)"},
                {"export_index": 7, "class": "BCS_ChobiCommand_SetPlayerRotation", "detail": "Rotation=(pitch=0,yaw=-90,roll=0)"},
                {"export_index": 4, "class": "BCS_ChobiCommand_SetCameraOffset", "detail": "Location=(90,-60,10)"},
            ],
            "switch_evaluation_order": [
                {
                    "case": 0,
                    "conditions": ["DemoBuild", "HasKey(KEY_GOLD)"],
                    "target": MISSING_060_00,
                    "reachable_in_shipping": False,
                    "reason": "Case condition list is conjunctive (peer-confirmed generic engine semantics); DemoBuild predicate stub 0x144480680 returns false unconditionally. Target package is also absent.",
                    "port_action": "Preserve the gate and missing target as dead. Do not redirect to CS_EVENT_060_01, do not fabricate CS_EVENT_060_00, and do not execute the missing script.",
                },
                {
                    "case": 1,
                    "conditions": ["HasKey(KEY_SILVER)", "GameLevel (serialized without explicit Op/Value; peer dossier reads as level 1)"],
                    "target": "/Game/Bacchus/EventScript/Event/EVENT_040/CS_EVENT_040_00",
                    "reachable_in_shipping": True,
                    "port_action": "Run original EVENT_040 script when condition matches.",
                },
                {
                    "case": 2,
                    "conditions": ["HasKey(KEY_GOLD)", "GameLevel Value=2"],
                    "target": EVENT_070_00,
                    "reachable_in_shipping": True,
                    "port_action": "Run original EVENT_070_00; it is the sole caller of CS_EVENT_060_01 (export 43).",
                },
                {
                    "case": 3,
                    "conditions": ["GameLevel Value=3", "HasKey(KEY_SILVER)", "HasKey(KEY_GOLD)"],
                    "target": "/Game/Bacchus/EventScript/Event/EVENT_120/CS_EVENT_120_00",
                    "reachable_in_shipping": True,
                    "port_action": "Run original EVENT_120 script when condition matches.",
                },
                {
                    "case": 4,
                    "conditions": [],
                    "target": "/Game/Bacchus/EventScript/Search/CS_Search_FamTalk_Normal",
                    "reachable_in_shipping": True,
                    "port_action": "Default fallback to original CS_Search_FamTalk_Normal.",
                },
            ],
        },
        "missing_runscript_target_semantics": "A missing/unresolvable CBS_Command_RunScript target does not crash. Execute returns false; dispatcher calls 0x14448a1d0, marks the command finished, clears current command, keeps engine state running, and the outer driver proceeds to the next command. For CS_EVENT_060_00 this path is unreachable through the dead DemoBuild case; keep it as defined defensive behavior for any forced/debug or future unresolved target.",
        "event_060_01_usage": "Present (33 exports) and reachable only via CS_EVENT_070_00 export 43 (case 0 of its result-index switch, chosen when the first choice at CS_EVENT_070_00 is selected). Do not attach it to the stool case 0 path.",
        "localization": "Keep all 11 recovered keys and 15 language rows. EVE_060_005 and EVE_060_025 have zero localization_map refs and no decoded EventScript hits; EVE_060_030 and EVE_060_040 have Audio/Voice refs only. Hypothesis (unconfirmed): these four keys may belong to the missing CS_EVENT_060_00 script; no cooked script reference proves this, so preserve keys without inventing a script.",
        "do_not": [
            "Do not rename CS_Serach_ConfirmFinishSearch to a corrected spelling when resolving the cooked asset path.",
            "Do not substitute CS_EVENT_060_01 for missing CS_EVENT_060_00.",
            "Do not enable DemoBuild or treat the missing case 0 as reachable.",
            "Do not crash or abort the whole script on an unresolved RunScript target.",
        ],
    }

    # Input hashes for provenance.
    input_files = {
        "event_scripts_decoded.json": {"path": "analysis/gameplay/event_scripts_decoded.json", "size": dec_path.stat().st_size, "sha256": sha256_file(dec_path)},
        "event_scripts_inventory.json": {"path": "analysis/gameplay/event_scripts.json", "size": inv_path.stat().st_size, "sha256": sha256_file(inv_path)},
        "classes.json": {"path": "analysis/gameplay/classes.json", "size": classes_path.stat().st_size, "sha256": sha256_file(classes_path)},
        "engine.json": {"path": "analysis/metadata/engine.json", "size": engine_path.stat().st_size, "sha256": sha256_file(engine_path)},
        "search_mode.json": {"path": "analysis/gameplay/search_mode.json", "size": search_mode_path.stat().st_size, "sha256": sha256_file(search_mode_path)},
        "localization_long.json": {"path": "analysis/text/extracted/localization_long.json", "size": loc_long_path.stat().st_size, "sha256": sha256_file(loc_long_path)},
        "localization_map.json": {"path": "analysis/text/localization_map.json", "size": loc_map_path.stat().st_size, "sha256": sha256_file(loc_map_path)},
    }

    evidence = {
        "schema": SCHEMA,
        "task": "p41",
        "agent": 40,
        "role": "helper",
        "slice": "stool branch / missing CS_EVENT_060_00 / full RunScript graph / EVENT_060-070 loc keys / native RunScript unresolved-target semantics",
        "generator": {
            "tool": "tools/rev/p41_agent40_stool_probe.py",
            "stdlib_only": True,
            "deterministic": True,
        },
        "confidence_legend": {
            "confirmed": "Decoded asset fields, raw bytes/strings in the shipping exe, raw token scans, or exact graph counts reproduced by this script.",
            "peer_confirmed": "Facts already established by p41 peers and cited without re-claiming independent derivation (e.g. generic Case condition conjunction, DemoBuild false via Unicorn, peer dossier condition reading).",
            "hypothesis": "Explicitly marked inference not proven by cooked data or native trace.",
        },
        "inputs": {
            "exe": {"path": str(EXE_REL).replace("\\", "/"), "size": exe_size, "sha256": exe_sha},
            "repo_files": input_files,
        },
        "counts": {
            "decoded_assets": len(assets_list),
            "decoded_exports_total": decoded["counts"]["exports_total"],
            "decoded_exports_failed": decoded["counts"]["exports_failed"],
            "stool_exports": len(stool_asset["exports"]),
            "runscript_commands": len(edges),
            "runscript_owning_assets": len(owning_assets),
            "runscript_unique_targets": len(target_packages),
            "runscript_missing_targets": len(missing_targets),
            "loc_keys": len(loc_keys),
            "loc_rows": len(rows),
            "loc_languages": len(loc_languages),
            "raw_scan_files": len(raw_files_json),
        },
        "verification": {
            "ok": len(errors) == 0,
            "error_count": len(errors),
            "errors": errors,
            "anchor_count": len(anchors_json),
            "string_reference_count": len(strings_json),
            "data_pointer_count": len(data_pointers_json),
        },
        "stool_branch": stool_asset_json,
        "runscript_graph": runscript_graph_json,
        "event_060_070": {
            "nodes": event_assets_json,
            "flows": event_flows,
        },
        "localization": {
            "key_count": len(loc_keys),
            "record_count": len(rows),
            "languages": loc_languages,
            "keys": loc_keys_json,
        },
        "native": native_json,
        "raw_scan": raw_scan_json,
        "port_rule": port_rule,
        "cross_check": {
            "peer_integrated_facts": [
                "agent-28/p41 and docs/rev/search_dossier.md: DemoBuild always false (stub bytes correction 32 C0 C3 CC), CS_EVENT_060_00 absent/dead, CS_EVENT_060_01 only referenced from CS_EVENT_070_00 export 43.",
                "agent-48/help-p41: persistence vectors independently assert DemoBuild stub and case 0 unreachable.",
                "agent-8/help-p41: Unicorn execution of real DemoBuild wrapper/stub returns false; 36 script checks pass.",
                "agent-60/help-p41: cooked/exe token absence and blocker B01 for CS_EVENT_060_00.",
                "docs/gameplay/search_mode.md §8.5: live stool flow and case targets; interpretation of GameLevel default level 1 marked peer-confirmed/hypothesis in original dossier.",
            ],
            "new_or_deepened_in_this_slice": [
                "Full 153-edge RunScript graph over all 126 decoded scripts (42 owners, 49 unique targets, exactly one missing target).",
                "Exact EVENT_060/EVENT_070 inbound/outbound edges and localization key/ref table (11 keys, 165 rows, 15 languages; four unreferenced/voice-only EVE_060 keys).",
                "Static instruction-level trace of CBS_Command_RunScript slot84 0x14448eb60 unresolved-target path and dispatcher/finalizer/outer-driver continuation.",
                "Raw token scan across exe + all six Content/Paks files (CS_EVENT_060_00 zero occurrences) and repeated reproducible probe with --check.",
            ],
        },
        "limitations": [
            "Static analysis only for native RunScript semantics; no live game execution or hardware trace in this slice. Confidence is high from direct control-flow and instruction bytes; peer Unicorn work covers DemoBuild execution, not this RunScript dispatch loop.",
            "The four left-over EVE_060_005/025/030/040 keys' ownership by the missing CS_EVENT_060_00 is an explicit hypothesis, not proven.",
            "Diagnostic strings in 0x14448eb60 are constructed and freed with no observed log call in the shipping binary; exact diagnostic sink is not claimed.",
            "Raw IoStore/Oodle payloads are compressed; zero raw token hits corroborate but do not alone prove package absence. Absence is established by the complete decoded 126-asset inventory + UTOC package references + search_mode reference check.",
            "RunScript failure path's optional 0x144488c50 check at ctx+0xb8 is not reverse-engineered here; ordinary failure returns true from 0x14448a1d0 and continues.",
            "GameLevel default comparison Op/Value semantics are not independently derived here; case 1 reading 'GameLevel == 1' cites the peer dossier.",
        ],
    }
    return evidence, errors


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo-root", default=None, help="repo root (default: two levels above this script)")
    ap.add_argument("--original-root", default=r"C:\dgps4-cache\original", help="original game cache root")
    ap.add_argument("--out", default=None, help="output JSON (default: <repo>/analysis/rev/p41_agent40_stool_branch.json)")
    ap.add_argument("--check", action="store_true", help="verify invariants and exact match with existing output; do not write")
    args = ap.parse_args(argv)

    script_path = Path(__file__).resolve()
    repo_root = Path(args.repo_root).resolve() if args.repo_root else script_path.parents[2]
    original_root = Path(args.original_root)
    out_path = Path(args.out).resolve() if args.out else repo_root / "analysis/rev/p41_agent40_stool_branch.json"

    try:
        evidence, errors = build_report(repo_root, original_root)
    except ProbeError as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 2

    payload = dump_json(evidence)
    payload_sha = sha256_bytes(payload)

    if evidence["verification"]["ok"] is not True:
        print(f"FAIL: {len(errors)} invariant error(s):", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    if args.check:
        if not out_path.is_file():
            print(f"FAIL: output missing for --check: {out_path}", file=sys.stderr)
            return 1
        existing = out_path.read_bytes()
        if existing != payload:
            print(f"FAIL: artifact differs from regenerated bytes: {out_path}", file=sys.stderr)
            print(f"  existing sha256 {sha256_bytes(existing)} ({len(existing)} B)", file=sys.stderr)
            print(f"  computed sha256 {payload_sha} ({len(payload)} B)", file=sys.stderr)
            return 1
        print(
            "PASS: p41_agent40_stool_probe --check "
            f"anchors={evidence['verification']['anchor_count']} "
            f"strings={evidence['verification']['string_reference_count']} "
            f"runscript_edges={evidence['counts']['runscript_commands']} "
            f"owners={evidence['counts']['runscript_owning_assets']} "
            f"targets={evidence['counts']['runscript_unique_targets']} "
            f"missing={evidence['counts']['runscript_missing_targets']} "
            f"loc_keys={evidence['counts']['loc_keys']} "
            f"loc_rows={evidence['counts']['loc_rows']} "
            f"languages={evidence['counts']['loc_languages']} "
            f"json_sha256={payload_sha} bytes={len(payload)}"
        )
        return 0

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(payload)
    print(
        "WROTE: "
        f"{out_path} ({len(payload)} B) json_sha256={payload_sha} "
        f"anchors={evidence['verification']['anchor_count']} "
        f"runscript_edges={evidence['counts']['runscript_commands']} "
        f"runscript_missing={evidence['counts']['runscript_missing_targets']} "
        f"loc_keys={evidence['counts']['loc_keys']} loc_rows={evidence['counts']['loc_rows']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
