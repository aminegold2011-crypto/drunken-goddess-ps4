#!/usr/bin/env python3
"""fix12 agent-53: F2 BustBartender/T26 script-selection polarity audit.

Cross-review finding (2027-01-01): agent-25's F1+F2 commit 0bec5b2a selected
the BustBartender result script from ``was_fam_won`` and mapped
already-won -> CS_EVENT_010_00 / first-win -> CS_Battle_Win.  The original
shipping exe and the original Kismet say the opposite:

  * BCS_PlayerProgressSubsystem::MarkFamWon (impl VA 0x144e0d530, exec thunk
    0x144d248f0, name->exec table entry #101 at file offset 0x7918b60) returns
    TRUE iff it newly set save byte bFamWon (+0x1b8) 0->1, and FALSE when the
    flag was already set (ResetProgressForNewGame 0x144e106f0 clears +0x1b8).
  * GA_MainGameState_BustBartender ExecuteUbergraph @4349 calls MarkFamWon
    into CallFunc_MarkFamWon_ReturnValue, @4391 copies that bool into
    Temp_bool_Variable, @4410 sets Temp_object_Variable_1 = CS_EVENT_010_00,
    @4429 sets Temp_object_Variable_2 = CS_Battle_Win, and @4546 SwitchValue
    {EX_False -> Temp_object_Variable_2, EX_True -> Temp_object_Variable_1}
    feeds RunScriptAsync.
  * Therefore FIRST win (fam_won false before the call -> MarkFamWon TRUE)
    runs CS_EVENT_010_00; REPEAT win (already fam_won -> MarkFamWon FALSE)
    runs CS_Battle_Win.

The audit is deterministic and stdlib-only.  It verifies:
  1. the original exe identity + exact instruction bytes / branch targets
     (unless --skip-exe / exe cache absent);
  2. the committed Kismet excerpt derived from the CUE4Parse state_probe dump
     on origin/agent-46/help-fix12 (reports/evidence/fix12/agent-53/);
  3. the port source selector in src/gameplay/main_game_session.cpp
     (BustBartenderState::on_enter) and the regression assertions in
     tests/gameplay/test_main_game_session_results.cpp.

Exit codes: 0 all checked items PASS, 1 mismatch, 2 setup error (missing exe
without --skip-exe, missing files).  Original binaries are never committed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import struct
import sys
from pathlib import Path

AUDIT_VERSION = "fix12-agent53-f2-markfamwon-polarity-v1"

ORIGINAL_EXE_REL = (
    "PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/"
    "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
ORIGINAL_EXE_SHA256 = (
    "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
)
IMAGE_BASE = 0x140000000

# File offset of the BCS_PlayerProgressSubsystem name->exec-thunk table
# (entries are 16 bytes: <u64 name_cstr_va, u64 exec_thunk_va>).
TABLE_FILE_OFFSET = 0x7918510
TABLE_ENTRY_INDEX = 101
TABLE_ENTRY_FILE_OFFSET = TABLE_FILE_OFFSET + TABLE_ENTRY_INDEX * 16  # 0x7918b60

VA_MARKFAMWON_NAME = 0x1478E2C00
VA_MARKFAMWON_THUNK = 0x144D248F0
VA_MARKFAMWON_IMPL = 0x144E0D530
VA_RESET_PROGRESS_FN = 0x144E106F0

# Exact instruction anchors (see llvm-objdump -d --no-show-raw-insn):
#   0x144d2490e  callq impl (rel32 resolves to 0x144e0d530)
#   0x144d24913  movb  %al, (%rbx)        store bool return value
#   0x144e0d53a  movq  0x3d8(%rcx), %rbx  load save data ptr
#   0x144e0d5d2  cmpb  $0x0, 0x1b8(%rbx)  test bFamWon
#   0x144e0d5d9  je    0x144e0d5e8        not set -> set path
#   0x144e0d5db  xorb  %al, %al           already set -> return false
#   0x144e0d5e7  retq
#   0x144e0d5e8  movb  $0x1, 0x1b8(%rbx)  bFamWon = 1
#   0x144e0d5f6  jne   0x144e0d615
#   0x144e0d61a  movb  $0x1, %al          newly set -> return true
#   0x144e0d621  retq
#   0x144e10700  xorl  %esi, %esi         reset clears with sil=0
#   0x144e1075a  movb  %sil, 0x1b8(%rdi)  bFamWon = 0
EXE_CHECKS = [
    ("exe.impl.load_save_ptr", 0x144E0D53A, bytes.fromhex("488b99d8030000"),
     "movq 0x3d8(%rcx),%rbx (load save data pointer)"),
    ("exe.impl.cmp_bfamwon", 0x144E0D5D2,
     bytes.fromhex("80bbb801000000"), "cmpb $0x0,0x1b8(%rbx) (test bFamWon)"),
    ("exe.impl.je_set_path", 0x144E0D5D9, bytes.fromhex("740d"),
     "je 0x144e0d5e8 (flag not set -> set path)"),
    ("exe.impl.already_set_returns_false", 0x144E0D5DB,
     bytes.fromhex("32c0"), "xor al,al (already set -> return false)"),
    ("exe.impl.already_set_ret", 0x144E0D5E7, bytes.fromhex("c3"),
     "retq after xor al,al"),
    ("exe.impl.newly_sets_bfamwon", 0x144E0D5E8,
     bytes.fromhex("c683b801000001"), "movb $0x1,0x1b8(%rbx) (set bFamWon)"),
    ("exe.impl.jne_return_true", 0x144E0D5F6, bytes.fromhex("751d"),
     "jne 0x144e0d615 (return true after set/broadcast)"),
    ("exe.impl.newly_returns_true", 0x144E0D61A, bytes.fromhex("b001"),
     "movb $0x1,%al (newly set -> return true)"),
    ("exe.impl.ret_true", 0x144E0D621, bytes.fromhex("c3"),
     "retq after mov al,1"),
    ("exe.reset.xor_esi", 0x144E10700, bytes.fromhex("33f6"),
     "xorl %esi,%esi (reset zero value, 33 /r encoding)"),
    ("exe.reset.clears_bfamwon", 0x144E1075A,
     bytes.fromhex("4088b7b8010000"), "movb %sil,0x1b8(%rdi) (bFamWon = 0)"),
]

KISMET_REL = (
    "reports/evidence/fix12/agent-53/"
    "bustbartender_markfamwon_kismet_excerpt.json"
)
SOURCE_REL = "src/gameplay/main_game_session.cpp"
RESULTS_TEST_REL = "tests/gameplay/test_main_game_session_results.cpp"


class Audit:
    def __init__(self) -> None:
        self.checks: list[dict] = []

    def add(self, cid: str, ok, detail: str, expected=None, actual=None) -> None:
        entry = {"id": cid, "pass": ok, "detail": detail}
        if expected is not None:
            entry["expected"] = expected
        if actual is not None:
            entry["actual"] = actual
        self.checks.append(entry)

    def skip(self, cid: str, reason: str) -> None:
        self.checks.append(
            {"id": cid, "pass": None, "skipped": True, "detail": reason}
        )


def parse_pe_sections(data: bytes):
    if data[:2] != b"MZ":
        raise ValueError("not an MZ image")
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    if data[pe:pe + 4] != b"PE\x00\x00":
        raise ValueError("missing PE signature")
    nsec = struct.unpack_from("<H", data, pe + 6)[0]
    opt_size = struct.unpack_from("<H", data, pe + 20)[0]
    opt = pe + 24
    magic = struct.unpack_from("<H", data, opt)[0]
    if magic != 0x20B:
        raise ValueError(f"expected PE32+ magic 0x20b, got 0x{magic:x}")
    image_base = struct.unpack_from("<Q", data, opt + 24)[0]
    sec = opt + opt_size
    out = []
    for i in range(nsec):
        o = sec + i * 40
        name = data[o:o + 8].rstrip(b"\x00").decode("latin1")
        vsize, vaddr, rawsize, rawptr = struct.unpack_from("<IIII", data, o + 8)
        out.append(
            {"name": name, "vsize": vsize, "vaddr": vaddr,
             "rawsize": rawsize, "rawptr": rawptr}
        )
    return image_base, out


def va_to_offset(data: bytes, sections, image_base: int, va: int):
    rva = va - image_base
    for s in sections:
        if s["vaddr"] <= rva < s["vaddr"] + max(s["vsize"], s["rawsize"]):
            delta = rva - s["vaddr"]
            if delta < s["rawsize"]:
                return s["rawptr"] + delta
    return None


def cstr_at(data: bytes, off: int, limit: int = 96) -> str:
    end = data.find(b"\x00", off, off + limit)
    if end < 0:
        end = min(len(data), off + limit)
    return data[off:end].decode("latin1", errors="replace")


def audit_exe(exe_path: Path, audit: Audit) -> dict:
    data = exe_path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    audit.add(
        "exe.sha256",
        digest == ORIGINAL_EXE_SHA256,
        "original shipping exe sha256",
        expected=ORIGINAL_EXE_SHA256,
        actual=digest,
    )
    image_base, sections = parse_pe_sections(data)
    info = {
        "relative_path": ORIGINAL_EXE_REL,
        "bytes": len(data),
        "sha256": digest,
        "pe_image_base": f"0x{image_base:x}",
        "table": {
            "file_offset_base": f"0x{TABLE_FILE_OFFSET:x}",
            "entry_index": TABLE_ENTRY_INDEX,
            "entry_file_offset": f"0x{TABLE_ENTRY_FILE_OFFSET:x}",
        },
    }
    audit.add(
        "exe.pe_image_base",
        image_base == IMAGE_BASE,
        "PE32+ optional header ImageBase",
        expected=f"0x{IMAGE_BASE:x}",
        actual=f"0x{image_base:x}",
    )

    # 1) name->exec table entry #101: (name VA, thunk VA) with neighbor names.
    name_va, thunk_va = struct.unpack_from("<QQ", data, TABLE_ENTRY_FILE_OFFSET)
    audit.add(
        "exe.table.entry_101",
        name_va == VA_MARKFAMWON_NAME and thunk_va == VA_MARKFAMWON_THUNK,
        "BCS_PlayerProgressSubsystem table entry #101 = (MarkFamWon, exec thunk)",
        expected=[f"0x{VA_MARKFAMWON_NAME:x}", f"0x{VA_MARKFAMWON_THUNK:x}"],
        actual=[f"0x{name_va:x}", f"0x{thunk_va:x}"],
    )
    name_off = va_to_offset(data, sections, image_base, VA_MARKFAMWON_NAME)
    name_str = cstr_at(data, name_off) if name_off is not None else None
    audit.add(
        "exe.table.entry_101_name",
        name_str == "MarkFamWon",
        "entry #101 name C-string at 0x1478e2c00",
        expected="MarkFamWon",
        actual=name_str,
    )
    neighbors = {}
    for idx in (TABLE_ENTRY_INDEX - 1, TABLE_ENTRY_INDEX + 1):
        nva, _ = struct.unpack_from(
            "<QQ", data, TABLE_FILE_OFFSET + idx * 16
        )
        noff = va_to_offset(data, sections, image_base, nva)
        neighbors[str(idx)] = cstr_at(data, noff) if noff is not None else None
    audit.add(
        "exe.table.neighbors",
        neighbors.get("100") == "MarkFamRuleSuggestSeen"
        and neighbors.get("102") == "MarkRabbitMemoAcquired",
        "neighbor table entries #100/#102 confirm table layout",
        expected={100: "MarkFamRuleSuggestSeen", 102: "MarkRabbitMemoAcquired"},
        actual=neighbors,
    )
    info["table"]["name"] = name_str
    info["table"]["neighbors"] = neighbors

    # 2) thunk 0x144d248f0: rel32 call resolves to impl 0x144e0d530; stores al.
    call_off = va_to_offset(data, sections, image_base, 0x144D2490E)
    call_bytes = data[call_off:call_off + 5]
    rel = struct.unpack_from("<i", call_bytes, 1)[0]
    call_target = 0x144D2490E + 5 + rel
    audit.add(
        "exe.thunk.call_impl",
        call_bytes[0] == 0xE8 and call_target == VA_MARKFAMWON_IMPL,
        "exec thunk 0x144d248f0 callq rel32 target",
        expected=f"0x{VA_MARKFAMWON_IMPL:x}",
        actual=f"0x{call_target:x}",
    )
    store = data[va_to_offset(data, sections, image_base, 0x144D24913):
                 va_to_offset(data, sections, image_base, 0x144D24913) + 2]
    audit.add(
        "exe.thunk.store_al_return",
        store == bytes.fromhex("8803"),
        "movb %al,(%rbx) stores the MarkFamWon bool return value",
        expected="8803",
        actual=store.hex(),
    )

    # 3) impl 0x144e0d530 instruction anchors.
    for cid, va, want, desc in EXE_CHECKS:
        off = va_to_offset(data, sections, image_base, va)
        got = data[off:off + len(want)] if off is not None else b""
        audit.add(
            cid,
            got == want,
            f"{desc} @ 0x{va:x}",
            expected=want.hex(),
            actual=got.hex(),
        )
    # branch target decode for je/jne.
    je_off = va_to_offset(data, sections, image_base, 0x144E0D5D9)
    je_b = data[je_off:je_off + 2]
    je_target = 0x144E0D5D9 + 2 + struct.unpack("<b", je_b[1:2])[0]
    jne_off = va_to_offset(data, sections, image_base, 0x144E0D5F6)
    jne_b = data[jne_off:jne_off + 2]
    jne_target = 0x144E0D5F6 + 2 + struct.unpack("<b", jne_b[1:2])[0]
    audit.add(
        "exe.impl.branch_targets",
        je_target == 0x144E0D5E8 and jne_target == 0x144E0D615,
        "je/jne branch targets in MarkFamWon impl",
        expected=["0x144e0d5e8", "0x144e0d615"],
        actual=[f"0x{je_target:x}", f"0x{jne_target:x}"],
    )
    info["impl"] = {
        "va": f"0x{VA_MARKFAMWON_IMPL:x}",
        "returns_true_iff_newly_set_0x1b8": True,
        "branch": {
            "je_not_set_to_set_path": f"0x{je_target:x}",
            "jne_return_true": f"0x{jne_target:x}",
        },
    }
    info["thunk"] = {
        "va": f"0x{VA_MARKFAMWON_THUNK:x}",
        "calls_impl": f"0x{call_target:x}",
        "stores_al_to_return_ptr": True,
    }
    info["reset"] = {
        "fn_va": f"0x{VA_RESET_PROGRESS_FN:x}",
        "clear_0x1b8_va": "0x144e1075a",
    }
    return info


def audit_kismet(repo: Path, audit: Audit) -> dict:
    path = repo / KISMET_REL
    if not path.exists():
        audit.add("kismet.file", False, f"missing {KISMET_REL}")
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    prov = data.get("provenance", {})
    stmts = data.get("statements", {})
    audit.add(
        "kismet.provenance",
        prov.get("export_name") == "ExecuteUbergraph_GA_MainGameState_BustBartender"
        and prov.get("asset_path", "").endswith(
            "GA_MainGameState_BustBartender.uasset"
        )
        and prov.get("source_blob") == (
            "reports/evidence/fix12/agent-46/state_probe_bust_bartender.json"
        ),
        "Kismet excerpt provenance (BustBartender ubergraph, a46 state_probe)",
        expected="ExecuteUbergraph_GA_MainGameState_BustBartender",
        actual=prov.get("export_name"),
    )
    s4349 = stmts.get("4349", "")
    audit.add(
        "kismet.4349_calls_markfamwon",
        "BCS_PlayerProgressSubsystem:MarkFamWon" in s4349
        and "CallFunc_MarkFamWon_ReturnValue" in s4349,
        "@4349 calls MarkFamWon into CallFunc_MarkFamWon_ReturnValue",
    )
    s4391 = stmts.get("4391", "")
    audit.add(
        "kismet.4391_return_to_temp_bool",
        "CallFunc_MarkFamWon_ReturnValue" in s4391
        and "Temp_bool_Variable" in s4391,
        "@4391 Temp_bool_Variable = CallFunc_MarkFamWon_ReturnValue",
    )
    s4410 = stmts.get("4410", "")
    audit.add(
        "kismet.4410_var1_cs_event_010_00",
        "Temp_object_Variable_1" in s4410 and "CS_EVENT_010_00" in s4410,
        "@4410 Temp_object_Variable_1 = CS_EVENT_010_00",
    )
    s4429 = stmts.get("4429", "")
    audit.add(
        "kismet.4429_var2_cs_battle_win",
        "Temp_object_Variable_2" in s4429 and "CS_Battle_Win" in s4429,
        "@4429 Temp_object_Variable_2 = CS_Battle_Win",
    )
    s4546 = stmts.get("4546", "")
    false_case = (
        "CaseIndexValueTerm:EX_False() CaseTerm:EX_LocalVariable(Variable={New:{Path:[Temp_object_Variable_2]"
    )
    true_case = (
        "CaseIndexValueTerm:EX_True() CaseTerm:EX_LocalVariable(Variable={New:{Path:[Temp_object_Variable_1]"
    )
    ok_switch = (
        false_case in s4546
        and true_case in s4546
        and "IndexTerm=EX_LocalVariable(Variable={New:{Path:[Temp_bool_Variable]" in s4546
        and "CBS_AsyncAction_RunScript:RunScriptAsync" in s4546
        and "Temp_struct_Variable_2" in s4546
    )
    audit.add(
        "kismet.4546_switch_true_event010_false_battlewin",
        ok_switch,
        "@4546 SwitchValue(Temp_bool_Variable): true->Temp_object_Variable_1"
        " (CS_EVENT_010_00), false->Temp_object_Variable_2 (CS_Battle_Win),"
        " empty CBS_ScriptArgs, RunScriptAsync",
    )
    if ok_switch:
        mapping = {
            "mark_fam_won_true": "CS_EVENT_010_00",
            "mark_fam_won_false": "CS_Battle_Win",
        }
    else:
        mapping = None
    return {
        "excerpt": KISMET_REL,
        "source_blob_sha256": prov.get("source_blob_sha256"),
        "mapping": mapping,
    }


def extract_bustbartender_block(source: str):
    start = source.find("class BustBartenderState final")
    if start < 0:
        return None
    enter = source.find("void on_enter(StateMachine& sm) override", start)
    if enter < 0:
        return None
    end = source.find("ctx.run_script(script_id", enter)
    if end < 0:
        return None
    return source[enter:end]


def audit_port(repo: Path, audit: Audit, kismet_mapping) -> dict:
    src_path = repo / SOURCE_REL
    if not src_path.exists():
        audit.add("port.source_file", False, f"missing {SOURCE_REL}")
        return {}
    src = src_path.read_text(encoding="utf-8")
    block = extract_bustbartender_block(src)
    audit.add(
        "port.bustbartender_block_found",
        block is not None,
        "BustBartenderState::on_enter block located in main_game_session.cpp",
    )
    if block is None:
        return {}
    # Two equivalent port shapes are accepted:
    #   (a) return-value shape (current): mark_fam_won() returns TRUE only on
    #       the 0->1 transition (matching the original 0x144e0d530 return), and
    #       the selector uses that bool;
    #   (b) sample-before-mark shape (earlier a53/a50 fix): !fam_won() is
    #       sampled immediately before the single mark_fam_won() call.
    return_mark_stmt = "const bool mark_fam_won_result = ctx.progress->mark_fam_won();"
    return_shape = (
        return_mark_stmt in block
        and block.count("ctx.progress->mark_fam_won()") == 1
    )
    sample_idx = block.find("const bool newly_fam_won = !ctx.progress->fam_won();")
    mark_idx = block.find("ctx.progress->mark_fam_won();")
    sample_shape = (
        sample_idx >= 0 and mark_idx >= 0 and sample_idx < mark_idx
        and block.count("ctx.progress->mark_fam_won()") == 1
    )
    audit.add(
        "port.newly_won_sampled_before_mark",
        return_shape or sample_shape,
        "single mark_fam_won() call supplies the newly-won polarity "
        "(return-value shape: MarkFamWon bool from 0->1 transition; or "
        "sampling !fam_won() immediately before the call)",
        expected="return-value shape or sample_index < mark_index",
        actual=f"return_shape={return_shape} sample={sample_idx} mark={mark_idx}",
    )
    selector_ok = (
        'newly_fam_won ? "CS_EVENT_010_00" : "CS_Battle_Win"' in block
        or 'mark_fam_won_result ? "CS_EVENT_010_00" : "CS_Battle_Win"' in block
    )
    audit.add(
        "port.selector_newly_won_true_cs_event_010_00",
        selector_ok,
        'script_id = <newly won> ? "CS_EVENT_010_00" : "CS_Battle_Win"',
    )
    inverted_patterns = [
        'was_fam_won ? "CS_EVENT_010_00"',
        'fam_won() ? "CS_EVENT_010_00"',
        "was_fam_won",
    ]
    audit.add(
        "port.no_inverted_was_fam_won_selector",
        not any(p in block for p in inverted_patterns),
        "no already-won (was_fam_won) selector remains",
        expected=False,
        actual=any(p in block for p in inverted_patterns),
    )
    trace_ok = (
        '"MarkFamWon=" + bool_text(newly_fam_won)' in block
        or '"MarkFamWon=" + bool_text(mark_fam_won_result)' in block
    )
    audit.add(
        "port.trace_uses_markfamwon_return",
        trace_ok,
        'script_select trace records MarkFamWon=<newly won> -> <script>',
    )
    port_mapping = None
    if selector_ok:
        port_mapping = {
            "mark_fam_won_true": "CS_EVENT_010_00",
            "mark_fam_won_false": "CS_Battle_Win",
        }
    audit.add(
        "port.mapping_matches_original_kismet",
        port_mapping is not None and port_mapping == kismet_mapping,
        "port selector mapping equals original Kismet SwitchValue mapping",
        expected=kismet_mapping,
        actual=port_mapping,
    )

    test_path = repo / RESULTS_TEST_REL
    tests = test_path.read_text(encoding="utf-8") if test_path.exists() else ""
    events_test = (
        "tests/gameplay/test_main_game_session_results.cpp"
    )
    audit.add(
        "port.test_file_present",
        bool(tests),
        f"{events_test} readable",
    )
    test_asserts = {
        "first_win_selects_event010": (
            'MarkFamWon=true -> CS_EVENT_010_00 (SwitchValue @4546)' in tests
            and 'calls().front().script, std::string("CS_EVENT_010_00")' in tests
        ),
        "repeat_win_selects_battlewin": (
            'MarkFamWon=false -> CS_Battle_Win (SwitchValue @4546)' in tests
            and 'calls().front().script, std::string("CS_Battle_Win")' in tests
        ),
        "r15_cheer_first_win_event010": (
            'trace_has(ctx, "script", "BustBartender", "CS_EVENT_010_00 async")'
            in tests
        ),
    }
    for cid, ok in test_asserts.items():
        audit.add(f"port.regression.{cid}", ok, "regression assertion present")
    return {
        "source": SOURCE_REL,
        "tests": events_test,
        "mapping": port_mapping,
        "regression_assertions": test_asserts,
    }


def main(argv=None) -> int:
    default_repo = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo", default=str(default_repo))
    parser.add_argument(
        "--exe",
        default=os.environ.get(
            "DG_ORIGINAL_EXE",
            str(Path(r"C:\dgps4-cache\original") / ORIGINAL_EXE_REL),
        ),
        help="path to the original shipping exe (never committed)",
    )
    parser.add_argument(
        "--skip-exe",
        action="store_true",
        help="skip original exe byte checks (original-free host)",
    )
    parser.add_argument("--json-out", default="")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)
    repo = Path(args.repo).resolve()
    audit = Audit()

    exe_info = {"checked": False, "skip_reason": ""}
    if args.skip_exe:
        exe_info["skip_reason"] = "--skip-exe"
        for cid, _va, _want, _desc in EXE_CHECKS:
            audit.skip(cid, "--skip-exe")
        for cid in ("exe.sha256", "exe.pe_image_base", "exe.table.entry_101",
                    "exe.table.entry_101_name", "exe.table.neighbors",
                    "exe.thunk.call_impl", "exe.thunk.store_al_return",
                    "exe.impl.branch_targets"):
            audit.skip(cid, "--skip-exe")
    else:
        exe_path = Path(args.exe)
        if not exe_path.exists():
            print(
                f"ERROR: original exe not found at {exe_path}; run "
                "`python bin/ps4-fetch.py ensure` or pass --skip-exe",
                file=sys.stderr,
            )
            return 2
        exe_info = {"checked": True}
        exe_info.update(audit_exe(exe_path, audit))

    kismet_info = audit_kismet(repo, audit)
    port_info = audit_port(repo, audit, kismet_info.get("mapping"))
    # Cross-check the exe-derived semantics against the Kismet mapping.
    if exe_info.get("checked") and exe_info.get("impl"):
        audit.add(
            "cross.exe_impl_returns_true_iff_newly_won_matches_kismet_true_branch",
            exe_info["impl"]["returns_true_iff_newly_set_0x1b8"]
            and kismet_info.get("mapping")
            == {"mark_fam_won_true": "CS_EVENT_010_00",
                "mark_fam_won_false": "CS_Battle_Win"},
            "MarkFamWon()==true <=> bFamWon 0->1 => SwitchValue true => "
            "CS_EVENT_010_00; false => CS_Battle_Win",
        )

    checked = [c for c in audit.checks if c["pass"] is not None]
    failed = [c for c in checked if not c["pass"]]
    skipped = [c for c in audit.checks if c["pass"] is None]
    if not args.quiet:
        for c in audit.checks:
            tag = "SKIP" if c["pass"] is None else ("PASS" if c["pass"] else "FAIL")
            print(f"[{tag}] {c['id']}: {c['detail']}")
    print(
        f"fix12-agent53-f2-polarity: checked={len(checked)} "
        f"passed={len(checked) - len(failed)} failed={len(failed)} "
        f"skipped={len(skipped)} -> "
        f"{'PASS' if not failed else 'FAIL'}"
    )
    result = {
        "schema": "fix12-agent53-f2-markfamwon-polarity-audit-v1",
        "audit_version": AUDIT_VERSION,
        "original_exe": exe_info,
        "original_kismet": kismet_info,
        "port": port_info,
        "expected_mapping": {
            "first_win_fam_won_false_before_call": "CS_EVENT_010_00",
            "repeat_win_fam_won_true_before_call": "CS_Battle_Win",
        },
        "checks": audit.checks,
        "summary": {
            "checked": len(checked),
            "passed": len(checked) - len(failed),
            "failed": len(failed),
            "skipped": len(skipped),
            "result": "PASS" if not failed else "FAIL",
        },
    }
    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(
            json.dumps(result, indent=1, sort_keys=False) + "\n",
            encoding="utf-8",
            newline="\n",
        )
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
