#!/usr/bin/env python3
"""Extract small curated pseudocode excerpts from p37 Ghidra decompile output.

The full Ghidra decompile files are temporary analysis artifacts and are not
committed.  This script selects short excerpts (by exact marker lines) and
writes the small derived JSON consumed by tools/rev/ue_runtime_anchors.py.

Usage:
  python tools/rev/p37_extract_pseudocode_excerpts.py \
      --ghidra-dir C:/tmp/p37/ghidra_out \
      --ghidra-dir C:/tmp/p37/ghidra_out2 \
      --ghidra-dir C:/tmp/p37/ghidra_out3 \
      --ghidra-dir C:/tmp/p37/ghidra_out4 \
      --out tools/rev/pseudocode_excerpts.json
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

# (excerpt_id, anchor_id, target_key, description, marker, lines_before, lines_after)
EXCERPTS = [
    ("crt_main_winmain_call", "pe_entry_winmain_guardedmain", "crt_main",
     "CRT main prepares command-line arguments and calls WinMain at 0x14446c5c0.",
     "uVar5 = FUN_1467cb86c();", 0, 4),
    ("winmain_guardedmain_call", "pe_entry_winmain_guardedmain", "winmain",
     "WinMain wrapper calls GuardedMain (0x144464d10).",
     "uVar1 = FUN_144464d10();", 0, 2),
    ("guardedmain_engine_dispatch", "pe_entry_winmain_guardedmain", "guardedmain",
     "GuardedMain selects the guarded startup path (0x1444639e0) or engine loop (0x1444636c0).",
     "if ((cRam0000000148842dd8 == '\\0')", 0, 8),
    ("engine_loop_preinit_init", "engine_loop_lifecycle", "engine_loop",
     "Loop body calls PreInitPre (0x1444679b0), PreInitPost (0x144465c70), and FEngineLoop::Init (0x144463a20).",
     "iVar2 = FUN_1444679b0(0x148707830,param_1);", 0, 24),
    ("engine_loop_tick_loop", "engine_loop_lifecycle", "engine_loop",
     "The main loop repeatedly calls FEngineLoop::Tick (0x14446b0a0) until exit flag is set.",
     "while (cRam0000000148842e0a == '\\0') {", 1, 3),
    ("engine_loop_exit_call", "engine_loop_lifecycle", "engine_loop",
     "After the tick loop ends, LaunchEngineLoop calls the exit routine (0x144462f70).",
     "FUN_1412b7560(&UNK_147553480);", 1, 2),
    ("engine_init_gengine_creation", "engine_loop_lifecycle", "engine_init",
     "FEngineLoop::Init finds the Engine class, constructs GEngine via 0x14138b180, and stores it in 0x1489a1348.",
     "lVar8 = FUN_141500b40(", 0, 12),
    ("engine_init_parse_commandline", "engine_loop_lifecycle", "engine_init",
     "GEngine virtual call at +0x2c0 follows the 'GEngine->Init' string checkpoint.",
     "func_0x00014115eda0(auStack_158,&UNK_147554e68);", 0, 2),
    ("engine_init_start", "engine_loop_lifecycle", "engine_init",
     "GEngine virtual call at +0x2c8 follows the 'GEngine->Start()' string checkpoint.",
     "func_0x00014115eda0(auStack_158,&UNK_147554f78);", 0, 2),
    ("process_event_object_flag_lookup", "uobject_process_event", "process_event",
     "ProcessEvent reads the UObject index at +0xc and checks GUObjectArray flags (0x10200000) and UFunction native flag (0x400).",
     "uVar4 = *(uint *)((longlong)param_1 + 0xc);", 0, 22),
    ("process_event_default_object", "uobject_process_event", "process_event",
     "For flagged functions ProcessEvent obtains the default object through UClass vtable +0x390.",
     "uVar9 = (**(code **)(**(longlong **)(param_2 + 0x20) + 0x390))", 0, 3),
    ("process_event_fframe_and_invoke", "uobject_process_event", "process_event",
     "ProcessEvent constructs an FFrame via 0x1414c3280 and calls UFunction::Invoke at 0x1413ee620.",
     "FUN_1414c3280(apuStack_f8,param_1,param_2,uVar10);", 0, 2),
    ("process_event_invoke_call", "uobject_process_event", "process_event",
     "The script/reflection path calls the UFunction::Invoke function at 0x1413ee620.",
     "FUN_1413ee620(param_2,param_1,apuStack_f8,lVar15);", 2, 2),
    ("ufunction_invoke_body", "ufunction_invoke", "ufunction_invoke",
     "UFunction::Invoke stores the UFunction at FFrame+0x90, calls [UFunction+0xd8], then restores the old value.",
     "void FUN_1413ee620(longlong param_1,undefined8 param_2,longlong param_3,undefined8 param_4)", 0, 28),
    ("gnatives_vm_dispatch", "gnatives_script_vm", "vm_func_a",
     "VM loop reads opcode byte from FFrame+0x20 and dispatches through GNatives table 0x148650550 (with a special opcode 0x71 path).",
     "lVar5 = *param_1;", 0, 18),
    ("fframe_ctor_vtable_fields", "fframe_construction", "fframe_ctor",
     "FFrame constructor installs vtable 0x1469c2578 and initializes its UFunction/bytecode/outer fields.",
     "*param_1 = &UNK_1469c2578;", 0, 16),
    ("fname_ascii_ctor_tail", "fname_construction_pool", "fn_anon_unrealnames_a",
     "FName ANSI/c-string constructor lowercases ASCII letters and calls hash helper 0x1411bd530.",
     "puVar4 = auStack_428;", 0, 20),
    ("fname_wide_ctor_tail", "fname_construction_pool", "fn_anon_unrealnames_b",
     "FName wide-string constructor (composite 0x141302940-0x141302b4a across three chained .pdata fragments) lowercases UTF-16 letters, calls 0x1411bd530(buf,len*2), and packs the result.",
     "uVar6 = (ulonglong)(param_3 - (int)uVar5);", 0, 12),
    ("fnamepool_lookup_insert", "fname_construction_pool", "fnpool_lookup_insert",
     "FNamePool lookup chooses ASCII/wide constructor, locks the pool block, probes hash buckets, inserts or returns an index.",
     "param_1 = ((ulonglong)uStack_28 + 0x401) * 0x40 + param_1;", 2, 36),
    ("unrealnames_execute_ubergraph", "unrealnames_hardcoded_init", "fn_anon_namepool_init",
     "Hardcoded FName initialization passes the string at 0x146963e80 ('ExecuteUbergraph') through FNamePool lookup 0x141312450.",
     "plStack_38 = (longlong *)&UNK_146963e80;", 2, 10),
    ("unrealnames_duplicate_hardcoded_tail", "unrealnames_hardcoded_init", "fn_anon_namepool_init",
     "End of 0x141304920 references the wide diagnostic string at 0x1469643f0 ('FNamePool.DuplicateHardcodedName').",
     "FUN_141328630(0,&UNK_1469643f0);", 3, 3),
    ("uobject_dtor_body", "uobject_lifetime_allocation", "uobject_dtor",
     "UObject deleting destructor installs vtable 0x146978150, runs destructor body 0x1414c4f90, and conditionally deallocates (flag bit 4, size 0x28).",
     "undefined8 * FUN_1413912e0(undefined8 *param_1,ulonglong param_2)", 0, 13),
    ("newobject_wrapper_call", "uobject_lifetime_allocation", "allocate_object",
     "NewObject wrapper 0x14138b180 validates the name, builds a construction parameter block, and calls 0x1414fdda0.",
     "FUN_1414fdda0(auStack_c8);", 6, 9),
    ("static_construct_lookup_callback", "uobject_lifetime_allocation", "static_construct_object",
     "Construction helper 0x1414fdda0 calls lookup 0x1414fd450 and invokes class callback at +0xb0.",
     "uVar6 = FUN_1414fd450(lVar8,lVar2,param_1[2],uVar1);", 2, 12),
    ("staticfind_wrapper_body", "static_find_object", "fn_anon_staticfind",
     "StaticFindObjectFast wrapper checks serializing/GC guards, obtains context via 0x141474ff0 and 0x1414f2380, then calls 0x1415004e0.",
     "void FUN_141500380(undefined8 param_1,undefined8 param_2,undefined8 param_3,undefined4 param_4,", 0, 22),
    ("staticfind_impl_bucket_probe", "static_find_object", "staticfind_impl",
     "StaticFindObjectFastInternal walks hash buckets (entries stride 0x20), then resolves objects through GUObjectArray.",
     "lVar7 = *(longlong *)(param_1 + 0x68);", 3, 25),
    ("class_reg_wrapper_call", "class_registration_umg", "class_coreuobject_reg",
     "0x1413ec640 is a direct wrapper around class registration implementation 0x1413e1240.",
     "void FUN_1413ec640(void)", 0, 7),
    ("class_reg_impl_alloc", "class_registration_umg", "class_reg_impl",
     "Class registration allocates 0x210 bytes, installs UClass vtable 0x14698e8f8, initializes fields, and invokes callbacks.",
     "plVar1 = (longlong *)FUN_1414c6910(0x14891b624,0x210,8,1,0);", 1, 35),
    ("native_fn_register_body", "native_function_binding", "native_fn_register",
     "Native function registration converts an FName via 0x141304350 and appends {FName, fn} to UClass+0x1f8 (+0x200 count, +0x204 capacity).",
     "void FUN_1413efeb0(longlong param_1,undefined8 param_2,undefined8 param_3)", 0, 17),
    ("native_fn_binder_body", "native_function_binding", "fn_anon_nativefn_bind",
     "Table binder 0x1413eff20 iterates 16-byte {ptr,count} lookup rows and appends each {FName,fn} to UClass+0x1f8.",
     "plVar5 = (longlong *)*param_2;", 1, 23),
    ("userwidget_init_callback", "umg_widget_base_classes", "userwidget_init_cb",
     "UUserWidget init callback calls registration stub 0x143dbe0a0 then binds 0x43 native functions from table 0x1473ca430.",
     "void FUN_143ddf410(void)", 0, 12),
]


def extract(ghidra_dirs, out_path):
    files = {}
    for d in ghidra_dirs:
        p = Path(d)
        if not p.is_dir():
            continue
        for c in sorted(p.glob("*.c")):
            # Prefer first occurrence; target keys are unique across output dirs.
            files.setdefault(c.stem, c)
    missing = sorted({e[2] for e in EXCERPTS if e[2] not in files})
    if missing:
        raise SystemExit("missing decompile files for targets: " + ", ".join(missing))
    out = {
        "schema": "dgps4.pseudocode-excerpts.v1",
        "note": "Small curated excerpts derived from Ghidra 12.2 decompilation of the original shipping exe. Full .c dumps are temporary and not committed.",
        "generator": "tools/rev/p37_extract_pseudocode_excerpts.py",
        "excerpts": [],
    }
    for eid, anchor, target, desc, marker, before, after in EXCERPTS:
        path = files[target]
        raw = path.read_text(encoding="utf-8").splitlines()
        if len(raw) < 2 or not raw[0].startswith("// key="):
            raise SystemExit(f"unexpected decompile header in {path}")
        header = raw[0]
        addr = None
        for part in header.split():
            if part.startswith("addr="):
                addr = part.split("=", 1)[1]
        hits = [i for i, line in enumerate(raw) if marker in line]
        if len(hits) != 1:
            raise SystemExit(f"marker for {eid} matched {len(hits)} lines in {path}: {marker!r}")
        hi = hits[0]
        lo = max(1, hi - before)
        hi2 = min(len(raw), hi + after + 1)
        code = "\n".join(raw[lo:hi2])
        if not code.strip():
            raise SystemExit(f"empty excerpt {eid}")
        out["excerpts"].append({
            "id": eid,
            "anchor_id": anchor,
            "target_key": target,
            "function": addr,
            "description": desc,
            "origin": f"Ghidra 12.2 decompile target {target} ({addr}); regenerate with tools/rev/ghidra_targets.tsv",
            "code": code,
        })
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {len(out['excerpts'])} excerpts from {len(files)} decompile files to {out_path}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ghidra-dir", action="append", required=True)
    ap.add_argument("--out", default=str(Path(__file__).with_name("pseudocode_excerpts.json")))
    args = ap.parse_args()
    extract(args.ghidra_dir, args.out)


if __name__ == "__main__":
    main()
