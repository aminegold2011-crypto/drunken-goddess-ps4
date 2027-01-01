#!/usr/bin/env python3
"""Independent original-exe + Kismet + port audit for fix12a (agent-52 helper).

Scope: F2 MarkFamWon polarity / T26 script selection, the bIsRecoverCoinFlip
default gate, the decoded HideCoinUI -> out_coin_ui(WB_MainGame) sink, and the
F2/F7 saved-progress -> session bridge + round-progress write-back (a9 f8db4ee9
+ a17 75c2f4aa ported onto the fix12a integration tree).

The audit is deliberately independent of a53's naming-specific regexes: it
checks the original shipping exe instruction anchors directly (PE VA->file
offset), the committed Kismet state_probe excerpt, and semantic properties of
the port source (which variable is sampled once from MarkFamWon and how the
true/false branches map to CS_EVENT_010_00 / CS_Battle_Win).

Usage:
  python tools/parity/fix12a_agent52_polarity_bridge_audit.py \
      --repo-root . --original-root C:\\dgps4-cache\\original \
      --out reports/evidence/fix12a/agent-52/fix12a_agent52_polarity_bridge_audit.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import struct
import sys
from pathlib import Path

SCHEMA = "dgps4.fix12a-agent52-polarity-bridge-audit/1"
TOOL = "tools/parity/fix12a_agent52_polarity_bridge_audit.py"

EXE_REL = "PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
TABLE_FILE_OFFSET = 0x7918510
TABLE_ENTRY_INDEX = 101
VA_MARKFAMWON_THUNK = 0x144D248F0
VA_MARKFAMWON_IMPL = 0x144E0D530
VA_RESET_PROGRESS_FN = 0x144E106F0

KISMET_REL = "reports/evidence/fix12/agent-53/bustbartender_markfamwon_kismet_excerpt.json"
A53_EVIDENCE_REL = "reports/evidence/fix12/agent-53/f2_markfamwon_polarity_audit.json"
MAIN_SESSION_REL = "src/gameplay/main_game_session.cpp"
MAIN_SESSION_H_REL = "src/gameplay/main_game_session.h"
SEARCH_CPP_REL = "src/gameplay/search_runtime.cpp"
SEARCH_H_REL = "src/gameplay/search_runtime.h"
BRIDGE_H_REL = "src/gameplay/saved_progress_bridge.h"
ENGINE_CPP_REL = "src/ps4_app/runtime_engine.cpp"
ENGINE_H_REL = "src/ps4_app/runtime_engine.h"
TEST_CPP_REL = "tests/ps4_app/test_fix12_agent9_saved_progress_bridge.cpp"

# Exact byte anchors of MarkFamWon impl / ResetOrTransitionCore reset path
# (matches a53's llvm-objdump disassembly; re-read from the original exe).
EXE_ANCHORS = [
    ("exe.impl.load_save_ptr", 0x144E0D53A, "488b99d8030000",
     "movq 0x3d8(%rcx),%rbx (load save data ptr)"),
    ("exe.impl.cmp_bfamwon", 0x144E0D5D2, "80bbb801000000",
     "cmpb $0x0,0x1b8(%rbx) (test bFamWon)"),
    ("exe.impl.je_set_path", 0x144E0D5D9, "740d",
     "je 0x144e0d5e8 (not set -> set path)"),
    ("exe.impl.already_set_returns_false", 0x144E0D5DB, "32c0",
     "xor al,al (already set -> return false)"),
    ("exe.impl.already_set_ret", 0x144E0D5E7, "c3",
     "retq after xor al,al"),
    ("exe.impl.newly_sets_bfamwon", 0x144E0D5E8, "c683b801000001",
     "movb $0x1,0x1b8(%rbx) (set bFamWon)"),
    ("exe.impl.jne_return_true", 0x144E0D5F6, "751d",
     "jne 0x144e0d615 (return true after set/broadcast)"),
    ("exe.impl.newly_returns_true", 0x144E0D61A, "b001",
     "movb $0x1,%al (newly set -> return true)"),
    ("exe.impl.ret_true", 0x144E0D621, "c3",
     "retq after mov al,1"),
    ("exe.reset.xor_esi", 0x144E10700, "33f6",
     "xorl %esi,%esi (reset zero value)"),
    ("exe.reset.clears_bfamwon", 0x144E1075A, "4088b7b8010000",
     "movb %sil,0x1b8(%rdi) (bFamWon = 0)"),
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def pe_sections(data: bytes):
    if data[:2] != b"MZ":
        raise ValueError("not MZ")
    pe_off = struct.unpack_from("<I", data, 0x3C)[0]
    if data[pe_off:pe_off + 4] != b"PE\0\0":
        raise ValueError("not PE")
    coff = pe_off + 4
    num_sections = struct.unpack_from("<H", data, coff + 2)[0]
    opt_size = struct.unpack_from("<H", data, coff + 16)[0]
    opt = coff + 20
    magic = struct.unpack_from("<H", data, opt)[0]
    image_base = struct.unpack_from("<Q", data, opt + 24)[0] if magic == 0x20B else struct.unpack_from("<I", data, opt + 28)[0]
    sec_off = opt + opt_size
    sections = []
    for i in range(num_sections):
        base = sec_off + i * 40
        name = data[base:base + 8].rstrip(b"\0").decode("ascii", "replace")
        vsize, vaddr, raw_size, raw_ptr = struct.unpack_from("<IIII", data, base + 8)
        sections.append((name, vaddr, vsize, raw_ptr, raw_size))
    return image_base, sections


def va_to_offset(sections, image_base: int, va: int):
    rva = va - image_base
    for _name, vaddr, vsize, raw_ptr, raw_size in sections:
        span = max(vsize, raw_size)
        if vaddr <= rva < vaddr + span:
            off = raw_ptr + (rva - vaddr)
            if off < raw_ptr + raw_size:
                return off
    return None


class Audit:
    def __init__(self) -> None:
        self.checks: list[dict] = []

    def add(self, cid: str, ok: bool, detail: str, actual=None) -> None:
        item = {"id": cid, "pass": bool(ok), "detail": detail}
        if actual is not None:
            item["actual"] = actual
        self.checks.append(item)

    def to_json(self) -> dict:
        failed = [c["id"] for c in self.checks if not c["pass"]]
        return {
            "schema": SCHEMA,
            "tool": TOOL,
            "summary": {
                "checks_total": len(self.checks),
                "checks_passed": len(self.checks) - len(failed),
                "checks_failed": len(failed),
                "failed": failed,
                "pass": not failed,
            },
            "checks": self.checks,
        }


def extract_body(text: str, signature_regex: str):
    m = re.search(signature_regex, text)
    if not m:
        return None
    start = text.find("{", m.end() - 1)
    if start < 0:
        return None
    depth = 0
    for i in range(start, len(text)):
        ch = text[i]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return text[start:i + 1]
    return None


def check_exe(audit: Audit, original_root: Path) -> dict:
    exe = original_root / EXE_REL
    info = {"relative_path": EXE_REL}
    if not exe.is_file():
        audit.add("exe.present", False, f"missing original exe at {EXE_REL}")
        return info
    data = exe.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    info["bytes"] = len(data)
    info["sha256"] = digest
    audit.add("exe.present", True, "original shipping exe read")
    audit.add("exe.sha256", digest == EXE_SHA256, "shipping exe sha256 pinned",
              {"expected": EXE_SHA256, "actual": digest})
    image_base, sections = pe_sections(data)
    info["pe_image_base"] = hex(image_base)

    # Name->thunk table entry 101 = MarkFamWon.
    entry_off = TABLE_FILE_OFFSET + TABLE_ENTRY_INDEX * 16
    name_va, thunk_va = struct.unpack_from("<QQ", data, entry_off)
    name_off = va_to_offset(sections, image_base, name_va)
    name = ""
    if name_off is not None:
        end = data.find(b"\0", name_off)
        name = data[name_off:end].decode("ascii", "replace")
    info["table"] = {"entry_index": TABLE_ENTRY_INDEX, "entry_file_offset": hex(entry_off),
                     "name": name, "name_va": hex(name_va), "exec_thunk_va": hex(thunk_va)}
    audit.add("exe.table_entry_markfamwon",
              name == "MarkFamWon" and thunk_va == VA_MARKFAMWON_THUNK,
              "exec table entry 101 = MarkFamWon -> thunk 0x144d248f0",
              {"name": name, "thunk": hex(thunk_va)})

    thunk_off = va_to_offset(sections, image_base, VA_MARKFAMWON_THUNK)
    call_va = VA_MARKFAMWON_THUNK + 0x1E  # 0x144d2490e
    call_off = va_to_offset(sections, image_base, call_va)
    calls_impl = False
    store_al = False
    if thunk_off is not None and call_off is not None:
        rel = struct.unpack_from("<i", data, call_off + 1)[0]
        target = call_va + 5 + rel
        calls_impl = data[call_off] == 0xE8 and target == VA_MARKFAMWON_IMPL
        store_al = data[call_off + 5:call_off + 7] == bytes.fromhex("8803")
    info["thunk"] = {"va": hex(VA_MARKFAMWON_THUNK), "call_va": hex(call_va),
                     "calls_impl": calls_impl, "stores_al_to_ptr": store_al}
    audit.add("exe.thunk_calls_impl", calls_impl,
              "thunk 0x144d248f0 callq rel32 resolves to impl 0x144e0d530")
    audit.add("exe.thunk_stores_return_bool", store_al,
              "movb %al,(%rbx) after call returns MarkFamWon bool")

    for cid, va, hexbytes, detail in EXE_ANCHORS:
        off = va_to_offset(sections, image_base, va)
        expected = bytes.fromhex(hexbytes)
        ok = off is not None and data[off:off + len(expected)] == expected
        actual = data[off:off + len(expected)].hex() if off is not None else None
        audit.add(cid, ok, f"{detail} @ {hex(va)}", {"expected": hexbytes, "actual": actual})

    # Branch targets in impl.
    je_off = va_to_offset(sections, image_base, 0x144E0D5D9)
    jne_off = va_to_offset(sections, image_base, 0x144E0D5F6)
    branch_ok = False
    if je_off is not None and jne_off is not None:
        je_target = 0x144E0D5D9 + 2 + struct.unpack_from("<b", data, je_off + 1)[0]
        jne_target = 0x144E0D5F6 + 2 + struct.unpack_from("<b", data, jne_off + 1)[0]
        branch_ok = je_target == 0x144E0D5E8 and jne_target == 0x144E0D615
    audit.add("exe.impl.branch_targets", branch_ok,
              "je -> 0x144e0d5e8 (set path), jne -> 0x144e0d615 (true return)")

    audit.add("exe.reset_fn", va_to_offset(sections, image_base, VA_RESET_PROGRESS_FN) is not None,
              "ResetOrTransitionCore impl VA 0x144e106f0 maps to file bytes")
    return info


def check_kismet(audit: Audit, repo_root: Path) -> dict:
    kpath = repo_root / KISMET_REL
    apath = repo_root / A53_EVIDENCE_REL
    info = {"excerpt": KISMET_REL}
    if not kpath.is_file() or not apath.is_file():
        audit.add("kismet.files_present", False, "Kismet excerpt or a53 evidence missing")
        return info
    kdoc = json.loads(kpath.read_text(encoding="utf-8"))
    adoc = json.loads(apath.read_text(encoding="utf-8"))
    st = kdoc.get("statements", {})
    info["excerpt_sha256"] = sha256_file(kpath)
    info["source_blob_sha256"] = kdoc.get("provenance", {}).get("source_blob_sha256")

    audit.add("kismet.provenance_matches_a53",
              kdoc.get("provenance", {}).get("source_blob_sha256")
              == adoc.get("original_kismet", {}).get("source_blob_sha256")
              and kdoc.get("provenance", {}).get("export_name", "").endswith(
                  "ExecuteUbergraph_GA_MainGameState_BustBartender"),
              "state_probe excerpt source blob matches a53 polarity audit provenance")

    s4349 = st.get("4349", "")
    audit.add("kismet.4349_markfamwon_into_return_var",
              "BCS_PlayerProgressSubsystem:MarkFamWon" in s4349
              and "CallFunc_MarkFamWon_ReturnValue" in s4349,
              "@4349 calls MarkFamWon into CallFunc_MarkFamWon_ReturnValue")
    s4391 = st.get("4391", "")
    audit.add("kismet.4391_temp_bool_gets_return",
              "CallFunc_MarkFamWon_ReturnValue" in s4391 and "Temp_bool_Variable" in s4391,
              "@4391 Temp_bool_Variable = MarkFamWon return")
    s4410 = st.get("4410", "")
    audit.add("kismet.4410_var1_event010",
              "CS_EVENT_010_00" in s4410 and "Temp_object_Variable_1" in s4410,
              "@4410 Temp_object_Variable_1 = CS_EVENT_010_00")
    s4429 = st.get("4429", "")
    audit.add("kismet.4429_var2_battlewin",
              "CS_Battle_Win" in s4429 and "Temp_object_Variable_2" in s4429,
              "@4429 Temp_object_Variable_2 = CS_Battle_Win")
    s4546 = st.get("4546", "")
    # SwitchValue: EX_True case -> Temp_object_Variable_1 (CS_EVENT_010_00),
    # EX_False case -> Temp_object_Variable_2 (CS_Battle_Win), IndexTerm
    # Temp_bool_Variable.  Order in the serialized text: Cases[0]=False, Cases[1]=True.
    true_case = re.search(r"CaseIndexValueTerm:EX_True\(\)\s+CaseTerm:EX_LocalVariable\(Variable=\{New:\{Path:\[Temp_object_Variable_1\]", s4546)
    false_case = re.search(r"CaseIndexValueTerm:EX_False\(\)\s+CaseTerm:EX_LocalVariable\(Variable=\{New:\{Path:\[Temp_object_Variable_2\]", s4546)
    audit.add("kismet.4546_switch_true_event010_false_battlewin",
              bool(true_case) and bool(false_case)
              and "IndexTerm=EX_LocalVariable(Variable={New:{Path:[Temp_bool_Variable]" in s4546
              and "CBS_AsyncAction_RunScript:RunScriptAsync" in s4546,
              "@4546 SwitchValue(Temp_bool_Variable): true->CS_EVENT_010_00, false->CS_Battle_Win, RunScriptAsync")
    s6117 = st.get("6117", "")
    audit.add("kismet.recover_gate_default_skips_coinflip",
              "bIsRecoverCoinFlip" in s6117 and "CodeOffset=6168" in s6117
              and "Start CoinFlip" in st.get("6153", "") and "Bust" in st.get("6168", ""),
              "@6117 JumpIfNot bIsRecoverCoinFlip -> @6168 Bust (Start CoinFlip @6153 opt-in only)")
    a53_ok = (adoc.get("original_kismet", {}).get("mapping", {})
              == {"mark_fam_won_true": "CS_EVENT_010_00",
                  "mark_fam_won_false": "CS_Battle_Win"}
              and adoc.get("original_exe", {}).get("impl", {}).get("va") == "0x144e0d530"
              and adoc.get("original_exe", {}).get("reset", {}).get("clear_0x1b8_va") == "0x144e1075a"
              and all(c.get("pass") is True for c in adoc.get("checks", [])))
    audit.add("kismet.a53_evidence_consistent", a53_ok,
              "a53 polarity audit evidence: 36/36 checks pass, mapping true->CS_EVENT_010_00 false->CS_Battle_Win")
    return info


def check_port(audit: Audit, repo_root: Path) -> dict:
    session = read_text(repo_root / MAIN_SESSION_REL)
    session_h = read_text(repo_root / MAIN_SESSION_H_REL)
    search_cpp = read_text(repo_root / SEARCH_CPP_REL)
    search_h = read_text(repo_root / SEARCH_H_REL)
    bridge_h = read_text(repo_root / BRIDGE_H_REL)
    engine_cpp = read_text(repo_root / ENGINE_CPP_REL)
    engine_h = read_text(repo_root / ENGINE_H_REL)
    test_cpp = read_text(repo_root / TEST_CPP_REL)

    cls_idx = session.find("class BustBartenderState")
    body = None
    if cls_idx >= 0:
        m = re.search(r"void\s+on_enter\s*\([^)]*\)\s*(?:override\s*)?\{", session[cls_idx:])
        if m:
            start = cls_idx + m.end() - 1
            depth = 0
            for k in range(start, len(session)):
                if session[k] == "{":
                    depth += 1
                elif session[k] == "}":
                    depth -= 1
                    if depth == 0:
                        body = session[start:k + 1]
                        break
    if body is None:
        audit.add("port.bustbartender_block_found", False, "BustBartenderState::on_enter not found")
        return {}

    audit.add("port.bustbartender_block_found", True, "BustBartenderState::on_enter body extracted")
    mark_calls = re.findall(r"([A-Za-z_][A-Za-z0-9_]*)\s*=\s*ctx\.progress->mark_fam_won\(\)\s*;", body)
    mark_any = re.findall(r"mark_fam_won\s*\(", body)
    audit.add("port.single_markfamwon_call_assigned_to_bool",
              len(mark_calls) == 1 and len(mark_any) == 1,
              "exactly one MarkFamWon call sampled once into a named bool",
              {"assigned": mark_calls, "call_count": len(mark_any)})
    var = mark_calls[0] if mark_calls else "?"
    sel_ok = bool(re.search(
        r'const\s+std::string\s+script_id\s*=\s*' + re.escape(var)
        + r'\s*\?\s*"CS_EVENT_010_00"\s*:\s*"CS_Battle_Win"\s*;', body))
    trace_ok = ('"MarkFamWon=" + bool_text(' + var + ') + " -> " +' in body)
    audit.add("port.selector_newly_won_true_cs_event_010_00",
              sel_ok and trace_ok,
              f"script_id = {var} ? CS_EVENT_010_00 : CS_Battle_Win; trace records MarkFamWon=<{var}> -> <script>",
              {"selector_ok": sel_ok, "trace_ok": trace_ok, "sampled_var": var})
    audit.add("port.no_inverted_selector",
              "was_fam_won" not in body
              and not re.search(r'fam_won\(\)\s*\?\s*"CS_Battle_Win"', body)
              and not re.search(r'!\s*ctx\.progress->fam_won\(\)\s*\?\s*"CS_EVENT_010_00"', body),
              "no already-won / negated selector maps to CS_Battle_Win on MarkFamWon true")

    # Recover-coin-flip opt-in branch must precede the MarkFamWon/script path and
    # be the only place WB_CoinFlip is created in this state.
    mark_pos = body.find("mark_fam_won()")
    last_coinflip = body.rfind("WB_CoinFlip")
    recover_gate = "recover coin flip true:" in body or "recover coin flip" in body.lower()
    audit.add("port.recover_gate_before_mark_path",
              recover_gate and mark_pos > 0 and last_coinflip != -1 and last_coinflip < mark_pos,
              "bIsRecoverCoinFlip opt-in Start CoinFlip branch precedes MarkFamWon; default path creates no WB_CoinFlip",
              {"mark_pos": mark_pos, "last_wb_coinflip_pos": last_coinflip})
    audit.add("port.out_coin_ui_sink",
              'ctx.presentation->out_coin_ui("WB_MainGame")' in session
              and "void MemoryPresentationService::out_coin_ui(" in session
              and "void out_coin_ui(" in session_h,
              "HideCoinUI decoded command reaches out_coin_ui(WB_MainGame) sink")

    # a9 restore + resets.
    restore_body = extract_body(session, r"void\s+MemoryProgressService::restore_saved_progress\s*\([^)]*\)[^{]*")
    audit.add("bridge.restore_impl_semantics",
              restore_body is not None
              and "snapshot_.fam_won = saved_has_won_against_fam;" in restore_body
              and "snapshot_.achieved_endings.clear();" in restore_body
              and "std::find(snapshot_.achieved_endings.begin()" in restore_body,
              "MemoryProgressService::restore_saved_progress sets fam_won and dedup-appends endings")
    reset_body = extract_body(session, r"void\s+MemoryProgressService::reset_progress_for_new_game\s*\([^)]*\)[^{]*") or ""
    newgame_body = extract_body(session, r"void\s+MemoryProgressService::start_new_game_with_difficulty\s*\([^)]*\)[^{]*") or ""
    audit.add("bridge.reset_clears_fam_won_keeps_endings",
              reset_body.count("reset_recovered_progress_baseline();") == 1
              and reset_body.count("snapshot_.fam_won = false;") == 1
              and "achieved_endings.clear" not in reset_body
              and newgame_body.count("reset_recovered_progress_baseline();") == 1
              and newgame_body.count("snapshot_.fam_won = false;") == 1
              and "achieved_endings.clear" not in newgame_body,
              "ResetProgressForNewGame / StartNewGameWithDifficulty clear fam_won only (endings persist)")

    apply_body = extract_body(search_cpp, r"void\s+SearchRuntime::apply_round_progress_to_saved_profile\s*\([^)]*\)[^{]*")
    audit.add("bridge.search_apply_round_progress_semantics",
              apply_body is not None
              and "base_profile_.has_won_against_fam = has_won_against_fam;" in apply_body
              and "state_.endings_achieved.push_back(id);" in apply_body
              and "base_profile_.achieved_ending_ids.push_back(token);" in apply_body,
              "SearchRuntime::apply_round_progress_to_saved_profile writes fam_won both ways + appends endings")
    reset_search = extract_body(search_cpp, r"void\s+SearchRuntime::reset_saved_fam_won_for_new_game\s*\([^)]*\)[^{]*")
    audit.add("bridge.search_reset_helper",
              reset_search is not None
              and "base_profile_.has_won_against_fam = false;" in reset_search
              and "achieved_ending_ids" not in reset_search,
              "SearchRuntime::reset_saved_fam_won_for_new_game clears only has_won_against_fam")
    audit.add("bridge.header_contract",
              "struct SavedProgressBridge" in bridge_h
              and "saved_progress_from_bcs_save" in bridge_h
              and "saved_progress_from_profile_save" in bridge_h
              and "parse_saved_ending_token" in bridge_h
              and "restore_saved_progress(MemoryProgressService&" in bridge_h,
              "saved_progress_bridge.h provides BCS/Profile mappers + restore_saved_progress")

    # RuntimeEngine wiring.
    ng_pos = engine_cpp.find("reset_saved_fam_won_for_new_game();")
    save_pos = engine_cpp.find("search_runtime->export_profile()", ng_pos if ng_pos > 0 else 0)
    audit.add("bridge.runtime_newgame_resets_before_save",
              0 < ng_pos < save_pos,
              "begin_new_game resets saved fam_won before persistence->save_profile")
    launch_pos = engine_cpp.find("bool RuntimeEngine::Impl::launch_gameplay")
    launch_body = extract_body(engine_cpp, r"bool\s+RuntimeEngine::Impl::launch_gameplay\s*\([^)]*\)[^{]*") or ""
    seed_pos = launch_body.find("restore_saved_progress(*session_progress, bridge);")
    round_pos = launch_body.find("run_full_round_scenario(")
    wb_pos = launch_body.find("apply_round_progress_to_saved_profile(round_fam_won,")
    persist_pos = launch_body.find("search_runtime->persist();")
    audit.add("bridge.runtime_launch_seeds_progress",
              seed_pos > 0 and 0 < seed_pos < round_pos and "saved_progress_from_profile_save" in launch_body[:seed_pos],
              "launch_gameplay seeds MemoryProgressService from saved profile before run_full_round_scenario")
    audit.add("bridge.runtime_round_writeback_persists",
              round_pos > 0 and wb_pos > round_pos and persist_pos > wb_pos
              and "(void)search_runtime->persist()" not in launch_body
              and "status.gameplay_progress_written_back = persisted;" in launch_body
              and "const bool round_fam_won = session_progress->fam_won();" in launch_body
              and "import_profile_save(" in launch_body[wb_pos:persist_pos + 200],
              "launch_gameplay writes round fam_won/endings back to SearchRuntime, syncs story_state, persists profile (checked result)")
    audit.add("bridge.status_fields",
              all(f in engine_h for f in [
                  "gameplay_progress_seeded_from_save", "gameplay_saved_has_won_against_fam",
                  "gameplay_saved_achieved_ending_count", "gameplay_progress_written_back",
                  "gameplay_persisted_has_won_against_fam",
                  "gameplay_persisted_achieved_ending_count"]),
              "RuntimeEngineStatus exposes seeded + persisted bridge fields")
    audit.add("bridge.test_pins_bridge_and_writeback",
              all(tok in test_cpp for tok in [
                  "restore_saved_progress", "save_bcs_savegame_file", "load_bcs_savegame_file",
                  "CS_EVENT_010_00", "CS_Battle_Win", "MarkFamWon=false -> CS_Battle_Win",
                  "apply_round_progress_to_saved_profile", "gameplay_progress_written_back",
                  "gameplay_persisted_has_won_against_fam", "reloaded post-Retry"])
              and re.search(r"CHECK_STR\(fresh\.trace_hash,\s*std::string\(\"[0-9a-f]{16}\"\)\)", test_cpp) is not None,
              "bridge regression test pins polarity, GVAS roundtrip, engine seeding/reset + post-round write-back")
    return {"sampled_var": var}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo-root", default=".")
    ap.add_argument("--original-root", default=r"C:\dgps4-cache\original")
    ap.add_argument("--out", default="")
    args = ap.parse_args()
    repo_root = Path(args.repo_root).resolve()
    original_root = Path(args.original_root)

    audit = Audit()
    result = {"exe": check_exe(audit, original_root)}
    if audit.checks and not audit.checks[0]["pass"]:
        pass
    else:
        result["kismet"] = check_kismet(audit, repo_root)
        result["port"] = check_port(audit, repo_root)
    doc = audit.to_json()
    doc["result"] = result
    for c in doc["checks"]:
        print(f"[{'PASS' if c['pass'] else 'FAIL'}] {c['id']}: {c['detail']}")
    s = doc["summary"]
    print(f"fix12a-agent52-polarity-bridge: checked={s['checks_total']} passed={s['checks_passed']} "
          f"failed={s['checks_failed']} -> {'PASS' if s['pass'] else 'FAIL'}")
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    return 0 if s["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
